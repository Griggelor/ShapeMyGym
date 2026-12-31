"""Spielwelt über den echten lokalen Fachdiensten, nur in dedizierten Testbeständen."""
import hashlib
import json
import re
import time
from .common import audit, now, one, rows, ensure, SITES
from . import access, sim_actions

DEFAULT = dict(clock="14:00", reader="Eingang", protocol="kapri", scenario="normal",
               autoCheckin=True, payment="paid", method="card", doorType="827HA",
               epassi="normal", wellpass="normal", capacity=30, alarmSeconds=90,
               bridge=False, channel="test01", pollMs=2500, interval=8, lockerCount=16,
               remote=True, monitorBackup=True, alias="Eingang 01")
PARTNER = ("normal","lost","late","malformed","interrupted","denied","wrong_site","wrong_account","wrong_net")
CHOICES = dict(reader=access.READERS, protocol=("kapri","qr"), scenario=access.SCENARIOS,
               epassi=PARTNER, wellpass=PARTNER, payment=("paid","failed","pending","unknown"),
               method=("card","paypal"), doorType=("Bestand","827HA","828"))
LIMITS = dict(capacity=(1,500),alarmSeconds=(1,600),interval=(3,120),pollMs=(1000,30000),lockerCount=(1,500))
VISIT = ("visit","scan","foreign","replay","expired")
ROOMS = ("desk","lockers","weights","course","cardio")
SWITCHES = {"power_off":("power",False,"Netz ausgefallen"),"power_on":("power",True,"Netz zurück"),
            "emergency":("emergency",True,"Nottaste betätigt"), "release":("emergency",False,"Nottaste entriegelt"),
            "fire":("fire",True,"Brandmeldung aktiv"),"clear_fire":("fire",False,"Brandmeldung beendet"),
            "wifi_off":("wifi",False,"Meldeweg offline"),"wifi_on":("wifi",True,"Meldeweg wieder online"),
            "bond_off":("bond",False,"Haftung fehlt"), "bond_on":("bond",True,"Haftkontakt wieder verfügbar"),
            "relay_off":("relay",False,"K1 gestört"),"relay_on":("relay",True,"K1 bereit"),
            "sensor_off":("sensor",False,"Meldekontakt B2 unterbrochen"),"sensor_on":("sensor",True,"B2 wieder bereit"),
            "psu_off":("psu",False,"N1 ausgefallen"),"psu_on":("psu",True,"N1 wieder bereit")}

def validated(current, patch):
    ensure(type(patch) is dict and patch and patch.keys() <= DEFAULT.keys(),"Unbekannte oder leere Konfiguration.")
    for k,v in patch.items():
        ensure(type(v) is type(DEFAULT[k]), "Datentyp prüfen · "+k)
        if k in CHOICES: ensure(v in CHOICES[k], "Auswahl prüfen · "+k)
        if k in LIMITS: ensure(LIMITS[k][0]<=v<=LIMITS[k][1],"Wertebereich prüfen · "+k)
        if k=="clock": ensure(re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]",v),"Uhrzeit prüfen.")
        if k=="channel": ensure(re.fullmatch(r"[a-z0-9-]{3,30}",v),"Kanalname mit 3–30 Kleinbuchstaben, Zahlen oder Bindestrichen.")
        if k=="alias": ensure(re.fullmatch(r"[\w .-]{1,36}",v) and v.strip(),"Gerätename prüfen.")
    return {**current,**patch}

def read(db,key):
    r=one(db,"SELECT value FROM meta WHERE key=?",(key,))
    return json.loads(r["value"]) if r else None

def write(db,key,obj):
    db.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)",
               (key,json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':'))))

def world(db,ctx):
    site=ctx["site"]
    return read(db,"sim.v1."+site) or dict(site=site,config=dict(DEFAULT),inside=[],events=[],seq=0,
        stats=dict(granted=0,denied=0,unclear=0),goals=[],revision=0,
        device=dict(power=True,psu=True,wifi=True,relay=True,bond=True,sensor=True,held=False,
            emergency=False,fire=False,latched=False,since=None,notified=False,offset=0))

def save(db,w):
    write(db,"sim.v1."+w["site"],w)

def record(w, event):
    from .twin import observe
    observe("physical",event)
    w["seq"]+=1
    e={**event,"seq":w["seq"],"created":now(),"clock":event.get("clock",w["config"]["clock"])}
    w["events"]=[e]+w["events"][:149]
    return e

def hardware(w):
    d=w["device"]
    c=w["config"]
    magnet=c["doorType"]!="Bestand"
    powered=magnet and d["power"] and d["psu"] and not d["latched"]
    locked=powered and d["bond"] and not d["held"]
    online=c["remote"] and d["wifi"] and (d["power"] or c["monitorBackup"])
    elapsed=0 if d["since"] is None else max(0,int(time.time()-d["since"]+d["offset"]))
    overdue=d["since"] is not None and elapsed>=c["alarmSeconds"]
    alarm=overdue or d["latched"] or (powered and not d["held"] and not d["bond"])
    return dict(**{k:v for k,v in d.items() if k not in ("since","offset")},locked=locked,
                powered=powered,magnet=magnet,online=online,elapsed=elapsed,overdue=overdue,alarm=alarm)

def signal(w):
    d=w["device"]
    if d["held"] or not d["sensor"]:
        if d["since"] is None: d.update(since=time.time(),offset=0)
    else:
        d.update(since=None,offset=0,notified=False)
    h=hardware(w)
    if h["online"] and h["overdue"] and not h["notified"]:
        record(w,dict(action="notify",decision="warning",reason="B2 offen · lokale Testmeldung nach mindestens %d s"%w["config"]["alarmSeconds"]))
        d["notified"]=True
        return True
    return False

def roster(db,ctx):
    return dict(people=sim_actions.people(db,ctx),courses=sim_actions.courses(db,ctx),
                recent=rows(db,"SELECT id,created,action FROM audit WHERE site=? ORDER BY id DESC LIMIT 20",(ctx["site"],)))

def snapshot(db,ctx,w):
    if signal(w):save(db,w)
    return {**{k:v for k,v in w.items() if k!="device"}, "door":hardware(w),
            **(ctx["_remote"].rpc("roster") if "_remote" in ctx else roster(db,ctx))}

def progress(w,e):
    goals=w["goals"]
    def hit(key):
        if key not in goals: goals.append(key)
    if e.get("allowed"):hit("enter")
    if e.get("decision")=="denied":hit("deny")
    if e.get("called") and e.get("allowed"):hit("partner")
    if e.get("action") in ("pay","confirm") and e.get("status")=="paid":hit("pay")
    if e.get("action")=="book":hit("book")
    if e.get("action")=="reset":hit("reset")
    if e.get("action")=="move":hit("move")
    if e.get("action")=="exit" and e.get("member_id"):hit("exit")
    if e.get("replay",{}).get("decision")=="denied":hit("replay")

def admit(w,e,zone="desk"):
    if e.get("decision") in w["stats"]: w["stats"][e["decision"]]+=1
    if e.get("replay",{}).get("decision")=="denied": w["stats"]["denied"]+=1
    if e.get("door")=="open_alarm":
        w["device"].update(held=True,since=time.time(),offset=w["config"]["alarmSeconds"])
    if e.get("allowed") and e.get("member_id"):
        if not any(i["member_id"]==e["member_id"] for i in w["inside"]):
            w["inside"].append(dict(name=e["name"],member_id=e["member_id"],contract_id=e["contract_id"],
                                    zone=zone,locker=None,entered=now()))
        e["zone"]=zone

def blocked(w,extra=0):
    d=w["device"]
    if not d["power"]:return "Netz aus · kein Einlass über Leser"
    if d["latched"]:return "Alarmsperre · Einlass ausgesetzt"
    if d["held"]:return "Tür offen · zuerst Türschluss prüfen"
    if w["config"]["doorType"]!="Bestand" and not (d["relay"] and d["psu"] and d["bond"]):
        return "Störung im Verriegelungsmodell · Einlass ausgesetzt"
    if len(w["inside"])+extra>=w["config"]["capacity"]:return "Kapazität erreicht · erst auschecken"
    return ""

def device_action(w,action,p):
    d=w["device"]
    result=dict(action=action,decision="ok",allowed=False)
    if action in SWITCHES:
        key,value,reason=SWITCHES[action]
        ensure(w["config"]["doorType"]!="Bestand" or key not in ("emergency","fire","relay","psu","bond"),
               "Für diese Funktion Magnetvariante wählen.")
        d[key]=value
        if d["emergency"] or d["fire"]:d["latched"]=True
    elif action=="reset":
        ensure(d["latched"],"Keine Rückstellung erforderlich.")
        ensure(not any(d[x] for x in ("held","emergency","fire")) and all(d[x] for x in ("power","psu","bond","relay")),
               "Zuerst Alarmursache beheben, Nottaste entriegeln, Tür schließen und Versorgung prüfen.")
        d["latched"]=False
        reason="Rückstellung vor Ort simuliert"
    elif action=="advance":
        secs=p.get("seconds",90)
        ensure(type(secs) is int and 1<=secs<=3600 and d["since"] is not None,"Nur bei offenem Meldekontakt · 1–3600 s.")
        d["offset"]+=secs
        reason="Meldezeit um %d s vorgestellt"%secs
    elif action in ("hold","close"):
        d["held"]=action=="hold"
        reason="Tür offengehalten" if d["held"] else "Tür geschlossen"
    elif action in ("move","locker","exit"):
        mid=p.get("member_id")
        i=next((x for x in w["inside"] if x["member_id"]==mid and type(mid) is int),None)
        if i:result.update(member_id=mid,name=i["name"],contract_id=i["contract_id"])
        if action=="exit":
            ensure(mid is None or i,"Diese Person ist nicht eingecheckt.")
            if i:w["inside"].remove(i)
            reason="Ausgecheckt · Spind frei" if i else "EXIT · Ausgangszyklus simuliert"
            result.update(pulse="Y2" if w["config"]["doorType"]!="Bestand" else "mechanisch")
        else:
            ensure(i,"Zuerst einchecken.")
            if action=="move":
                zone=p.get("zone")
                ensure(zone in ROOMS,"Trainingsbereich wählen.")
                i["zone"]=zone
                result["zone"]=zone
                reason="Am Empfang" if zone=="desk" else "Bereich gewechselt · "+dict(cardio="Cardio",weights="Kraft",course="Kursraum",lockers="Umkleide")[zone]
            elif i["locker"]:
                i["locker"]=None
                reason="Spind zurückgegeben"
            else:
                slot=next((n for n in range(1,w["config"]["lockerCount"]+1) if not any(x["locker"]==n for x in w["inside"])),None)
                ensure(slot,"Alle Spinde belegt.")
                i.update(locker=slot,zone="lockers")
                reason="Spind %02d belegt"%slot
    else: raise ValueError("Unbekannte Aktion.")
    return dict(result,reason=reason)

def manager_action(db,ctx,op,data):
    """Einen im Verwaltungsfenster ausgelösten Scan atomar in die Welt spiegeln."""
    remote=ctx.get("_remote")
    w=remote.world if remote else world(db,ctx)
    if op in ("kapri","scan"):ensure(not (reason:=blocked(w,ctx["_remote"].extra() if "_remote" in ctx else 0)),reason)
    if op=="resolve":ensure(not w["device"]["held"],"Zuerst die Tür schließen.")
    if remote:
        ans,r=remote.rpc("access",op=op,data=data)
    else:
        ans=access.handle(db,ctx,op,data)
    if op=="resolve":
        event={"action":"resolve","decision":"ok","reason":"Vorgang in Verwaltung geklärt","event_id":data["id"]}
    else:
        if not remote:r=one(db,"""SELECT e.contract_id,e.member_id,e.reason,m.name FROM access_events e
                    LEFT JOIN members m ON m.id=e.member_id AND m.site=e.site WHERE e.id=? AND e.site=?""",(ans["id"],ctx["site"]))
        event={**ans,**r,"action":"visit","event_id":ans["id"],"allowed":ans["door"] in ("opened","open_alarm")}
        admit(w,event)
    event["source"]="Verwaltung"
    if op!="resolve":
        from .common import berlin
        event.update(clock=data.get("clock") or berlin().strftime("%H:%M"),
                     scenario=data.get("scenario","normal"),protocol=op)
    progress(w,event)
    record(w,event)
    signal(w)
    save(db,w)
    return ans

def action(db,ctx,w,d):
    rid=d.get("request_id")
    ensure(isinstance(rid,str) and re.fullmatch(r"[A-Za-z0-9_-]{12,64}",rid),"Vorgangskennung prüfen.")
    act,p=d.get("action"),d.get("params",{})
    ensure(type(act) is str and type(p) is dict and len(p)<=12,"Aktion und Parameter prüfen.")
    key="sim.req."+ctx["site"]+"."+rid
    signature=hashlib.sha256(json.dumps([act,p],sort_keys=True,allow_nan=False).encode()).hexdigest()
    prior=read(db,key)
    if prior:
        ensure(prior["signature"]==signature,"Vorgangskennung bereits anders verwendet.")
        return dict(event=prior["event"],state=snapshot(db,ctx,w),duplicate=True)
    signal(w)
    cfg=dict(w["config"])
    if act in VISIT:
        ensure(not (reason:=blocked(w,ctx["_remote"].extra() if "_remote" in ctx else 0)),reason)
        if act!="scan":
            person=next((i for i in (ctx["_remote"].rpc("people") if "_remote" in ctx else sim_actions.people(db,ctx)) if i["id"]==p.get("contract_id")),None)
            ensure(person and type(p.get("contract_id")) is int,"Vertrag am Standort wählen.")
            from .twin import observe
            observe("profile",person)
            if cfg["scenario"]=="normal" and person["kind"] in access.PARTNERS:
                cfg["scenario"]=cfg[person["kind"]]
    if act in SWITCHES or act in ("reset","hold","close","move","exit","locker","advance"):
        e=device_action(w,act,p)
    else:
        if act=="resolve" and w["device"]["held"]:raise ValueError("Zuerst die Tür schließen.")
        e=ctx["_remote"].perform(act,p,cfg) if "_remote" in ctx else sim_actions.perform(db,ctx,act,p,cfg)
        if act in VISIT:
            e.setdefault("scenario",p.get("scenario",cfg["scenario"]))
            e["reader"]=cfg["reader"]
            e["protocol"]=cfg["protocol"]
            if e.get("allowed"):
                e["pulse"]="Y1 + Y2" if cfg["doorType"]!="Bestand" else "Y1"
            admit(w,e)
    progress(w,e)
    e=record(w,{**e,"source":"Adapter" if d.get("_adapter") else "Spielwelt"})
    signal(w)
    save(db,w)
    write(db,key,dict(signature=signature,event=e))
    audit(db,ctx,"sim."+act,"Spielzug %d"%e["seq"])
    return dict(event=e,state=snapshot(db,ctx,w),duplicate=False)

def handle(db,ctx,op,d):
    ensure(ctx["role"]=="admin" and ctx["demo"] and ctx["site"] in SITES,"Nur für die Laborleitung.")
    remote=ctx.get("_remote")
    w=remote.world if remote else world(db,ctx)
    if "_adapter" in d:
        ensure(w["config"]["bridge"] and d["_adapter"]==w["config"]["channel"],"Testkanal inaktiv.")
        ensure(op in ("action","state"),"Vorgang am Testkanal gesperrt.")
    if op=="state": return snapshot(db,ctx,w)
    if op=="config":
        if "revision" in d:ensure(d["revision"]==w["revision"],"Konfiguration wurde zwischenzeitlich geändert. Neu laden.")
        cfg=validated(w["config"],d["config"])
        ensure(cfg["capacity"]>=len(w["inside"])+(remote.extra() if remote else 0) and all((x["locker"] or 0)<=cfg["lockerCount"] for x in w["inside"]),
               "Kapazität liegt unter der aktuellen Belegung.")
        if cfg["doorType"]!=w["config"]["doorType"]:
            h=hardware(w)
            ensure(not (h["latched"] or h["held"]) and all(h[k] for k in ("power","bond","psu","relay")),"Zuerst die Störung beheben.")
        w.update(config=cfg,revision=w["revision"]+1)
        record(w,{"action":"config","decision":"ok","reason":"Einstellungen übernommen · Stand %d"%w["revision"]})
        audit(db,ctx,"sim.config","Stand %d"%w["revision"])
        save(db,w)
        return snapshot(db,ctx,w)
    if op=="action":return action(db,ctx,w,d)
    if op=="catalog":
        from .sim_cases import catalog
        return {"cases":catalog(),"defaults":DEFAULT}
    if op=="custom_catalog":
        from .sim_custom import catalog
        return catalog()
    if op in ("case","custom"):
        from contextlib import nullcontext
        # Im getrennten Betrieb ist die angemeldete Generation der Prüfling.
        # Nie still auf das mitgelieferte Management zurückfallen.
        make_trial=getattr(remote.backend,"trial",None) if remote else None
        with (make_trial() if make_trial else nullcontext()) as factory:
            if op=="custom":
                from .sim_custom import run
                ensure(d.get("revision")==w["revision"],"Einstellungen wurden geändert. Spielwelt aktualisieren und erneut prüfen.")
                result={**run(d["steps"],ctx["site"],w["config"],connected=bool(remote),factory=factory),"revision":w["revision"]}
            else:
                from .sim_cases import run
                result=run(d["id"],ctx["site"],connected=bool(remote),factory=factory)
            if factory:
                result.update(managerVersion=remote.backend.version,generation=remote.backend.generation)
            return result
    raise ValueError("Unbekannte Laborfunktion.")
