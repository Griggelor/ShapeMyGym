"""Standorte gemeinsam steuern. Die vorhandene Aufgabenliste ist die einzige Quelle."""
import json
import re
from datetime import timedelta

from . import facility
from .common import SITES, audit, berlin, eligible, ensure, iso, now, one, rows
from .operations import _all, _digest, _get, _identifier, _key, _save, _text

PAGE_SIZE=12

def _team(db, site):
    return [u["login"] for u in rows(db, """SELECT login FROM users WHERE enabled=1 AND
        (site=? OR (role='admin' AND site='*')) AND role IN ('admin','service','finance')
        ORDER BY login""", (site,))]


def _locks(db, site):
    return {d["task_id"] for d in _all(db,site,"asset") if d["status"]!="ok" and d.get("task_id")}


def _stamp(t, meta, locked):
    keys=("site","id","title","owner","status","due","member_id","created")
    return _digest([[t[k] for k in keys], meta, locked])


def _details(db, site, tasks):
    locked=_locks(db,site)
    # Bei einer einzelnen Seite keine älteren Aufgabenstände laden.
    meta={v["id"]:v for v in _all(db,site,"task319")} if len(tasks)>32 else None
    for task in tasks:
        tid=task["id"]
        v=meta.get(tid,{}) if meta is not None else (_get(db,site,"task319",tid) or {})
        task.update(version319=_stamp(task,v,tid in locked),locked319=tid in locked,
                    urgent319=v.get("urgent",False))
    return tasks


def _bump(db, t, urgent):
    tid, site=t["id"], t["site"]
    old=_get(db,site,"task319",tid) or {}
    _save(db,site,"task319",tid,dict(id=tid,urgent=urgent,n=old.get("n",0)+1))


def _version(t, revision):
    ensure(t["version319"]==revision,
           "Aufgabe wurde inzwischen geändert. Bitte aktualisieren und die Zuständigkeit erneut prüfen.",
           code="DB_CONFLICT",status=409)


def _can_close(t):
    ensure(not t["locked319"],"Die Gerätestörung ist offen. Bitte zuerst im Studiobetrieb prüfen und freigeben.",
           code="DB_CONFLICT",status=409)


def local_edit(db,ctx,t,op,d):
    """Gilt auch für ältere Dialoge und über das Labor übernommene Aufgaben."""
    _details(db,ctx["site"],[t])
    if "revision" in d:
        _version(t,d["revision"])
    ensure(not t["owner"] or t["owner"]==ctx["user"] or ctx["role"]=="admin",
           "Diese Aufgabe ist schon vergeben. Bitte die zuständige Person oder die Leitung ansprechen.",
           code="ACCESS_DENIED",status=403)
    if op=="task_claim":
        ensure(t["status"]=="Offen","Diese Aufgabe ist erledigt.")
        db.execute("UPDATE tasks SET owner=? WHERE id=?",('' if t['owner'] else ctx['user'],t['id']))
    else:
        _can_close(t)
        db.execute("UPDATE tasks SET status=? WHERE id=?",('Erledigt' if t['status']=='Offen' else 'Offen',t['id']))
    _bump(db,t,t["urgent319"])


def _metrics(db,ctx,site,days):
    day=days[-1]
    result={}
    result["members"]=db.execute("SELECT COUNT(*) FROM members WHERE site=?",(site,)).fetchone()[0]
    contracts=rows(db,"SELECT * FROM contracts WHERE site=? AND status IN ('active','cancelled')",(site,))
    valid=[c for c in contracts if eligible(c,day) and c["visits"]!=0]
    result["active"]=len({c["member_id"] for c in valid})
    last=str(iso(day)+timedelta(days=29))
    result["ending"]=sum(day<=c["end"]<=last for c in contracts if c["end"])
    result.update(one(db,"""SELECT COALESCE(SUM(MAX(amount-paid-credit,0)),0) AS outstanding,
        COUNT(CASE WHEN amount>paid+credit AND due<? THEN 1 END) AS overdue,
        COUNT(CASE WHEN review!='' OR dispute=1 OR i.id IN (SELECT invoice_id FROM fin_attempts WHERE status='unknown') THEN 1 END) AS checkPayment
        FROM fin_invoices i WHERE site=?""",(day,site)))
    visits=dict(db.execute("""SELECT day,COUNT(*) FROM access_events WHERE site=? AND day BETWEEN ? AND ?
             AND decision='granted' AND (door IN ('opened','open_alarm') OR resolution='used') GROUP BY day""",(site,days[0],day)))
    trend=[visits.get(d,0) for d in days]
    result.update(today=trend[-1],week=sum(trend[-7:]),previous=sum(trend[:7]))
    result["unresolved"]=db.execute("SELECT COUNT(*) FROM access_events WHERE site=? AND pending=1",(site,)).fetchone()[0]
    result["assets"]=len(_locks(db,site))
    result["mail"]=sum(m["state"]!="closed" for m in _all(db,site,"mail"))
    if ctx.get("server315"):
        from .remote315 import summary
        result["remote"]=summary(db,dict(ctx,site=site))["open"]
    return result,trend[-7:]


def _board(db, ctx, d):
    ensure(set(d)<={"location","filter","page"},"Filter prüfen.")
    loc,mode,page=d.get("location",""),d.get("filter","open"),d.get("page",0)
    ensure(loc=="" or loc in SITES,"Standort prüfen.")
    ensure(mode in ("open","late","mine","free","closed","urgent") and type(page) is int and 0<=page<=1000000,
           "Filter oder Seitennummer prüfen.")
    clock=berlin()
    days=[str(clock.date()-timedelta(days=i)) for i in range(13,-1,-1)]
    day=days[-1]
    sites,totals,display=[],{},[]
    for site in SITES:
        v,trend=_metrics(db,ctx,site,days)
        v.update(tasks=0,late=0,urgent=0,free=0)
        team=_team(db,site)
        # Für die Zähler reichen vier Felder. Weder Titel noch Versionsdaten
        # abgeschlossener Aufgaben werden für die offene Liste benötigt.
        members=set(team)
        for tid,due,owner,extra in db.execute("""SELECT t.id,t.due,t.owner,m.value FROM tasks t
                LEFT JOIN meta m ON m.key=(? || t.id)
                WHERE t.site=? AND t.status='Offen'""",(_key(site,"task319",""),site)):
            late=due<day
            free=owner not in members
            urgent=bool(extra and json.loads(extra)["urgent"])
            v["tasks"]+=1
            v["late"]+=late
            v["urgent"]+=urgent
            v["free"]+=free
            if (not loc or site==loc) and (mode=="open" or mode=="late" and late or mode=="free" and free
                or mode=="mine" and owner==ctx["user"] or mode=="urgent" and urgent):
                display.append((not urgent,due,tid))
        for k,n in v.items():
            totals[k]=totals.get(k,0)+n
        sites.append(dict(site=site,label=facility.get(db,site)["profile"]["label"],values=v,team=team,trend=trend))
    if mode=="closed":
        args=(loc,loc) if loc else SITES
        where="FROM tasks WHERE site IN (?,?) AND status='Erledigt'"
        count=db.execute("SELECT COUNT(*) "+where,args).fetchone()[0]
    else:
        count=len(display)
    page=min(page,max(0,(count-1)//PAGE_SIZE))
    offset=PAGE_SIZE*page
    if mode=="closed":
        result=rows(db,"SELECT * "+where+" ORDER BY id DESC LIMIT ? OFFSET ?",(*args,PAGE_SIZE,offset))
    else:
        display.sort()
        result=[one(db,"SELECT * FROM tasks WHERE id=?",(tid,)) for _,_,tid in display[offset:offset+PAGE_SIZE]]
    for site in SITES:
        _details(db,site,[t for t in result if t["site"]==site])
    for task in result:
        for key in ("member_id","created"):
            del task[key]
    return dict(sites=sites,totals=totals,days=days[-7:],time=clock.strftime("%H:%M"),
                tasks=result,page=page,count=count)


def handle(db,ctx,op,d):
    ensure(ctx.get("role")=="admin" and ctx.get("site") in SITES and one(db,
           "SELECT 1 FROM users WHERE login=? AND enabled=1 AND role='admin' AND site='*'",(ctx["user"],)),
           "Beide Standorte sind nur für die übergreifende Leitung freigegeben.",code="ACCESS_DENIED",status=403)
    if op=="leitung.board":
        return _board(db,ctx,d)
    new=op=="leitung.create"
    keys={"location","owner","due","urgent","request_id"}|({"title"} if new else {"id","revision","status"})
    ensure((new or op=="leitung.update") and set(d)==keys,"Bitte alle Aufgabenfelder prüfen und erneut senden.")
    site,rid=d["location"],d["request_id"]
    ensure(site in SITES and isinstance(rid,str) and re.fullmatch(r"[a-zA-Z0-9_-]{12,72}",rid),
           "Standort und Vorgangskennung prüfen.")
    signature=_digest([op,d,ctx["user"]])
    receipt=_get(db,"all","taskReceipt319",rid)
    if receipt:
        ensure(receipt["signature"]==signature,"Diese Vorgangskennung wurde bereits verwendet. Bitte aktualisieren.",
               code="DB_CONFLICT",status=409)
        return dict(id=receipt["id"],repeat=True)
    owner,urgent=d["owner"],d["urgent"]
    ensure(type(urgent) is bool and (owner=="" or owner in _team(db,site)),
           "Nur aktive Konten mit Aufgabenrechten am Zielstandort auswählen.")
    due=str(iso(d["due"]))
    if new:
        ensure(isinstance(d["title"],str),"Anliegen als Text eingeben.")
        title=_text(d["title"],200)
        tid=db.execute("INSERT INTO tasks(site,title,owner,due,created) VALUES(?,?,?,?,?)",
                       (site,title,owner,due,now())).lastrowid
        t=dict(id=tid,site=site)
        action="Aufgabe angelegt"
    else:
        tid=_identifier(d["id"])
        status=d["status"]
        t=one(db,"SELECT * FROM tasks WHERE id=? AND site=?",(tid,site))
        ensure(t and status in ("Offen","Erledigt"),"Bitte Aufgabe und Zielstandort erneut prüfen.")
        _details(db,site,[t])
        _version(t,d["revision"])
        if status!=t["status"]:
            _can_close(t)
        db.execute("UPDATE tasks SET due=?,owner=?,status=? WHERE id=? AND site=?",(due,owner,status,tid,site))
        action="Aufgabe "+("aktualisiert" if t["status"]==status else "erledigt" if status=="Erledigt" else "wieder geöffnet")
    _bump(db,t,urgent)
    _save(db,"all","taskReceipt319",rid,dict(id=tid,signature=signature))
    audit(db,dict(ctx,site=site),action,"A-"+str(tid))
    return dict(id=tid,repeat=False)
