"""Vorschau und einzelne Seiten derselben standortgebundenen Aufgabenliste."""
import json
import re

from . import leitung319
from .common import SITES, ensure, one, rows, today
from .operations import _key


PAGE_SIZE = 20
PREVIEW = 5
FILTERS = ("all", "open", "late", "mine", "free", "urgent", "closed")


def _counts(db, site, day):
    return one(db, """SELECT COUNT(*) AS total,
        COUNT(CASE WHEN status='Offen' THEN 1 END) AS open,
        COUNT(CASE WHEN status='Offen' AND due<=? THEN 1 END) AS due
        FROM tasks WHERE site=?""", (day,site))


def preview(db, site, day):
    counts = _counts(db, site, day)
    tasks = rows(db, """SELECT * FROM tasks WHERE site=? AND status='Offen'
                        ORDER BY due,id LIMIT ?""", (site,PREVIEW))
    counts.update(shown=len(tasks), partial=len(tasks)<counts["total"])
    return dict(taskSummary321=counts, tasks=leitung319._details(db,site,tasks))


def _where(db, ctx, day, mode, query):
    parts = ["t.site=?"]
    args = [ctx["site"]]
    if mode != "all":
        parts.append("t.status=?")
        args.append("Erledigt" if mode == "closed" else "Offen")
    if mode == "late":
        parts.append("t.due<?")
        args.append(day)
    elif mode == "mine":
        parts.append("t.owner=?")
        args.append(ctx["user"])
    elif mode == "free":
        # Wie im Leitungsboard zählen deaktivierte Zuständige hier mit.
        parts.append("""NOT EXISTS (SELECT 1 FROM users u WHERE u.login=t.owner AND u.enabled=1
            AND (u.site=t.site OR (u.role='admin' AND u.site='*'))
            AND u.role IN ('admin','service','finance'))""")
    elif mode == "urgent":
        # Auch ohne SQLite-JSON-Erweiterung auf älteren lokalen Laufzeiten.
        db.create_function("task_urgent321",1,lambda raw: bool(json.loads(raw).get("urgent")))
        parts.append("EXISTS (SELECT 1 FROM meta m WHERE m.key=(? || t.id) AND task_urgent321(m.value))")
        args.append(_key(ctx["site"],"task319",""))
    if query:
        # LIKE ist in SQLite nur für ASCII unabhängig von Groß-/Kleinschreibung.
        needle = query.casefold()
        db.create_function("task_contains321",2,lambda title,owner:
                           needle in (title or "").casefold() or needle in (owner or "").casefold())
        parts.append("task_contains321(t.title,t.owner)")
    return " FROM tasks t WHERE " + " AND ".join(parts), args


def page(db, ctx, data):
    site = ctx["site"]
    ensure(ctx["role"] in ("admin","service","finance") and site in SITES,
           "Die Aufgabenliste ist nur für Leitung, Service und Finanzen freigegeben.",
           code="ACCESS_DENIED",status=403)
    mode, number, query = data.get("filter","all"), data.get("page",0), data.get("query","")
    ensure(set(data)<={"filter","page","query","focusId"} and mode in FILTERS and
           type(number) is int and 0<=number<=1_000_000,
           "Bitte den Aufgabenfilter und die Seitennummer prüfen.")
    ensure(isinstance(query,str) and len(query)<=100 and not re.search(r"[\x00-\x1f\x7f\ud800-\udfff]",query),
           "Für die Aufgabensuche bis zu 100 Zeichen in einer Zeile eingeben.")
    query = query.strip()
    day = today()
    counts = _counts(db, site, day)
    where, args = _where(db, ctx, day, mode, query)
    if not query and mode in ("all","open"):
        count = counts["total" if mode=="all" else "open"]
    else:
        count = db.execute("SELECT COUNT(*)"+where,args).fetchone()[0]
    order = " ORDER BY (t.status='Offen') DESC,t.due,t.id" if mode=="all" else " ORDER BY t.due,t.id"
    if "focusId" in data:
        # Kalendereinträge, Postfach und Gerätebuch verweisen auf eine konkrete
        # Aufgabe. Position und Zielseite immer im selben Standortstand ermitteln.
        focus = data["focusId"]
        ensure(type(focus) is int and 0<focus<2**53 and mode=="all" and not query and number==0,
               "Für den Direktsprung die Aufgabe ohne weitere Filter öffnen.")
        target = one(db,"SELECT n FROM (SELECT t.id,ROW_NUMBER() OVER ("+order+") AS n"+
                     where+") WHERE id=?",(*args,focus))
        if target:
            number = (target["n"]-1)//PAGE_SIZE
    number = min(number,max(0,(count-1)//PAGE_SIZE))
    tasks = rows(db,"SELECT t.*"+where+order+" LIMIT ? OFFSET ?", (*args,PAGE_SIZE,number*PAGE_SIZE))
    return dict(site=site, today=day, summary=counts, filter=mode, query=query,
                page=number, pageSize=PAGE_SIZE, count=count, tasks=leitung319._details(db,site,tasks))
