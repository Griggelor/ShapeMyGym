"""Zwei unabhängige Anmeldedatenbanken, eine gemeinsame Kursvergabe im PostgreSQL-Labor."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict
from datetime import timedelta
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import db, pgkurse331 as courses, pgspeicher330 as pg
from app.common import AppError, SITES, berlin, ensure
from app.server import Service


def check(ok):
    if not ok:
        raise AssertionError("Abweichende Kursvergabe im privaten Prüflabor.")


def expect(code, action):
    try:
        action()
    except AppError as error:
        check(error.code==code)
        return
    raise AssertionError("Die erwartete Ablehnung ist ausgeblieben.")


def body(revision=0, intent="book", cid=1):
    return dict(version=1,id=cid,revision=revision,intent=intent,
                request_id=f"kurs-{cid:02d}-{revision:02d}")


def actors():
    for index,site in enumerate(SITES):
        for i in range(1,4):
            mid = 10*index+i
            yield site, f"konto-{mid}", mid


class Portal(Service):
    """SQLite dient allein der lokalen Demo-Anmeldung. Keine parallele Kurskopie pflegen."""
    def __init__(self,path,lab):
        super().__init__(path,demo=True)
        self.lab = lab
        self.tokens = {}
        with closing(db.connect(self.path)) as conn:
            for site,login,mid in actors():
                conn.execute("INSERT INTO users(login,role,site,member_id,demo) VALUES(?,'member',?,?,1)",
                             (login,site,mid))
                self.tokens[site,mid%10] = self.request("","login",dict(login=login))["session"]

    def request(self,session,op,data):
        ensure(op in ("login","logout","member.home","member.booking"))
        return super().request(session,op,data)

    def dispatch(self,conn,ctx,op,d):
        account = courses.Account.from_context(self.lab,ctx)
        if op=="member.booking":
            return account.submit(d)
        ensure(op=="member.home" and d==dict(version=1))
        return account.courses()

    def send(self,site,index,order):
        return self.request(self.tokens[site,index],"member.booking",dict(order,_site=site))

    def home(self,site,index):
        return self.request(self.tokens[site,index],"member.home",dict(version=1,_site=site))


def race(actions):
    ready = threading.Barrier(len(actions),timeout=15)

    def attempt(action):
        ready.wait()
        try:
            return action()
        except AppError as error:
            if error.code=="RULE" and error.status==400:
                return None
            raise

    with ThreadPoolExecutor(max_workers=len(actions)) as pool:
        return list(pool.map(attempt,actions))


def last_place(left,right,site):
    replies = race([lambda:left.send(site,1,body()),lambda:right.send(site,2,body())])
    check(replies.count(None)==1)
    second = replies.index(None)+1
    first = 3-second
    check(replies[first-1]==dict(id=1,intent="book",revision=1,version=1))
    row = right.home(site,second)[0]
    check(row["booked"]==1 and row["position"]==0 and row["revision"]==1)
    wait = body(1,"wait")
    twins = race([lambda:left.send(site,second,wait),lambda:right.send(site,second,wait)])
    check(sorted(r.get("duplicate",False) for r in twins)==[False,True])
    check(all(r["revision"]==2 for r in twins))
    left.send(site,3,body(2,"wait"))
    right.send(site,second,body(3,"cancel"))
    left.send(site,second,body(4,"wait"))
    check(right.home(site,second)[0]["waiting"]==2)
    right.send(site,first,body(5,"cancel"))
    check(left.home(site,3)[0]["position"]==1 and left.home(site,second)[0]["waiting"]==1)
    check(right.send(site,first,body())==dict(replies[first-1],duplicate=True))
    expect("RULE",lambda:left.send(site,first,dict(body(),id=2)))
    return first


def worker():
    spec = json.loads(sys.stdin.readline())
    class Interrupted(courses.Account):
        def _before_commit(self):
            if not spec["after"]:
                os._exit(73)

        def _after_commit(self):
            os._exit(74)

    args = spec["account"]
    args["lab"] = pg.Lab(**args["lab"])
    Interrupted(**args).submit(spec["order"])
    raise AssertionError("Erwarteter Abbruch ausgeblieben.")


def interrupt(account,order,after):
    payload = dict(account=asdict(account),order=order,after=after)
    child = subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--abbruch"],
                           cwd=ROOT,input=json.dumps(payload),text=True,timeout=35)
    check(child.returncode==(74 if after else 73))


def switch(lab,right):
    reached = threading.Event()
    release = threading.Event()

    class Held(courses.Account):
        def _before_commit(self):
            reached.set()
            check(release.wait(25))

    account = Held(lab,"Nord","konto-1",1)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(account.submit,body(cid=2))
        try:
            check(reached.wait(15))
            expect("LAB_LOCKED",lambda:lab.switch("admin"))
            check(right.send("Sued",1,body(cid=2))["revision"]==1)
        finally:
            release.set()
        check(future.result(timeout=15)["revision"]==1)
    return lab.switch("admin")


def probe(folder):
    lab = pg.Lab.create("admin")
    start = (berlin()+timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    catalog = [(site,cid,start,1) for site in SITES for cid in (1,2,3)]
    courses.prepare(lab,"admin",catalog,list(actors()))
    left,right = [Portal(folder/f"portal-{i}.sqlite3",lab) for i in range(2)]
    winners = {site:last_place(left,right,site) for site in SITES}
    before = courses.snapshot(lab,"admin")
    check(len(before.receipts)==12 and len(before.places)==4)
    current = switch(lab,right)
    expect("STALE_WRITER",lambda:left.send("Nord",1,body(cid=2)))
    right.lab = current
    for site,first in winners.items():
        check(right.send(site,first,body())["duplicate"])
        name = "konto-"+str(10*SITES.index(site)+first)
        courses.set_enabled(current,"admin",site,name,False)
        expect("ACCESS_DENIED",lambda:right.send(site,first,body()))
        expect("ACCESS_DENIED",lambda:right.home(site,first))
    for site,login,mid in actors():
        if mid%10!=3:
            continue
        actor = courses.Account(current,site,login,mid)
        before = courses.snapshot(current,"admin")
        order = body(cid=3)
        interrupt(actor,order,False)
        check(courses.snapshot(current,"admin")==before)
        interrupt(actor,order,True)
        saved = courses.snapshot(current,"admin")
        check(right.send(site,3,order)["duplicate"])
        check(courses.snapshot(current,"admin")==saved and len(saved.receipts)==len(before.receipts)+1)
    final = courses.snapshot(current,"admin")
    check(len(final.receipts)==16 and len(final.places)==8)
    return dict(portale=2,standorte=len(SITES),letzte_plaetze=2,nachruecker=2,abbrueche=4,
                generation=current.generation,quittungen=len(final.receipts),belegungen=len(final.places))


if __name__=="__main__":
    if sys.argv[1:]==["--abbruch"]:
        worker()
    elif not sys.argv[1:]:
        with tempfile.TemporaryDirectory() as folder:
            print(json.dumps(probe(Path(folder))))
    else:
        raise SystemExit(2)
