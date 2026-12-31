"""Alle Läufe einer Schichtsammlung mit zwei lokal gestarteten Managern prüfen."""
import argparse
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import sim_replay as replay
from app.common import AppError, ensure, strict_json
from scripts.generationstest import ROOT, Failure, attach, check, clone, process

MAX_BYTES = 32768
NAME = r"(?:Betreuung|Zutritt|Geräte|Stoßzeit|Wartezeiten|Ferndienst) [1-9][0-9]{0,2}"
FILE_ERROR = "Bitte eine unveränderte Sammlung aus dem Schichtstudio mit zwei bis vier Läufen wählen."
CHECKS = (*replay.METRICS, "base", "timeline")


def validate(bundle):
    """Prüft die ganze Sammlung vor dem ersten Start einer Managerinstanz."""
    ensure(type(bundle) is dict and set(bundle) == {"format", "name", "selected", "runs"} and
           bundle["format"] == "studio.collection.1" and type(bundle["name"]) is str and
           re.fullmatch(NAME, bundle["name"]) and type(bundle["runs"]) is list and
           2 <= len(bundle["runs"]) <= 4 and type(bundle["selected"]) is int and
           0 <= bundle["selected"] < len(bundle["runs"]), FILE_ERROR)
    for i, spec in enumerate(bundle["runs"], 1):
        try:
            replay.validate(spec, signed=True)
            ensure(spec["start"] == bundle["runs"][0]["start"])
        except AppError:
            raise AppError(f"Lauf {i} prüfen. Gleiche Startvorgaben und vollständige Sollwerte erforderlich.") from None
    return bundle


def read_collection(path):
    ensure(path.is_file() and not path.is_symlink(), FILE_ERROR)
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    ensure(len(raw) <= MAX_BYTES, FILE_ERROR)
    bundle = validate(strict_json(raw))
    # Wie im Browser sind kompakte und zweistellig eingerückte Exportdateien zulässig.
    source = raw.decode("utf-8-sig").strip().replace("\r\n", "\n")
    ensure(source in (json.dumps(bundle, ensure_ascii=False, indent=2),
                      json.dumps(bundle, ensure_ascii=False, separators=(",", ":"))), FILE_ERROR)
    return bundle


def first_change(before, after, *, same_run):
    """Erster beobachteter Unterschied. Nie konkrete Gäste, Aktionen oder Bilddaten ausgeben."""
    one, two = ({f["minute"]: f for f in frames} for frames in (before, after))
    for minute in sorted(set(one) | set(two)):
        if minute not in one or minute not in two:
            if same_run:
                return dict(minute=minute, fields=["sample"])
            continue
        x, y = one[minute], two[minute]
        # Eingriffe folgen auf den Messzeitpunkt. Für die Wirkung nur den Stand davor vergleichen.
        keys = ["physical", "granted", "solved", "reports", "mood"]
        if same_run:
            keys.extend(("title", "event", "time", "extras", "cases", "training", "actions"))
        changed = [k for k in keys if x.get(k) != y.get(k)]
        if changed:
            return dict(minute=minute, fields=changed)
    return None


def compare(want, actual):
    return {k: dict(expected=want[k], actual=actual[k]) for k in CHECKS if want[k] != actual[k]}


def summarize(spec, baseline, pair, first, number):
    """Generation, Datei und geänderte Spielsituation getrennt ausweisen."""
    reference, candidate = pair
    ref, other = (r["file"]["expected"] for r in pair)
    cross = compare(ref, other)
    view = first_change(reference["frames"], candidate["frames"], same_run=True)
    changes = [dict(event=b["event"], before=dict(action=a["action"], minute=a["minute"]),
                    after=dict(action=b["action"], minute=b["minute"]))
               for a, b in zip(baseline["choices"], spec["choices"]) if a != b]
    labs = []
    for side, run in enumerate(pair):
        actual, prior = run["file"]["expected"], first[side]["file"]["expected"]
        labs.append(dict(actual=actual, againstFile=compare(spec["expected"], actual),
                         deltaFromStart={k: actual[k]-prior[k] for k in replay.METRICS if actual[k] != prior[k]},
                         endMood=run["frames"][-1]["mood"],
                         firstImpact=first_change(first[side]["frames"], run["frames"], same_run=False)))
    passed = not cross and not view and not any(lab["againstFile"] for lab in labs)
    return dict(number=number, passed=passed, changedDecisions=changes,
                betweenManagers=cross, firstFrameDifference=view, reference=labs[0], candidate=labs[1])


def verify(bundle, candidate=ROOT):
    validate(bundle)
    candidate = candidate.resolve()
    check((candidate / "studio.py").is_file(), "Manager-Paket fehlt")
    specs = bundle["runs"]
    rows, generations = [], []
    with tempfile.TemporaryDirectory(prefix="Schichtreihe 312 ") as tmp:
        base = Path(tmp)/"Start"
        base.mkdir()
        # Die ältere Installation erzeugt den Testbestand. Nur geschlossene Kopien weitergeben.
        with process(ROOT, base, "server", seed_date=replay.DAY) as server:
            with attach(server, candidate, base) as (manager, _):
                check(manager.call("state", _site=specs[0]["start"]["site"])["ctx"]["demo"] is True,
                      "Synthetischer Ausgangsstand fehlt")
        for i, spec in enumerate(specs, 1):
            pair, versions = [], []
            try:
                for label, root in (("Referenz", ROOT), ("Vergleich", candidate)):
                    target = Path(tmp)/str(i)/label
                    clone(base, target)
                    with process(ROOT, target, "server") as server:
                        with attach(server, root, target) as (manager, info):
                            versions.append(dict(simulator=info["simulatorVersion"], manager=info["managerVersion"]))
                            pair.append(replay.run(spec, server.call, manager.call))
            except Exception:
                raise Failure(f"Lauf {i} · {label} · Laborstart oder Schichtablauf fehlgeschlagen.") from None
            if i == 1:
                first, generations = pair, versions
            check(versions == generations, "Programmversion innerhalb der Reihe gewechselt")
            rows.append(summarize(spec, specs[0], pair, first, i))
    return dict(format="studio.collection-check.1", name=bundle["name"], start=specs[0]["start"],
                passed=all(row["passed"] for row in rows), externalPackage=candidate != ROOT,
                checksPerRun=len(CHECKS), runs=rows, reference=generations[0], candidate=generations[1],
                failedRuns=[row["number"] for row in rows if not row["passed"]])


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("datei", nargs="?", type=Path, default=ROOT/"Beispiele/Reihe-Nord.json",
                        help="Eigene Sammlung im Format studio.collection.1")
    parser.add_argument("--manager", type=Path, default=ROOT,
                        help="Vertrauenswürdige lokale Installation mit studio.py")
    parser.add_argument("--bericht", type=Path, help="Bericht zusätzlich als neue JSON-Datei sichern")
    options = parser.parse_args(args)
    try:
        if options.bericht:
            ensure(options.bericht.suffix.lower() == ".json" and not options.bericht.exists() and
                   not options.bericht.is_symlink(), "Für den Bericht eine neue JSON-Datei wählen.")
        result = verify(read_collection(options.datei), options.manager)
        if options.bericht:
            with options.bericht.open("x", encoding="utf-8") as dst:
                json.dump(result, dst, ensure_ascii=False, indent=2)
    except (Failure, AppError) as err:
        result = dict(passed=False, error=str(err))
    except Exception:
        result = dict(passed=False, error="Datei, Testpaket und lokalen Laborstart prüfen.")
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
