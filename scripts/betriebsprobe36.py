"""Betriebsprobe über getrennte HTTP-Prozesse auf einem isolierten, neuen Spielstand."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.generationstest import Failure, ROOT, attach, check, one, play, process

SITE = "Nord"
OTHER = "Sued"
CODE = "bike"


def state(manager, site=SITE):
    return manager.call("state", _site=site)


def view(manager, site=SITE, **params):
    return manager.call("ops.view", _site=site, **params)


def write(manager, op, rid, **params):
    return manager.call("ops."+op, _site=SITE, request_id="betrieb-36-"+rid, **params)


def world(server, site=SITE):
    return server.call("sim.state", _site=site)


def life(server, cmd, rid, **params):
    return server.call("sim.life", _site=SITE, cmd=cmd, request_id="betrieb-36-"+rid, **params)


def schedule(server, **options):
    return life(server, "event_fire", "letter", type="mail", kind="cancel", delay=5, **options)


def profile(server):
    before = world(server)["events36"]
    check(before["supported"], "Betriebsmodul des aktuellen Managers fehlt")
    settings = dict(before["settings"], mode="test", seed=42, visits=0, automatic=False,
                    pilot=False, incidentRate=0, returnRate=0, scenes=[], faults=[], wear=False,
                    reviews=False, social=False, letters=["cancel"], perDay=0, telemetry=True, counter=True)
    life(server, "event_settings", "profile", revision=before["revision"],
         settings=settings, cancelArrivals=True)
    after = world(server)["events36"]
    check(after["revision"] != before["revision"] and after["settings"] == settings
          and after["arrivals"] == 0, "Testprofil wurde nicht übernommen")
    return settings


def check_mail(manager, server, baseline):
    play(server, "delivery", "advance", minutes=1)
    # Denselben Auftrag und denselben Zeitschritt erneut einreichen.
    schedule(server)
    play(server, "delivery", "advance", minutes=1)
    inbox = view(manager)
    events = world(server)["events36"]
    check(events["elapsed"] == 6 and not events["queue"] and inbox["mailTotal"] == 1
          and inbox["kpi"]["mails"] == 1, "Zustellung nicht eindeutig oder falscher Zeitpunkt")
    msg = one(inbox["mail"], category="cancel", state="new")
    receipt = one(events["receipts"], type="mail")
    check(receipt["id"] == msg["id"] and receipt["kind"] == "cancel" and receipt["status"] == "received",
          "Empfangsbeleg passt nicht zum Posteingang")
    check(not msg["member_id"] and not msg["task_id"] and len(msg["matches"]) == 1,
          "Zuordnung vorweggenommen oder Vorschlag fehlt")
    member = msg["matches"][0]["id"]
    task = dict(id=msg["id"], member_id=member, category="cancel", due="2027-02-01",
                note="Mitglied und Anliegen im Test geprüft")
    write(manager, "triage", "unchecked", confirmed=False, expect=(400,), **task)
    check(view(manager)["mail"] == inbox["mail"] and state(manager)["tasks"] == baseline["tasks"],
          "Unbestätigte Zuordnung verändert den Stand")
    result = write(manager, "triage", "checked", confirmed=True, **task)
    check(not result["duplicate"], "Erstzuordnung als Wiederholung behandelt")
    return task, result["task_id"]


def check_device(manager, server, reported, status, usable):
    st = one(world(server)["training"]["stations"], id=CODE)
    d = one(manager.call("ops.devices", _site=SITE)["devices"], code=CODE)
    check((d["reported"], d["status"]) == (reported, status)
          and (st["physical"], st["status"]) == (reported, "free" if usable else "broken")
          and bool(st["hold"]) != usable, "Gerätemeldung und Nutzbarkeit widersprechen sich")
    return d["revision"]


def check_calendar(manager):
    plan = write(manager, "plan", "plan", code=CODE, kind="inspection",
                 title="Funktionsprüfung", due="2027-01-31", months=1)
    pid = plan["id"]
    one(view(manager)["calendar"], kind="inspection", id=pid, date="2027-01-31")
    args = dict(id=pid, revision=plan["revision"], note="Prüfung ohne Beanstandung")
    result = write(manager, "complete", "complete", **args)
    check(result["next"] == "2027-02-28" and not result["duplicate"]
          and write(manager, "complete", "complete", **args)["duplicate"], "Folgetermin oder Wiederholung")
    jan = view(manager)
    check(jan["kpi"]["completed"] == 1 and jan["kpi"]["due"] == 0, "Abschluss nicht eindeutig")
    one(jan["history"], plan_id=pid, date="2027-01-31")
    feb = view(manager, month="2027-02")
    one(feb["calendar"], kind="inspection", id=pid, date="2027-02-28")
    march = view(manager, month="2027-03")
    one(march["calendar"], kind="forecast", id=pid, date="2027-03-31")
    check(feb["kpi"]["due"] == 1 and march["kpi"]["due"] == 0, "Vorschau zählt als Auftrag")


def run(folder, candidate):
    report = {}
    with process(ROOT, folder, "server", seed_date="2027-01-31") as server:
        if candidate is not None:
            with attach(server, candidate, folder) as (_, version):
                events = world(server)["events36"]
                report.update(previousVersion=version["managerVersion"], previousOperations=events["supported"])
                if not events["supported"]:
                    schedule(server, expect=(400,))
                    check(world(server)["events36"] == events, "Vorgänger hat eine Mail angenommen")
                    report["unsupportedRejected"] = True

        with attach(server, ROOT, folder) as (manager, version):
            report.update(managerVersion=version["managerVersion"], simulatorVersion=version["simulatorVersion"])
            check(state(manager)["ctx"]["demo"], "Testbetrieb fehlt")
            manager.call("sim.state", _site=SITE, expect=(403,))
            server.call("ops.view", _site=SITE, expect=(403,))
            # Der erste Schritt startet den normalen Tageslauf mit eigenen Entwürfen.
            # Erst danach den gesamten Finanzstand als Referenz für alle Ereignisse sichern.
            play(server, "neutral", "settings", settings=dict(visits=0, seed=42, pilot=False,
                                                              incidentRate=0, returnRate=0))
            play(server, "daystart", "advance", minutes=1)
            baseline = state(manager)
            check(baseline["contracts"] and baseline["finance"]["invoices"], "Testbestand fehlt")
            other = view(manager, OTHER)
            other_profile = world(server, OTHER)["events36"]
            settings = profile(server)
            check_device(manager, server, "ok", "ok", True)
            schedule(server)
            schedule(server)
            play(server, "before", "advance", minutes=4)
            pending = world(server)["events36"]["queue"]
            check(len(pending) == 1 and pending[0]["due"] == 6 and not view(manager)["mailTotal"],
                  "Mail doppelt geplant oder vor der Fälligkeit zugestellt")

        with attach(server, ROOT, folder) as (manager, _):
            events = schedule(server)["events36"]
            check(events["settings"] == settings and events["queue"] == pending
                  and not view(manager)["mailTotal"], "Vormerkung beim Neustart verändert")
            task, tid = check_mail(manager, server, baseline)
            life(server, "training", "fault", intervention="break", target=CODE)
            rev = check_device(manager, server, "broken", "broken", False)
            write(manager, "release", "premature", code=CODE, revision=rev,
                  note="Ohne Reparatur", expect=(400,))
            life(server, "training", "repair", intervention="repair", target=CODE)
            repaired = check_device(manager, server, "ok", "broken", False)
            check(repaired > rev, "Reparaturmeldung fehlt")

        with attach(server, ROOT, folder) as (manager, _):
            schedule(server)
            repeated = write(manager, "triage", "checked", confirmed=True, **task)
            check(repeated["duplicate"] and repeated["task_id"] == tid, "Doppelte Aufgabe nach Neustart")
            one(view(manager)["mail"], id=task["id"], state="assigned", member_id=task["member_id"], task_id=tid)
            original_ids = {row["id"] for row in baseline["tasks"]}
            created = [row for row in state(manager)["tasks"] if row["id"] not in original_ids]
            check(len(created) == 2, "Erwartet werden eine Postaufgabe und eine Störung")
            one(created, id=tid, member_id=task["member_id"], due=task["due"], status="Offen")
            repair_task = one(view(manager)["devices"], code=CODE)["task_id"]
            one(created, id=repair_task, status="Offen")
            one(view(manager, month="2027-02")["calendar"], kind="task", id=tid, date=task["due"])
            check(check_device(manager, server, "ok", "broken", False) == repaired,
                  "Sperre nach Neustart verändert")
            write(manager, "release", "release", code=CODE, revision=repaired,
                  note="Reparatur vor Ort geprüft und Funktion bestätigt")
            check_device(manager, server, "ok", "ok", True)
            check_calendar(manager)
            end = state(manager)
            one(end["tasks"], id=repair_task, status="Erledigt")
            one(end["tasks"], id=tid, status="Offen")
            check(end["contracts"] == baseline["contracts"] and end["finance"] == baseline["finance"],
                  "Vertrags- oder Finanzdaten verändert")
            check(view(manager, OTHER) == other and world(server, OTHER)["events36"] == other_profile,
                  "Anderer Standort verändert")
            totals = view(manager)
            meter = totals["kpi"]["occupancy"]
            check(meter["minutes"] == 5 and meter["rate"] == 0 and meter["slotMinutes"] > 0,
                  "Zählintervalle fehlen, sind doppelt oder leer statt gemessen")
            check(totals["mailTotal"] == totals["kpi"]["openMail"] == 1 and not totals["kpi"]["blocked"],
                  "Posteingang oder Freigabe nicht dauerhaft")
            report.update(managerRestarts=2, deliveries=totals["mailTotal"], assignedTasks=1,
                          measuredMinutes=meter["minutes"],
                          devices=len(totals["devices"]), blockedAfterRepair=True, released=True,
                          completed=totals["kpi"]["completed"], monthlyFollowUp=True,
                          otherSiteUnchanged=True, financeUnchanged=True, contractsUnchanged=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manager", type=Path,
                        help="Optionales vertrauenswürdiges Vorgängerpaket für den Vorlauf")
    candidate = parser.parse_args().manager
    with tempfile.TemporaryDirectory(prefix="Betriebsprobe 36 ") as temp:
        report = run(Path(temp).resolve(), candidate.resolve() if candidate else None)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Failure as exc:
        raise SystemExit("Betriebsprobe abgebrochen. "+str(exc)) from None
    except Exception:
        # Keine Prozessausgaben, Dateipfade, Startschlüssel oder Datensätze weitergeben.
        raise SystemExit("Betriebsprobe abgebrochen. Paketordner, Laufzeit und Schnittstellen prüfen.") from None
