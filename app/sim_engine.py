"""Ortsspezifische Spieluhr und Ereignisgenerator mit austauschbarer Fachanbindung."""
import hashlib
import json
import random
import re
import threading
from contextlib import closing, contextmanager, nullcontext
from datetime import datetime, timedelta, timezone

from . import access, diagnostics, finance, sim_actions, simulator
from .common import SITES, TZ, AppError, audit, berlin, eligible, ensure, one, sim_time, today
from .db import connect
from .errors import describe

MIX = dict(monthly=25, flex=10, u18=5, day=15, week=5, ten=10, epassi=20, wellpass=10)
OPTIONS = dict(visits=20, seed=42, returnRate=15, incidentRate=5, discrepancy=True, pilot=True, webhook="normal", speed=5, mix=MIX)
CAP = 3000
MINUTES = 1440
FIRST = 9*60
GIVEN = "Lea Ben Sora Tom Uta Leo Alina Dario Noor Mia Jan Noah Toni Lara Juri Paula Kian Sina Kim Lio Kimani Ella Ada Amir Mira Anton Bea Milan Alex Maja Lina Paul Finn Josie Elisa Timo".split()
FAMILY = "Wolff Lange Beck Rose Frank Peters Zahn Kraft Held Stein Adler Kruse Koch Roth Kurz Witt Martens West Hansen Hahn Engel Gross Kastner Lenz Nguyen Meier Bauer Friedrich Neumann Brandt Demir Amiri".split()


def initial():
    return dict(**OPTIONS, enabled=False, running=False, day=1, elapsed=0, at=today()+"T09:00",
                counts=dict(new=0, visits=0, granted=0, denied=0, returns=0, reminders=0,
                            errors=0, kinds=dict.fromkeys(MIX,0)),
                error="", agenda=[], pool={}, billing={}, months=[])


def validate(patch):
    ensure(type(patch) is dict and patch and patch.keys() <= OPTIONS.keys(),
           "Bitte nur Einstellungen für den Spielmodus übergeben.",code="SIM_INVALID")
    for k,v in patch.items():
        ensure(type(v) is type(OPTIONS[k]),"Datentyp in den Spieleinstellungen prüfen.",code="SIM_INVALID")
        if k=="mix":
            ensure(v.keys()==MIX.keys() and all(type(n) is int and 0<=n<=100 for n in v.values())
                   and sum(v.values())>0,"Acht Gewichte von 0 bis 100 und mindestens einen positiven Wert wählen.")
        if k=="webhook": ensure(v in ("normal","late","lost","duplicate"),"Zustellart prüfen.")
        if k=="speed": ensure(v in (1,5,15,60),"Pro Sekunde 1, 5, 15 oder 60 Spielminuten wählen.")
        if k=="seed": ensure(1<=v<=999999,"Startwert zwischen 1 und 999999 wählen.")
        if k=="visits": ensure(0<=v<=80,"Je Spieltag 0 bis 80 Besuche einstellen.")
        if k=="incidentRate": ensure(0<=v<=100,"Störungsquote zwischen 0 und 100 wählen.")
        if k=="returnRate": ensure(0<=v<=100,"Rückgabequote zwischen 0 und 100 wählen.")


class Log:
    """Eigenes, begrenztes Standortjournal, keine Eingabe- oder Fehlertexte übernehmen."""
    numeric = set("""incident_id confidence count window followRate unstaffed incidentRate lead delay discrepancy amount stage fee id contract_id member_id invoice_id attempt_id message_id
        event_id minutes speed day visits return_day debits pilot notices issued drafts ms
        mood load reputation stars unregistered booked physical xp social automatic rate detected elapsed referrals checked booked duplicates differences new duplicate pending allowed seed returnRate retries duration motivation wait sessions index valueCent costCent netCent regulars""".split())
    labels = set("signal detection direction kind op decision stage provider status zone code scenario action cmd method period source ref phase station".split())

    def __init__(self,db,site):
        self.db=db
        self.prefix="sim.log2."+site+"."
        last=one(db,"SELECT key FROM meta WHERE key>=? AND key<? ORDER BY key DESC LIMIT 1",
                 (self.prefix,self.prefix+"~"))
        self.seq=int(last['key'].split('.')[-1]) if last else 0

    @classmethod
    def fields(cls,data):
        out={}
        for k,v in data.items():
            if k in cls.numeric and type(v) in (int,bool):
                out[k]=v
            if (k in cls.labels and isinstance(v,str) and re.fullmatch(r"[a-zA-Z0-9._-]{1,42}",v)
                and (k!="ref" or re.fullmatch("[a-fA-F0-9]{12}",v))):
                out[k]=v
        return out

    def key(self,number):
        return self.prefix+str(number).zfill(12)

    def add(self,kind,data):
        self.seq+=1
        t=diagnostics.current()
        row=dict(id=self.seq,at=berlin().strftime("%Y-%m-%dT%H:%M"),kind=kind,data=self.fields(data),
                 utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        if t: row["support"]=t.ref
        simulator.write(self.db,self.key(self.seq),row)
        if self.seq>CAP:
            self.db.execute("DELETE FROM meta WHERE key>=? AND key<=?",(self.prefix,self.key(self.seq-CAP)))

    def last(self,n):
        return [json.loads(v) for v, in self.db.execute(
            "SELECT value FROM meta WHERE key>=? AND key<? ORDER BY key DESC LIMIT ?",
            (self.prefix,self.prefix+"~",n))]


def pilot_status(db,site,invoice):
    item=one(db,"""SELECT paid+credit>=amount paid, stage,
        EXISTS(SELECT 1 FROM fin_attempts WHERE invoice_id=i.id AND status='returned') returned,
        EXISTS(SELECT 1 FROM fin_mail WHERE invoice_id=i.id AND status='entwurf') draft
        FROM fin_invoices i WHERE site=? AND id=?""",(site,invoice))
    if item:
        if item["paid"]: return "settled" if item["returned"] else "paid"
        if item["draft"]: return "draft"
        if item["returned"]: return "returned"
    return ""


def candidate(db,site,ids,kind,occupied):
    for cid in ids[:20]:
        c=one(db,"SELECT * FROM contracts WHERE site=? AND id=?",(site,cid))
        if not c or not eligible(c,today()) or c["visits"]==0 or c["member_id"] in occupied:continue
        if one(db,"SELECT id FROM access_events WHERE site=? AND member_id=? AND (day=? OR pending=1) LIMIT 1",
               (site,c["member_id"],today())):continue
        if kind not in access.PARTNERS and not finance.is_paid(db,cid):continue
        return cid,c["member_id"]


class Game:
    def __init__(self,db,ctx,backend):
        self.db,self.ctx,self.backend=db,ctx,backend
        self.site=ctx["site"]
        self.key="sim.game2."+self.site
        self.state=simulator.read(db,self.key) or initial()
        self.state.setdefault("webhook","normal")
        self.world=simulator.world(db,ctx)
        self.log=Log(db,self.site)

    def clock(self):
        s=self.state
        if not (s["enabled"] or s.get("primed")): return nullcontext()
        return sim_time(s['at'],s['elapsed']*60,s.get("fold",0))

    def local(self):
        return datetime.fromisoformat(self.state["at"]).replace(tzinfo=TZ,fold=self.state.get("fold",0))

    def delay(self,minutes):
        # Termine im Kalender sind Ortszeiten. Den Tageswechsel auch an
        # 23- oder 25-Stunden-Tagen exakt einmal ausführen.
        instant=self.local()
        target=instant+timedelta(minutes=minutes)
        return int((target.timestamp()-instant.timestamp())/60)

    @contextmanager
    def scope(self,manual=False):
        adapter=nullcontext()
        if self.backend is not None:
            from . import providers
            adapter=providers.use(self.backend,self.site,self.emit,config={} if manual else self.world['config'])
        with self.clock(),adapter:
            yield

    def emit(self,kind,data):
        from .twin import observe
        observe(kind,data)
        self.log.add(kind,data)
        count=self.state['counts']
        if kind=="billing.return": count["returns"]+=1
        if kind=="billing.draft": count["reminders"]+=1
        if kind in ("error","billing.skipped"): count["errors"]+=1

    def pilot_status(self,invoice):
        return pilot_status(self.db,self.site,invoice)

    def view(self):
        s=self.state
        out={k:s[k] for k in (*OPTIONS,"at","running","day","enabled","counts","error")}
        out["primed"]=bool(s.get("primed"))
        bill=s.get("billing",{})
        invoice=bill.get("pilotInvoice")
        status=self.pilot_status(invoice) if invoice else ""
        others=[site for site in SITES if site!=self.site and
                (simulator.read(self.db,"sim.game2."+site) or {}).get("running")]
        return dict(**out,others=others,backend=bool(self.backend and self.backend.alive),trace=self.log.last(80),
                    replay=s.get("replay"),pilotInvoice=invoice,pilotContract=bill.get("pilotContract"),pilotStatus=status)

    def request(self,op,d,dispatch):
        with self.scope(op=="sim.action"):
            if op in ("sim.play","sim.trace"):
                ensure(self.ctx["role"]=="admin" and self.ctx["demo"] and "_adapter" not in d,
                       "Nur die Laborleitung darf die Spieluhr steuern und den Verlauf exportieren.")
                if op=="sim.trace":
                    return dict(site=self.site,trace=self.log.last(CAP),total=self.log.seq,limit=CAP)
                self.control(d)
                with self.clock():
                    answer=simulator.snapshot(self.db,self.ctx,self.world)
            else:
                answer=dispatch()
                if op=="state":
                    answer["simClock"]=dict(enabled=self.state["enabled"] or self.state.get("primed",False),running=self.state["running"],
                                            day=self.state["day"])
                    if self.ctx["role"] in finance.STAFF:
                        answer["simClock"]["invoice"]=self.state["billing"].get("pilotInvoice")
                if op=="sim.action" and not answer['duplicate']:
                    event=answer['event']
                    self.log.add("manual",{k:event.get(k) for k in (
                        "action","status","decision","event_id","invoice_id","member_id","contract_id")})
                if op.startswith("incidents.") or op in ("access.kapri","access.scan","access.resolve","finance.dispatch","finance.pay",
                          "finance.finish","finance.return","finance.refund","finance.run"):
                    info={k:answer.get(k) for k in ("status","decision","id","attempt_id","invoice_id")}
                    for k in ("id","attempt_id","invoice_id"):
                        if k in d and type(d[k]) is int: info[k]=d[k]
                    if op=="finance.dispatch" and type(d.get("message_id")) is int:
                        info["message_id"]=d["message_id"]
                        info.update(stage=answer.get("stage"))
                    self.log.add("manager",dict(info,op=op))
            if op in ("sim.state","sim.play","sim.config"): answer["game"]=self.view()
            if op=="sim.action":answer["state"]["game"]=self.view()
            return answer

    def control(self,d):
        cmd=d.get("cmd")
        rid=d.get("request_id")
        ensure(type(rid) is str and re.fullmatch(r"[A-Za-z0-9_-]{12,64}",rid),"Vorgangskennung prüfen.")
        ensure(cmd in ("start","pause","advance","settings") or (cmd=="replay" and "_remote" in self.ctx),"Aktion der Spieluhr prüfen.")
        allowed={"request_id","cmd"}
        if cmd=="advance":allowed.add("minutes")
        if cmd=="settings":allowed.add("settings")
        ensure(d.keys()==allowed,"Parameter der Spieluhr prüfen.")
        key="sim.ctrl2."+self.site+"."+rid
        signature=hashlib.sha256(json.dumps(d,sort_keys=True,allow_nan=False).encode()).hexdigest()
        prior=simulator.read(self.db,key)
        if prior:
            ensure(prior==signature,"Diese Vorgangskennung wurde anders benutzt.")
            return
        s=self.state
        if cmd=="settings":
            validate(d["settings"])
            s.update(d["settings"])
        elif cmd=="replay":
            self.reconcile()
        elif cmd=="pause":
            s["running"]=False
        else:
            amount=d.get("minutes",0)
            if cmd=="advance":ensure(type(amount) is int and 1<=amount<=10080,"1 Minute bis 7 Spieltage wählen.")
            ensure(self.backend and self.backend.alive,"Das Testbackend ist nicht bereit. Simulator neu starten.",
                   code="PROVIDER_UNAVAILABLE")
            s.update(running=cmd=="start",error="")
            if not s["enabled"]:
                s["enabled"]=True
                if not s.pop("primed",False):s["at"]=today()+"T09:00"
                with self.clock():
                    self.daily()
            self.advance(amount)
        with self.clock():
            self.emit("clock",dict(cmd=cmd,day=s["day"],minutes=d.get("minutes",0),speed=s["speed"],
                                   visits=s["visits"],incidentRate=s["incidentRate"],discrepancy=s["discrepancy"],seed=s["seed"],returnRate=s["returnRate"],pilot=s["pilot"]))
            audit(self.db,self.ctx,"sim.play",f"{cmd} · Tag {s['day']} · {s['at']}")
        self.save()
        simulator.write(self.db,key,signature)

    def save(self):
        simulator.write(self.db,self.key,self.state)
        simulator.save(self.db,self.world)

    def schedule(self,minutes,op,**args):
        self.state["agenda"].append([self.state["elapsed"]+minutes,op,args])

    def daily(self):
        from . import sim_billing,providers
        s=self.state
        sim_billing.daily(self.db,self.ctx,s,self.emit)
        if berlin().day==1 and s['day']>1:
            s['months'].append((berlin()-timedelta(days=1)).strftime("%Y-%m"))
        for month in list(s["months"]):
            try:
                result=providers.settle_month(self.db,self.ctx,month,discrepancy=s["discrepancy"])
                self.emit("month",dict(result,period=month))
                s["months"].remove(month)
            except AppError as exc:
                self.emit("error",dict(code=exc.code,op="month",period=month))
        self.plan()

    def plan(self):
        """Schwerpunkt am Morgen und am Feierabend, erster Besuch kurz nach Spielbeginn."""
        s=self.state
        rng=random.Random(f"{self.site}/{s['seed']}/{s['day']}")
        n=self.demand()
        offset=FIRST if s["day"]==1 else 0
        # Drei Zeitbänder mit unterschiedlich hoher Belegung pro Stunde.
        bands=[(max(offset+1,360),660),(660,990),(990,1275)]
        slots=[]
        for _ in range(n):
            start,end=rng.choices(bands,[30,22,48])[0]
            slots.append(rng.randrange(start,end))
        slots.sort()
        if n and s['day']==1: slots[0]=offset+1
        for slot in slots:
            kind=rng.choices(list(MIX),[s["mix"][k] for k in MIX])[0]
            self.schedule(self.delay(slot-offset),"arrival",kind=kind,seed=rng.randrange(1<<32))

    def measure(self,current,delta):
        pass

    def advance(self,amount):
        """Volle Kalendertage in Ortszeit, kürzere Schritte in verstrichenen Minuten."""
        s=self.state
        end=s["elapsed"]+(self.delay(amount) if amount and amount%MINUTES==0 else amount)
        ensure(end<=366*MINUTES,"Ein Spieljahr ist abgeschlossen. Bitte mit einem neuen Spielstand starten.",code="SIM_LIMIT")
        while s["elapsed"]<end:
            current=self.local()
            midnight=s["elapsed"]+self.delay(MINUTES-current.hour*60-current.minute)
            nxt=min(self.deadlines()+[end,midnight,(s["elapsed"]//60+1)*60]+[entry[0] for entry in s["agenda"]])
            delta=nxt-s["elapsed"]
            self.measure(current,delta)
            stamp=datetime.fromtimestamp(current.timestamp()+delta*60,TZ)
            s.update(at=stamp.replace(tzinfo=None).isoformat(timespec="minutes"),fold=stamp.fold,elapsed=nxt)
            if self.world["device"]["since"] is not None:
                self.world["device"]["offset"]+=delta*60
            with self.clock():
                simulator.signal(self.world)
                self.step()
                if nxt==midnight:
                    s["day"]+=1
                    self.daily()
                due=[event for event in s["agenda"] if event[0]==nxt]
                s["agenda"]=[event for event in s["agenda"] if event[0]!=nxt]
                for _,op,params in due:
                    if op=="arrival": self.arrive(**params)
                    else: self.move(op,params)

    def record(self,event):
        e=dict(event,clock=berlin().strftime("%H:%M"),source="Automatik")
        simulator.progress(self.world,e)
        simulator.record(self.world,e)

    def move(self,op,params):
        guest=next((i for i in self.world["inside"] if i["member_id"]==params["member_id"]),None)
        if not guest or guest.get('trip')!=params["trip"]: return
        if op=="locker" and (guest['locker'] or sum(bool(i["locker"]) for i in self.world["inside"])
                          >=self.world['config']['lockerCount']): return
        event=simulator.device_action(self.world,op,params)
        self.record(event)
        self.emit(op,dict(member_id=guest["member_id"],contract_id=guest["contract_id"],zone=guest["zone"]))

    def extra(self):
        return 0

    def demand(self):
        return self.state["visits"]

    def deadlines(self):
        return []

    def step(self,arrival=None):
        pass

    def find_customer(self,ids,kind,occupied):
        return candidate(self.db,self.site,ids,kind,occupied)

    def perform(self,action,params,config):
        return sim_actions.perform(self.db,self.ctx,action,params,config)

    def create_customer(self,kind,name,config):
        from .sim_billing import _step
        with _step(self.db):
            return self.perform("new",dict(kind=kind,name=name),config)

    def enroll(self,cid):
        from . import sim_billing
        sim_billing.enroll(self.db,self.ctx,cid,self.emit)

    def customer(self,kind,rng,config):
        """Nur selbst erzeugte Vertragsnummern erneut auswählen. Stammdaten bleiben in der Verwaltung."""
        from . import sim_billing
        s,w=self.state,self.world
        pool=s["pool"].setdefault(kind,[])
        if kind!="day" and pool and rng.random()<.78:
            ids=pool.copy()
            rng.shuffle(ids)
            occupied={item["member_id"] for item in w["inside"]}
            existing=self.find_customer(ids[:20],kind,list(occupied))
            if existing:return existing
        name=rng.choice(GIVEN)+" "+rng.choice(FAMILY)
        guest=self.create_customer(kind,name,config)
        cid,mid=guest["contract_id"],guest["member_id"]
        if kind!="day":
            pool.append(cid)
            del pool[:-200]
        self.record(guest)
        self.emit("new",dict(kind=kind,member_id=mid,contract_id=cid,invoice_id=guest.get("invoice_id")))
        s["counts"]["new"]+=1
        if guest.get("invoice_id"):
            if config["scenario"]=="card_error":
                config.update(scenario="normal",payment="failed")
                self.emit("incident",dict(kind=kind,scenario="card_error"))
            payment=self.perform("pay",dict(contract_id=cid),config)
            self.record(payment)
            self.emit("purchase",dict(kind=kind,status=payment["status"],invoice_id=guest["invoice_id"],
                                      contract_id=cid,attempt_id=payment.get("attempt_id")))
            if payment["status"]=="paid" and kind in finance.SUB:
                self.enroll(cid)
        return cid,mid

    def visit_plan(self,guest,kind,trip,rng):
        # Vereinfachte Agenda für den isolierten Einzeltest ohne das Studio-Labor.
        mid=guest["member_id"]
        self.schedule(2,"locker",member_id=mid,trip=trip)
        self.schedule(6,"move",member_id=mid,trip=trip,zone=rng.choice(["cardio","weights","course"]))
        self.schedule(rng.randint(35,95),"exit",member_id=mid,trip=trip)

    def arrive(self,kind,seed):
        rng=random.Random(seed)
        w=self.world
        counts=self.state["counts"]
        counts["visits"]+=1
        counts["kinds"][kind]+=1
        info=dict(kind=kind,decision="denied")
        try:
            config=dict(w["config"],clock=berlin().strftime("%H:%M"))
            if config["scenario"]=="normal" and kind in access.PARTNERS:
                config["scenario"]=config[kind]
            # Manuell gewählte Störungen haben Vorrang. Eigenes Los für den Fehler,
            # damit die Kundenauswahl beim Ändern der Quote nachvollziehbar bleibt.
            fault=random.Random(seed ^ 0xACED)
            if config["scenario"]=="normal" and fault.randrange(100)<self.state["incidentRate"]:
                options=(["denied","lost","late"] if kind in access.PARTNERS else
                         (["offline","card_error","no_contact"] if config["payment"]=="paid" else ["offline","no_contact"]))
                selected=self.state.get("events36",{}).get("faults",options)
                possible=[k for k in options if k in selected]
                if possible:
                    config["scenario"]=fault.choice(possible)
                if possible and config["scenario"]!="card_error":
                    self.emit("incident",dict(kind=kind,scenario=config["scenario"]))
            cid,mid=self.customer(kind,rng,config)
            from .twin import observe
            observe("profile",dict(id=cid,kind=kind))
            info.update(contract_id=cid,member_id=mid)
            if config["scenario"]=="card_error":
                # Wiederkehrende Gäste haben keinen neuen Erstbeleg.
                # Ein Fehler der Erstzahlung darf bei Bestandskunden keinen abgewählten Leserausfall auslösen.
                if "offline" in self.state.get("events36",{}).get("faults",["offline"]):
                    config["scenario"]="offline"
                    self.emit("incident",dict(kind=kind,scenario="offline"))
                else:
                    config["scenario"]="normal"
            block=simulator.blocked(w,self.extra())
            if block:
                event=dict(action="visit",allowed=False,reason=block,member_id=mid,contract_id=cid,decision="denied")
            else:
                event=self.perform("visit",dict(contract_id=cid),config)
                event.update(reader=config["reader"],protocol=config["protocol"])
            simulator.admit(w,event)
            self.record(event)
            info.update(decision=event["decision"],event_id=event.get("event_id"),allowed=event["allowed"])
            if event["allowed"]:
                counts["granted"]+=1
                guest=next(i for i in w["inside"] if i["member_id"]==mid)
                trip=guest["trip"]=counts["visits"]
                self.visit_plan(guest,kind,trip,rng)
            else:
                counts["denied"]+=1
        except AppError as exc:
            if exc.status>=500:raise
            counts["denied"]+=1
            self.emit("error",dict(op="arrival",code=exc.code,kind=kind))
            self.record(dict(action="visit",decision="denied",reason="Automatik angehalten für diesen Besuch · "+exc.code))
        self.emit("arrival",info)
        if "allowed" in info:self.step(info)


def _background(db,site,backend):
    ensure(one(db,"SELECT 1 FROM meta WHERE key='sim.slot'"),"Nur im Spielstand.")
    return Game(db,dict(role="admin",user="admin",demo=True,site=site,member_id=None),backend)


def _pause(db,site,backend,code=""):
    game=_background(db,site,backend)
    if game.state["running"]:
        with game.clock():
            game.state.update(running=False,error=code)
            if code: game.emit("error",dict(code=code,op="tick"))
            game.emit("clock",dict(cmd="pause",day=game.state["day"]))
            game.save()


class Driver:
    """Ein Taktgeber pro laufendem Spielstand. Browserfenster sind reine Clients."""
    def __init__(self,path,backend):
        self.path,self.backend=path,backend
        self.stop=threading.Event()
        with closing(connect(path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            for site in SITES:_pause(db,site,backend)
        self.thread=threading.Thread(target=self.loop,name="ShapeMyGym-Spieluhr",daemon=True)
        self.thread.start()

    def close(self):
        self.stop.set()
        self.thread.join()

    def loop(self):
        while not self.stop.wait(1):
            for site in SITES:
                if self.stop.is_set(): return
                with diagnostics.trace(self.path,"sim.tick") as t:
                    try:
                        self.tick(site)
                    except Exception as exc:
                        code=diagnostics.choice(describe(exc,"sim.tick").code,diagnostics.CODES,"UNEXPECTED")
                        t.record("sim","execute",code,level="ERROR",exc=exc)
                        try:
                            with closing(connect(self.path)) as db,db:
                                db.execute("BEGIN IMMEDIATE")
                                _pause(db,site,self.backend,code)
                        except Exception as failure:
                            t.record("sim","rollback","SIM_PAUSED",level="ERROR",exc=failure)

    def tick(self,site):
        # Bei Pause keine Schreibsperre. Erneut unter Sperre lesen, falls gerade pausiert wurde.
        with closing(connect(self.path)) as db,db:
            if not (simulator.read(db,"sim.game2."+site) or {}).get("running"):return
            db.execute("BEGIN IMMEDIATE")
            game=_background(db,site,self.backend)
            if not game.state["running"]:return
            sim_actions._guard(db,game.ctx)
            ensure(self.backend.alive,"Verbindung zum Testbackend verloren.",code="PROVIDER_UNAVAILABLE")
            with game.scope():
                before=game.log.seq
                game.advance(game.state["speed"])
                if before!=game.log.seq:
                    diagnostics.event("sim","execute","OK",level="INFO")
                game.save()
