"""Standortoptionen der Verwaltung. Keine Abhängigkeit von der virtuellen Umgebung."""
import hashlib
import json
import re
from .common import SITES, audit, ensure, one, strict_json

from . import storage3223 as storage
from .settings322 import FORMAT, PROFILE_BYTES, defaults, validate, checked, catalog, append
from .settings322 import distinct_labels as _distinct


def get(db, site):
    ensure(site in SITES)
    item = one(db, "SELECT value FROM meta WHERE key=?", (storage.profile(site),))
    if item:
        return checked(site,strict_json(item["value"]))
    return dict(revision=0, profile=defaults(site))


def labels(db, sites):
    """Nur die für die Standortauswahl vorgesehenen Anzeigenamen."""
    return {site: get(db,site)["profile"]["label"] for site in sites}


def _save(db, site, previous, profile):
    current = dict(profile=profile, revision=previous["revision"]+1)
    append(db,site,previous,current)
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (storage.profile(site),json.dumps(current)))
    return current


def initialize(db, names):
    """Zusammen mit der ersten Leitung im selben Schreibvorgang einrichten."""
    ensure(type(names) is dict and names.keys() == set(SITES),
           "Bitte beide Standortnamen angeben.")
    profiles = {site: validate(site,dict(defaults(site),label=names[site])) for site in SITES}
    _distinct(names.values())
    for site,profile in profiles.items():
        previous = get(db,site)
        if profile == previous["profile"]:
            continue
        ensure(previous["revision"] == 0, "Das Profil ist bereits eingerichtet.")
        _save(db,site,previous,profile)
        audit(db,dict(site=site,user="admin"),"Standortprofil","Ersteinrichtung · Version 1")


def confirmed_revision(value, digest, requested):
    """Frühere Quittungen bestehen nur aus dem Abgleichswert."""
    if value == digest:
        return None
    ensure(value == digest+"."+str(requested+1),"Diese Vorgangskennung wurde anders benutzt.")
    return requested+1


def handle(db, ctx, op, d):
    ensure(ctx["role"] == "admin", "Nur die Studioleitung darf Standortprofile bearbeiten.",
           status=403, code="ACCESS_DENIED")
    site = ctx["site"]
    previous = get(db, site)
    if op == "profileCatalog":
        shared = bool(one(db,"SELECT 1 FROM users WHERE login=? AND site='*' AND role='admin'",(ctx["user"],)))
        return catalog(db,site,previous,d,shared=shared)
    if op == "profileRead":
        ensure(not d)
        return previous
    if op == "profilePreview":
        ensure(d.keys() == {"source"} and type(d["source"]) is str and len(d["source"].encode()) <= PROFILE_BYTES,
               f"Bitte eine Standortdatei bis {PROFILE_BYTES} Byte wählen.")
        return {"profile":validate(site, strict_json(d["source"]))}
    ensure(op == "profileSet" and d.keys() == {"request_id", "revision", "profile", "confirmed"}
           and d["confirmed"] is True, "Übernahme des Standortprofils bestätigen.")
    rid = d["request_id"]
    ensure(type(rid) is str and re.fullmatch(r"[a-zA-Z0-9_-]{12,72}", rid), "Vorgangskennung prüfen.")
    profile = validate(site, d["profile"])
    ensure(type(d["revision"]) is int and d["revision"] >= 0, "Profilversion prüfen.")
    key = storage.prefix(storage.PROFILE_ACK,site)+rid
    digest = hashlib.sha256(json.dumps([ctx["user"],d],sort_keys=True).encode()).hexdigest()
    prior = one(db, "SELECT value FROM meta WHERE key=?", (key,))
    if prior:
        confirmed = confirmed_revision(prior["value"], digest, d["revision"])
        return dict(previous, repeat=True, confirmedRevision=confirmed)
    ensure(previous["revision"] == d["revision"], "Das Profil wurde inzwischen geändert. Bitte aktualisieren.",
           status=409, code="DB_CONFLICT")
    others = labels(db,(s for s in SITES if s != site))
    _distinct([profile["label"], *others.values()])
    # Alte Clients senden nur die vier bisherigen Felder. Explizite Standardgrenzen
    # setzen den Zusatz zurück. Der Quittungsabgleich oben bleibt auf den Originaldaten.
    limits = storage.photo_limits(profile if "photoLimits" in profile else previous["profile"])
    profile = dict(profile)
    if limits == storage.photo_limits({}):
        profile.pop("photoLimits",None)
    else:
        profile["photoLimits"] = limits
    current = _save(db,site,previous,profile)
    db.execute("INSERT INTO meta VALUES (?,?)",(key,digest+"."+str(current["revision"])))
    mode = "Ferndienst" if profile["unstaffed"] else "Besetzt"
    audit(db,ctx,"Standortprofil",f"{mode} · Version {current['revision']} · {profile['window']} s · {profile['days']} Tage"
          f" · Fotos je Standort {limits['site']} · je Mitglied {limits['member']}")
    return dict(current, repeat=False, confirmedRevision=current["revision"])
