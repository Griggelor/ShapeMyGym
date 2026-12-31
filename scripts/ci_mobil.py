"""Vergleicht die ausgelieferte Webansicht des nativen Piloten mit der Vorschau."""
import argparse
from pathlib import Path
import plistlib
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
PREVIEW = ROOT / "mobile" / "Vorschau"


def directory(path):
    return {f.relative_to(path).as_posix(): f.read_bytes()
            for f in path.rglob("*") if f.is_file()}


def android(path):
    prefix = "assets/club/"
    with ZipFile(path) as apk:
        if apk.testzip() is not None or len(apk.namelist()) != len(set(apk.namelist())):
            raise ValueError("Das APK-Archiv ist beschädigt oder enthält doppelte Einträge.")
        if not apk.read("classes.dex") or not apk.read("AndroidManifest.xml"):
            raise ValueError("APK ohne Anwendungscode oder Manifest.")
        return {name[len(prefix):]: apk.read(name) for name in apk.namelist()
                if name.startswith(prefix) and not name.endswith("/")}


def ios(path):
    info = plistlib.loads((path / "Info.plist").read_bytes())
    if info["CFBundleIdentifier"] != "de.shapemygym.labor.club" or info["CFBundlePackageType"] != "APPL":
        raise ValueError("Unerwartete Anwendung im iOS-Paket.")
    if not (path / info["CFBundleExecutable"]).stat().st_size:
        raise ValueError("Das iOS-Paket enthält kein ausführbares Programm.")
    return directory(path / "Club")


def check(system, path):
    expected = directory(PREVIEW)
    actual = {"android": android, "ios": ios}[system](path)
    if "index.html" not in expected or not any(name.startswith("static/") for name in expected):
        raise ValueError("Vorschau unvollständig.")
    if actual != expected:
        names = [name for name in sorted(actual.keys() | expected.keys())
                 if actual.get(name) != expected.get(name)]
        raise ValueError("Abweichende App-Dateien: " + ", ".join(names))
    print(f"{system} – {len(expected)} Webdateien im gebauten Paket stimmen mit der Vorschau überein.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", choices=("android", "ios"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    check(args.system, args.path)
