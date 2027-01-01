"""Verbindliche Feldregeln und standortgebundene Revisionen. Keine Prozesskopie."""
import json
import os
import re
from contextlib import closing
from . import diagnostics, storage3223 as store
from .common import SITES, ensure, now, one, strict_json

FORMAT = "shapemygym.standort/1"
DEFAULT_LABELS = {"Nord": "Studio Nord", "Sued": "Studio Süd"}
LIMIT = 8
PROFILE_BYTES = 4096
CATALOG_VERSION = 2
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


PROCESS_REFERENCES = {key: (title,owner,purpose) for key,title,owner,purpose in (
    ("SHAPEMYGYM_DB","Datenbank","db","Vorgabe bei Start ohne expliziten Datenbankpfad"),
    ("SHAPEMYGYM_APP_CERT","App-Zertifikat","mobile","Zertifikat für den HTTPS-Testzugang"),
    ("SHAPEMYGYM_APP_KEY","App-Schlüssel","mobile","Zusammen mit dem App-Zertifikat angeben"),
    ("SHAPEMYGYM_BACKUP_PYTHON","Sicherungshilfe","server_backup","Optionale Python-Laufzeit für Serversicherungen"),
)}
# Diese Schalter gehören anderen Prozessen. Die Oberfläche liest sie nie.
INTERNAL_PROCESS = {
    "NOTIFY_SOCKET": ("anlauf320","Dienstaufsicht"),
    "WATCHDOG_PID": ("anlauf320","Dienstaufsicht"),
    "SHAPEMYGYM_CONTROL_NOTIFY": ("monitor317","Kontrollstelle"),
    "SHAPEMYGYM_WATCH_RESTART": ("server315","Dienststart"),
    "SHAPEMYGYM_SYSTEM_PYTHON": ("linux-python","Linux-Start"),
    "SHAPEMYGYM_MCP_TOKEN": ("mcp_stdio","Assistenz"),
    "SHAPEMYGYM_MOLLIE_TEST_KEY": ("finance_mollie","Zahlungstest"),
    "SHAPEMYGYM_TWIN_KEY": ("twin_feed","Spiegelung"),
}


def process_registry():
    return {**{k: dict(owner=v[1],scope="Prozess",internal=False) for k,v in PROCESS_REFERENCES.items()},
            **{k: dict(owner=v[0],scope=v[1],internal=True) for k,v in INTERNAL_PROCESS.items()}}


def profile_fields():
    return {**RULES, **{"photoLimits."+key: rule for key,rule in store.PHOTO_RULES.items()}}


def defaults(site):
    ensure(site in SITES)
    return dict(format=FORMAT, site=site, **{k: DEFAULT_LABELS[site] if k=="label" else rule["default"]
                                            for k, rule in RULES.items()})


def distinct_labels(names, *, code="RULE"):
    normalized = {" ".join(name.casefold().split()) for name in names}
    ensure(len(normalized) == len(names), "Bitte für jeden Standort einen eigenen Anzeigenamen wählen.",
           code=code)


def validate(site, profile):
    ensure(type(profile) is dict and profile.keys()-{"photoLimits"} == RULES.keys() | {"site","format"}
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
    store.photo_limits(profile)
    return profile


def editor():
    """Beschreibt die vom Server unterstützten Erweiterungen des Profilformulars."""
    def bounds(rules,keys):
        return {key: {k: rule[k] for k in keys}
                for key,rule in rules.items() if "maximum" in rule}
    return dict(limits=bounds(RULES,("minimum","maximum")),
                photoRules=bounds(store.PHOTO_RULES,("minimum","maximum","default")),
                profileBytes=PROFILE_BYTES,catalogVersion=CATALOG_VERSION)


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


def _entries(fields,active,origin,shared):
    profile,revision = active["profile"],active["revision"]
    limits = store.photo_limits(profile)
    entries = []
    for item in fields + [dict(rule,key="photoLimits."+key,value=limits[key])
                          for key,rule in store.PHOTO_RULES.items()]:
        photo = item["key"].startswith("photoLimits.")
        entry = dict(item,scope="Standort",owner="message_photo" if photo else "facility",
                     levels=["Standard","Standort"],readRole="admin",writeRole="admin",
                     revision=revision,effective="ab Speicherung für neue Fotos" if photo else "ab Speicherung",
                     lifetime="bis zur nächsten Profiländerung",restart=False,change="studio.profileSet",
                     origin="Standard" if photo and "photoLimits" not in profile else origin)
        entry.setdefault("minimum",None)
        entry.setdefault("maximum",None)
        entries.append(entry)

    def fixed(key,title,value,unit,owner,purpose):
        entries.append(dict(key=key,title=title,kind="integer",unit=unit,value=value,
                            minimum=value,maximum=value,default=value,owner=owner,purpose=purpose,
                            scope="Software",levels=["Software"],
                            readRole="admin:*" if owner=="diagnostics" else "admin",writeRole=None,
                            revision=diagnostics.VERSION,lifetime="bis zum Softwarewechsel",restart=True,
                            effective="ab Programmstart",change="Softwareupdate",origin="Software"))
    fixed("profileBytes","Profildatei",PROFILE_BYTES,"Byte","facility","Höchstgröße beim Einlesen")
    fixed("historyPage","Profilverlauf",LIMIT,"Versionen","settings322","Frühere Versionen je Seite")
    if shared:
        fixed("diagnostics.limit","Diagnose",diagnostics.LIMIT,"Einträge","diagnostics",
              "Höchstzahl nach einem neuen Diagnoseeintrag")
        fixed("diagnostics.days","Diagnosefrist",diagnostics.KEEP_DAYS,"Tage","diagnostics",
              "Ältere Diagnoseeinträge werden beim nächsten Öffnen entfernt")
        # Feste Positivliste. Nur die Existenz einer Referenz anzeigen, niemals ihren Inhalt.
        for key,(title,owner,purpose) in PROCESS_REFERENCES.items():
            entries.append(dict(key=key,title=title,kind="boolean",unit="",default=False,
                                value=key in os.environ,minimum=None,maximum=None,purpose=purpose,
                                owner=owner,scope="Prozess",levels=["Prozess"],readRole="admin:*",
                                writeRole="Betreiber",revision=None,lifetime="Prozesslaufzeit",
                                restart=True,effective="nach Neustart",change="Startumgebung",
                                origin="Umgebung",referenceOnly=True))
    return entries


def catalog(db,site,active,data,*,shared=False):
    before = data.get("before",active["revision"])
    version = data.get("catalogVersion",1)
    ensure(type(version) is int and version in (1,CATALOG_VERSION),"Katalogversion prüfen.")
    ensure(data.keys() <= {"before","catalogVersion"} and type(before) is int and 0 <= before <= active["revision"],
           "Seitenmarke des Profilverlaufs prüfen.")
    latest = _latest(db,site,active)
    prefix = _prefix(site)
    history = [_decode(site,*row) for row in db.execute(
        "SELECT key,value FROM meta WHERE key>=? AND key<? ORDER BY key DESC LIMIT ?",
        (prefix,_key(site,before),LIMIT+1))]
    standard = defaults(site)
    fields = [dict(rule,key=k,default=standard[k],value=active["profile"][k]) for k,rule in RULES.items()]
    storage = store.overview(db,site,profile=active["profile"])
    result = dict(version=version,site=site,revision=active["revision"],owner="facility",scope="Standort",
                readRole="admin",writeRole="admin",restart=False,effective="ab Speicherung",
                origin=latest["origin"],fields=fields,history=history[:LIMIT],storage=storage,
                next=history[LIMIT-1]["revision"] if len(history)>LIMIT else None)
    if version == CATALOG_VERSION:
        result["entries"] = _entries(fields,active,latest["origin"],shared)
        if shared:
            storage["instance"] = store.instance(db)
        else:
            del storage["databaseBytes"], storage["reusableBytes"]
    return result


def verify_history(db):
    """Übernahme und Rückspiel prüfen auch alte Profile ohne gespeicherten Verlauf."""
    # Auch bei einer verketteten Ausnahme darf kein aktiver Lesecursor verbleiben.
    with closing(db.cursor()) as cur:
        cur.row_factory = None
        for (key,) in cur.execute("SELECT key FROM meta WHERE key GLOB ? OR key GLOB ?",
                                  (store.PROFILE+"*",store.PROFILE_LOG+"*")):
            ensure(any(key==store.profile(site) or key.startswith(_prefix(site)) for site in SITES),
                   "Standort des Profils prüfen.")
        labels=[]
        for site in SITES:
            row=cur.execute("SELECT value FROM meta WHERE key=?",(store.profile(site),)).fetchone()
            active=checked(site,strict_json(row[0])) if row else None
            labels.append(active["profile"]["label"] if active else DEFAULT_LABELS[site])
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
        distinct_labels(labels,code="START_VERSION")
