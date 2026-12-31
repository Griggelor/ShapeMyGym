"""Zutrittsereignisse über zwei unabhängig gestartete Manager vergleichen."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from app.common import AppError, SITES, TZ, strict_json
from app.twin import FORMAT, PROFILES, decode
from scripts.generationstest import Failure, attach, check, clone, command, process

REFERENCE = ROOT
BASE_DAY = "2026-12-27"
SUPPORTED = PROFILES[1:8]
LIMIT = 24


def _seed(target, site):
    """Einen Satz abgeschlossener Demodateien ohne zufällige Ankünfte erzeugen."""
    target.mkdir()
    with process(ROOT, target, "server", seed_date=BASE_DAY) as server, \
            attach(server, ROOT, target) as (manager, _):
        data = manager.call("state", _site=site)
        check(data["ctx"]["demo"] is True and data["today"] == BASE_DAY, "Testbestand oder Datum")
        server.call("sim.play", _site=site, cmd="settings", request_id="twin-settings",
                    settings=dict(seed=42, pilot=False, speed=1, visits=0))
        server.call("sim.life", _site=site, cmd="settings", request_id="twin-remote-1",
                    settings=dict(automatic=False, unstaffed=True))
        server.call("sim.play", _site=site, cmd="advance", request_id="twin-start-1", minutes=1)


def _clock(stamp):
    # Der Kalender der Testverträge ist fix, die Tarifprobe übernimmt die
    # Uhrzeit am ursprünglichen Tag einschließlich Sommer-/Winterzeit.
    utc = datetime.fromisoformat(stamp[:-1]).replace(tzinfo=timezone.utc)
    return utc.astimezone(TZ).strftime("%H:%M")


def _run(site, probes, target, root):
    with process(ROOT, target, "server") as server, attach(server, root, target) as (manager, status):
        state = server.call("sim.state", _site=site)
        data = manager.call("state", _site=site)
        check(data["ctx"]["demo"] is True and data["today"] == BASE_DAY and not state["inside"],
              "Ausgangsbestand prüfen")
        contracts = {p["kind"]: p["id"] for p in state["people"]}
        check(len(contracts) == len(state["people"]) and set(SUPPORTED) <= contracts.keys(),
              "Testverträge für die Tarifprobe fehlen")
        results = []
        for i, probe in enumerate(probes):
            key = "twin-access-" + str(i)
            # Der kurze Doppelscanschutz darf nicht von der Laufzeit abhängen.
            if i:
                server.call("sim.play", _site=site, cmd="advance", request_id=key+"-tick", minutes=1)
            visit = server.call("sim.action", _site=site, action="visit", request_id=key+"-in",
                                params=dict(contract_id=contracts[probe["profile"]], clock=probe["clock"]))
            event = visit["event"]
            decision = "pending" if event.get("pending") else event["decision"]
            check(decision in ("granted", "denied", "pending") and event["clock"] == probe["clock"],
                  "Unerwartetes Ergebnis der Tarifprobe")
            if event.get("allowed"):
                leave = server.call("sim.action", _site=site, action="exit", request_id=key+"-out",
                                    params=dict(member_id=event["member_id"]))
                check(not leave["state"]["inside"], "Testbesuch konnte nicht beendet werden")
            results.append(decision)
        check(server.status(True)["generation"] == status["generation"], "Managerwechsel im Prüflauf")
        return status["managerVersion"], results


def compare(site, rows, other=REFERENCE):
    """Die Oberfläche übergibt ausschließlich Standort und gefilterte Ereignisse."""
    check(site in SITES, "Standort prüfen")
    events, _ = decode(dict(format=FORMAT, site=site, events=rows), site)
    eligible = [e for e in events if e["channel"] == "access" and e["profile"] in SUPPORTED]
    probes = [dict(id=e["id"], profile=e["profile"], at=e["at"], clock=_clock(e["at"]),
                   observed=e["event"]) for e in sorted(eligible, key=lambda x:x["at"])[:LIMIT]]
    check(probes, "Keine Zutritte mit unterstütztem Testtarif")
    other = Path(other).resolve()
    command(other)
    with tempfile.TemporaryDirectory(prefix="ShapeMyGym Zutritt ") as tmp:
        base, left, right = (Path(tmp).resolve()/p for p in ("Start", "Aktuell", "Vergleich"))
        _seed(base, site)
        clone(base, left)
        clone(base, right)
        first, a = _run(site, probes, left, ROOT)
        second, b = _run(site, probes, right, other)
    results = [dict(e, first=x, second=y, same=x==y) for e,x,y in zip(probes, a, b, strict=True)]
    return dict(versions=[first, second], results=results, skipped=len(rows)-len(results),
                different=sum(not row["same"] for row in results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("datei", nargs="?", type=Path, default=ROOT/"Beispiele"/"Zwilling-Nord.json",
                        help="Standortexport mit Ereignissen im Format shapemygym.stream/1")
    parser.add_argument("--manager", type=Path, default=REFERENCE,
                        help="Nur ein vertrauenswürdiges lokales Paket mit studio.py angeben")
    args = parser.parse_args()
    try:
        with args.datei.open("rb") as stream:
            raw = stream.read(2_000_001)
        check(len(raw) <= 2_000_000, "Export zu groß")
        data = strict_json(raw)
        check(type(data) is dict and data.get("site") in SITES, "Export und Standort prüfen")
        decode(data, data["site"])
        report = compare(data["site"], data["events"], args.manager)
    except Failure as exc:
        report = dict(error=str(exc))
    except AppError:
        report = dict(error="Ereignisexport prüfen")
    except Exception:
        report = dict(error="Vergleich nicht möglich. Export, Laufzeit und Paket prüfen.")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return int("error" in report)


if __name__ == "__main__":
    raise SystemExit(main())
