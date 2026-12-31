"""Wiederanlauf des Dateieingangs über getrennte HTTP-Prozesse auf leerem Testbestand."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.intake import Inbox, Manager, Retry
from scripts.generationstest import Failure, attach, check, command, process


def launch(portal, folder, site, expected, *args):
    # Die vollständige Adresse bleibt ausschließlich in der kurzlebigen Eingabepipe.
    cmd = command(ROOT)+["scripts/eingang37.py","--ordner",str(folder),"--standort",site,*args]
    p = subprocess.run(cmd, cwd=ROOT, timeout=60, input=(portal.url+"\n").encode("ascii"),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    check(p.returncode == expected, "Antwort des Eingangsprozesses")
    output = p.stdout + p.stderr
    for secret in (portal.headers["X-Start"],"@example.invalid","Trainingspause","Testkontakt"):
        check(secret.encode() not in output,"Konsoleninhalt")
    return output


def interrupt_after_commit(address, box):
    class Interrupted(Manager):
        def send(self, op, fields):
            super().send(op,fields)
            raise Retry("Probe")

    client = Interrupted(address,box.slot,box.site)
    try:
        client.connect()
        with box.opened():
            try:
                box.run(client)
            except Retry:
                check(len(list(box.pending.iterdir())) == 1, "Wiederanlaufdatei")
                check(not list(box.receipts.iterdir()), "Unbestätigte Übergabe")
                return
        raise Failure("Ungeklärte Übergabe fehlt")
    finally:
        client.close()


def run(root):
    folder = root / "Lokale Übergabe"
    box = Inbox(folder,"1","Nord")
    def view(app, site="Nord"):
        return app.call("ops.view",_site=site,month="2026-12")
    with process(ROOT,root,"server",seed_date="2026-12-27") as server:
        with attach(server, ROOT, root) as (mgr, _):
            launch(mgr,folder,"Nord",0,"--beispiele")
            interrupt_after_commit(mgr.url,box)
            check(view(mgr)["mailTotal"]==1, "Erste Nachricht fehlt")
            check(view(mgr,"Sued")["mailTotal"]==0, "Fremder Standort")
        with attach(server, ROOT, root) as (mgr, _):
            # Wiederanlauf in einem neuen Eingangsprozess nach einem Managerwechsel.
            (box.new/"04-defekt.json").write_text("{",encoding="utf-8")
            (box.new/"05-standort.json").write_bytes(
                (ROOT/"Beispiele"/"Eingang"/"Sued"/"02-stoerung.json").read_bytes())
            launch(mgr,folder,"Nord",3)
            receipts = [json.loads(p.read_bytes()) for p in box.receipts.glob("*.json")]
            check(sorted(x["status"] for x in receipts)==["doppelt","fehler","fehler","neu","neu"],
                  "Quittungen nach Wiederanlauf")
            check(len(list(box.failed.iterdir()))==2 and len(list(box.archive.iterdir()))==3,
                  "Fehlertrennung")
            check(not list(box.pending.iterdir()) and not list(box.new.iterdir()),"Unerwarteter Rückstand")
            before = view(mgr)
            check(before["mailTotal"]==1 and before["kpi"]["blocked"]==1
                  and before["kpi"]["occupancy"]["minutes"]==10,"Fachliche Übergabe")
            check(view(mgr,"Sued")["mailTotal"]==0 and not view(mgr,"Sued")["devices"],
                  "Standortgrenze")
            launch(mgr,folder,"Nord",0,"--beispiele")
            launch(mgr,folder,"Nord",0)
            check(view(mgr)==before,"Wiederholte Buchung")
            launch(mgr,folder,"Sued",0,"--beispiele")
            launch(mgr,folder,"Sued",0)
            second = view(mgr,"Sued")
            check(second["mailTotal"]==1 and second["kpi"]["blocked"]==1
                  and second["kpi"]["occupancy"]["minutes"]==10 and view(mgr)==before,
                  "Zweiter Standort")
            return dict(passed=True, managerRestarts=1, sites=2, new=6, duplicate=4,
                        rejected=2, replayAfterMissingReceipt=True, stableAfterReplay=True)


if __name__=="__main__":
    try:
        with tempfile.TemporaryDirectory(prefix="Eingang 37 ") as temp:
            print(json.dumps(run(Path(temp)),indent=2))
    except Failure as exc:
        raise SystemExit("Dateiprobe abgebrochen. "+str(exc)) from None
    except Exception:
        raise SystemExit("Dateiprobe abgebrochen. Laufzeit, Paket und Zugriffsrechte prüfen.") from None
