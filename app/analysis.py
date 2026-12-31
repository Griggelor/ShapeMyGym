"""Monatsanalyse je Standort. Nur bestätigte Fach- und Messdaten der Verwaltung."""
from datetime import datetime, time, timedelta, timezone
import re
import json

from .common import TZ, addmonths, audit, berlin, ensure, iso
from . import occupancy, operations as op


def _month(text):
    ensure(type(text) is str and len(text)==7, "Monat als JJJJ-MM angeben.")
    return iso(text+"-01")


def _spans(text):
    """Einen lokalen Wochentag mit bis zu drei Öffnungsintervallen prüfen."""
    ensure(type(text) is str and len(text)<=64, "Öffnungszeiten prüfen.")
    if not text.strip():
        return []
    parts = text.strip().replace("–","-").split(",")
    ensure(len(parts)<=3, "Bis zu drei Öffnungszeiten pro Tag eintragen.")
    result = []
    for part in parts:
        match = re.fullmatch(r"([0-2][0-9]):([0-5][0-9])\s*-\s*([0-2][0-9]):([0-5][0-9])",part.strip())
        ensure(match, "Zeitfenster wie 06:00-22:00 angeben oder für einen geschlossenen Tag leer lassen.")
        a,b,c,d = map(int, match.groups())
        x,y = a*60+b,c*60+d
        ensure(x<y<=1440 and (not result or x>=result[-1][1]),
               "Öffnungsintervalle aufsteigend und ohne Überschneidung angeben. An Mitternacht aufteilen.")
        result.append((x,y))
    return result


def _normal(text):
    def hhmm(n):
        return f"{n//60:02d}:{n%60:02d}"
    return ", ".join(hhmm(a)+"-"+hhmm(b) for a,b in _spans(text))


def _calendar(db,site,month):
    # Monatsregel ab dem gewählten Monat bis zu einer neueren Regel.
    latest = max((x for x in op._all(db,site,"hours") if x["month"]<=month),
                 key=lambda x:x["month"],default=None)
    if not latest:
        return dict(month=month,source="",revision=0,week=["00:00-24:00"]*7,exceptions={})
    return dict(month=month,source=latest["month"],revision=latest["revision"],week=latest["week"],
                exceptions=latest["exceptions"] if latest["month"]==month else {})


def _save_hours(db,ctx,d):
    ensure(ctx["role"]=="admin","Nur die Leitung darf den Zeitplan für die Auswertung ändern.",
           code="ACCESS_DENIED",status=403)
    ensure(set(d)=={"month","week","exceptions","revision","request_id"} and db.in_transaction,
           "Vollständigen Wochenplan und Version angeben.")
    site,month,rid=ctx["site"],d["month"],d["request_id"]
    _month(month)
    ensure(type(rid) is str and re.fullmatch(r"[a-zA-Z0-9._:-]{8,100}",rid),"Vorgangskennung prüfen.")
    key,signature = op._digest(rid),op._digest(["hours",{k:v for k,v in d.items() if k!="request_id"}])
    previous=op._get(db,site,"receipt",key)
    if previous:
        ensure(previous["signature"]==signature,"Diese Vorgangskennung wurde bereits anders verwendet.")
        return dict(previous["answer"],duplicate=True)
    ensure(type(d["revision"]) is int and _calendar(db,site,month)["revision"]==d["revision"],
           "Der Öffnungsplan wurde inzwischen geändert. Monat neu laden.")
    ensure(type(d["week"]) is list and len(d["week"])==7 and type(d["exceptions"]) is dict
           and len(d["exceptions"])<=31,"Sieben Wochentage und bis zu 31 Ausnahmen angeben.")
    week = [_normal(x) for x in d["week"]]
    exceptions = {}
    for date,interval in d["exceptions"].items():
        ensure(iso(date).isoformat()[:7]==month,"Ausnahmen müssen im gewählten Monat liegen.")
        exceptions[date]=_normal(interval)
    revision=op._new_id(db)
    saved=dict(month=month,week=week,exceptions=exceptions,revision=revision)
    op._save(db,site,"hours",month,saved)
    op._save(db,site,"hoursHistory",revision,dict(saved,actor=ctx["user"],at=op._stamp()))
    answer=dict(id=revision,duplicate=False,revision=revision)
    op._save(db,site,"receipt",key,dict(signature=signature,answer=answer))
    audit(db,ctx,"ops.hours",f"Öffnungsplan {month} · Version {revision}")
    return answer


def _minute(dt):
    return int(dt.timestamp()//60)


def _start(day):
    return datetime.combine(day,time.min,tzinfo=TZ)


def _utc(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _pct(n,d):
    return round(100*n/d,1) if d else None


def _intervals(day,stop,plan):
    # Nur die tatsächlich existierenden Minuten einer lokalen Stunde abdecken.
    spans = _spans(plan["exceptions"].get(day.isoformat(),plan["week"][day.weekday()]))
    end=min(stop,_minute(_start(day+timedelta(days=1))))
    for hour,a,b in occupancy._parts(_minute(_start(day)),end):
        begin=hour.hour*60+hour.minute
        for x,y in spans:
            left=max(0,x-begin)
            right=min(b-a,y-begin)
            if right>left:
                yield a+left,a+right,hour.hour


def _meter(db,site,first,stop,plan):
    """Betriebsminuten schneiden, fehlende Intervalle als Lücken belassen."""
    bins=[[[0,0,0,0] for _ in range(24)] for _ in range(7)]
    opened=observed=people=slots=outside=over=0
    peak=instant=None
    windows=[]
    days=[]
    day=first
    while _minute(_start(day))<stop:
        incoming=op._get(db,site,"meter",day.isoformat()) or []
        cursor=0
        od=md=pd=sd=0
        for a,b,hour in _intervals(day,stop,plan):
            cell=bins[day.weekday()][hour]
            cell[0]+=b-a
            od+=b-a
            windows.append((a,b))
            while cursor<len(incoming) and incoming[cursor][1]<=a:
                cursor+=1
            j=cursor
            while j<len(incoming) and incoming[j][0]<b:
                x,y,p,c=incoming[j]
                n=min(y,b)-max(x,a)
                if n>0:
                    md+=n
                    pd+=p*n
                    sd+=c*n
                    cell[1]+=n
                    cell[2]+=p*n
                    cell[3]+=c*n
                    if p>c:
                        over+=n
                    if peak is None or p>peak:
                        peak=p
                        instant=occupancy._local(max(a,x)).isoformat(timespec="minutes")
                j+=1
        outside+=sum(max(0,min(y,stop)-x) for x,y,_,_ in incoming)-md
        days.append(dict(day=day.isoformat(),open=od,measured=md,rate=_pct(pd,sd)))
        opened+=od
        observed+=md
        people+=pd
        slots+=sd
        day+=timedelta(days=1)
    series=[[dict(open=a,measured=b,rate=_pct(c,d)) for a,b,c,d in row] for row in bins]
    return dict(open=opened,measured=observed,missing=opened-observed,outside=outside,
                peopleMinutes=people,slotMinutes=slots,coverage=_pct(observed,opened),
                rate=_pct(people,slots),peak=peak,peakAt=instant,over=over,
                average=round(people/observed,2) if observed else None,
                heat=series,days=days),windows


def _asset_events(db,site):
    codes={x["id"]:x["code"] for x in op._all(db,site,"asset")}
    journal={key:[] for key in codes.values()}
    prefix=op._key(site,"journal","")
    for key,raw in db.execute("SELECT key,value FROM meta WHERE key>=? AND key<?",
                              (prefix,prefix[:-1]+"/")):
        code=codes.get(int(key[len(prefix):].split(".")[0]))
        if code:
            ev=json.loads(raw)
            stamp=datetime.fromisoformat(ev["at"]).replace(tzinfo=TZ,fold=ev.get("fold",0))
            journal[code].append((_minute(stamp),ev["revision"],ev["status"]))
    for seq in journal.values():
        seq.sort()
    return journal


def _downtime(journal,start,end,windows,until):
    result=[]
    for code,events in journal.items():
        since=None
        periods=[]
        transfers=0
        for at,rev,status in events:
            if at>=until:
                break
            if status!="ok" and since is None:
                since=at
                transfers+=int(start<=at<until)
            elif status=="ok" and since is not None:
                if since<end and at>start:
                    periods.append((max(start,since),at))
                since=None
        if since is not None and since<end:
            periods.append((max(start,since),end))
        total=sum(b-a for a,b in periods)
        if not (total or transfers):
            continue
        cursor=0
        during=0
        for a,b in periods:
            while cursor<len(windows) and windows[cursor][1]<=a:
                cursor+=1
            pos=cursor
            while pos<len(windows) and windows[pos][0]<b:
                x,y=windows[pos]
                during+=max(0,min(b,y)-max(a,x))
                pos+=1
        result.append(dict(code=code,minutes=total,openMinutes=during,blocks=transfers))
    result.sort(key=lambda r:(-r["openMinutes"],-r["minutes"],r["code"]))
    return dict(devices=result,minutes=sum(x["minutes"] for x in result),
                openMinutes=sum(x["openMinutes"] for x in result),blocks=sum(x["blocks"] for x in result))


def _journal(db,site,begin,end):
    """Forderungsbuchungen und Zahlungen einschließlich Gegenbuchungen getrennt summieren."""
    totals=dict(charged=0,credited=0,paid=0,refunded=0,returned=0,recovered=0,unclassified=0)
    rows=db.execute("""SELECT l.code,l.amount,l.attempt_id FROM fin_ledger l
                       JOIN fin_invoices i ON l.invoice_id=i.id
                       WHERE i.site=? AND l.created>=? AND l.created<?""",
                    (site,begin,end))
    for code,amount,attempt in rows:
        if attempt is None:
            totals["charged" if amount>=0 else "credited"]+=abs(amount)
        elif code=="Zahlung":
            totals["paid"]-=amount
        elif code.startswith("Erstattung"):
            totals["refunded"]+=amount
        elif code.startswith("Rückbuchung aufgehoben"):
            totals["recovered"]-=amount
        elif code=="Rücklastschrift" or code.startswith("Rückbuchung "):
            totals["returned"]+=amount
        else:
            totals["unclassified"]+=1
    totals["billed"]=totals["charged"]-totals["credited"]
    totals["net"]=totals["paid"]+totals["recovered"]-totals["returned"]-totals["refunded"]
    return totals


def _event(item,field):
    # Bei älteren Beständen ist die doppelte Herbststunde nicht unterschieden.
    t=datetime.fromisoformat(item[field]).replace(tzinfo=TZ,fold=item.get(field+"Fold",0))
    return _minute(t)


def _mail(db,site,begin,until):
    """Eingangskohorte bis zum Stichtag, keine personenbezogenen Daten in der Ausgabe."""
    incoming=0
    assigned=[]
    closed=[]
    for msg in op._all(db,site,"mail"):
        t=_event(msg,"received")
        if not begin<=t<until:
            continue
        incoming+=1
        for field,target in (("assigned",assigned),("closed",closed)):
            if msg.get(field):
                stamp=_event(msg,field)
                if t<=stamp<until:
                    target.append(stamp-t)
    def average(values):
        return round(sum(values)/len(values)) if values else None
    return dict(incoming=incoming,assigned=len(assigned),closed=len(closed),
                unassigned=incoming-len(assigned),pending=incoming-len(closed),
                toAssignment=average(assigned),toClose=average(closed))


def _repairs(db,site,begin,until,end_day):
    """Ereignisse im Monat und offene Aufträge zum Stichtag, ohne Auftragsinhalte."""
    counts=dict(assigned=0,accepted=0,rework=0,recurring=0,cancelled=0,open=0,late=0,timely=0)
    steps=dict(assign="assigned",accept="accepted",rework="rework",fault="recurring",cancel="cancelled")
    starts,latest,finished={},{},[]
    for event in op._all(db,site,"assetlog"):
        if event.get("entry")!="repair":
            continue
        at=_minute(datetime.fromisoformat(event["at"]).replace(tzinfo=TZ,fold=event["fold"]))
        if at>=until:
            continue
        job,step=event["repairId"],event["step"]
        if step=="assign":
            starts[job]=at
        if job not in latest or event["revision"]>latest[job][0]:
            latest[job]=(event["revision"],event["state"],event["due"])
        if at<begin:
            continue
        if step in steps:
            counts[steps[step]]+=1
        if step=="accept":
            counts["timely"]+=int(event["at"][:10]<=event["due"])
            finished.append((job,at))
    for _,state,due in latest.values():
        if state not in ("accepted","cancelled"):
            counts["open"]+=1
            counts["late"]+=int(due<end_day)
    durations=[at-starts[job] for job,at in finished if job in starts and at>=starts[job]]
    counts["toAcceptance"]=round(sum(durations)/len(durations)) if durations else None
    return counts


def _report(db,ctx,first,period,events,history):
    cutoff,inclusive=period
    site=ctx["site"]
    month=first.isoformat()[:7]
    plan=_calendar(db,site,month)
    start=_start(first)
    stop=min(_minute(cutoff),_minute(_start(addmonths(first,1))))
    stop=max(_minute(start),stop)
    meter,windows=_meter(db,site,first,stop,plan)
    # Dauern bis zur letzten vollen Minute. Punktmeldungen der laufenden Minute
    # zählen schon bei pausierter Uhr, am Monatswechsel nur im neuen Monat.
    until=stop+int(inclusive)
    tech=_downtime(events,_minute(start),stop,windows,until)
    # Eine absolute Sekunde ergänzen, auch wenn dabei die Ortszeit springt.
    bound=cutoff.astimezone(timezone.utc)+timedelta(seconds=int(inclusive))
    lower,upper=_utc(start),_utc(bound)
    access=db.execute("""SELECT COUNT(*),COUNT(DISTINCT member_id) FROM access_events WHERE site=?
        AND created>=? AND created<? AND decision='granted'
        AND (door IN ('opened','open_alarm') OR resolution='used')""",(site,lower,upper)).fetchone()
    end_day=(bound-timedelta(seconds=1)).astimezone(TZ).date().isoformat()
    completed=[x for x in history if first.isoformat()<=x["date"]<=end_day
               and (not x.get("at") or _event(x,"at")<until)]
    timely=sum(x["date"]<=x["due"] for x in completed)
    out=dict(month=month,until=occupancy._local(stop).isoformat(timespec="minutes"),
             partial=stop<_minute(_start(addmonths(first,1))),hours=plan,
             entries=access[0],visitors=access[1],meter=meter,downtime=tech,
             maintenance=dict(count=len(completed),timely=timely,rate=_pct(timely,len(completed)),
                              failed=sum(x.get("result")=="failed" for x in completed)))
    if ctx["role"] in op.EDIT:
        out["repairs"]=_repairs(db,site,_minute(start),until,end_day)
    if ctx["role"] in op.MAIL:
        out["mail"]=_mail(db,site,_minute(start),until)
    if ctx["role"]=="admin":
        known=[x["costCent"] for x in completed if x.get("costCent") is not None]
        out["finance"]=dict(_journal(db,site,lower,upper),costCent=sum(known),priced=len(known))
    return out


def _periods(first,clock):
    """Volle Kalendermonate oder derselbe laufende Tagesabschnitt im Vormonat."""
    date=clock.date()
    if first>date:
        return (_start(first),False),None
    if first<date.replace(day=1):
        return (_start(addmonths(first,1)),False),(_start(first),False)
    prior=addmonths(date,-1)
    # Außerhalb des kürzeren Vormonats den ganzen Vormonat verwenden.
    if prior.day<date.day:
        return (clock,True),(_start(first),False)
    local=datetime.combine(prior,clock.time(),tzinfo=TZ)
    actual=local.astimezone(timezone.utc).astimezone(TZ)
    if actual.hour!=local.hour:
        # Für eine fehlende Uhrzeit in der Frühlingslücke endet der Vergleich
        # genau am Zeitsprung. Kein Teil der Stunde danach ist bereits vergangen.
        return (clock,True),(actual.replace(minute=0,second=0),False)
    return (clock,True),(actual,True)


def handle(db,ctx,action,d):
    ensure(ctx["role"] in op.ROLES,"Keine Berechtigung für die Betriebsanalyse.",
           code="ACCESS_DENIED",status=403)
    ensure(type(d) is dict)
    if action=="ops.hours":
        return _save_hours(db,ctx,d)
    if action in ("ops.report","ops.publishReport"):
        from . import reports
        ensure(ctx["role"]=="admin","Monatsberichte sind der Leitung vorbehalten.",
               code="ACCESS_DENIED",status=403)
        clock=berlin().replace(microsecond=0)
        first=_month(d.get("month"))
        def compute():
            return _report(db,ctx,first,_periods(first,clock)[0],_asset_events(db,ctx["site"]),
                           op._all(db,ctx["site"],"completion"))
        return reports.handle(db,ctx,action,d,clock,first,compute)
    op._fields(d,"month")
    clock=berlin().replace(microsecond=0)
    first=_month(d.get("month",clock.strftime("%Y-%m")))
    cutoff,prior=_periods(first,clock)
    journal=_asset_events(db,ctx["site"])
    history=list(op._all(db,ctx["site"],"completion"))
    current=_report(db,ctx,first,cutoff,journal,history)
    compare=None
    if prior and first.isoformat()>"1900-01-01":
        compare=_report(db,ctx,addmonths(first,-1),prior,journal,history)
    return dict(site=ctx["site"],at=clock.isoformat(timespec="minutes"),
                canEdit=ctx["role"]=="admin",current=current,previous=compare)
