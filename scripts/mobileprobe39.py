"""Zwei unabhängige App-Clients ohne Manager-Schlüssel. Nur Wegwerfbestand."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlsplit
import json
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.generationstest import ROOT, attach, check, process, one
from scripts.mitgliedsprobe38 import account, SITE


def request(url,path,body=None,key="",headers=None):
    target=urlsplit(url)
    check(target.hostname=="127.0.0.1" and target.port and not target.fragment,"Ungültiges lokales Ziel")
    values={"Origin":url[:-1],"Content-Type":"application/json"}
    if key:values["X-Device"]=key
    with closing(HTTPConnection("127.0.0.1",target.port,timeout=30)) as conn:
        conn.request("GET" if body is None else "POST",path,body,{**values,**(headers or {})})
        response=conn.getresponse()
        return response.status,response.read(),dict(response.getheaders())


class Phone:
    def __init__(self,grant):
        self.url=grant["url"]
        self.key=""
        self.key=self.call("link",code=grant["code"])["device"]

    def call(self,op,status=200,**body):
        if op not in ("link","logout","ticket"):body.setdefault("version",1)
        code,raw,_=request(self.url,"/v1/"+op,json.dumps(body),self.key)
        check(code==status,f"Geräteprobe · {op} · HTTP {code} statt {status}")
        return json.loads(raw)

    def course(self,cid):
        return one(self.call("home")["courses"],id=cid)


def pair(portal,label):
    return portal.call("devices.pair",label=label,_site=SITE)


def probe(directory):
    with process(ROOT,directory,"server",seed_date="2026-12-01") as server:
        with attach(server,ROOT,directory) as (mgr,version):
            owners=[account(mgr,u) for u in ("mitglied","gast")]
            mgr.call("devices.pair",_site=SITE,label="Leitung",expect=(403,))
            grants=[pair(u,"Testgerät") for u in owners]
            phones=[Phone(g) for g in grants]
            check(urlsplit(phones[0].url).port not in (mgr.port,server.port),"App-Port")
            a,b=phones
            check(a.call("home")["firstName"]!=b.call("home")["firstName"],"Konten getrennt")
            a.call("home",status=400,_site="Sued")
            a.call("sim.action",status=404)
            a.call("ops.view",status=404)
            mgr.call("studio.course",_site=SITE,title="Morgenkurs",coach="Studio",kind="Kurs",
                     starts="2026-12-28T09:00",capacity=1)
            item=one(a.call("home")["courses"],title="Morgenkurs")
            cid=item["id"]
            body=dict(version=1,id=cid,revision=item["revision"],request_id="app39-kurs-1",intent="book")
            def book(phone):
                return request(phone.url,"/v1/booking",json.dumps(body),phone.key)[0]
            with ThreadPoolExecutor(2) as pool:
                results=list(pool.map(book,phones))
            check(sorted(results)==[200,400],"Genau ein Platz wird verbindlich gebucht")
            win,wait=phones[results.index(200)],phones[results.index(400)]
            check(win.call("booking",**body)["duplicate"],"Buchungsquittung")
            current=wait.course(cid)
            check(not current["position"],"Keine automatische Warteliste")
            wait.call("booking",id=cid,revision=current["revision"],intent="wait",request_id="app39-warte-1")
            check(wait.course(cid)["waiting"]==1,"Warteliste")
            wait.call("calendar",status=400,id=cid,revision=wait.course(cid)["revision"])
            win.call("booking",id=cid,revision=win.course(cid)["revision"],intent="cancel",request_id="app39-absage")
            current=wait.course(cid)
            check(current["position"]==1 and current["waiting"]==0,"Nachrücken")
            content=wait.call("calendar",id=cid,revision=current["revision"])["content"]
            check("DTSTART:20261228T080000Z" in content,"Kalender")
            grant=pair(owners[0],"Ersatzgerät")
            other=Phone(grant)
            start=a.call("logWorkout",revision=0,request_id="app39-training",step="start")
            check(other.call("workout")["active"]["id"]==start["id"] and not b.call("workout")["active"],
                  "Aktives Training am Zweitgerät")
            owners[0].call("devices.revoke",_site=SITE,id=grant["items"][0]["id"])
            other.call("home",status=401)
            a.call("home")
            owners[0].call("logout")
            a.call("home",status=401)
            b.call("home")
            b.call("logout")
            b.call("home",status=401)
            return dict(manager=version["managerVersion"],simulator=version["simulatorVersion"],
                        accounts=2,devices=3,booked=1,waiting=1,promoted=1,calendar=True,
                        workoutHandover=True,revocations=3,passed=True)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="App Prüfung ") as folder:
        print(json.dumps(probe(Path(folder)),ensure_ascii=False))
