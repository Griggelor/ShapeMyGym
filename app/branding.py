"""Öffentlicher Studioauftritt. Feste Pixelmatrix statt beliebiger Bildformate im Backend."""
import base64
import hashlib
import json
import re
from . import facility, storage3223 as store
from .common import AppError, SITES, audit, ensure, one, strict_json
from .settings322 import MAX_REVISION

FORMAT = "shapemygym.brand/1"
FIELDS = {"format","site","operator","name","accent","logo"}
SIDE = 96
MAX_SOURCE = 56 * 1024


def _defaults(site):
    return dict(format=FORMAT,site=site,operator="",name="ShapeMyGym",accent="#18675F",logo="")


def stored(site, raw):
    """Ein gespeicherter Auftritt entspricht dem Importformat plus bestätigter Revision."""
    try:
        data = strict_json(raw)
        ensure(type(data) is dict and data.keys()==FIELDS | {"revision"})
        revision = data.pop("revision")
        ensure(type(revision) is int and 1 <= revision <= MAX_REVISION)
        return dict(validate(site, data), revision=revision)
    except (ValueError,TypeError,RecursionError) as exc:
        raise AppError("Gespeicherten Studioauftritt, Standort und Version prüfen.",
                       code="START_VERSION") from exc


def view(db, site):
    """Lesemodell ohne Berechtigungen, Verträge oder interne Betreiberinformationen."""
    ensure(site in SITES)
    item = one(db,"SELECT value FROM meta WHERE key=?",(store.BRAND+site,))
    data = stored(site,item["value"]) if item else dict(revision=0,**_defaults(site))
    return dict(data,label=facility.get(db,site)["profile"]["label"])


def validate(site, profile):
    ensure(type(profile) is dict and profile.keys()==FIELDS and profile["format"]==FORMAT,
           "Eine vollständige ShapeMyGym-Markendatei der Version 1 wählen.")
    ensure(profile["site"]==site,"Standort der Markendatei prüfen. Gegebenenfalls oben wechseln.")
    for key,limit,title in (("operator",60,"Betreiber"),("name",40,"Markenname")):
        text=profile[key]
        if key=="operator" and text=="":continue
        ensure(type(text) is str and 0<len(text)<=limit and text==text.strip()
               and text[0].isalnum() and re.fullmatch(r"[\w .+,&()!/'’®–-]+",text),
               f"{title} mit einem Buchstaben oder einer Zahl beginnen. Maximal {limit} Zeichen.")
    accent=profile["accent"]
    ensure(type(accent) is str and re.fullmatch(r"#[a-fA-F0-9]{6}",accent),
           "Bitte eine sechsstellige Akzentfarbe wählen.")
    logo=profile["logo"]
    ensure(type(logo) is str,"Bitte das Logo erneut auswählen.")
    if logo:
        ensure(len(logo)==SIDE*SIDE*4//3*4 and re.fullmatch(r"[a-zA-Z0-9+/]+",logo),
               "Das Logo benötigt ein quadratisches 96-Pixel-Raster der Markendatei.")
        raster=base64.b64decode(logo,validate=True)
        ensure(any(raster[3::4]),"Das Logo ist vollständig transparent. Ein sichtbares Motiv wählen.")
    return dict(profile, accent=accent.upper())


def handle(db, ctx, op, d):
    ensure(ctx["role"]=="admin","Nur die Studioleitung darf den Auftritt ändern.",
           status=403,code="ACCESS_DENIED")
    site=ctx["site"]
    previous=view(db,site)
    if op=="brandRead":
        ensure(not d)
        return previous
    if op=="brandPreview":
        ensure(d.keys()=={"source"} and type(d["source"]) is str and len(d["source"].encode())<=MAX_SOURCE,
               "Eine Markendatei mit höchstens 56 KiB wählen.")
        return dict(profile=validate(site,strict_json(d["source"])))
    ensure(op=="brandSet" and d.keys()=={"request_id","confirmed","revision","profile"}
           and d["confirmed"] is True,"Änderung des Auftritts bestätigen.")
    rid=d["request_id"]
    ensure(type(rid) is str and re.fullmatch(r"[a-zA-Z0-9_-]{12,72}",rid),"Vorgangskennung prüfen.")
    ensure(type(d["revision"]) is int and 0 <= d["revision"] < MAX_REVISION,"Markenversion prüfen.")
    profile=validate(site,d["profile"])
    key=store.prefix(store.BRAND_ACK,site)+rid
    digest=hashlib.sha256(json.dumps([ctx["user"],d],sort_keys=True).encode()).hexdigest()
    prior=one(db,"SELECT value FROM meta WHERE key=?",(key,))
    if prior:
        confirmed=facility.confirmed_revision(prior["value"],digest,d["revision"])
        return dict(brand=previous,repeat=True,confirmedRevision=confirmed)
    ensure(previous["revision"]==d["revision"],"Der Auftritt wurde zwischenzeitlich geändert. Bitte neu laden.",
           status=409,code="DB_CONFLICT")
    current=dict(profile,revision=previous["revision"]+1)
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)",(store.BRAND+site,json.dumps(current)))
    db.execute("INSERT INTO meta VALUES (?,?)",(key,digest+"."+str(current["revision"])))
    audit(db,ctx,"Studioauftritt",f"Version {current['revision']} · "+("Eigenes Logo" if profile["logo"] else "Standardsymbol"))
    return dict(brand=dict(current,label=previous["label"]),repeat=False,confirmedRevision=current["revision"])
