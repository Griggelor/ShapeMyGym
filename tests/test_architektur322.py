"""Startgrenzen und Wettlauf um den letzten Platz, mit getrennten lokalen Prozessen."""
import ast
from contextlib import closing, ExitStack
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from app import db
from app.common import AppError,SITES
from app.server import Service,build

ROOT=Path(__file__).resolve().parents[1]
CHILD="""
from app.server import Service
from app.common import AppError
import sys,json
s=Service(sys.argv[1])
site,login=sys.argv[2:]
token=s.request('', 'login',dict(login=login))['session']
def req(op,**d):
    return s.request(token,op,dict(d,_site=site,version=1))
c=req('member.home')['courses'][0]
print(json.dumps(c),flush=True)
if sys.stdin.readline().strip()!='start':raise SystemExit(2)
try:
    result=req('member.booking',id=c['id'],intent='book',revision=c['revision'],request_id='kurs-' + login)
except AppError as e:
    result=dict(error=str(e))
print(json.dumps(result),flush=True)
"""


def login(s,name,site):
    token=s.request("","login",dict(login=name))["session"]
    return lambda op,**data:s.request(token,op,dict({"_site":site},**data))


class Grenzen(unittest.TestCase):
    def test_imports(self):
        for name in ("server","finance","access","settings322","studio","db","common","operations","member","facility"):
            tree=ast.parse((ROOT/"app"/(name+".py")).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node,ast.ImportFrom):
                    names=[(node.module or "")+"."+x.name for x in node.names]
                elif isinstance(node,ast.Import):
                    names=[x.name for x in node.names]
                else:continue
                for path in names:
                    module=path.lstrip(".").removeprefix("app.").split(".")[0]
                    self.assertFalse(module.startswith(("sim_","simulator","lab","twin")) and
                        not (name=="server" and module=="lab_bridge322"),(name,path))

    def test_server_only(self):
        code="""
import sys,tempfile
from app.server import build
with tempfile.TemporaryDirectory() as t,build(t+'/studio.sqlite3') as srv:
    s=srv.service
    key=s.request('','login',dict(login='admin'))['session']
    for op in ('state','studio.profileCatalog'):
        s.request(key,op,dict(_site='Nord'))
    assert not any(n.startswith(('app.sim_', 'app.simulator','app.lab','app.twin')) for n in sys.modules)
    assert not any(n.startswith('sim/') for n in srv.assets)
"""
        subprocess.run([sys.executable,"-B","-c",code],cwd=ROOT,check=True,timeout=30)

    def test_frontend(self):
        view=(ROOT/"web/settings322.js").read_text(encoding="utf-8")
        self.assertNotIn("localStorage",view)
        self.assertNotIn("fetch(",view)
        self.assertIn("call('studio.profileCatalog'",view)
        for file in ("member.html","member.js"):
            mobile=(ROOT/"web"/file).read_text(encoding="utf-8")
            self.assertNotIn("settings322",mobile)
            self.assertNotIn("studio.profile",mobile)

    def test_nord(self):
        self.check_course(0)

    def test_sued(self):
        self.check_course(1)

    def check_course(self,idx):
        site=SITES[idx]
        with tempfile.TemporaryDirectory() as folder,ExitStack() as stack:
            path=Path(folder)/"studio.sqlite3"
            service=Service(path)
            admin=login(service,"admin",site)
            names=["probe1","probe2"]
            members=[10*idx+1,10*idx+3]
            with closing(db.connect(path)) as conn:
                conn.execute("UPDATE courses SET capacity=1 WHERE site=?",(site,))
                conn.executemany("INSERT INTO users(login,role,site,member_id,demo) VALUES(?,'member',?,?,1)",
                                 [(name,site,mid) for name,mid in zip(names,members)])
            processes=[]
            for name in names:
                child=stack.enter_context(subprocess.Popen(
                    [sys.executable,"-B","-c",CHILD,str(path),site,name],cwd=ROOT,
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="utf-8"))
                stack.callback(lambda p=child:p.kill() if p.poll() is None else None)
                processes.append(child)
            before=[json.loads(child.stdout.readline()) for child in processes]
            self.assertEqual(before[0],before[1])
            self.assertEqual((before[0]["booked"],before[0]["capacity"]),(0,1))
            for child in processes:
                child.stdin.write("start\n")
                child.stdin.flush()
            results=[]
            for child in processes:
                self.assertEqual(child.wait(timeout=25),0)
                results.append(json.loads(child.stdout.readline()))
            self.assertEqual(sum(r.get("intent")=="book" for r in results),1)
            loser=next(i for i,r in enumerate(results) if "error" in r)
            self.assertIn("aktualisieren",results[loser]["error"])
            winner=1-loser
            course=admin("state")["courses"][0]
            self.assertEqual([b["member_id"] for b in course["bookings"]],[members[winner]])
            self.assertGreater(course["bookings"][0]["booking_id"],0)
            client=login(service,names[loser],site)
            with self.assertRaises(AppError) as err:
                client("member.home",version=1,_site=SITES[1-idx])
            self.assertEqual(err.exception.status,403)
            with self.assertRaises(AppError):client("member.home",version=2)
            fresh=client("member.home",version=1)["courses"][0]
            self.assertEqual((fresh["position"],fresh["booked"]),(0,1))
            wait=dict(version=1,id=course["id"],intent="wait",revision=fresh["revision"],request_id="warteliste-322")
            client("member.booking",**wait)
            self.assertEqual(client("member.home",version=1)["courses"][0]["waiting"],1)
            after=Service(path)
            again=login(after,names[winner],site)
            self.assertTrue(again("member.booking",version=1,id=course["id"],intent="book",
                revision=before[0]["revision"],request_id="kurs-"+names[winner])["duplicate"])
            self.assertTrue(login(after,names[loser],site)("member.booking",**wait)["duplicate"])
            # Eigenständiger Spielstand und eigenes Mitglied derselben Nummer.
            with build(Path(folder)/"spiel-1.sqlite3",simulator=True) as lab:
                lab_admin=login(lab.service,"admin",site)
                separate=lab_admin("state")["courses"][0]
                self.assertEqual(separate["booked"],0)
                lab_admin("studio.book",id=separate["id"],member_id=members[loser],
                          revision=separate["revision"],intent="book",request_id="labor-kurs-322")
                self.assertEqual(lab_admin("state")["courses"][0]["booked"],1)
                self.assertEqual(admin("state")["courses"][0]["booked"],2)
            current=again("member.home",version=1)["courses"][0]
            again("member.booking",version=1,id=course["id"],intent="cancel",
                  revision=current["revision"],request_id="storno-322")
            promoted=client("member.home",version=1)["courses"][0]
            self.assertEqual((promoted["position"],promoted["waiting"]),(1,0))
            self.assertEqual([b["member_id"] for b in admin("state")["courses"][0]["bookings"]],[members[loser]])
