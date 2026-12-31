"""Isolierte HTTP-Schicht vom Mitgliedskonto über die Werkstatt bis zur Antwort."""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.betriebsprobe36 import SITE, OTHER, life, profile, view, world
from scripts.generationstest import API, ROOT, Failure, attach, check, one, play, process


def account(manager,name):
    client = API(manager.port,manager.headers["X-Start"],"manager")
    auth = client.call("login",login=name)
    check(auth["role"]=="member" and auth["site"]==SITE,"Mitgliederanmeldung")
    client.headers["X-Session"] = auth["session"]
    return client


def app(client,action="home",**payload):
    return client.call("member."+action,version=1,_site=SITE,**payload)


def write(manager,action,rid,**payload):
    return manager.call("ops."+action,_site=SITE,request_id="mitglied-38-"+rid,**payload)


def station(server):
    return one(world(server)["training"]["stations"],id="bike")


def probe(folder):
    message = dict(topic="device",subject="Ergometer",body="Die Kurbel ruckelt beim Treten.",
                   request_id="kunde-38-meldung")
    answer = "Danke für den Hinweis. Das Ergometer ist wieder freigegeben."
    with process(ROOT,folder,"server",seed_date="2026-12-01") as server:
        with attach(server,ROOT,folder) as (mgr,version):
            profile(server)
            member = account(mgr,"mitglied")
            home = app(member)
            check(home["version"]==1 and not home["mailbox"]["items"],"Erstansicht im Mitgliedskonto")
            course = next(c for c in home["courses"] if not c["position"] and c["booked"]<c["capacity"])
            booking = dict(id=course["id"],revision=course["revision"],intent="book",
                           request_id="kunde-38-buchung")
            app(member,"booking",**booking)
            position = one(app(member)["courses"],id=course["id"])["position"]
            check(0<position<=course["capacity"],"Kursplatz")

            mid = app(member,"message",**message)["id"]
            incoming = one(view(mgr)["mail"],id=mid)
            check(incoming["appMember"]==incoming["member_id"] and not station(server)["hold"],
                  "Identität oder zu frühe Sperre")
            task = write(mgr,"triage","zuordnung",id=mid,category="device",code="bike",
                         member_id=incoming["appMember"],confirmed=True)
            target = dict(id=mid,task_id=task["task_id"])
            check(not station(server)["hold"],"Zuordnung ohne Befund sperrt das Gerät")

            # Der Sensor meldet einen echten Zustandswechsel der simulierten Station.
            life(server,"training","defekt38",intervention="break",target="bike")
            device = one(view(mgr)["devices"],code="bike")
            broken = station(server)
            check(device["status"]==broken["physical"]==broken["hold"]=="broken","Gerätesperre")
            job = write(mgr,"repair","auftrag",code="bike",step="assign",task_id=device["task_id"],
                        assetRevision=0,deviceRevision=device["revision"],contractor="Testwerkstatt",
                        due="2026-12-02",note="Lager prüfen")
            play(server,"arbeit38","advance",minutes=20)
            life(server,"training","instand38",intervention="repair",target="bike")
            fixed = station(server)
            device = one(view(mgr)["devices"],code="bike")
            check(fixed["physical"]==device["reported"]=="ok" and fixed["hold"]==device["status"]=="broken",
                  "Freigabe vor Abnahme")
            base = dict(id=job["id"],code="bike",deviceRevision=device["revision"])
            report = write(mgr,"repair","bericht",**base,step="report",revision=job["revision"],
                           proof="Werkstatt-38",note="Lager erneuert")
            check(station(server)["hold"]=="broken","Rückmeldung hob die Sperre auf")
            play(server,"abnahme38","advance",minutes=5)
            approval = dict(base,step="accept",revision=report["revision"],inspected=True,note="Probelauf geprüft")
            write(mgr,"repair","abnahme",**approval)
            check(not station(server)["hold"],"Sperre nach Abnahme")
            write(mgr,"draft","entwurf",**target,revision=0,body=answer)
            reviewed = write(mgr,"draft","pruefung",**target,revision=1,reviewed=True)
            check("reply" not in one(app(member,"inbox")["items"],id=mid),"Entwurf vor Freigabe sichtbar")

        with attach(server,ROOT,folder) as (mgr,_):
            member = account(mgr,"mitglied")
            guest = account(mgr,"gast")
            mgr.call("member.home",version=1,_site=SITE,expect=(403,))
            member.call("member.home",version=1,_site=OTHER,expect=(403,))
            guest.call("ops.view",_site=SITE,expect=(403,))
            check(app(member,"message",**message)["duplicate"] and app(member,"booking",**booking)["duplicate"]
                  and write(mgr,"repair","abnahme",**approval)["duplicate"],"Doppelverarbeitung beim Neustart")
            check(not station(server)["hold"] and one(app(member)["courses"],id=course["id"])["position"]==position,
                  "Technik- oder Buchungsstand verloren")
            check("reply" not in one(app(member,"inbox")["items"],id=mid),"Entwurf beim Neustart sichtbar")
            reply = dict(target,revision=reviewed["revision"],confirmed=True)
            write(mgr,"postReply","antwort",**reply)
            write(mgr,"close","erledigt",id=mid,note="Interner Abschluss")
            check(write(mgr,"postReply","antwort",**reply)["duplicate"],"Antwort doppelt verarbeitet")
            delivered = app(member)["mailbox"]["items"]
            visible = one(delivered,id=mid)
            check(len(delivered)==1 and visible["state"]=="closed" and visible["reply"]["body"]==answer
                  and set(visible["reply"])=={"body","at"},"Sichtbare Antwort")
            check(not app(guest,"inbox")["items"] and not view(mgr,OTHER)["mail"] and view(mgr)["mailTotal"]==1,
                  "Fremde Nachricht oder doppelter Posteingang")
            minutes = mgr.call("ops.analysis",_site=SITE)["current"]["downtime"]["openMinutes"]
            check(minutes==25,"Erfasste Sperrdauer")
            return dict(passed=True,manager=version["managerVersion"],simulator=version["simulatorVersion"],
                        memberApi=home["version"],managerRestarts=1,duplicates=4,deniedRequests=3,
                        messages=len(delivered),publishedReplies=1,courseBookings=1,blockedMinutes=minutes,
                        heldUntilAcceptance=True,released=True,privateDraft=True,otherAccountAndSiteIsolated=True)


if __name__=="__main__":
    try:
        with tempfile.TemporaryDirectory(prefix="Mitgliedsprobe 38 ") as folder:
            result = probe(Path(folder))
        print(json.dumps(result,indent=2))
    except Failure as exc:
        raise SystemExit("Mitgliedsprobe fehlgeschlagen. "+str(exc)) from None
    except Exception:
        raise SystemExit("Mitgliedsprobe fehlgeschlagen. Paket, Laufzeit und lokale Dienste prüfen.") from None
