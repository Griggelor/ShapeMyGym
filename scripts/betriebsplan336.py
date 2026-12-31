"""Lokale Speicherübersicht der Testzentrale. Keine Änderungen und keine Netzabfragen."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import restore
from app import anlauf320, archiv317, archiv320, betrieb317, daemon315, db, erneuerung318
from app import facility, server_backup, settings322, storage3223, zentrale318
from app.common import SITES, ensure
from scripts import walstand340


HINTS = {
    "ROOT": "Privaten Ordner der eingerichteten Zentrale prüfen.",
    "CONFIG": "Gespeicherte Starteinstellungen mit der Einrichtung prüfen.",
    "TLS": "Gültigkeit und anstehende Wechsel der Geräteprofile prüfen.",
    "FILES": "Vollständigkeit von Bestand, Alarmjournal und Sicherung prüfen.",
    "BUSY": "SQLite-Begleitdateien vorhanden. Nach geordnetem Stopp nochmals messen.",
    "WAL": "Keine bestätigte WAL-Momentaufnahme. Testbetrieb und private Arbeitsfläche prüfen.",
    "STALE": "Kein aktuelles Betriebssignal oder Messdauer überschritten. Erneut prüfen.",
    "DATABASE": "Keine verlässlichen Standortzahlen. Profil, Zuordnung und Verlauf prüfen.",
    "SIZE": "Datenbank oder WAL überschreitet die Messgrenze.",
    "PHOTOS": "Fotogrenze erreicht. Neue Hinweise ohne Foto bleiben möglich.",
    "ARCHIVE": "Lokale Archive fehlen, ändern sich oder sind nicht prüfbar.",
    "RECOVERY": "Aktuelle erfolgreiche Rückspielprobe ohne Rückfall fehlt.",
    "MISSING": "Kein Zweitziel angegeben oder erreichbar.",
    "OVERLAP": "Server und Zweitziel überlappen sich.",
    "TARGET": "Direkten privaten Zielordner und lesbare Archive prüfen.",
    "BINDING": "Zuordnung des Zweitziels zur Zentrale nicht bestätigt.",
    "COPY": "Aktuelle erfolgreiche Zweitkopie nicht bestätigt.",
    "SAME": "Zweitziel und Zentrale nutzen mindestens ein gemeinsames Dateisystem.",
    "SPACE": "Freiraum unbekannt oder unter der angegebenen Reserve.",
    "CHANGED": "Der Bestand hat sich während der Messung geändert. Erneut prüfen.",
}
# Nur bekannte Rückgabecodes verwenden. Insbesondere keine Dateinamen aus Ausnahmen.
_ERRORS = (OSError, ValueError, TypeError, KeyError, OverflowError, RuntimeError,
           sqlite3.Error, server_backup.BackupError, archiv320._Stop)


def _folder(path):
    path = Path(path).absolute()
    ensure(".." not in path.parts and not path.anchor.startswith(("//", "\\\\")))
    path.lstat()
    return zentrale318.directory(path)


def _space(path, minimum):
    try:
        free = shutil.disk_usage(path).free
        ensure(type(free) is int and free >= 0)
    except _ERRORS:
        free = None
    return dict(freeBytes=free, minimumBytes=minimum, sufficient=free is not None and free >= minimum,
                shortfallBytes=None if free is None else max(0, minimum - free))


def _file(path):
    info = archiv320._identity(path)
    ensure(stat.S_ISREG(info[2]) and info[3] == 1 and info[4] > 0)
    return info


def _archives(folder):
    """Metadaten und Lesezugriff. Kein Entschlüsseln, keine temporäre Rückspielkopie."""
    entries = archiv320._inventory(folder, None)
    sizes = []
    for path, before in entries.items():
        ensure(_file(path) == before and before[4] <= server_backup._MAX_ARCHIVE)
        with path.open("rb"):
            sizes.append(before[4])
    ensure(archiv320._inventory(folder, None) == entries)
    return dict(files=len(sizes), bytes=sum(sizes), largestBytes=max(sizes, default=0))


def _catalog(book):
    # Titel, Ort und Zuständigkeit stammen aus den festen Feldregeln. Keine Profilwerte.
    fields = {}
    for entry in book["entries"]:
        item = {key: entry[key] for key in ("title", "owner", "scope", "lifetime", "change", "restart")}
        if entry.get("referenceOnly"):
            item["presentHere"] = entry["value"] is True
        elif entry["scope"] == "Software":
            item.update(limit=entry["maximum"], unit=entry["unit"])
        fields[entry["key"]] = item
    return dict(version=book["version"], fields=fields)


def _sites(path, profile):
    """Ein Lesezeitpunkt für beide Standorte. Bei SQLite-Begleitdateien aussetzen."""
    before = _file(path)
    restore._check_alone(path)
    with closing(restore._read_only(path)) as conn:
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("BEGIN")
        result = _read_sites(conn, profile)
    restore._check_alone(path)
    ensure(_file(path) == before)
    return result


def _read_sites(conn, profile):
    restore.check_site_links(conn)
    db.check_site_keys(conn)
    settings322.verify_history(conn)
    entries = dict(conn.execute(
        "SELECT key,value FROM meta WHERE key IN ('mode','profile.instance','profile.v1','sim.slot')"))
    ensure(entries == {"mode": "leer", "profile.instance": profile, "profile.v1": "server-local"})
    conn.row_factory = sqlite3.Row
    sites = {}
    for site in SITES:
        book = settings322.catalog(conn, site, facility.get(conn, site),
                                   {"catalogVersion": settings322.CATALOG_VERSION}, shared=not sites)
        data = book["storage"]
        if not sites:
            catalog = _catalog(book)
            shared = {key: data[key] for key in ("databaseBytes", "reusableBytes")}
            shared["diagnosticsBytes"] = data["instance"]["diagnosticsBytes"]
        groups = data["breakdown"]["groups"]
        sites[site] = dict(revision=book["revision"], origin=book["origin"],
                           counts={k: data[k] for k in ("members", "invoices", "tasks", "courses",
                                                       "bookings", "contracts")},
                           measuredBytes=data["breakdown"]["measuredBytes"],
                           areas={g["key"]: {k: g[k] for k in ("count", "bytes", "limit",
                                  "memberLimit", "remaining") if k in g} for g in groups})
    return dict(catalog=catalog, shared=shared, sites=sites)


def _data(root, result, issues, live, target):
    try:
        anlauf320._paths(root)
        result["filesPresent"] = True
    except _ERRORS:
        issues.append("FILES")
    try:
        folder = _folder(root / "bestand")
        result["space"]["data"] = _space(folder, daemon315.MIN_FREE)
        main, partner = (folder / name for name in server_backup._FILES)
        sizes = dict(manager=_file(main)[4], partner=_file(partner)[4])
        if result["filesPresent"]:
            alarm = _folder(root / "alarm")
            sizes["alarm"] = _file(alarm / "empfang.sqlite3")[4]
            result["space"]["alarm"] = _space(alarm, daemon315.MIN_FREE)
        result["fileBytes"] = sizes
        if max(sizes["manager"], sizes["partner"]) > server_backup._MAX_DB:
            issues.append("SIZE")
            return
        if live:
            if not result["filesPresent"] or not result["setupValid"]:
                return
            try:
                result.update(walstand340.measure(root, main, target, _read_sites))
            except walstand340.Unavailable as error:
                issues.append(error.args[0])
                return
            except _ERRORS:
                issues.append("WAL")
                return
        else:
            try:
                restore._check_alone(main)
            except ValueError:
                issues.append("BUSY")
                return
            _file(root / "profil.id")
            result.update(_sites(main, archiv317.identity(root)))
        if any(not entry["areas"]["photos"]["remaining"] for entry in result["sites"].values()):
            issues.append("PHOTOS")
    except _ERRORS:
        issues.append("DATABASE")


def _same_device(target, folders):
    device = target.stat().st_dev
    return any(folder.stat().st_dev == device for folder in folders)


def _mirror(root, target, result, issues, copy):
    if target is None:
        issues.append("MISSING")
        return
    try:
        target = _folder(target)
        if target.is_relative_to(root) or root.is_relative_to(target) or target.samefile(root):
            issues.append("OVERLAP")
            return
        root, target = archiv317.folders(root, target)
        folders = (root, *(_folder(root / name) for name in ("bestand", "alarm", "sicherungen")))
        if any(target.samefile(p) for p in folders):
            issues.append("OVERLAP")
            return
        try:
            archiv317.check_binding(root, target)
        except _ERRORS:
            issues.append("BINDING")
            return
        before = archiv320._identity(target)
        stats = _archives(target)
        same = _same_device(target, folders)
        space = _space(target, archiv317.MIN_FREE + (result["archive"] or {}).get("largestBytes", 0))
        archiv317.check_binding(root, target)
        ensure(archiv320._identity(target) == before)
        result["space"]["target"] = space
        result["target"] = dict(**stats, sameDevice=same, bound=True)
        if same:
            issues.append("SAME")
        # Der letzte Kopierbericht allein bestätigt den heutigen Inhalt des Ziels nicht.
        if copy and result["archive"] and copy["fresh"] and copy["ok"] and not copy["rejected"]:
            copied = copy["copied"] + copy["unchanged"]
            result["copyCurrent"] = (
                0 < copied <= stats["files"] and copy["latest"] is not None
                and copy["total"] == result["archive"]["files"] == copied + copy["empty"]
                and 0 < copy["bytes"] <= min(stats["bytes"], result["archive"]["bytes"])
                and copy["sameDevice"] == same)
        if not result["copyCurrent"]:
            issues.append("COPY")
    except FileNotFoundError:
        issues.append("MISSING")
    except _ERRORS:
        issues.append("TARGET")


def report(root, target=None, *, live=False):
    """Nur die aufgelisteten Messwerte herausgeben. Physische Trennung bleibt ein Vor-Ort-Nachweis."""
    issues = []
    result = dict(accepted=False, status="BLOCKED", issues=issues, setupValid=False,
                  filesPresent=False, certificates=None, sites=None, space={}, archive=None,
                  target=None, recoveryCurrent=False, copyCurrent=False,
                  backupLimitBytes=server_backup._MAX_DB, catalog=None)
    try:
        root = _folder(root)
        first = root.stat()
    except _ERRORS:
        issues.append("ROOT")
        return result
    result["space"]["center"] = _space(root, zentrale318.MIN_FREE)
    try:
        zentrale318.load(root)
        result["setupValid"] = True
    except _ERRORS:
        issues.append("CONFIG")
    cert = erneuerung318.inspect_profiles(root)
    result["certificates"] = dict(state=cert["state"], daysLeft=cert["daysLeft"],
                                  prepared=cert.get("prepared") is True)
    if cert["state"] != "ready" or cert.get("prepared"):
        issues.append("TLS")
    try:
        vault = _folder(root / "sicherungen")
        # Planungsreserve für einmal die größte erlaubte Archivdatei.
        result["space"]["archive"] = _space(vault, server_backup._MAX_ARCHIVE)
        stats = _archives(vault)
        result["archive"] = dict(**stats, sharesDataDevice=_same_device(vault, [_folder(root / "bestand")]))
        ensure(stats["files"] > 0)
    except _ERRORS:
        issues.append("ARCHIVE")
    copy = None
    try:
        status = betrieb317.overview(root)
        trial, copy = status["rehearsal"], status["archive"]
        result["recoveryCurrent"] = bool(result["archive"] and result["archive"]["files"] and
                                         trial and trial["fresh"] and trial["ok"] and not trial["fallback"])
    except _ERRORS:
        pass
    if not result["recoveryCurrent"]:
        issues.append("RECOVERY")
    _mirror(root, target, result, issues, copy)
    _data(root, result, issues, live, target)
    if any(not area["sufficient"] for area in result["space"].values()):
        issues.append("SPACE")
    try:
        ensure(os.path.samestat(first, _folder(root).stat()))
    except _ERRORS:
        issues.append("CHANGED")
        result["sites"] = result["catalog"] = None
        result.pop("shared", None)
        result.pop("snapshot", None)
    if not issues:
        result["status"] = "ON_SITE"
    return result


def _bytes(value):
    return "unbekannt" if value is None else f"{value:,} Byte".replace(",", ".")


def display(plan):
    lines = ["Speicher und Einstellungen · Abnahme offen",
             "Physische Trennung des Zweitziels vor Ort prüfen."]
    cert = plan["certificates"]
    if cert:
        lines.append("Starteinstellungen · " + ("gültiges Format" if plan["setupValid"] else "ungeprüft"))
        days = cert["daysLeft"]
        lines.append("Geräteprofile · " + ("Restlaufzeit unbekannt" if days is None else f"{days} volle Tage verbleiben"))
    if "fileBytes" in plan:
        sizes = plan["fileBytes"]
        lines.append(f"Verwaltung {_bytes(sizes['manager'])} · Partner {_bytes(sizes['partner'])} · "
                     f"Grenze pro Datenbank für die Sicherung {_bytes(plan['backupLimitBytes'])}")
    for name, title in (("center", "Zentrale"), ("data", "Betriebsdaten"), ("alarm", "Alarmjournal"),
                        ("archive", "Archiv"), ("target", "Zweitziel")):
        space = plan["space"].get(name)
        if space:
            shortage = f" · fehlen {_bytes(space['shortfallBytes'])}" if space["shortfallBytes"] else ""
            lines.append(f"{title} · frei {_bytes(space['freeBytes'])} · Reserve {_bytes(space['minimumBytes'])}{shortage}")
        files = plan.get(name)
        if files:
            lines.append(f"{title} · {files['files']} Archive · {_bytes(files['bytes'])}")
    if plan["archive"] and plan["archive"]["sharesDataDevice"]:
        lines.append("Lokale Archive und Betriebsdaten liegen auf demselben Dateisystem.")
    if plan["recoveryCurrent"]:
        lines.append("Die letzte Rückspielprobe meldet Erfolg.")
    if plan["copyCurrent"]:
        lines.append("Die letzte Kopierprüfung meldet Erfolg.")
    if "snapshot" in plan:
        snap = plan["snapshot"]
        lines.append(f"WAL-Momentaufnahme · {snap['sampledAt']} · Commit-Frame {snap['commitFrame']} · "
                     f"{_bytes(snap['walBytes'])} · Messdauer {snap['ageMs']}/{snap['maxAgeMs']} ms")
        if snap["newerCommits"]:
            lines.append("Während der Messung wurden weitere Änderungen bestätigt.")
    for site, data in (plan["sites"] or {}).items():
        photo = data["areas"]["photos"]
        lines.append(f"{site} · Profil {data['revision']} · {_bytes(data['measuredBytes'])} in Inhaltsgruppen · "
                     f"Fotos {photo['count']}/{photo['limit']} · je Mitglied höchstens {photo['memberLimit']}")
        for key, group in data["areas"].items():
            lines.append(f"  {storage3223.AREAS[key][0]} · {group['count']} Einträge · {_bytes(group['bytes'])}")
    if plan["catalog"]:
        for item in plan["catalog"]["fields"].values():
            suffix = ""
            if "limit" in item:
                suffix = f" · {item['limit']} {item['unit']}"
            if "presentHere" in item:
                suffix = " · hier gesetzt" if item["presentHere"] else " · hier nicht gesetzt"
            lines.append(f"{item['title']} · {item['scope']} · {item['lifetime']}{suffix}")
    lines.extend("Prüfen · " + HINTS[code] for code in plan["issues"])
    return "\n".join(lines)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Aufruf prüfen. Hilfe mit --help.\n")


def main(argv=None):
    parser = _Parser(prog="betriebsplan336", description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=zentrale318.DEFAULT, help="Eingerichtete Testzentrale")
    parser.add_argument("--target", type=Path, help="Privates, bereits zugeordnetes Zweitziel")
    parser.add_argument("--live", action="store_true", help="WAL-Momentaufnahme im laufenden Testbetrieb")
    parser.add_argument("--json", action="store_true", help="Kennzahlen statt Kurzansicht")
    args = parser.parse_args(argv)
    plan = report(args.root, args.target, live=args.live)
    print(json.dumps(plan, indent=2) if args.json else display(plan))
    return int(bool(plan["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
