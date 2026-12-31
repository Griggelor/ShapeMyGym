"""Auswahl des iPhone-Simulators und Prüfung der Xcode-Testzusammenfassung."""
import argparse
import json
import re
import sys


def select_device(report):
    candidates = []
    for runtime, entries in report["devices"].items():
        match = re.fullmatch(r"com\.apple\.CoreSimulator\.SimRuntime\.iOS-([0-9]+(?:-[0-9]+)*)", runtime)
        if not match:
            continue
        version = tuple(map(int, match[1].split("-")))
        for entry in entries:
            name, udid = entry["name"], entry["udid"]
            if (version >= (16,) and entry.get("isAvailable") is True
                    and name.startswith("iPhone ") and entry["state"] == "Shutdown"
                    and re.fullmatch(r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}", udid)):
                candidates.append((version, "Pro Max" in name, name, udid))
    if not candidates:
        raise ValueError("Kein freier iPhone-Simulator ab iOS 16 verfügbar.")
    version, _, name, udid = max(candidates)
    print(name, "· iOS", ".".join(map(str, version)), file=sys.stderr)
    return udid


def verify_summary(report):
    expected = {"result": "Passed", "totalTestCount": 4, "passedTests": 4,
                "failedTests": 0, "skippedTests": 0}
    if any(report.get(key) != value for key, value in expected.items()):
        raise ValueError("Xcode hat die vier UI-Tests nicht vollständig als bestanden bestätigt.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("device", "summary"))
    mode = parser.parse_args().mode
    try:
        data = json.load(sys.stdin)
        if mode == "device":
            print(select_device(data))
        else:
            verify_summary(data)
            print("ShapeMyGym · alle vier iOS-Bedienprüfungen bestanden")
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"iOS-Probe · Ausgabe von Xcode prüfen ({error})")
