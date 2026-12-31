"""Stabile Speichernamen und standortgebundene Belegung im Managerbestand.

Kein freier Schlüsselzugriff über die API. Es werden nur Zähler und Bytezahlen gelesen.
Physische Datenbankseiten gehören zum gesamten Bestand.
"""
from .common import SITES, ensure

PROFILE = "facility.1."
PROFILE_LOG = "settings322.facility."
PROFILE_ACK = "facility.receipt.1."
CASES = "altfall3222."
OPS = "ops.v1."
PHOTO = "photo1"
PHOTO_SITE_LIMIT = 24
PHOTO_MEMBER_LIMIT = 8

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
    ensure(scope in (PROFILE_LOG,PROFILE_ACK,CASES,OPS) and site in SITES)
    return scope+site+"."


def _measure(db,base):
    # Der abschließende Punkt begrenzt das Präfix auch bei ähnlich benannten Gruppen.
    return db.execute("""SELECT count(*),coalesce(sum(length(CAST(value AS BLOB))),0)
                        FROM meta WHERE key>=? AND key<?""",(base,base[:-1]+"/")).fetchone()


def overview(db,site):
    ensure(site in SITES)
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
            item.update(limit=PHOTO_SITE_LIMIT,memberLimit=PHOTO_MEMBER_LIMIT)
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
