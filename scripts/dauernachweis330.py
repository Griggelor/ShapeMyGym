"""Prüft ein einzelnes vollständiges Dauerprotokoll gegen den vorliegenden Quellstand."""
import argparse
from datetime import datetime, timezone
import time
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.common import AppError, strict_json
from scripts.dauerprobe329 import LONG, VERSION, counters, expired_slots, fingerprint, timing_matches


def check(ok, text):
    if not ok:
        raise ValueError(text)


def read_row(stream):
    raw = stream.readline(4097)
    check(0 < len(raw) <= 4096, "Fehlende oder überlange Messzeile.")
    check(raw.endswith(b"\n"), "Unvollständige Messzeile.")
    try:
        row = strict_json(raw)
    except (AppError, ValueError, RecursionError):
        raise ValueError("Keine eindeutige JSON-Messzeile.") from None
    check(type(row) is dict, "Ungültige Messzeile.")
    return row


def stamp(value):
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S+00:00")
    except (TypeError, ValueError):
        raise ValueError("UTC-Zeit fehlt oder ist ungültig.") from None


def number(value):
    return type(value) is int and value >= 0


def verify(stream, *, short=False):
    first = read_row(stream)
    seconds, run = first.get("requestedSeconds"), first.get("run")
    check(number(seconds) and (1 <= seconds <= 3600 if short else seconds == LONG),
          "Die Messdauer passt nicht zum geforderten Prüfmodus.")
    values = counters(seconds)
    period = values["intervalSeconds"]
    code = fingerprint()
    check(type(run) is str and re.fullmatch("[0-9a-f]{32}", run), "Laufkennung fehlt.")
    started = stamp(first.get("startedUtc"))
    timing = {}
    if "timing" in first:
        check(type(first["timing"]) is int and first["timing"] == 2, "Unbekannte Zeitmessung.")
        timing["timing"] = 2
    check(type(first.get("backups")) is bool and type(first.get("intervalSeconds")) is int and
          first == dict(event="start", run=run, version=VERSION, source=code, requestedSeconds=seconds,
                        intervalSeconds=period, startedUtc=first["startedUtc"], backups=first["backups"], **timing),
          "Startdaten und geprüfter Dienst stimmen nicht überein.")
    values.update(cleanStop=True, completed=True, backups=first["backups"])
    earliest = 0
    for i in range(seconds // period + 1):
        row = read_row(stream)
        numeric = ("number", "missed", "elapsedMs", "gapMs", "driftMs", "latencyMs")
        check(set(row) == {"event","run","failed",*numeric} and all(number(row[k]) for k in numeric)
              and row["event"] == "sample" and row["run"] == run and row["number"] == i + 1
              and row["missed"] == 0 and row["failed"] == [], f"Messpunkt {i+1} fehlt oder ist fehlerhaft.")
        due, elapsed = i * period * 1000, row["elapsedMs"]
        # Gap und elapsed werden getrennt auf ganze Millisekunden abgerundet.
        delta = elapsed - values["elapsedMs"]
        check(due <= elapsed and not expired_slots(i * period, elapsed, period, seconds)
              and elapsed >= earliest and
              delta - row["gapMs"] in (0, 1) and row["gapMs"] <= 2000 * period and row["driftMs"] <= 30000,
              f"Zeitverlauf bei Messpunkt {i+1} widersprüchlich.")
        earliest = elapsed + row["latencyMs"]
        values["samples"] += 1
        values["elapsedMs"] = elapsed
        values["maxGapMs"] = max(values["maxGapMs"], row["gapMs"])
        values["maxClockDriftMs"] = max(values["maxClockDriftMs"], row["driftMs"])
    last = read_row(stream)
    ended = stamp(last.get("endedUtc"))
    check(ended.replace(tzinfo=timezone.utc).timestamp() <= time.time(),
          "Die Abschlusszeit liegt nach der Prüfuhr.")
    span = int((ended - started).total_seconds()) * 1000
    if timing:
        for name in ("setupMs", "shutdownMs"):
            check(number(last.get(name)), "Einrichtungs- oder Abschlusszeit fehlt.")
            values[name] = last[name]
        measured = values["setupMs"] + earliest + values["shutdownMs"]
        check(timing_matches(span, measured, values["maxClockDriftMs"]), "Abschlusszeit und Messdauer widersprechen sich.")
    else:
        # Früheres Format desselben Quellstands ohne getrennte Phasendauern.
        margin = values["maxClockDriftMs"] + 1004
        check(earliest - margin <= span <= earliest + margin + 600000,
              "Zeitraum des älteren Protokolls ist unplausibel.")
    expected = dict(event="summary", run=run, version=VERSION, source=code, endedUtc=last["endedUtc"],
                    phase="done", ok=True, continuous72h=seconds == LONG, **values)
    check(json.dumps(expected, sort_keys=True) == json.dumps(last, sort_keys=True) and not stream.read(1),
          "Unpassende Abschlussdaten oder weitere Zeilen nach dem Lauf.")
    return dict(version=VERSION, source=code, samples=values["samples"], elapsedMs=values["elapsedMs"],
                maxGapMs=values["maxGapMs"], backups=values["backups"], continuous72h=seconds == LONG)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("protokoll", type=Path)
    parser.add_argument("--kurz", action="store_true", help="Ausdrücklich nur eine kurze Funktionsprobe prüfen")
    args = parser.parse_args()
    try:
        with args.protokoll.open("rb") as stream:
            print(json.dumps(verify(stream, short=args.kurz), sort_keys=True))
    except OSError:
        sys.exit("Protokoll oder Quellstand nicht lesbar.")
    except ValueError as exc:
        sys.exit(str(exc))
