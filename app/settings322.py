"""Verbindliche Feldregeln und standortgebundene Revisionen. Keine Prozesskopie."""
import json
import re
from contextlib import closing
from . import storage3223 as store
from .common import SITES, ensure, now, one, strict_json

FORMAT = "shapemygym.standort/1"
DEFAULT_LABELS = {"Nord": "Studio Nord", "Sued": "Studio Süd"}
LIMIT = 8
MAX_REVISION = 2**53 - 1
RULES = {
    "label": dict(title="Anzeigename", kind="text", unit="Zeichen", minimum=1, maximum=40,
                  purpose="Name in der Verwaltung", default=None),
    "unstaffed": dict(title="Betriebsart", kind="boolean", unit="", default=False,
                      purpose="Hinweise zu Empfang und Ferndienst"),
    "window": dict(title="Suchfenster", kind="integer", unit="s", minimum=1, maximum=300,
                   purpose="Neue Zutrittsmeldungen im Testverbund", default=45),
    "days": dict(title="Antwortfrist", kind="integer", unit="Tage", minimum=1, maximum=30,
                 purpose="Neue Namensauskünfte", default=2),
}


def defaults(site):
    ensure(site in SITES)
    return dict(format=FORMAT, site=site, **{k: DEFAULT_LABELS[site] if k=="label" else rule["default"]
                                            for k, rule in RULES.items()})


def validate(site, profile):
    ensure(type(profile) is dict and profile.keys() == RULES.keys() | {"site","format"}
           and profile["format"] == FORMAT, "Bitte eine vollständige Standortdatei der Version 1 wählen.")
    ensure(site in SITES and profile["site"] == site, "Die Datei gehört zu einem anderen Standort. Erst oben wechseln.")
    name = profile["label"]
    ensure(type(name) is str and name == name.strip() and len(name) <= RULES["label"]["maximum"]
           and re.fullmatch(r"[^\W_][\w .&()/-]*", name)
           and not any(name.casefold() == s.casefold() for s in SITES if s != site),
           "Anzeigenamen mit einem Buchstaben oder einer Zahl beginnen. Maximal 40 Zeichen und keine fremde Standortkennung.")
    ensure(type(profile["unstaffed"]) is bool, "Bitte eine Betriebsart auswählen.")
    for key in ("window","days"):
        r = RULES[key]
        ensure(type(profile[key]) is int and r["minimum"] <= profile[key] <= r["maximum"],
               f"{r['title']} zwischen {r['minimum']} und {r['maximum']} {r['unit']} wählen.")
    return profile


def checked(site, record):
    ensure(type(record) is dict and set(record) == {"revision","profile"}
           and type(record["revision"]) is int and 0 <= record["revision"] <= MAX_REVISION,
           "Gespeicherte Profilversion prüfen.")
    validate(site,record["profile"])
    ensure(record["revision"] or record["profile"] == defaults(site), "Standardprofil prüfen.")
    return record


def _prefix(site):
    return store.prefix(store.PROFILE_LOG,site)


def _key(site, revision):
    return _prefix(site)+f"{revision:016d}"


def _decode(site, key, raw):
    item = strict_json(raw)
    ensure(type(item) is dict and set(item)=={"revision","profile","origin","at"}
           and item["origin"] in ("Standard","Altbestand","Standort")
           and type(item["at"]) is str and (item["at"]=="" or
               re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",item["at"])),
           "Profilverlauf prüfen.")
    checked(site,dict(revision=item["revision"],profile=item["profile"]))
    ensure(key == _key(site,item["revision"]), "Standort und Profilversion prüfen.")
    return item


def _latest(db,site,active):
    prefix = _prefix(site)
    row = one(db,"SELECT key,value FROM meta WHERE key>=? AND key<? ORDER BY key DESC LIMIT 1",
              (prefix,prefix+"~"))
    if not row:
        return dict(active,origin="Altbestand" if active["revision"] else "Standard",at="")
    entry = _decode(site,row["key"],row["value"])
    ensure(all(entry[k]==v for k,v in active.items()), "Profil und Verlauf weichen ab. Sicherung prüfen.")
    return entry


def append(db,site,previous,current):
    ensure(db.in_transaction and current["revision"] <= MAX_REVISION, "Profilversion prüfen.")
    last = _latest(db,site,previous)
    def insert(item):
        db.execute("INSERT INTO meta(key,value) VALUES (?,?)",
                   (_key(site,item["revision"]), json.dumps(item,ensure_ascii=False)))
    if last["origin"] != "Standort":
        insert(last)
    insert(dict(current,origin="Standort",at=now()))


def catalog(db,site,active,data):
    before = data.get("before",active["revision"])
    ensure(data.keys() <= {"before"} and type(before) is int and 0 <= before <= active["revision"],
           "Seitenmarke des Profilverlaufs prüfen.")
    latest = _latest(db,site,active)
    prefix = _prefix(site)
    history = [_decode(site,*row) for row in db.execute(
        "SELECT key,value FROM meta WHERE key>=? AND key<? ORDER BY key DESC LIMIT ?",
        (prefix,_key(site,before),LIMIT+1))]
    standard = defaults(site)
    fields = [dict(rule,key=k,default=standard[k],value=active["profile"][k]) for k,rule in RULES.items()]
    storage = store.overview(db,site)
    return dict(version=1,site=site,revision=active["revision"],owner="facility",scope="Standort",
                readRole="admin",writeRole="admin",restart=False,effective="ab Speicherung",
                origin=latest["origin"],fields=fields,history=history[:LIMIT],storage=storage,
                next=history[LIMIT-1]["revision"] if len(history)>LIMIT else None)


def verify_history(db):
    """Übernahme und Rückspiel prüfen auch alte Profile ohne gespeicherten Verlauf."""
    # Auch bei einer verketteten Ausnahme darf kein aktiver Lesecursor verbleiben.
    with closing(db.cursor()) as cur:
        cur.row_factory = None
        for (key,) in cur.execute("SELECT key FROM meta WHERE key GLOB ? OR key GLOB ?",
                                  (store.PROFILE+"*",store.PROFILE_LOG+"*")):
            ensure(any(key==store.profile(site) or key.startswith(_prefix(site)) for site in SITES),
                   "Standort des Profils prüfen.")
        for site in SITES:
            row=cur.execute("SELECT value FROM meta WHERE key=?",(store.profile(site),)).fetchone()
            active=checked(site,strict_json(row[0])) if row else None
            last=None
            for key,raw in cur.execute("SELECT key,value FROM meta WHERE key GLOB ? ORDER BY key",
                                       (_prefix(site)+"*",)):
                item=_decode(site,key,raw)
                if last is None:
                    ensure(item["origin"]==("Altbestand" if item["revision"] else "Standard")
                           and not item["at"],"Ausgangsversion des Profils prüfen.")
                else:
                    ensure(item["revision"]==last["revision"]+1 and item["origin"]=="Standort"
                           and item["at"],"Lücke im Profilverlauf.")
                last=item
            if last:
                ensure(active and last["origin"]=="Standort" and all(last[k]==v for k,v in active.items()),
                       "Profil und letzte Version stimmen nicht überein.")
