"""Echter Abbruch des Simulatorprozesses, getrennte Verwaltung bleibt im Dienst."""
from contextlib import closing, contextmanager
import http.client
import os
from pathlib import Path
import queue
import sqlite3
import subprocess
import sys
import tempfile
import threading
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import lab_store, link_protocol
from app.common import SITES
from scripts.architekturprobe import roster, serve
from scripts.generationstest import ROOT, Failure, attach, check, listen, one, process
from scripts.twinprobe313 import configure, control


# Ausschließlich im selbst gestarteten Testprozess. Die Spielwelt hat bereits
# gespeichert. Die Verbindung endet vor oder nach der Bestätigung des Managers,
# jeweils vor dem Abschluss der Spielwelt und vor der HTTP-Antwort.
CUT = """
import os, sys
from pathlib import Path
sys.path.insert(0,sys.argv.pop(1))
phase=sys.argv.pop(1)
from app.link_server import Hub
import studio

original=Hub.call
def call(self,verb,emit=None,**data):
    cut=verb=="commit" and data.get("receipt") and Path("abbruch").is_file()
    if cut and phase=="before":
        os._exit(47)
    answer=original(self,verb,emit,**data)
    if cut and phase=="after":
        os._exit(48)
    return answer

Hub.call=call
studio.main()
"""


@contextmanager
def child(folder,mode,phase):
    args=[sys.executable,"-X","utf8","-B"]
    if mode=="server":
        args+=["-c",CUT,str(ROOT),phase,"--lab-server","--slot","1","--lab-root",str(folder),
               "--lab-date","2026-12-27"]
    else:
        link=lab_store.slot_path(1,folder).with_name(link_protocol.NAME)
        check(link.is_file() and not link.is_symlink(),"Verbindungsdatei des Testlabors")
        args+=[str(ROOT/"studio.py"),"--lab-manager","--link",str(link)]
    args+=["--stop-on-eof","--no-browser"]
    env={k:v for k,v in os.environ.items() if k not in ("PYTHONPATH","PYTHONHOME")
         and not k.startswith("SHAPEMYGYM_")}
    env.update(TMP=str(folder),TEMP=str(folder),TMPDIR=str(folder),
               SHAPEMYGYM_DB=str(folder/"ungenutzt.sqlite3"))
    with subprocess.Popen(args,cwd=folder,env=env,stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
        ready=queue.Queue()
        reader=threading.Thread(target=listen,args=(proc.stdout,mode,ready),daemon=True)
        reader.start()
        try:
            api=ready.get(timeout=40)
            check(api is not None,mode+" · Start fehlgeschlagen")
            yield proc,api
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
                raise Failure(mode+" · Testprozess reagiert nicht") from None
            reader.join(timeout=3)


def bill(state,contract):
    return one(state["finance"]["invoices"],contract_id=contract,initial=1)


def inspect_closed(world):
    check(not world.with_name(link_protocol.NAME).exists(),"Verbindungsdatei nach regulärem Ende")
    for path in lab_store.components(world):
        check(path.is_file() and not path.is_symlink(),"Fehlender Laborbestand")
        with closing(sqlite3.connect(path,timeout=5)) as db:
            db.execute("BEGIN EXCLUSIVE")
            check(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
                  and not db.execute("PRAGMA foreign_key_check").fetchall(),"Integrität des Labors")
            if path==world:
                check(not db.execute("SELECT 1 FROM pending UNION ALL SELECT 1 FROM undo").fetchone(),
                      "Offener Spielzug nach dem Wiederanlauf")


def scenario(admin,folder,index,phase):
    site,other=SITES[index],SITES[1-index]
    visitor,debtor,member=10*index+4,10*index+2,10*index+1
    original=admin.call("state",_site=site)
    before=bill(original,debtor)
    opposite=admin.call("state",_site=other)["finance"]["summary"]
    world=lab_store.slot_path(1,folder)
    visit=dict(_site=site,request_id="abbruch-besuch",action="visit",params=dict(contract_id=visitor))
    committed=phase=="after"

    with child(folder,"server",phase) as (host,server),child(folder,"manager",phase) as (worker,manager):
        server.status(True)
        server.login()
        manager.login()
        check(len({admin.port,server.port,manager.port})==3,"Getrennte HTTP-Adressen")
        cid,bookings=roster(manager,site)
        check(not bookings,"Neuer Laborkurs")
        configure(server,True,site,["courses"])
        booking=dict(_site=site,request_id="abbruch-kurs",action="book",
                     params=dict(contract_id=member,course_id=cid))
        check(not server.call("sim.action",**booking)["duplicate"],"Erste Buchung im Testlabor")
        event=one(control(server,site=site)["events"],channel="courses",source="lab",event="book")
        lab_before=bill(manager.call("state",_site=site),debtor)
        stamp=server.call("sim.state",_site=site)["game"]["at"]
        (folder/"abbruch").touch()
        try:
            server.call("sim.action",**visit)
        except (http.client.RemoteDisconnected,ConnectionResetError,ConnectionAbortedError):
            pass
        else:
            raise Failure("Unerwartete Antwort auf abgebrochenen Spielzug")
        check(host.wait(timeout=15)==(48 if committed else 47),"Abbruchzeitpunkt des Simulators")
        check(worker.wait(timeout=15)==0,"Labormanager nach Verbindungsende")

    check(world.is_file(),"Spielwelt nach Abbruch")
    with closing(sqlite3.connect(world)) as conn:
        check(conn.execute("SELECT COUNT(*) FROM pending").fetchone()[0]==1,
              "Genau ein vorbereiteter Spielzug vor dem Wiederanlauf")
    # Derselbe Verwaltungszugang kann während des Ausfalls weiterhin buchen.
    check(roster(admin,site)[1]==[],"Laborkurs in unabhängiger Verwaltung")
    payment=dict(_site=site,invoice_id=before["id"],method="card",amount=100,
                 request_id="simulatorprobe-"+site+"-"+phase)
    paid=admin.call("finance.pay",**payment)
    check(paid["status"]=="paid","Buchung bei gestopptem Simulator")
    during=admin.call("state",_site=site)
    check(bill(during,debtor)["open"]==before["open"]-100,"Verminderter offener Betrag")
    check(during["access"]["events"]==original["access"]["events"],"Laborzutritt im Verwaltungsbestand")

    # Regulärer Neustart ohne Eingriff in die Quittungslogik.
    begin=perf_counter()
    with process(ROOT,folder,"server") as server,attach(server,ROOT,folder) as (manager,_):
        view=server.call("sim.state",_site=site)
        elapsed=perf_counter()-begin
        check(not view["game"]["running"] and view["game"]["at"]==stamp,"Spieluhr beim Wiederanlauf")
        check(len(view["inside"])==int(committed)
              and one(view["people"],id=visitor)["visits"]==10-int(committed),
              "Spielstand passend zur Bestätigung des Labormanagers")
        repeat=server.call("sim.action",**visit)
        check(repeat["duplicate"] is committed and server.call("sim.action",**visit)["duplicate"],
              "Wiederholung des unterbrochenen Besuchs")
        final=server.call("sim.state",_site=site)
        check(len(final["inside"])==1 and one(final["people"],id=visitor)["visits"]==9,
              "Eine Person und genau eine eingelöste Einheit")
        events=manager.call("state",_site=site)["access"]["events"]
        check(one(events,door="opened",contract_id=visitor)["id"]==repeat["event"]["event_id"],
              "Einmalige Leserfreigabe")
        check(server.call("sim.action",**booking)["duplicate"] and roster(manager,site)==(cid,[member]),
              "Bestätigte Kursbuchung nach Wiederanlauf")
        archive=control(server,site=site)
        check(not archive["active"] and archive["events"]==[event],"Archiv und Aufnahmestopp im Zwilling")
        check(bill(manager.call("state",_site=site),debtor)==lab_before,"Zahlung aus fremdem Bestand")
        check(not server.call("sim.state",_site=other)["inside"] and not roster(manager,other)[1]
              and not control(server,site=other)["events"],"Unveränderter Gegenstandort im Labor")
        check(admin.call("finance.pay",**payment)==paid and admin.call("state",_site=site)["finance"]==during["finance"],
              "Wiederholte Buchung der unabhängigen Verwaltung")
        check(admin.call("state",_site=other)["finance"]["summary"]==opposite,"Unveränderter Gegenstandort")
    inspect_closed(world)
    return elapsed


def main():
    check(not any("SHAPEMYGYM_APP_"+name in os.environ for name in ("CERT","KEY")),
          "Isolierte Probe ohne hinterlegtes App-Profil starten.")
    with tempfile.TemporaryDirectory(prefix="ShapeMyGym Verwaltung ") as admin_folder:
        with serve(Path(admin_folder)/"studio.sqlite3") as admin:
            for index,site in enumerate(SITES):
                for phase,label in (("before","vor"),("after","nach")):
                    with tempfile.TemporaryDirectory(prefix="ShapeMyGym Labor ") as lab_folder:
                        seconds=scenario(admin,Path(lab_folder).resolve(),index,phase)
                    print(f"{site} · Abbruch {label} Bestätigung · Labor wieder verfügbar in {seconds:.2f} s",
                          flush=True)
    print("Vier Wiederanläufe, getrennte Verwaltung durchgehend erreichbar und alle Kontrollbuchungen bestätigt.")


if __name__=="__main__":
    try:
        main()
    except Failure as exc:
        raise SystemExit("Simulatorprobe fehlgeschlagen · "+str(exc)) from None
