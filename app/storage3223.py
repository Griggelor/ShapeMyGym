"""Stabile Speichernamen und standortgebundene Belegung im Managerbestand.

Kein freier Schlüsselzugriff über die API. Es werden nur Zähler und Bytezahlen gelesen.
Physische Datenbankseiten gehören zum gesamten Bestand.
"""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import stat
from . import diagnostics
from .common import SITES, ensure

BRAND = "brand.1."
BRAND_ACK = "brand.receipt.1."
PROFILE = "facility.1."
PROFILE_LOG = "settings322.facility."
PROFILE_ACK = "facility.receipt.1."
CASES = "altfall3222."
OPS = "ops.v1."
REMOTE = "remote.1."
EDGE = "edge.1."
SITE_PREFIXES = (PROFILE_LOG, PROFILE_ACK, BRAND_ACK, CASES, OPS, REMOTE, EDGE)
# Die vier Fortschrittsfelder gehören zur gesamten Laborinstallation.
# Der getrennte Kontrollspeicher führt die Tabellen head und events.
JOURNAL = "journal330."
JOURNAL_KEYS = {name: JOURNAL + name.lower() for name in ("LAB", "OWNER", "POSITION", "TRANSITION")}
PHOTO = "photo1"
PHOTO_SITE_LIMIT = 24
PHOTO_MEMBER_LIMIT = 8
PHOTO_RULES = {
    "site": dict(title="Fotos je Standort", kind="integer", unit="Fotos", minimum=1,
                 maximum=PHOTO_SITE_LIMIT, default=PHOTO_SITE_LIMIT,
                 purpose="Obergrenze für alle gespeicherten Hinweisfotos am Standort"),
    "member": dict(title="Fotos je Mitglied", kind="integer", unit="Fotos", minimum=1,
                   maximum=PHOTO_MEMBER_LIMIT, default=PHOTO_MEMBER_LIMIT,
                   purpose="Obergrenze für Hinweisfotos eines Mitglieds am Standort"),
}


def photo_limits(profile):
    """Ein fehlender Abschnitt in einem Altprofil steht für beide bisherigen Grenzen."""
    if "photoLimits" not in profile:
        return {key: rule["default"] for key,rule in PHOTO_RULES.items()}
    limits = profile["photoLimits"]
    ensure(type(limits) is dict and limits.keys() == PHOTO_RULES.keys(),
           "Beide Fotogrenzen für Standort und Mitglied angeben.")
    for key,rule in PHOTO_RULES.items():
        ensure(type(limits[key]) is int and rule["minimum"] <= limits[key] <= rule["maximum"],
               f"{rule['title']} zwischen {rule['minimum']} und {rule['maximum']} wählen.")
    ensure(limits["member"] <= limits["site"],
           "Die Grenze je Mitglied darf die Standortgrenze nicht überschreiten.")
    return dict(limits)

# Titel und fachliche Zuständigkeit für die Verwaltung und das Modulverzeichnis.
AREAS = {
    "documents": ("Vertragstexte","studio"),
    "mail": ("Posteingänge","operations"),
    "photos": ("Hinweisfotos","message_photo"),
    "settings": ("Profilverlauf","settings322"),
    "cases": ("Klärvermerke","altfaelle3222"),
    "audit": ("Journaltexte","common"),
}


def profile(site):
    ensure(site in SITES)
    return PROFILE+site


def prefix(scope,site):
    ensure(scope in SITE_PREFIXES and site in SITES)
    return scope+site+"."


def _measure(db,base):
    # Der abschließende Punkt begrenzt das Präfix auch bei ähnlich benannten Gruppen.
    return db.execute("""SELECT count(*),coalesce(sum(length(CAST(value AS BLOB))),0)
                        FROM meta WHERE key>=? AND key<?""",(base,base[:-1]+"/")).fetchone()


def overview(db,site,*,profile=None):
    ensure(site in SITES)
    if profile is None:
        from .facility import get
        profile = get(db,site)["profile"]
    ensure(profile["site"] == site)
    limits = photo_limits(profile)
    ops = prefix(OPS,site)
    usage = {
        "documents": db.execute("""SELECT count(*),coalesce(sum(length(CAST(body AS BLOB))),0)
                                    FROM docs WHERE site=?""",(site,)).fetchone(),
        "mail": _measure(db,ops+"mail."),
        "photos": _measure(db,ops+PHOTO+"."),
        "settings": _measure(db,prefix(PROFILE_LOG,site)),
        "cases": _measure(db,prefix(CASES,site)),
        "audit": db.execute("""SELECT count(*),coalesce(sum(length(CAST(detail AS BLOB))),0)
                               FROM audit WHERE site=?""",(site,)).fetchone(),
    }
    groups = []
    for key,(title,owner) in AREAS.items():
        count,size = usage[key]
        item = dict(key=key,title=title,owner=owner,count=count,bytes=size)
        if key=="photos":
            item.update(limit=limits["site"],memberLimit=limits["member"],
                        remaining=max(0,limits["site"]-count))
        groups.append(item)
    result = dict(versions=usage["settings"][0],historyBytes=usage["settings"][1],
                  breakdown=dict(version=1,site=site,groups=groups,
                                 measuredBytes=sum(g["bytes"] for g in groups)))
    for name,table in (("members","members"),("invoices","fin_invoices"),("tasks","tasks"),
                       ("courses","courses"),("bookings","bookings"),("contracts","contracts")):
        result[name] = db.execute("SELECT COUNT(*) FROM "+table+" WHERE site=?",(site,)).fetchone()[0]
    page = db.execute("PRAGMA page_size").fetchone()[0]
    result["databaseBytes"] = page * db.execute("PRAGMA page_count").fetchone()[0]
    result["reusableBytes"] = page * db.execute("PRAGMA freelist_count").fetchone()[0]
    return result


def _file_bytes(path):
    """Eine fehlende Datei belegt nichts. Eine unlesbare ist unbekannt."""
    try:
        if path.parent.is_symlink():
            return None
        info = path.lstat()
        return info.st_size if stat.S_ISREG(info.st_mode) else None
    except FileNotFoundError:
        return 0
    except OSError:
        return None


def _copies(path):
    """Nur abgeschlossene lokale Kopien dieses Bestands, ohne Dateiinhalte zu lesen."""
    folder = path.parent/"Sicherungen"
    pattern = re.compile(re.escape(path.stem)+r"-\d{4}-\d\d-\d\dT\d{6}Z-(?:[0-9a-f]{6}|[a-z0-9_]{8})\.sqlite3")
    count = size = 0
    try:
        if folder.is_symlink():
            return None
        with os.scandir(folder) as files:
            for index,item in enumerate(files):
                if index >= 512:
                    return None  # Lesetransaktion begrenzen, keine Teilsumme melden
                if pattern.fullmatch(item.name):
                    info = item.stat(follow_symlinks=False)
                    if stat.S_ISREG(info.st_mode) and info.st_size > 0:
                        count += 1
                        size += info.st_size
    except FileNotFoundError:
        if folder.exists():
            return None
    except OSError:
        return None
    return dict(count=count,bytes=size)


def instance(db):
    """Gemeinsame Momentaufnahme nur für die Leitung aller Standorte. Keine Pfade."""
    cache = db.execute("PRAGMA cache_size").fetchone()[0]
    page = db.execute("PRAGMA page_size").fetchone()[0]
    # Die Uhr des Simulators darf den Zeitpunkt einer Servermessung nicht ersetzen.
    result = dict(at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  cacheTargetBytes=abs(cache)*(1024 if cache < 0 else page),
                  busyTimeoutMs=db.execute("PRAGMA busy_timeout").fetchone()[0],
                  freeBytes=None,diagnosticsBytes=None,walBytes=None,localCopies=None)
    filename = next((name for _,schema,name in db.execute("PRAGMA database_list") if schema=="main"),"")
    if filename:
        path = Path(filename)
        try:
            result["freeBytes"] = shutil.disk_usage(path.parent).free
        except OSError:
            pass
        result.update(diagnosticsBytes=_file_bytes(diagnostics.store_path(path)),
                      walBytes=_file_bytes(Path(filename+"-wal")),localCopies=_copies(path))
    return result
