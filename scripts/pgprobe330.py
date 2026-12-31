"""PostgreSQL-Prüfauftrag im lokalen Labor. Keine Verbindung zu einem Studio."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.common import AppError, SITES
from app.pgspeicher330 import Lab, Order, Writer


def _check(ok):
    if not ok:
        raise AssertionError("Die PostgreSQL-Probe hat einen abweichenden Stand festgestellt.")


def _expect_error(action,code):
    try:
        action()
    except AppError as error:
        if error.code==code:
            return
        raise
    raise AssertionError("Eine erwartete Ablehnung ist ausgeblieben.")


def _race(actions):
    ready = threading.Barrier(len(actions),timeout=15)

    def call(action):
        ready.wait()
        try:
            return action()
        except AppError as error:
            if error.code not in ("DB_CONFLICT","STALE_WRITER","LAB_LOCKED"):
                raise
            return error.code

    with ThreadPoolExecutor(max_workers=len(actions)) as pool:
        return list(pool.map(call,actions))


class _Interrupted(Writer):
    def _before_commit(self):
        # Die SQL-Funktion hat geschrieben, aber die Transaktion ist noch offen.
        os._exit(73)


class _LostReply(Writer):
    def _after_commit(self):
        # Erfolgreich gespeichert, der Auftraggeber erhält keine Quittung.
        os._exit(74)


def _worker():
    spec = json.loads(sys.stdin.readline())
    writer = (_LostReply if spec["after"] else _Interrupted)(**spec["writer"])
    writer.submit(Order(**spec["order"]))
    raise AssertionError("Erwarteter Prozessabbruch ist ausgeblieben.")


def _interrupt(writer,order,*,after):
    payload = dict(writer=asdict(writer),order=asdict(order),after=after)
    child = subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--abbruch"],
                           cwd=ROOT,input=json.dumps(payload),text=True,timeout=35)
    _check(child.returncode==(74 if after else 73))


def _one_site(lab,site):
    a,b = lab.writer("service",site),lab.writer("service",site)
    first = Order(site,"auftrag-01",0,4)
    replies = _race([lambda:a.submit(first),lambda:b.submit(first)])
    _check(replies[0][0]==replies[1][0] and sorted(r[1] for r in replies)==[False,True])
    _expect_error(lambda:a.submit(replace(first,units=5)),"DB_CONFLICT")

    # Verschiedene Kennungen konkurrieren um dieselbe Standortrevision.
    conflicting = _race([lambda:a.submit(Order(site,"auftrag-02-a",1,2)),
                         lambda:b.submit(Order(site,"auftrag-02-b",1,2))])
    _check(conflicting.count("DB_CONFLICT")==1)
    before = lab.snapshot("admin")
    pending = Order(site,"auftrag-03",2,3)
    _interrupt(a,pending,after=False)
    _check(lab.snapshot("admin")==before)
    receipt,repeat = b.submit(pending)
    _check(not repeat and (receipt.revision,receipt.total)==(3,9))

    confirmed = Order(site,"auftrag-04",3,4)
    _interrupt(a,confirmed,after=True)
    receipt,repeat = b.submit(confirmed)
    _check(repeat and (receipt.revision,receipt.total)==(4,13))
    return first,replies[0][0]


def _overlap(lab):
    # Beide Standorte müssen gleichzeitig mit offenen Schreibtransaktionen
    # hier ankommen. Eine globale Schreibsperre würde die Probe scheitern lassen.
    gates = threading.Barrier(len(SITES)+1,timeout=15)
    release = threading.Event()

    class Held(Writer):
        def _before_commit(self):
            gates.wait()
            _check(release.wait(15))

    def submit(site):
        writer = Held(lab.key,lab.generation,site,"service")
        return writer.submit(Order(site,"auftrag-05",4,1))

    with ThreadPoolExecutor(max_workers=len(SITES)) as pool:
        results = [pool.submit(submit,site) for site in SITES]
        try:
            gates.wait()
            _expect_error(lambda:lab.switch("admin"),"LAB_LOCKED")
        finally:
            release.set()
        for result in results:
            receipt,repeated = result.result(timeout=15)
            _check(not repeated and receipt.total==14)


def run():
    lab = Lab.create("admin")
    initial = {site:_one_site(lab,site) for site in SITES}
    _overlap(lab)
    changes = _race([lambda:lab.switch("admin"),lambda:lab.switch("admin")])
    active, = [item for item in changes if isinstance(item,Lab)]
    _check(active.generation==2 and any(x in ("STALE_WRITER","LAB_LOCKED") for x in changes))
    for site in SITES:
        old,new = lab.writer("service",site),active.writer("service",site)
        first,original = initial[site]
        order = Order(site,"auftrag-06",5,2)
        _expect_error(lambda:old.submit(order),"STALE_WRITER")
        _expect_error(lambda:old.submit(first),"STALE_WRITER")
        _check(new.submit(first)==(original,True))
        receipt,repeat = new.submit(order)
        _check(not repeat and (receipt.revision,receipt.total,receipt.generation)==(6,16,2))

    saved = active.snapshot("admin")
    _check(saved.totals==tuple((s,6,16) for s in SITES))
    replacement = Lab.restore("admin",saved)
    _check(replacement.key!=active.key and replacement.snapshot("admin")==saved)
    return dict(passed=True,synthetic=True,generation=active.generation,
                standorte=[dict(standort=s,quittungen=r,einheiten=t) for s,r,t in saved.totals],
                abbrueche_vor_commit=len(SITES),abbrueche_nach_commit=len(SITES),
                parallele_transaktionen=len(SITES),altschreiber_gesperrt=True,rueckspiel=True)


if __name__=="__main__":
    try:
        if sys.argv[1:]==["--abbruch"]:
            _worker()
        elif len(sys.argv)==1:
            print(json.dumps(run(),sort_keys=True))
        else:
            sys.exit("Ohne Argumente im isolierten PostgreSQL-Labor starten.")
    except AppError as error:
        sys.exit(str(error))
