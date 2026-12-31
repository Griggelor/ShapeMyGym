"""Digitaler Zwilling. Einwegdaten pro Standort, ohne Steuerung des Quellsystems."""
from collections import deque
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import threading
from .common import AppError, SITES, ensure, strict_json, now, berlin

LIMIT = 2000
FORMAT = "shapemygym.stream/1"
BACKUP = "shapemygym.mirror/1"
PROFILES = ("unknown","monthly","flex","u18","ten","epassi","wellpass","day","week")
CHANNELS = {
    "access": ("Zutritt · Kapri", "granted denied pending"),
    "passage": ("Durchgang & Sensor", "entry exit pair uncertain alarm"),
    "counter": ("Personenzähler", "count"),
    "epassi": ("Epassi / Hansefit", "ok denied pending failed"),
    "wellpass": ("Wellpass", "ok denied pending failed"),
    "payment": ("Zahlungsdienst", "paid returned refunded pending failed ok"),
    "sepa": ("SEPA", "debit returned notice mandate failed"),
    "finance": ("Finanzen & Mahnungen", "draft notice settled update"),
    "mail": ("Kundenpost", "received reply closed"),
    "equipment": ("Gerät & Wartung", "ok broken dirty held released update"),
    "case": ("Vorfälle", "opened reported review closed"),
    "courses": ("Kurse", "book wait cancel update"),
    "app": ("Mitglieder-App", "message workout privacy update"),
    "studio": ("Mitglied & Vertrag", "new update"),
    "world": ("Spielwelt", "arrival locker cardio weights course exit alarm update"),
    "other": ("Weitere Schnittstellen", "ok pending failed update"),
}
FLAGS = tuple(CHANNELS)
TAP = threading.local()

def wire(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()

def digest(obj):
    return hashlib.sha256(wire(obj)).hexdigest()

def validate_channels(names):
    ensure(type(names) is list and all(type(x) is str and x in FLAGS for x in names)
           and len(set(names))==len(names),"Kanäle prüfen.")
    return [k for k in FLAGS if k in names]

def check_event(e):
    ensure(type(e) is dict and set(e)=={"id","at","channel","event","alias","profile","value","source"},
           "Genau die Felder des Ereignisvertrags verwenden. Keine Rohdaten senden.")
    for key in ("id","at","channel","event","profile","alias","source"):
        ensure(type(e[key]) is str,"Textfelder prüfen.")
    ensure(re.fullmatch("[a-f0-9]{32}",e["id"]) and re.fullmatch("(?:[a-f0-9]{24})?",e["alias"]),
           "Nur zufällige Ereignis-IDs und vorbereitete Pseudonyme verwenden.")
    ch=e["channel"]
    ensure(ch in FLAGS and e["event"] in CHANNELS[ch][1].split() and e["profile"] in PROFILES and
           e["source"] in ("feed","lab","demo"),"Unbekannter Kanal, Ereignistyp oder Tarif.")
    ensure(type(e["value"]) is int and 0<=e["value"]<=(5000 if ch=="counter" else 0),
           "Nur Personenmessungen dürfen einen Zählwert enthalten.")
    ensure(re.fullmatch(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ",e["at"]),"Zeitpunkt in UTC angeben.")
    try:datetime.fromisoformat(e["at"][:-1])
    except ValueError:raise AppError("Ungültiges Datum.") from None
    return e.copy()

def decode(bundle,site,backup=False):
    keys={"format","site","events"}
    if backup:
        ensure(type(bundle) is dict and set(bundle)=={"body","sha256"} and digest(bundle["body"])==bundle["sha256"],
               "Prüfsumme der Sicherung stimmt nicht.")
        bundle=bundle["body"]
        keys.add("channels")
    ensure(type(bundle) is dict and set(bundle)==keys and bundle["format"]==(BACKUP if backup else FORMAT)
           and bundle["site"]==site,"Format oder Standort passt nicht.")
    rows=bundle["events"]
    ensure(type(rows) is list and len(rows)<=LIMIT,"Maximal 2.000 Ereignisse je Standort.")
    seen={}
    for i,e in enumerate(rows,1):
        try:
            e=check_event(e)
            ensure(e["id"] not in seen or seen[e["id"]]==e,"ID mit anderem Inhalt.")
            seen[e["id"]]=e
        except AppError as exc:
            raise AppError(f"Eintrag {i} · {exc}") from None
    return list(seen.values()),validate_channels(bundle["channels"]) if backup else None

def pack(site,rows,channels=None):
    body=dict(format=FORMAT,site=site,events=rows)
    if channels is None:return body
    body.update(format=BACKUP,channels=channels)
    return dict(body=body,sha256=digest(body))

def observe(kind,data):
    sink=getattr(TAP,"sink",None)
    if sink is None:return
    try:sink(kind,data)
    except Exception:
        # Der Beobachter ist nie Teil der fachlichen Fehlerbehandlung.
        if sink.owner is not None:sink.owner.lost+=1

OPS={
    "member.message":("app","message"),"member.followup":("app","message"),
    "member.logWorkout":("app","workout"),"member.deletion":("app","privacy"),
    "member.exportData":("app","privacy"),"ops.mail":("mail","received"),
    "ops.postReply":("mail","reply"),"ops.close":("mail","closed"),
    "ops.signal":("equipment","held"),"ops.release":("equipment","released"),
    "finance.dispatch":("finance","notice"),"finance.return":("sepa","returned"),
    "finance.mandate":("sepa","mandate"),"finance.sepa_notice":("sepa","notice"),
    "incidents.close":("case","closed"),"studio.member":("studio","new")
}
FIXED={
    "life.spawn":("case","opened"),"life.detect":("case","reported"),
    "life.resolve":("case","closed"),"life.escalate":("case","review"),
    "billing.return":("sepa","returned"),"billing.debit":("sepa","debit"),
    "billing.mandate":("sepa","mandate"),"billing.notice":("finance","notice"),
    "billing.draft":("finance","draft"),"billing.settled":("finance","settled"),
    "mail.reaction":("mail","reply")
}

class Batch:
    def __init__(self,owner,game,readers=None):
        self.owner=owner
        self.game=game
        self.rows=deque(maxlen=LIMIT)
        self.displaced=0
        self.profiles={}
        self.readers=readers or {}

    def add(self,ch,kind,d=None,profile="unknown",value=0,stamp=None):
        if ch not in self.owner.channels:return
        d=d or {}
        mid=d.get("member_id")
        if type(mid) is int:
            alias=hashlib.blake2s(str(mid).encode(),key=self.owner.salt,digest_size=12).hexdigest()
        else:alias=""
        event=check_event(dict(id=secrets.token_hex(16),at=stamp or now(),channel=ch,
            event=kind,profile=profile if profile in PROFILES else "unknown",alias=alias,value=value,source="lab"))
        # Wie im Archiv bleiben die jüngsten Eingänge erhalten. Erst nach
        # Bestätigung des Spielzugs zählen tatsächlich verdrängte Signale.
        if len(self.rows)==self.rows.maxlen:self.displaced+=1
        self.rows.append(event)

    def __call__(self,k,d):
        if k=="physical" and d.get("action")=="foreign":
            # Nur der fremde Leser kennt die dortige Entscheidung. Kein Profil,
            # Alias oder Vertragsbezug aus dem auslösenden Studio übernehmen.
            target=self.readers.get(d.get("event_site"))
            if target and d.get("stage")=="scan":
                observation={key:d.get(key) for key in ("clock","source","decision","pending")}
                try:target("physical",dict(observation,action="scan"))
                except Exception:target.owner.lost+=1
            return
        if self.owner is None or not self.owner.active:return
        if k=="profile":
            self.profiles[d["id"]]=d["kind"]
        elif k=="physical":
            op=d.get("action")
            cid=d.get("contract_id")
            if op in ("visit","scan","expired","replay"):
                # Eine gescheiterte Kartenausgabe erreicht keinen Leser.
                # Ältere Manager lieferten für echte Lesungen noch keine Stufe.
                if d.get("stage")=="issue":return
                prof=self.profiles.get(cid)
                if not prof and type(cid) is int:
                    i=cid-(10 if self.owner.site=="Sued" else 0)
                    if 1<=i<=7:prof=PROFILES[i]
                outcome="pending" if d.get("pending") else "granted" if d.get("decision")=="granted" else "denied"
                stamp=None
                # Die Tarifuhr eines manuellen Scans kann von der Spieluhr abweichen.
                if d.get("source")!="Automatik" and re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]",str(d.get("clock"))):
                    hour,minute=map(int,d["clock"].split(":"))
                    stamp=berlin().replace(hour=hour,minute=minute).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                self.add("access",outcome,d,prof,stamp=stamp)
                if type(d.get("replay")) is dict:
                    repeat=d["replay"]
                    self.add("access","pending" if repeat.get("pending") else "granted" if repeat.get("decision")=="granted" else "denied",d,prof,stamp=stamp)
                if d.get("allowed"):self.add("world","arrival",d,prof,stamp=stamp)
            elif op in ("pay","confirm","fail","refund"):
                result=d.get("status")
                self.add("payment",result if result in ("paid","failed","refunded","returned") else "pending",d)
            elif op in ("move","locker","exit"):
                zone=d.get("zone") if op=="move" else op
                if zone=="lockers":zone="locker"
                self.add("world",zone if zone in ("cardio","weights","course","locker","exit") else "update",d)
            elif op in ("book","unbook"):
                self.add("courses","cancel" if op=="unbook" else
                         d["intent"] if d.get("intent") in ("book","wait") else "update",d)
            elif op=="new":self.add("studio","new",d)
            elif op=="notify":self.add("world","alarm")
            elif op not in ("config","advance"):self.add("world","update")
        elif k=="provider":
            provider=d.get("provider")
            state=d.get("status")
            if provider in ("epassi","wellpass"):
                self.add(provider,state if state in ("ok","denied","pending") else "failed")
            elif state in ("offline","malformed","unknown","timeout") or d.get("scenario")=="webhook_lost":
                self.add("payment","pending")
        elif k=="passage.signal":
            self.add("passage","uncertain" if d.get("status")!="reported" else
                     "pair" if d.get("count")==2 else "entry")
        elif k=="events.mail" and d.get("status")=="received":self.add("mail","received")
        elif k=="training.fault":
            if not self.game or not self.game.state.get("events36",{}).get("telemetry"):
                self.add("equipment","dirty" if d.get("status")=="dirty" else "broken")
        elif k=="events.signal":
            self.add("equipment",d["status"] if d["status"] in ("ok","broken","dirty") else "update")
        elif k=="training.action":
            m={"repair":"ok","clean":"ok"}
            if self.game and self.game.state.get("events36",{}).get("telemetry"):return
            if d.get("op") in m:self.add("equipment",m[d["op"]])
        elif k=="meter":
            self.add("counter","count",value=d["people"],stamp=datetime.fromisoformat(d["start"]).astimezone(
                timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        elif k in FIXED:self.add(*FIXED[k],d)
        elif k=="operation":
            op=d["op"]
            if op in OPS:self.add(*OPS[op])
            elif op in ("member.booking","studio.book","studio.unbook"):
                self.add("courses",d["intent"] if d.get("intent") in ("book","wait","cancel") else "update")
            elif op.startswith("incidents."):self.add("case","review")
            elif op in ("finance.start","finance.pay","finance.finish","finance.refund"):
                state=d.get("status")
                self.add("payment",state if state in ("paid","failed","refunded","returned","ok") else "pending")
            elif op.startswith("finance.") and op!="finance.export":self.add("finance","update")
            elif op in ("ops.repair","ops.plan","ops.assign","ops.asset","ops.complete"):self.add("equipment","update")
            elif op.startswith("studio.") and op not in ("studio.profileRead","studio.profileCatalog","studio.profilePreview","studio.brandRead","studio.brandPreview"):self.add("studio","update")
            elif op.startswith("access.wp"):self.add("wellpass","ok")
            elif op in ("ai.review","ops.publishReport","access.import","access.settle"):self.add("other","update")

@contextmanager
def collect(owner,game,*,mirrors=None):
    readers={site:Batch(mirror,game) for site,mirror in (mirrors or {}).items()
             if mirror is not owner and mirror.active and "access" in mirror.channels}
    if not readers and (not owner or not owner.active):
        yield None
        return
    sink=Batch(owner,game,readers)
    token=getattr(TAP,"sink",None)
    TAP.sink=sink
    try:yield sink
    finally:TAP.sink=token

def commit(sink):
    if not sink:return
    for target in sink.readers.values():
        commit(target)
    if sink.rows:
        sink.owner.lost+=sink.displaced
        try:sink.owner.append(sink.rows,local=True)
        except Exception:sink.owner.lost+=len(sink.rows)

class Mirror:
    """Ein Laborstand und Standort. Schalter, Schlüssel und Alias-Salz gelten nur für diesen Start."""
    def __init__(self,path,site):
        ensure(site in SITES)
        self.site=site
        self.path=Path(path).with_suffix("."+site+".mirror.json")
        self.undo=self.path.with_suffix(".before")
        self.lock=threading.RLock()
        self.rows=[]
        self.channels=list(FLAGS)
        self.active=False
        self.key=None
        self.revision=secrets.token_hex(12)
        self.salt=secrets.token_bytes(32)
        self.lost=0
        self.job=None
        if self.path.exists():
            self.rows,self.channels=self.read(self.path)

    def read(self,path):
        ensure(path.is_file() and not path.is_symlink() and path.stat().st_size<=1100000,
               "Lokale Zwillingsdatei prüfen.")
        return decode(strict_json(path.read_bytes()),self.site,True)

    def save(self,path,rows,channels):
        ensure(not path.is_symlink(),"Verknüpfungen sind nicht zulässig.")
        name=path.with_suffix("."+secrets.token_hex(10)+".part")
        try:
            with name.open("xb") as f:
                f.write(wire(pack(self.site,rows,channels)))
                f.flush()
                os.fsync(f.fileno())
            name.replace(path)
        finally:name.unlink(missing_ok=True)

    def replace(self,rows,channels,*,checkpoint=False):
        if checkpoint:self.save(self.undo,self.rows,self.channels)
        self.save(self.path,rows,channels)
        self.rows,self.channels=rows,channels
        self.revision=secrets.token_hex(12)

    def append(self,rows,*,local=False,preview=False):
        with self.lock:
            seen={e["id"]:e for e in self.rows}
            new=[]
            for e in rows:
                old=seen.get(e["id"])
                ensure(old is None or old==e,"Kennung mit anderem Inhalt. Import abgebrochen.",status=409)
                if old is None:
                    new.append(e)
                    seen[e["id"]]=e
            count=len(new)
            ensure(local or len(seen)<=LIMIT,"Archiv voll. Zuerst sichern und leeren.")
            if count and not preview:
                combined=self.rows+new
                self.replace(combined[-LIMIT:],self.channels)
                self.lost+=max(0,len(combined)-LIMIT)
            return dict(inserted=count,duplicates=len(rows)-count)

    def receive(self,token,bundle):
        with self.lock:
            ensure(self.active and self.key and type(token) is str and token.isascii()
                   and secrets.compare_digest(token,self.key),"Eingang nicht freigegeben.",status=403)
            rows,_=decode(bundle,self.site)
            ensure(1<=len(rows)<=100 and all(e["channel"] in self.channels and e["source"]=="feed"
                   for e in rows),"Nur aktive Kanäle und 1 bis 100 Eingangssignale zulässig.")
            return self.append(rows)

    def start_job(self,rows):
        from scripts.twin_compare import compare
        ensure(not self.job or self.job["state"]!="running","Ein Vergleich läuft bereits.")
        ensure(any(e["channel"]=="access" and e["profile"] in PROFILES[1:8] for e in rows),
               "Mindestens einen Zutritt mit bekanntem Testtarif wählen.")
        job=dict(state="running",revision=self.revision)
        self.job=job
        def run():
            try:
                result=compare(self.site,rows)
                with self.lock:job.update(state="done",result=result)
            except Exception:
                with self.lock:job.update(state="failed")
        threading.Thread(target=run,name="Zwilling-Vergleich",daemon=True).start()

    def control(self,d):
        with self.lock:
            cmd=d.get("cmd")
            def fields(*args):
                ensure(set(d)=={"cmd",*args},"Parameter für den Zwilling prüfen.")
            def current():
                ensure(d.get("revision")==self.revision,"Neue Ereignisse oder Änderungen. Ansicht aktualisieren.",
                       status=409,code="DB_CONFLICT")
            if cmd=="view":
                ensure(d.keys()<={"cmd","since"})
                out=dict(active=self.active,feed=bool(self.key),channels=self.channels,
                         labels={k:v[0] for k,v in CHANNELS.items()},site=self.site,revision=self.revision,
                         lost=self.lost,job=dict(self.job) if self.job else None,undo=self.undo.is_file(),limit=LIMIT)
                if d.get("since")!=self.revision:out["events"]=self.rows
                return out
            if cmd=="configure":
                fields("channels","active","revision")
                current()
                channels=validate_channels(d["channels"])
                ensure(type(d["active"]) is bool and (not d["active"] or channels),"Mindestens einen Kanal wählen.")
                self.replace(self.rows,channels)
                self.active=d["active"]
                self.key=None
                return dict(active=self.active)
            if cmd=="key":
                fields("issue","revision")
                current()
                ensure(type(d["issue"]) is bool and self.active,"Zuerst Spiegelung aktivieren.")
                self.key=secrets.token_urlsafe(32) if d["issue"] else None
                self.revision=secrets.token_hex(12)
                return dict(token=self.key)
            if cmd=="example":
                fields()
                doc=strict_json((Path(__file__).resolve().parents[1]/"Beispiele"/f"Zwilling-{self.site}.json").read_bytes())
                decode(doc,self.site)
                return doc
            if cmd in ("export","backup"):
                fields()
                return pack(self.site,self.rows,self.channels if cmd=="backup" else None)
            if cmd in ("preview","import","restore"):
                fields("document","revision")
                current()
                obj=d["document"]
                if type(obj) is str:obj=strict_json(obj)
                backup=type(obj) is dict and "body" in obj
                rows,channels=decode(obj,self.site,backup)
                if cmd=="preview":
                    return dict(backup=backup,count=len(rows),**({} if backup else self.append(rows,preview=True)))
                ensure(backup==(cmd=="restore"),"Dateityp prüfen.")
                if not backup:return self.append(rows)
            elif cmd in ("clear","undo","purge"):
                fields("revision")
                current()
                rows,channels=([],self.channels) if cmd in ("clear","purge") else self.read(self.undo)
            elif cmd=="compare":
                fields("revision","source","channel","until")
                current()
                ensure(d["source"] in ("all","demo","feed","lab") and d["channel"] in ("all",*FLAGS))
                rows=sorted((r for r in self.rows if d["source"] in ("all",r["source"]) and
                             d["channel"] in ("all",r["channel"])),key=lambda r:r["at"])
                ensure(type(d["until"]) is int and 0<d["until"]<=len(rows))
                self.start_job(rows[:d["until"]])
                self.job.update(source=d["source"],channel=d["channel"],until=d["until"])
                return dict(started=True)
            else:raise AppError("Unbekannte Zwillingsfunktion.")
            ensure(not self.active,"Aufzeichnung vor dem Ersetzen ausschalten.")
            ensure(not self.job or self.job["state"]!="running","Vergleich zuerst abschließen.")
            self.replace(rows,channels,checkpoint=cmd!="purge")
            if cmd=="purge":
                self.undo.unlink(missing_ok=True)
                self.salt=secrets.token_bytes(32)
            self.lost=0
            self.key=None
            self.job=None
            return dict(count=len(rows))

def feed(service,token,body):
    site=body.get("site") if type(body) is dict else None
    ensure(site in SITES and site in getattr(service,"mirrors",{}),"Eingang nicht aktiv.",status=403)
    return service.mirrors[site].receive(token,body)
