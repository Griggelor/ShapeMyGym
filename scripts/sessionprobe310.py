"""Abgleich nach verlorenem Beleg und Gerätewechsel am getrennten Manager."""
from contextlib import closing
from http.client import HTTPConnection, HTTPSConnection
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import ssl
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.generationstest import ROOT, attach, check, process
from scripts.mitgliedsprobe38 import account, SITE
from scripts.mobileprobe39 import pair


class Client:
    def __init__(self,grant,trust):
        target=urlsplit(grant["url"])
        self.tls=target.scheme=="https"
        check(target.hostname=="127.0.0.1" and target.port and not target.fragment,"Ungültiges lokales Ziel")
        check(self.tls or (not trust and target.scheme=="http"),"HTTPS-Test erfordert ein Zertifikat im Manager")
        self.ctx=ssl.create_default_context(cafile=str(trust) if trust else None) if self.tls else None
        self.port=target.port
        self.origin=grant["url"].rstrip("/")
        self.token=""
        if "code" in grant:self.token=self.call("link",code=grant["code"])["device"]

    def call(self,op,status=200,*,discard=False,origin=None,**data):
        if op not in ("link","signin","ticket","logout"):data["version"]=1
        return self.request(op,json.dumps(data),status,origin=origin,discard=discard)

    def request(self,op,body,status,*,media="application/json",origin=None,discard=False,declared=None):
        headers={"Origin":origin or self.origin,"Content-Type":media}
        if declared is not None:
            check(status==413 and body is None and declared==32769,"Größenprobe prüfen")
            headers["Content-Length"]=str(declared)
        if self.token:headers["X-Device"]=self.token
        host="127.0.0.1"
        connection=HTTPSConnection(host,self.port,timeout=30,context=self.ctx) if self.tls else HTTPConnection(
            host,self.port,timeout=30)
        with closing(connection) as conn:
            conn.request("POST","/v1/"+op,body,headers)
            res=conn.getresponse()
            check(res.status==status,f"Gerätetest {op} · HTTP {res.status} statt {status}")
            if discard:return
            return json.loads(res.read())


def probe(folder,trust):
    with process(ROOT,folder,"server",seed_date="2026-12-01") as server:
        with attach(server,ROOT,folder) as (mgr,version):
            member=account(mgr,"mitglied")
            second=account(mgr,"mitglied")
            guest=account(mgr,"gast")
            a=Client(pair(member,"Gerät 1"),trust)
            b=Client(pair(second,"Gerät 2"),trust)
            c=Client(pair(guest,"Anderes Konto"),trust)
            a.call("home",origin=mgr.origin,status=403)
            rid="verbindung-310-start"
            start=dict(request_id=rid,revision=0,step="start")
            a.call("logWorkout",discard=True,**start)
            check(b.call("receipt",request_id=rid)["status"]=="confirmed","Beleg fehlt")
            check(c.call("receipt",request_id=rid)["status"]=="unconfirmed","Fremder Beleg")
            first=b.call("logWorkout",**start)
            check(first["duplicate"],"Doppelter Trainingsstart")
            session=first["id"]
            entry=dict(step="add",id=session,revision=first["revision"],request_id="verbindung-310-add",
                       name="Seilzug",kind="strength",reps=12,grams=25000)
            a.call("logWorkout",**entry)
            b.call("logWorkout",status=400,**dict(entry,request_id="verbindung-310-veraltet"))
            a.call("logWorkout",step="finish",id=session,revision=2,confirmed=True,request_id="verbindung-310-ende")
            progress=b.call("progress",days=7)
            check(len(progress["points"])==1 and sum(x["count"] for x in progress["daily"])==1,"Verlauf")
            check(not c.call("progress",days=7)["points"],"Fremde Auswertung")
            fresh=a.call("logWorkout",step="start",revision=3,template_id=session,request_id="verbindung-310-vorlage")
            active=b.call("workout",withTemplate=True)["active"]
            check(active["id"]==fresh["id"] and not active["entries"] and active.get("template"),"Vorlage")
            check(len(second.call("devices.account",_site=SITE)["items"])==2,"Gerätebestand")
            home=a.call("home")
            card=next(x for x in home["passes"] if not x["reason"])
            check(a.call("ticket",contract_id=card["id"])["ttl"]>0,"Testausweis")
            block=dict(id="all",confirmed=True,request_id="verbindung-310-verlust",_site=SITE)
            lost=second.call("devices.block",**block)
            check(lost["tickets"]==1 and not lost["items"],"Kontoweite Sperre")
            a.call("home",status=401)
            b.call("home",status=401)
            c.call("home")
            d=Client(pair(second,"Ersatzgerät"),trust)
            check(second.call("devices.block",**block).get("duplicate"),"Doppelte Sperre")
            check(d.call("workout")["active"]["id"]==fresh["id"],"Training nicht übernommen")
            return dict(passed=True,tls=d.tls,manager=version["managerVersion"],simulator=version["simulatorVersion"],
                        revoked=2,recalled=lost["tickets"],recovered=True,confirmedOnce=True,template=True,
                        otherAccountUnaffected=True,originRejected=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trust",type=Path,help="PEM-Vertrauensanker für die lokale HTTPS-Probe")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="Gerätewechsel ") as folder:
        print(json.dumps(probe(Path(folder),args.trust),ensure_ascii=False))
