"""Anmeldung, Wiederanlauf und Auskunft in beiden Studios mit privatem TLS-Testport."""
from pathlib import Path
import argparse
import json
import ssl
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.generationstest import API, ROOT, attach, check, process
from scripts.sessionprobe310 import Client

SITES=("Nord","Sued")


def profile(site):
    name="test311-"+site.lower()
    return dict(login=name,password="Nur lokal fuer Tests 311",label="Gerät "+site)


def portal(manager,site,new):
    client=API(manager.port,manager.headers["X-Start"],"manager")
    login=profile(site)
    del login["label"]
    if new:
        ans=client.call("register",site=site,**login,name="Test "+site,birth="1992-11-12",
                        email=login["login"]+"@example.invalid",consent="yes")
    else:
        ans=client.call("login",**login)
    check(ans["role"]=="member" and ans["site"]==site,"Registrierung")
    client.headers["X-Session"]=ans["session"]
    return client


def probe(folder,trust,lab):
    with process(lab,folder,"server",seed_date="2026-12-01") as server:
        old={}
        for new in (True,False):
            with attach(server,ROOT,folder) as (mgr,version):
                for site in SITES:
                    user=portal(mgr,site,new)
                    endpoint=user.call("devices.open",_site=site)
                    phone=Client(endpoint,trust)
                    check(phone.tls and not endpoint["items"],"TLS oder Sitzungen prüfen")
                    phone.ctx.minimum_version=ssl.TLSVersion.TLSv1_3
                    if new:
                        for login in ("admin","mitglied"):
                            phone.call("signin",status=400,**dict(profile(site),login=login))
                        phone.call("signin",status=400,**dict(profile(site),password="Ungültig"))
                    else:
                        phone.token=old[site]
                        phone.call("home",status=401)
                        phone.token=""
                    ans=phone.call("signin",**profile(site))
                    check(set(ans)=={"device","ttl"} and ans["ttl"]==3600,"Schlüsselantwort")
                    phone.token=ans["device"]
                    phone.call("signin",status=400,**profile(site))
                    user.call("logout")
                    check(phone.call("home")["site"]==site,"Eigene App-Anmeldung")
                    check(phone.call("exportData",sections=["profile"],confirmed=True)["data"]["profile"]["name"]
                          =="Test "+site,"Profilauskunft")
                    rid="pilot-311-loeschantrag"
                    if new:
                        phone.call("deletion",confirmed=True,previous=0,request_id=rid,discard=True)
                    check(phone.call("receipt",request_id=rid)["status"]=="confirmed","Beleg fehlt")
                    request=phone.call("privacy")["request"]
                    replay=phone.call("deletion",confirmed=True,previous=0,request_id=rid)
                    check(replay["duplicate"] and request["id"]==replay["id"],"Doppelter Antrag")
                    guard=portal(mgr,site,False)
                    entry,=guard.call("devices.account",_site=site)["items"]
                    check(not entry["current"] and not entry["pending"],"Falsche Zuordnung")
                    guard.call("devices.block",_site=site,id=entry["id"])
                    phone.call("privacy",status=401)
                    phone.token=""
                    old[site]=phone.token=phone.call("signin",**profile(site))["device"]
                    if not new:
                        phone.call("logout")
                        phone.call("home",status=401)
        return dict(passed=True,tls=True,sites=list(SITES),manager=version["managerVersion"],
                    simulator=version["simulatorVersion"],restarted=True,revocations=4,unsupportedAccountsDenied=True,
                    portalIndependent=True,exportedProfiles=4,repeatedOnce=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trust",type=Path,required=True,help="PEM-Vertrauensanker für 127.0.0.1")
    parser.add_argument("--labor",type=Path,default=ROOT,help="Optionaler eigener Simulatorstand")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="App Pilot ") as tmp:
        print(json.dumps(probe(Path(tmp),args.trust,args.labor.resolve()),ensure_ascii=False))
