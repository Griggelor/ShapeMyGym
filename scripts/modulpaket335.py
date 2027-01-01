"""Verwaltung gemeinsam oder getrennt, Simulator und Offline-Vorschau ausgeben."""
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
    "app/vendor/LICENSE.reportlab.txt", "scripts/check_portable.py", "scripts/monatsabgleich315.py",
}
LAZY_LAB = {
    "studio.py": {"app.lab_store", "app.link_manager", "app.link_server"},
    "app/server.py": {"app.lab_bridge322"},
}
SIMULATION = frozenset("app/" + name + ".py" for name in """
    lab lab_bridge322 lab_store link_manager link_server link_trial manager_node sim_actions
    sim_billing sim_build sim_campaign sim_capture sim_cases sim_custom sim_engine sim_events
    sim_life sim_replay sim_season sim_shifts sim_training simulator twin
""".split())
LAB_RESOURCES = {
    "scripts/simulation341.py", "scripts/generationstest.py", "scripts/twin_compare.py",
    "web/sim/OFL-dm-mono.txt", "web/sim/OFL-dm-sans.txt", "web/sim/OFL-space-grotesk.txt",
}
# Keine Aufzeichnungen aus einem vorhandenen Labor oder veränderte Beispieltage übernehmen.
EXAMPLES = {
    "Beispiele/Zwilling-Nord.json": "6c09aa6f0f6ce476cd8e69fb4c2acff3eb6f98c97132f740e6dbba726d19b5fd",
    "Beispiele/Zwilling-Sued.json": "65b4e446af7175d3f74fd4d1cf686eebb1e75589379c197439fc30434fe0de24",
}
CATALOG = "docs/MODULVERZEICHNIS3223.json"
MANIFEST = web.MANIFEST
FRONTEND_VERSION = "1.0.0"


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


def check_catalog(report, *, simulator=False):
    if report["format"] != "shapemygym.module/1" or modules.problems(report):
        raise ValueError("Modulgrenzen prüfen.")
    for area, names in (("manager", web.MANAGER), ("member", web.MEMBER)):
        if report["registry"][area]["files"] != sorted(names):
            raise ValueError("Webdateien weichen vom Modulverzeichnis ab.")
    if simulator and report["registry"]["lab"]["files"] != sorted(web.LAB):
        raise ValueError("Spielwelt und Modulverzeichnis weichen voneinander ab.")
    included = PYTHON | SIMULATION if simulator else PYTHON
    resources = RESOURCES | LAB_RESOURCES if simulator else RESOURCES
    for name in included:
        owner = modules.owner(name)
        allowed = ("Studio und Labor",) if name in SIMULATION else ("Backend", "Testpartner")
        if owner not in allowed or report["files"][name]["owner"] != owner:
            raise ValueError("Unerwartete Zuordnung im Modulverzeichnis.")
        for dependency in report["files"][name].get("imports", ()):
            if not simulator and dependency in LAZY_LAB.get(name, ()):
                continue
            if dependency.startswith("scripts.") and dependency.replace(".", "/") + ".py" not in resources:
                raise ValueError("Hilfsmodul im Modulpaket fehlt.")
            if dependency.startswith("app.") and dependency.replace(".", "/") + ".py" not in included:
                raise ValueError("Abhängigkeit im Modulpaket fehlt.")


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
    simulator = module == "simulator"
    check_catalog(json.loads(read(CATALOG)), simulator=simulator)
    files = {"LICENSE.md": read("LICENSE.md"), "DRITTKOMPONENTEN.md": read("DRITTKOMPONENTEN.md"),
             "START.md": read("docs/Simulation341.md" if simulator else "docs/Modulpaket335.md")}
    if module in ("verwaltung", "simulator", "frontend", "backend"):
        names = set()
        if module != "frontend":
            names.update(PYTHON | RESOURCES)
        if module != "backend":
            names.update("web/" + item for item in web.MANAGER | web.MEMBER)
        if module in ("frontend","backend"):
            descriptor = (web.frontend_descriptor(FRONTEND_VERSION) if module == "frontend"
                          else web.backend_descriptor())
            files[web.PACKAGE] = (json.dumps(descriptor, indent=2, sort_keys=True) + "\n").encode()
        if simulator:
            names |= SIMULATION | LAB_RESOURCES | {"web/" + item for item in web.LAB}
            for name, digest in EXAMPLES.items():
                data = read(name)
                if hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError("Nur freigegebene Beispieltage für den Zwilling verwenden.")
                files[name] = data
        files.update((name, read(name)) for name in sorted(names))
    elif module == "vorschau":
        files.update(preview())
    else:
        raise ValueError("Unbekanntes Modul.")
    if module == "frontend":
        web.check_shell(files["web/shell.js"])
    files[MANIFEST] = web.checksums(files)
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
    parser.add_argument("modul", choices=("verwaltung", "vorschau", "simulator", "frontend", "backend"))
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
