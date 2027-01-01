"""Start und Koordination des geschlossenen Drei-Prozess-Labors."""
import hashlib
import json
import os
from pathlib import Path
import queue
import random
import re
import subprocess
import sys
import threading
from contextlib import closing,contextmanager
from datetime import timedelta

from . import twin
from . import diagnostics as diag,lab_store,sim_engine,sim_life,simulator,sim_training,sim_season,sim_events,sim_build,sim_campaign,sim_shifts
from .common import AppError,SITES,sim_time,audit,berlin,ensure,one,now,today
from .db import ROOT,connect
from .errors import describe
from .manager_node import PUBLIC

OFFLINE="Verwaltungsprozess nicht erreichbar. Spielstand schließen und erneut starten."


def clock(state=None):
    if state and (state.get("enabled") or state.get("primed")):
        return dict(at=state["at"],elapsed=state["elapsed"]*60,fold=state.get("fold",0))
    stamp=berlin()
    return dict(at=stamp.replace(tzinfo=None).isoformat(),fold=stamp.fold)


def startup_clock(start_day):
    return dict(at=start_day+"T09:00",fold=0) if start_day else clock()


class Pipe:
    brand=True
    facility=True
    operations=True
    """Ein synchroner, serieller Kanal je Spielstand. Keine öffentliche RPC-Adresse."""
    def __init__(self,path,start_day=None,*,rehearsal=False):
        self.online=False
        self.lock=threading.RLock()
        opts=dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name=="nt" else dict(start_new_session=True)
        self.proc=subprocess.Popen([sys.executable,"-X","utf8","-B","-m","app.manager_node",
                                    *map(str,lab_store.components(path)[1:])],cwd=ROOT,
                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,**opts)
        self.replies=queue.Queue()
        def receive():
            try:
                for line in self.proc.stdout:self.replies.put(line)
            finally:self.replies.put(None)
        self.reader=threading.Thread(target=receive,daemon=True)
        self.reader.start()
        try:
            hello=self.exchange(dict(clock=startup_clock(start_day),rehearsal=rehearsal),20)
            ensure(hello["pid"]==self.proc.pid)
            self.pid,self.partner=hello["pid"],hello["partner"]
            self.online=True
        except BaseException:
            self.close()
            raise

    @property
    def alive(self):
        return self.online and self.proc.poll() is None

    @property
    def connected(self):
        return self.proc.poll() is None

    def close(self):
        with self.lock:
            try:self.proc.stdin.close()
            except OSError:pass
            try:self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=3)
            self.reader.join(timeout=2)
            self.proc.stdout.close()
            self.online=False

    def exchange(self,msg,timeout=60):
        try:
            self.proc.stdin.write(json.dumps(msg,allow_nan=False,separators=(",",":")).encode("ascii")+b"\n")
            self.proc.stdin.flush()
            line=self.replies.get(timeout=timeout)
            if not line:raise OSError()
            reply=json.loads(line)
            if reply.get("v")!=1:raise OSError()
            return reply
        except (queue.Empty,OSError,ValueError):
            self.close()
            raise AppError(OFFLINE,code="PROVIDER_UNAVAILABLE",status=503) from None

    def call(self,verb,emit=None,**data):
        t=diag.current()
        with self.lock:
            reply=self.exchange(dict(v=1,verb=verb,data=data,op=t.op if t else "unknown",
                                     support=t.ref if t else None))
        self.online=reply["online"]
        if "error" in reply:raise AppError(**reply["error"])
        if emit:
            for kind,fields in reply["events"]:emit(kind,fields)
        return reply["result"]


class World(sim_engine.Game):
    def __init__(self,db,ctx,backend):
        super().__init__(db,ctx,backend)
        self.life=self.state.setdefault("life",sim_life.initial())
        # Ergänzt beim ersten Schreiben auch bestehende Spielstände der Version 3.0.
        for key,value in sim_life.REMOTE.items():self.life.setdefault(key,value)
        self.life.setdefault("reports",[])
        self.ctx["_remote"]=self
        self.manual=False
        self.readings=[]

    def measure(self,current,delta):
        sim_events.measure(self,current,delta)

    def save(self):
        sim_events.flush(self)
        super().save()

    def rpc(self,verb,**params):
        options={} if self.manual else self.world["config"].copy()
        options["webhook"]=self.state["webhook"]
        return self.backend.call(verb,emit=self.emit,clock=clock(self.state),options=options,body=params)

    @contextmanager
    def scope(self,manual=False):
        self.manual=manual
        with self.clock():yield

    def pilot_status(self,invoice):
        return self.rpc("pilot",invoice=invoice)

    def perform(self,action,params,config):
        return self.rpc("perform",action=action,params=params,config=config)

    def find_customer(self,ids,kind,occupied):
        preferred=sim_season.prefer(self.state,ids)
        return self.rpc("candidate",ids=preferred,kind=kind,occupied=occupied)

    def visit_plan(self,guest,kind,trip,rng):
        guest.update(workout=True,kind=kind)

    def training_event(self,kind,data):
        # Die private Simulationsauswertung erhält nur abgeschlossene Trainings.
        # Das Diagnosejournal übernimmt weiterhin ausschließlich erlaubte Felder.
        self.emit(kind,data)
        if kind=="training.end":
            review=sim_season.finish(self.state,data,self.emit)
            if review:
                sim_life.training_review(self.life,self.state,self.world,self.emit,review)

    def sync_training(self):
        sim_training.sync(self.state,self.world,self.life,self.training_event)
        if self.ctx["role"]=="admin" and self.ctx["demo"]:
            sim_events.telemetry(self)

    def training_command(self,body):
        if body["cmd"]=="wave":
            ensure(set(body)=={"cmd","count"} and type(body["count"]) is int
                   and body["count"] in (4,10,16),"Größe der Besuchergruppe prüfen.")
            self.wave(body["count"])
            return
        ensure(set(body)=={"cmd","intervention","target"} and type(body["intervention"]) is str,
               "Eingriff und Ziel prüfen.")
        op,target=body["intervention"],body["target"]
        if op in ("break","repair","clean","soil"):
            ensure(type(target) is str and len(target)<=24,"Gerät auswählen.")
        else:
            ensure(op in ("redirect","rest","encourage","auto") and type(target) is int
                   and target>0,"Gast auswählen.")
            ensure(not self.life["unstaffed"] or op=="auto",
                   "Die persönliche Betreuung erfordert eine besetzte Schicht.")
        self.sync_training()
        sim_training.action(self.state,self.world,self.life,self.training_event,op,target)
        sim_season.expense(self.state,op,target,self.emit)

    def prepare_time(self):
        s=self.state
        ensure(not s["running"],"Vor dem Zeitsprung bitte die Spielzeit pausieren.")
        ensure(self.backend and self.backend.alive,"Testbackend nicht bereit.")
        if not s["enabled"]:
            s["enabled"]=True
            if not s.pop("primed",False):s["at"]=today()+"T09:00"
            with self.clock():self.daily()

    def wave(self,count):
        """Befristeter Andrang über dieselben Besuchs- und Zahlungswege wie im Tagesspiel."""
        self.prepare_time()
        s=self.state
        with self.clock():
            # Gleiche Konfiguration und Startminute erzeugen die gleiche Sequenz.
            # Keine Abkürzung an der Zutrittskontrolle, auch bei vollem Studio.
            rng=random.Random(f"wave/{self.site}/{s['seed']}/{s['elapsed']}")
            for i in range(count):
                kind=rng.choices(list(sim_engine.MIX),[s["mix"][k] for k in sim_engine.MIX])[0]
                self.schedule(1+18*i//count,"arrival",kind=kind,seed=rng.randrange(1<<32))
            self.emit("training.wave",dict(count=count,minutes=20))
            self.advance(20)

    def create_customer(self,kind,name,config):
        return self.perform("new",dict(kind=kind,name=name),config)

    def enroll(self,cid):
        return self.rpc("enroll",cid=cid)

    def extra(self):
        return sim_life.unregistered(self.life)

    def demand(self):
        return sim_life.demand(self.life,self.state["visits"])

    def reconcile(self):
        self.state["replay"]=self.rpc("replay")
        self.emit("webhook.replay",self.state["replay"])

    def reactions(self):
        """Erst nach menschlicher Freigabe auf synthetische Testpost antworten."""
        s=self.state
        if not self.life["social"]:return
        for m in self.rpc("mail",after=s.get("post",0)):
            s["post"]=m["id"]
            action=random.Random(f"{self.site}/{s['seed']}/post/{m['id']}").choice(
                ("pay","pay","partial","dispute","ignore"))
            amount=m["balance"] if action!="partial" else max(1,m["balance"]//2)
            info=dict(message_id=m["id"],invoice_id=m["invoice_id"],action=action)
            if action!="ignore":
                try:
                    r=self.rpc("react",id=m["id"],act=action,amount=amount,invoice_id=m["invoice_id"])
                    info.update(status=r["status"],attempt_id=r.get("attempt_id"))
                except AppError as e:
                    if e.status>=500:raise
                    info.update(status="blocked",code=e.code)
            self.emit("mail.reaction",info)

    def daily(self):
        s=self.state
        if s["webhook"]=="late":self.reconcile()
        self.reactions()
        s["billing"]=self.rpc("daily",**{k:s[k] for k in ("day","seed","returnRate","pilot","billing")})
        if berlin().day==1 and s['day']>1:
            s['months'].append((berlin()-timedelta(days=1)).strftime("%Y-%m"))
        for month in list(s["months"]):
            try:
                result=self.rpc("settle",period=month,discrepancy=s["discrepancy"])
                self.emit("month",dict(result,period=month))
                s["months"].remove(month)
            except AppError as exc:
                if exc.status>=500:raise
                self.emit("error",dict(code=exc.code,op="month",period=month))
        sim_season.daily(s,self.emit)
        self.plan()

    def observe(self,case,witness=False,alarm=False):
        """Über den internen Kanal nur die Beobachtung übergeben, nie den Testvertrag."""
        sample=case["capture"]
        cid,kind=case["id"],case["kind"]
        direction="unknown" if alarm or kind in ("side_entry","refused") else "entry"
        signal="uncertain" if alarm else sample["signal"]
        data=dict(source="witness" if witness else sample["source"],at=sample["at"],
                  reader=sample["reader"],direction=direction,count=2 if kind=="tailgate" else 1)
        if witness:
            result=dict(data,status="reported" if direction=="entry" else "uncertain",confidence=70)
        else:
            result=self.rpc("sense",**data,signal=signal,deferred="retry" in case)
        case.pop("retry",None)
        status=case["evidence"]=result.pop("status")
        if status=="late":
            case["retry"]=self.state["elapsed"]+10
        info=dict(id=cid,kind=kind,status=status,source=data["source"],window=sample["window"])
        if status in ("reported","uncertain"):
            record=self.rpc("incident",reference=f"passage-{self.site}-{cid:08d}",
                            **result,kind=kind,window=sample["window"])
            case.update(incident_id=record["id"],detected=True)
            if not witness and not alarm:self.life["discoveries"]+=1
            info.update(incident_id=record["id"],count=result["count"],
                        confidence=result["confidence"],direction=result["direction"])
            reports=self.life["reports"]
            reports.insert(0,dict(info,at=result["at"],reader=result["reader"],false_alarm=alarm))
            del reports[20:]
        self.emit("passage.signal",info)

    def passage(self,body,rid):
        ensure(self.life["unstaffed"],"Zuerst den Betrieb ohne Personal einschalten.")
        if body["cmd"]=="false_alarm":
            ensure(len(body)==1 and self.life["detection"]!="witness","Sensor oder Video wählen.")
            self.life["seq"]+=1
            sample=dict(source=self.life["detection"],reader=self.world["config"]["reader"],
                        at=now(),window=self.life["window"],signal="uncertain")
            self.observe(dict(id=self.life["seq"],kind="tailgate",capture=sample),alarm=True)
            return
        cid=body.get("contract_id")
        ensure(type(cid) is int and len(body)==2,"Einen Vertrag für die Zutrittsprobe wählen.")
        ensure(len(self.life["cases"])<sim_life.MAX_OPEN,"Zuerst einen offenen Fall abschließen.")
        person=next((x for x in self.rpc("people") if x["id"]==cid),None)
        ensure(person and all(x["member_id"]!=person["member_id"] for x in self.world["inside"]),
               "Einen Gast wählen, der noch nicht im Studio ist.")
        # Bei einer gezielten Partnerstörung könnte der Nachweis schon verbraucht sein,
        # obwohl die Öffnung unklar bleibt. Solche Einzelscans im Besuchsmodus ausführen.
        cfg=self.world["config"]
        if person["kind"] in ("epassi","wellpass"):
            ensure(cfg["scenario"]==cfg[person["kind"]]=="normal",
                   "Für die Mitgehprobe bitte Leser und Partner auf Normal stellen. Gestörte Scans unter Besuch testen.")
        key="pass-"+hashlib.sha256(rid.encode()).hexdigest()[:48]
        action=dict(action="visit",request_id=key,params=dict(contract_id=cid,clock=berlin().strftime("%H:%M")))
        visit=simulator.action(self.db,self.ctx,self.world,action)
        event=visit["event"]
        ensure(not visit["duplicate"] and event["allowed"] and event.get("door")=="opened",
               "Die Türöffnung wurde nicht bestätigt. Probe zurückgesetzt. Bitte Tarif, Zahlung und Leser prüfen.")
        self.emit("passage.scan",dict(event_id=event.get("event_id"),decision=event["decision"]))
        spawn=dict(cmd="spawn",kind="tailgate")
        self.effects(sim_life.apply(self.life,self.state,self.world,spawn,self.emit))

    def effects(self,changes):
        tasks=self.state.setdefault("tasks",{})
        for effect in changes:
            key=str(effect["id"])
            if effect["op"] in ("sense","witness"):
                case=next(c for c in self.life["cases"] if c["id"]==effect["id"])
                self.observe(case,witness=effect["op"]=="witness")
            if effect["op"]=="task" and key not in tasks:
                tasks[key]=self.rpc("task",title=effect["title"])
                self.emit("shift.task",dict(id=effect["id"],event_id=tasks[key]))
            if effect["op"]=="done" and key in tasks:
                task=tasks.pop(key)
                closed=self.rpc("done",task=task)
                self.emit("shift.done",dict(id=effect["id"],event_id=task,status="done" if closed else "review"))
            if effect["op"]=="lead":
                self.rpc("lead",id=effect["id"])
                self.emit("shift.lead",dict(id=effect["id"]))

        active={str(c["id"]) for c in self.life["cases"]}
        for key in list(tasks):
            if key not in active:del tasks[key]

    def deadlines(self):
        return ([case["due"] if case["late"] else case["warning"] for case in self.life["cases"]]
                +[c["retry"] for c in self.life["cases"] if "retry" in c]
                +[duo["due"] for duo in self.life["friends"]]+sim_training.deadlines(self.state)+sim_campaign.deadlines(self.state)
                +sim_shifts.deadlines(self.state)
                +[job["due"] for job in self.state.get("eventQueue",[]) if job["due"]>self.state["elapsed"]])

    def step(self,arrival=None):
        for case in self.life["cases"]:
            if "retry" in case and case["retry"]<=self.state["elapsed"]:
                self.observe(case)
        self.effects(sim_life.tick(self.life,self.state,self.world,self.emit,arrival))
        sim_events.tick(self)
        self.sync_training()
        sim_campaign.checkpoint(self.state,self.emit)
        if arrival is None:
            sim_shifts.tick(self)

    def life_control(self,d):
        ensure(self.ctx["role"]=="admin" and self.ctx["demo"] and "_adapter" not in d,"Nur für die Laborleitung.")
        body=d.copy()
        rid=body.pop("request_id",None)
        ensure(type(rid) is str and re.fullmatch(r"[A-Za-z0-9_-]{12,64}",rid),"Vorgangskennung prüfen.")
        key="sim.life."+self.site+"."+rid
        signature=hashlib.sha256(json.dumps(body,sort_keys=True,allow_nan=False).encode()).hexdigest()
        prior=simulator.read(self.db,key)
        if prior:
            ensure(prior==signature,"Diese Vorgangskennung wurde anders benutzt.")
        else:
            if body.get("cmd")=="series":
                sim_shifts.control(self,body)
            elif body.get("cmd") in ("event_settings","event_fire","event_cancel"):
                sim_events.control(self,body)
                sim_campaign.checkpoint(self.state,self.emit)
            elif body.get("cmd")=="campaign":
                sim_campaign.control(self.state,body,self.emit)
            elif body.get("cmd")=="build":
                self.sync_training()
                sim_build.action(self.state,self.world,self.life,self.training_event,body)
            elif body.get("cmd") in ("training","wave"):
                if body["cmd"]=="wave":
                    sim_shifts.record(self,body)
                self.training_command(body)
            elif body.get("cmd") in ("passage","false_alarm"):
                self.passage(body,rid)
            else:
                case=next((x for x in self.life["cases"] if x["id"]==body.get("id")),None)
                self.effects(sim_life.apply(self.life,self.state,self.world,body,self.emit))
                if (body["cmd"]=="settings" and getattr(self.backend,"facility",False)
                        and {"unstaffed","window"}.intersection(body["settings"])):
                    current=self.rpc("dispatch",op="studio.profileRead",data={})
                    patch={k:self.life[k] for k in ("unstaffed","window")}
                    if any(current["profile"][k]!=v for k,v in patch.items()):
                        self.rpc("dispatch",op="studio.profileSet",data=dict(
                            confirmed=True,revision=current["revision"],request_id="shift-"+rid,
                            profile=dict(current["profile"],**patch)))
                if body["cmd"]=="resolve" and case:
                    sc=sim_life.scene(case["kind"],self.life["unstaffed"])
                    sim_training.decision(self.state,self.world,self.life,self.training_event,
                                          case["kind"],sc.care[0]==body["choice"])
                if self.life["unstaffed"] and not (self.state["enabled"] or self.state.get("primed")):
                    self.state.update(primed=True,at=today()+"T09:00")
            with self.clock():
                if body["cmd"] not in ("campaign","series"):
                    self.sync_training()
                if body["cmd"]!="wave":
                    sim_shifts.record(self,body)
                audit(self.db,self.ctx,"sim.life",body["cmd"])
            self.save()
            simulator.write(self.db,key,signature)
        with self.clock():
            return simulator.snapshot(self.db,self.ctx,self.world)

    def operate(self,op,d):
        def dispatch():
            if op.startswith("sim."):
                return simulator.handle(self.db,self.ctx,op[4:],d)
            if op in ("access.kapri","access.scan","access.resolve"):
                return simulator.manager_action(self.db,self.ctx,op[7:],d)
            return self.rpc("dispatch",op=op,data=d)
        if op=="sim.life":
            with self.scope():
                answer=self.life_control(d)
                answer["game"]=self.view()
        else:
            answer=self.request(op,d,dispatch)
        # Nur die Welt speichert Trainingsdaten. Beibehaltene Besuchs- und
        # Zugangsschnittstellen funktionieren auch mit einem älteren Manager.
        if (op=="sim.action" and not answer["duplicate"]) or op in ("access.kapri","access.scan"):
            with self.clock():
                if op=="sim.action":
                    event=answer["event"]
                    for guest in self.world["inside"]:
                        if guest["member_id"]!=event.get("member_id"):continue
                        if event["action"] in ("move","locker"):
                            sim_training.take_over(self.state,guest)
                            guest["workout"]=False
                        if not guest.get("kind"):
                            person=next((x for x in answer["state"]["people"] if x["id"]==guest["contract_id"]),None)
                            if person:guest["kind"]=person["kind"]
                self.sync_training()
                self.save()
        if op in ("ops.signal","ops.release","ops.complete","ops.repair","ops.serviceLink") and self.state.get("events36",{}).get("telemetry"):
            with self.clock():
                sim_events.reflect(self)
                self.save()
        if op=="studio.profileSet" and not answer["repeat"]:
            patch={k:answer["profile"][k] for k in ("unstaffed","window")}
            if any(self.life[k]!=v for k,v in patch.items()):
                with self.scope():
                    self.effects(sim_life.apply(self.life,self.state,self.world,dict(cmd="settings",settings=patch),self.emit))
                    if self.life["unstaffed"] and not (self.state["enabled"] or self.state.get("primed")):
                        self.state.update(primed=True,at=today()+"T09:00")
                    with self.clock():
                        self.sync_training()
                        sim_shifts.record(self,dict(cmd="settings",settings=patch))
                        audit(self.db,self.ctx,"sim.life","profile")
                    self.save()
        if op=="state":
            answer["simulator"]=True
            if "facility" in answer:
                # Bereits gespeicherte Spielstände behalten ihre aktiven Schichtregeln.
                answer["facility"]["linked"]=True
                answer["facility"]["profile"].update(unstaffed=self.life["unstaffed"],window=self.life["window"])
        if op in ("sim.config","sim.action","sim.state","sim.play","sim.life"):
            target=answer["state"] if op=="sim.action" else answer
            if getattr(self.backend,"brand",False):
                target["brand"]=self.rpc("dispatch",op="studio.brandRead",data={})
            target["facilityLinked"]=bool(getattr(self.backend,"facility",False))
            target["life"]=sim_life.view(self.life,self.state,self.world)
            target["training"]=sim_training.view(self.state,self.world,self.life)
            people={p["id"]:p for p in target["people"]}
            for guest in target["training"]["guests"]:
                contract=people.get(guest["contract_id"])
                if contract:guest["kind"]=contract["kind"]
            target["season"]=sim_season.view(self.state)
            target["events36"]=sim_events.view(self)
            target["build"]=sim_build.view(self.state)
            target["campaign"]=sim_campaign.view(self.state)
            target["series"]=sim_shifts.view(self)
        if type(answer) is dict and not (answer.get("duplicate") or answer.get("repeat")
                                         or op=="studio.unbook" and answer.get("unchanged")):
            with self.clock():twin.observe("operation",dict(op=op,intent=d.get("intent"),status=answer.get("status")))
        return answer


class Gateway:
    simulator=True
    def __init__(self,path,*,trial=None,rehearsal=False):
        self.path=Path(path).absolute()
        self.guard=threading.RLock()
        self.start_day=lab_store.init(self.path) if trial is None else None
        if rehearsal:
            ensure(trial is None and self.start_day and
                   not any(file.exists() for file in lab_store.components(self.path)[1:]),
                   "Schichtprobe braucht einen frischen Laborstand.")
        self.backend=trial if trial is not None else Pipe(self.path,self.start_day,rehearsal=rehearsal)
        try:
            self.synchronize()
        except BaseException:
            self.backend.close()
            raise

    def synchronize(self):
        with closing(connect(self.path)) as db:
            receipt=self.backend.call("receipt")
            lab_store.recover(db,receipt)
            if self.start_day is not None:
                # Beide Uhren und das Ende des Erststarts gehören zusammen.
                with sim_time(**startup_clock(self.start_day)),db:
                    db.execute("BEGIN IMMEDIATE")
                    for site in SITES:
                        key="sim.game2."+site
                        ensure(simulator.read(db,key) is None)
                        simulator.write(db,key,dict(sim_engine.initial(),primed=True))
                    lab_store.ready(db)
                self.start_day=None
            else:
                lab_store.ready(db)
            for site in SITES:self.pause(db,site)

    def start(self):
        return Driver(self)

    def pause(self,db,site,code=""):
        ctx=dict(site=site,role="admin",demo=True,user="admin",member_id=None)
        game=World(db,ctx,self.backend)
        if game.state["running"]:
            with db,game.clock():
                db.execute("BEGIN IMMEDIATE")
                game.state.update(running=False,error=code)
                if code:game.emit("error",dict(code=code,op="tick"))
                game.emit("clock",dict(cmd="pause",day=game.state["day"]))
                game.save()

    @contextmanager
    def unit(self,db,session,op,site,tick=False):
        channel=self.backend
        try:
            ctx=channel.call("begin",session=session,site=site,op=op,tick=tick)
            tx=lab_store.begin(db)
            game=World(db,ctx,channel)
            mirrors=getattr(self,"mirrors",{})
            with twin.collect(mirrors.get(ctx["site"]),game,mirrors=mirrors) as sink:
                yield game
            changed=lab_store.dirty(db)
            if changed:db.commit()
            else:db.rollback()
            channel.call("commit",receipt=tx if changed else None)
            if changed:lab_store.recover(db,tx)
            twin.commit(sink)
            if op not in ("sim.state","state","diagnostics"):
                diag.event("database","commit","COMMIT",level="INFO")
        except BaseException:
            db.rollback()
            if channel.connected:
                channel.call("abort")
                if one(db,"SELECT 1 FROM pending"):
                    lab_store.recover(db,channel.call("receipt"))
            diag.event("database","rollback","ROLLBACK",level="INFO")
            raise

    def request(self,session,op,data):
        d=data.copy()
        with self.guard,closing(connect(self.path)) as db:
            if op in PUBLIC:
                s=simulator.read(db,"sim.game2."+d["site"]) if d.get("site") in SITES else None
                ans=self.backend.call("public",op=op,data=d,session=session,clock=clock(s))
                if op=="info":
                    ans.update(simulator=True,slot=self.path.stem[-1] if re.fullmatch("spiel-[1-9]",self.path.stem) else None)
                return ans
            site=d.pop("_site",None)
            if op=="sim.twin":
                with self.unit(db,session,op,site) as game:
                    ensure(game.ctx["role"]=="admin" and game.ctx["demo"] and site in SITES,
                           "Nur für die Laborleitung.",status=403,code="ACCESS_DENIED")
                if not hasattr(self,"mirrors"):self.mirrors={}
                if site not in self.mirrors:self.mirrors[site]=twin.Mirror(self.path,site)
                return self.mirrors[site].control(d)
            with self.unit(db,session,op,site) as game:
                if op=="diagnostics":
                    ensure(game.ctx["role"]=="admin","Nur für die Studioleitung.",code="ACCESS_DENIED",status=403)
                    return self.diagnostics(d)
                if op=="sim.rehearsal":
                    ensure(game.ctx["role"]=="admin" and game.ctx["demo"], "Nur für die Laborleitung.",
                           status=403,code="ACCESS_DENIED")
                    ensure(not game.state["running"], "Zuerst die Spieluhr anhalten.")
                else:
                    ans=game.operate(op,d)
            if op=="sim.rehearsal":
                # Eigener Startstand und eigene Prozesse. Keine offene Transaktion im Spielstand.
                from . import sim_replay
                return sim_replay.isolated(site,d)
            if op=="backup":
                ans={"name":lab_store.backup(self.path,self.backend.call("snapshot"))}
            return ans

    def diagnostics(self,d):
        options=dict(only_issues=d.get("issues") is True,limit=500 if d.get("export") is True else 60)
        reports=[diag.report(p,d.get("ref",""),**options) for p in lab_store.components(self.path)[:2]]
        out=reports[0]
        events=out["events"]+reports[1]["events"]
        out["available"]=all(r["available"] for r in reports)
        out["skipped"]=sum(r["skipped"] for r in reports)
        out["truncated"]=len(events)>options["limit"] or any(r["truncated"] for r in reports)
        out["events"]=sorted(events,key=lambda e:e["utc"],reverse=True)[:options["limit"]]
        return out

    def check(self,session,site):
        """Nur lokale Prüfprogramme, kein HTTP-Kommando."""
        with self.guard,closing(connect(self.path)) as db,self.unit(db,session,"checks",site) as g:
            return dict(g.rpc("checks"),billing=g.state["billing"])


class Driver:
    def __init__(self,service):
        self.service=service
        self.stop=threading.Event()
        self.thread=threading.Thread(target=self.loop,name="ShapeMyGym-Spieluhr",daemon=True)
        self.thread.start()

    def close(self):
        self.stop.set()
        self.thread.join()

    def loop(self):
        svc=self.service
        while not self.stop.wait(1):
            for site in SITES:
                if self.stop.is_set():return
                with svc.guard,diag.trace(svc.path,"sim.tick") as t:
                    if getattr(svc,"detached",False) and not svc.backend.alive:continue
                    try:
                        with closing(connect(svc.path)) as db:
                            if not (simulator.read(db,"sim.game2."+site) or {}).get("running"):continue
                            with svc.unit(db,None,"sim.tick",site,tick=True) as game,game.scope():
                                ensure(svc.backend.alive,OFFLINE,code="PROVIDER_UNAVAILABLE")
                                before=game.log.seq
                                game.advance(game.state["speed"])
                                game.save()
                                if before!=game.log.seq:t.record("sim","execute","OK",level="INFO")
                    except Exception as exc:
                        code=diag.choice(describe(exc,"sim.tick").code,diag.CODES,"UNEXPECTED")
                        t.record("sim","execute",code,level="ERROR",exc=exc)
                        try:
                            with closing(connect(svc.path)) as db:
                                if not one(db,"SELECT 1 FROM pending"):svc.pause(db,site,code)
                        except Exception as failure:
                            t.record("sim","rollback","SIM_PAUSED",level="ERROR",exc=failure)
