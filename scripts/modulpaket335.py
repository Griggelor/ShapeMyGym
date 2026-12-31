"""Verwaltung oder Offline-Vorschau aus einem geprüften ShapeMyGym-Quellstand ausgeben."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import webassets3223 as web
from scripts import freigabe323, modulpruefung3223 as modules


# Bewusste Auswahl für den Einzelplatz. Ein neuer Backend-Eintrag im Verzeichnis
# oder eine zusätzliche Datei im Projekt ist keine Freigabe zur Auslieferung.
PYTHON = frozenset("app/" + name + ".py" for name in """
    __init__ access aggregator_api aggregator_lab ai alarm316 altfaelle3222 analysis
    aufgaben321 betriebsschutz331 branding common db diagnostics errors facility finance
    finanz319 finanzlisten3221 incidents kapri_api kapri_probe leitung319 link_protocol
    loopback_http mandate_api member member_calendar member_session message_photo mobile
    mollie_api mollie_journal occupancy operations parteien321 partner_manager partner_profile
    partner_webhook passage privacy providers providers_http providers_local providers_state
    providers_wire remote315 reports scheduler server settings322 storage3223 studio
    vendor/qrencoder vertrag319 verwaltung325 webassets3223 wellpass_api wellpass_local
    wellpass_manager workout
""".split()) | {"studio.py", "restore.py"}
RESOURCES = {
    "app/Berlin.tzif", "app/vendor/LICENSE.tzdata.txt", "app/vendor/LICENSE.qrencoder.txt",
    "app/vendor/LICENSE.reportlab.txt", "scripts/check_portable.py",
}
LAZY_LAB = {
    "studio.py": {"app.lab_store", "app.link_manager", "app.link_server"},
    "app/server.py": {"app.lab_bridge322"},
}
CATALOG = "docs/MODULVERZEICHNIS3223.json"
MANIFEST = "SHA256SUMS.txt"


def regular(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if not kind(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("Verknüpfung oder unerwarteter Dateityp.")


def read(name):
    path = ROOT
    *folders, filename = name.split("/")
    for folder in folders:
        path /= folder
        regular(path, directory=True)
    path /= filename
    regular(path)
    data = path.read_bytes()
    if not data and name != "app/__init__.py":
        raise ValueError("Leere Pflichtdatei.")
    freigabe323.check(name, data, ())
    return data


def check_catalog(report):
    if report["format"] != "shapemygym.module/1" or modules.problems(report):
        raise ValueError("Modulgrenzen prüfen.")
    for area, names in (("manager", web.MANAGER), ("member", web.MEMBER)):
        if report["registry"][area]["files"] != sorted(names):
            raise ValueError("Webdateien weichen vom Modulverzeichnis ab.")
    for name in PYTHON:
        owner = modules.owner(name)
        if owner not in ("Backend", "Testpartner") or report["files"][name]["owner"] != owner:
            raise ValueError("Unerwartete Zuordnung im Modulverzeichnis.")
        for dependency in report["files"][name].get("imports", ()):
            if (dependency.startswith("app.") and dependency not in LAZY_LAB.get(name, ())
                    and dependency.replace(".", "/") + ".py" not in PYTHON):
                raise ValueError("Abhängigkeit im Verwaltungspaket fehlt.")


def preview():
    from scripts import mobile_assets311

    names = (web.MEMBER - {"member.html"}) | {"native311.js", "demo311.js"}
    expected = {"index.html"} | {"static/" + name for name in names}
    files = {name: read("mobile/Vorschau/" + name) for name in sorted(expected)}
    # Der Generator legt einen eigenen Wegwerfbestand mit fester Übungszeit an.
    # Auch ein nachträglich ersetztes Demobeispiel darf nicht übernommen werden.
    if files != mobile_assets311.assets():
        raise ValueError("Vorschau weicht von den frisch erzeugten Übungsdaten ab.")
    return files


def contents(module):
    check_catalog(json.loads(read(CATALOG)))
    files = {"LICENSE.md": read("LICENSE.md"), "DRITTKOMPONENTEN.md": read("DRITTKOMPONENTEN.md"),
             "START.md": read("docs/Modulpaket335.md")}
    if module == "verwaltung":
        names = PYTHON | RESOURCES | {"web/" + item for item in web.MANAGER | web.MEMBER}
        files.update((name, read(name)) for name in sorted(names))
    elif module == "vorschau":
        files.update(preview())
    else:
        raise ValueError("Unbekanntes Modul.")
    files[MANIFEST] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())
    ).encode("utf-8")
    return files


def verify(target, files):
    """Gegen das Quellprojekt prüfen, auch wenn jemand die Prüfliste mitgeändert hat."""
    tree = {target: set()}
    for name in files:
        if not name or Path(name).anchor or {"", ".", ".."}.intersection(name.split("/")) or "\\" in name:
            raise ValueError("Ungültiger relativer Paketpfad.")
        path = target / name
        while path != target:
            tree.setdefault(path.parent, set()).add(path.name)
            path = path.parent
    for folder in sorted(tree, key=lambda p: len(p.parts)):
        regular(folder, directory=True)
        if set(os.listdir(folder)) != tree[folder]:
            raise ValueError("Fehlende oder zusätzliche Einträge im Modul.")
    for name, expected in files.items():
        path = target / name
        regular(path)
        if path.stat().st_size != len(expected) or path.read_bytes() != expected:
            raise ValueError("Moduldatei weicht vom Quellstand ab.")


def export(module, target, *, check_only=False):
    # Nur das bereits vorhandene Elternverzeichnis auflösen. Eine Verknüpfung
    # am Ziel selbst gilt auch bei fehlendem Verweisziel als belegt.
    target = target.parent.resolve(strict=True) / target.name
    if target.is_relative_to(ROOT) or target.name in ("", ".", ".."):
        raise ValueError("Eigenen Zielordner außerhalb des Projekts angeben.")
    if not check_only and os.path.lexists(target):
        raise ValueError("Der Zielordner ist bereits belegt.")
    files = contents(module)
    if check_only:
        verify(target, files)
    else:
        target.mkdir(mode=0o700)
        try:
            for name, data in files.items():
                path = target / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream:
                    stream.write(data)
            verify(target, files)
        except BaseException:
            shutil.rmtree(target)
            raise
    return len(files) - 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("modul", choices=("verwaltung", "vorschau"))
    parser.add_argument("--ziel", required=True, type=Path, help="Neuer Ordner außerhalb des Quellprojekts")
    parser.add_argument("--pruefen", action="store_true", help="Vorhandenen Export nur lesen und vergleichen")
    args = parser.parse_args(argv)
    try:
        count = export(args.modul, args.ziel, check_only=args.pruefen)
    except (OSError, ValueError, KeyError, TypeError):
        print("FEHLER · Quellstand, Modulgrenzen, Paketinhalt oder Zielordner prüfen.", file=sys.stderr)
        return 1
    print(f"OK · {args.modul} · {count} Dateien und {MANIFEST} geprüft")
    return 0


if __name__ == "__main__":
    sys.exit(main())
