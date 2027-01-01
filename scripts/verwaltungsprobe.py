"""Verwaltungsaufträge mit dem HTTP-Pfad des jeweils anderen Frontends in beiden Richtungen prüfen."""
import argparse
from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.generationstest import ROOT, API, Failure, attach, check, one, process


def frontend_path(root):
    shell=(root/"web/shell.js").read_text(encoding="utf-8")
    paths=set(re.findall(r"""fetch\(\s*['"](/api(?:/v\d+)?)['"]""",shell))
    check(len(paths)==1 and paths<={"/api","/api/v1"},"Verwaltungspfad nicht eindeutig")
    return paths.pop()


def post(manager,path,op,want=200,**data):
    with closing(HTTPConnection("127.0.0.1",manager.port,timeout=30)) as conn:
        conn.request("POST",path,json.dumps(dict(op=op,**data)),manager.headers)
        reply=conn.getresponse()
        check(reply.status==want,f"{path} · {op} · HTTP {reply.status}")
        version={"/api":"0","/api/v1":"1"}.get(path)
        check(reply.getheader("X-ShapeMyGym-API")==version,"Fehlerhafte Versionsbestätigung")
        if version:
            check(reply.getheader("X-ShapeMyGym-API-Supported")=="0, 1","Fehlende Versionsübersicht")
        raw=reply.read(16*1024*1024+1)
        check(len(raw)<=16*1024*1024,"Antwort zu groß")
        return json.loads(raw)


def exercise(manager,path,site,orders):
    repeat=site in orders
    member=API(manager.port,manager.headers["X-Start"],"manager")
    login=dict(login="kursprobe-"+site.lower(),password="Lokaler Test der Verwaltung")
    if repeat:
        actor=post(member,path,"login",**login)
    else:
        actor=post(member,path,"register",site=site,**login,name="Test "+site,birth="1992-11-12",
                   email=login["login"]+"@example.invalid",consent="yes")
    check(actor["role"]=="member" and actor["site"]==site,"Standort des Testkontos")
    member.headers["X-Session"]=actor["session"]

    def call(op,**data):
        client=member if op.startswith("member.") else manager
        return post(client,path,op,_site=site,**data)

    def read():
        return call("studio.profileRead"),one(call("member.home",version=1)["courses"])

    profile,course=read()
    if not repeat:
        check(profile["revision"]==course["revision"]==course["booked"]==0,"Startzustand")
        orders[site]=(
            dict(revision=0,confirmed=True,request_id="profil-test-"+site,
                 profile=dict(profile["profile"],label="Probe "+site)),
            dict(revision=0,request_id="kurs-test-"+site,id=course["id"],intent="book",version=1))
    edit,book=orders[site]
    for op,order in (("studio.profileSet",edit),("member.booking",book)):
        rejected=post(member if op=="member.booking" else manager,"/api/v2",op,want=400,_site=site,**order)
        check(rejected["code"]=="API_VERSION","Unbekannte API angenommen")
    check(read()==(profile,course),"Änderung trotz Versionsfehler")
    saved=call("studio.profileSet",**edit)
    booking=call("member.booking",**book)
    check(saved["revision"]==booking["revision"]==1 and saved["repeat"] is repeat
          and booking.get("duplicate",False) is repeat,"Quittung oder Wiederholung")
    if repeat:
        conflict=call("studio.profileSet",want=409,**dict(edit,request_id="alt-profil-"+site,
                      profile=dict(edit["profile"],label="Veraltet")))
        check(conflict["code"]=="DB_CONFLICT","Profilkonflikt")
        call("member.booking",want=400,**dict(book,request_id="alt-kurs-"+site))
    profile,course=read()
    check(profile["profile"]==edit["profile"] and profile["revision"]==course["revision"]==course["booked"]==1
          and course["position"]==1,"Profil- oder Buchungsstand")
    return dict(site=site,bookings=course["booked"],profileRevision=profile["revision"],replayed=repeat)


def probe(reference):
    results=[]
    for name,frontend,backend in (("currentToReference",ROOT,reference),("referenceToCurrent",reference,ROOT)):
        path=frontend_path(frontend)
        orders={}
        with tempfile.TemporaryDirectory(prefix="Verwaltungsprobe ") as tmp:
            folder=Path(tmp)
            with process(ROOT,folder,"server",seed_date="2026-12-01") as server:
                for _ in range(2):
                    with attach(server,backend,folder) as (manager,version):
                        rows=[exercise(manager,path,site,orders) for site in ("Nord","Sued")]
            results.append(dict(direction=name,path=path,manager=version["managerVersion"],sites=rows))
    return dict(passed=True,externalPackage=reference!=ROOT,directions=results)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference",type=Path,required=True,help="Vertrauenswürdiger lokaler Referenzordner")
    print(json.dumps(probe(parser.parse_args().reference.resolve()),indent=2))
