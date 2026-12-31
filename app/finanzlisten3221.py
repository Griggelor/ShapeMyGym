"""Lesevertrag 1 der Finanzverwaltung. Summen und Detailseite im selben Lesestand."""
import hashlib
import json
import re

from . import finance
from .common import ensure, one, rows, strict_json, today

LIMIT = 25
FIELDS = {
    "summary": set(), "bills": {"filter","offset"}, "payments": {"offset"},
    "dunning": {"offset","invoice","holdOffset","pilot"}, "mandates": set(),
    "invoice": {"invoice","offset"}, "member": {"member","offset"},
}
ATTEMPT = "a.id,a.invoice_id,a.method,a.amount,a.status,a.fee,a.created,a.updated,a.request_id"
ATTEMPTS = " FROM fin_attempts a JOIN fin_invoices i ON i.id=a.invoice_id WHERE i.site=?"
MESSAGES = " FROM fin_mail m JOIN fin_invoices i ON i.id=m.invoice_id WHERE i.site=?"


def _check(d):
    ensure(type(d) is dict and type(d.get("version")) is int and d["version"]==1,
           "Version der Finanzansicht prüfen.")
    kind=d.get("kind")
    ensure(type(kind) is str and kind in FIELDS,"Finanzansicht oder Auswahl prüfen.")
    allowed=FIELDS[kind]|{"kind","version"}
    if "offset" in allowed:
        allowed.add("snapshot")
    ensure(set(d)<=allowed,"Finanzansicht oder Auswahl prüfen.")
    if "snapshot" in d:
        token=d["snapshot"]
        ensure(type(token) is str and (token=="" or re.fullmatch("[0-9a-f]{64}",token)),
               "Vergleichsstand der Finanzliste prüfen.")
        ensure(token or not (d.get("offset") or d.get("holdOffset")),
               "Eine neue Finanzliste beginnt auf Seite eins.")
    for key in ("invoice","member","pilot"):
        if key in d or kind==key:
            ensure(type(d.get(key)) is int and 0<d[key]<2**53,"Zuordnung prüfen.")
    for key in ("offset","holdOffset"):
        n=d.get(key,0)
        ensure(type(n) is int and 0<=n<=10**9 and n%LIMIT==0,"Seitenanfang prüfen.")
    ensure(d.get("filter","alle") in ("alle","offen","prüfen"),"Belegfilter prüfen.")
    return kind


def _snapshot(db,site,d,result):
    """Im selben Lesestand wie Summen und Zeilen. Keine offene Transaktion zwischen Anfragen."""
    selection={k:v for k,v in d.items() if k not in ("offset","holdOffset","snapshot")}
    if d["kind"]=="bills":selection.setdefault("filter","alle")
    encode=json.JSONEncoder(ensure_ascii=False,sort_keys=True,separators=(",",":")).encode
    digest=hashlib.sha256(encode([site,selection,result["today"],result["rules"]]).encode())
    # Alle Seiten einschließlich unsichtbarer Einträge prüfen. Zähler und Beträge
    # allein erkennen weder einen Widerspruch noch zwei gegenläufige Buchungen.
    def include(sql,args=(site,)):
        digest.update(b"\n")
        for row in db.execute(sql,args):
            digest.update(encode(tuple(row)).encode())

    include("SELECT * FROM fin_invoices WHERE site=? ORDER BY id")
    include("SELECT a.*"+ATTEMPTS+" ORDER BY a.id")
    include("SELECT m.*"+MESSAGES+" ORDER BY m.id")
    include("""SELECT i.id,m.value FROM fin_invoices i JOIN meta m ON m.key=?||i.id
           WHERE i.site=? ORDER BY i.id""",(finance.HOLD,site))
    include("""SELECT a.id,k.value!='',m.value FROM fin_attempts a JOIN fin_invoices i ON i.id=a.invoice_id
           JOIN meta k ON k.key='mollie.id.'||a.id LEFT JOIN meta m ON m.key='mollie.corrections.'||a.id
           WHERE i.site=? ORDER BY a.id""")
    include("""SELECT c.id,c.member_id,c.tariff_name,c.kind,c.price,c.start,c.end,c.status,c.pause_from,c.pause_to,
                  p.holder,p.payer FROM contracts c LEFT JOIN participants p ON p.contract_id=c.id
           WHERE c.site=? ORDER BY c.id""")
    include("""SELECT m.* FROM fin_mandates m JOIN contracts c ON c.id=m.contract_id
           WHERE c.site=? ORDER BY m.id""")
    include("SELECT id,name FROM members WHERE site=? ORDER BY id")
    for family in ("parteien","pausen"):
        prefix=f"vertrag.v1.{family}.{site}."
        include("SELECT key,value FROM meta WHERE key>=? AND key<? ORDER BY key",
                (prefix,prefix[:-1]+"/"))
    return digest.hexdigest()


def _summary(db,site):
    result=one(db,"""SELECT COALESCE(SUM(MAX(0,amount-paid-credit)),0) AS open,
        COUNT(CASE WHEN amount>paid+credit AND due<? THEN 1 END) AS overdue,
        COALESCE(SUM(paid),0) AS paid,COALESCE(SUM(MAX(0,paid+credit-amount)),0) AS refund
        FROM fin_invoices WHERE site=?""",(today(),site))
    result.update(one(db,"""SELECT COALESCE(SUM(a.fee),0) AS fees,
        COALESCE(SUM(CASE WHEN a.status='paid' AND a.method='paypal' THEN a.amount END),0) AS paypal,
        COALESCE(SUM(CASE WHEN a.status='paid' AND a.method IN ('cash','transfer') THEN a.amount END),0) AS manual,
        COALESCE(SUM(CASE WHEN a.status='paid' AND a.method NOT IN ('cash','transfer','paypal')
            THEN a.amount END),0) AS provider"""+ATTEMPTS,(site,)))
    result["drafts"]=one(db,"SELECT COUNT(*) AS n"+MESSAGES+" AND m.status='entwurf'",(site,))["n"]
    return result


def _slice(db,page,select,source,args,order,offset):
    n=one(db,"SELECT COUNT(*) AS n"+source,args)["n"]
    pos=min(offset,max(0,n-1)//LIMIT*LIMIT)
    page.update(total=n,offset=pos,limit=LIMIT)
    return rows(db,"SELECT "+select+source+" ORDER BY "+order+" LIMIT ? OFFSET ?",(*args,LIMIT,pos))


def _enrich(db,site,items,attempts):
    for a in attempts:
        ref=a.pop("request_id")
        if a["method"] in finance.MANUAL:
            a["reference"]=ref.split(":")[-1] if ref else ""
    if not items:return
    ids=tuple(i["id"] for i in items)
    slots="("+",".join("?" for _ in ids)+")"
    holds={iid:strict_json(val) for iid,val in db.execute(
        """SELECT i.id,m.value FROM fin_invoices i JOIN meta m ON m.key=?||i.id
           WHERE i.site=? AND i.paid+i.credit<i.amount AND i.id IN """+slots,(finance.HOLD,site,*ids))}
    contracts={r["id"]:r for r in rows(db,"SELECT id,tariff_name FROM contracts WHERE site=? AND id IN "
        "(SELECT contract_id FROM fin_invoices WHERE id IN "+slots+")",(site,*ids))}
    mandates={r["contract_id"]:r for r in rows(db,"SELECT * FROM fin_mandates WHERE revoked='' AND contract_id IN "
        "(SELECT contract_id FROM fin_invoices WHERE id IN "+slots+")",ids)}
    inflight={r[0] for r in db.execute("SELECT invoice_id FROM fin_attempts WHERE status IN ('pending','unknown') "
                                      "AND invoice_id IN "+slots,ids)}
    upcoming=dict(db.execute("SELECT invoice_id,planned FROM fin_mail WHERE status='angekündigt' AND invoice_id IN "
                             +slots+" ORDER BY id DESC",ids))
    finance.decorate(db,items,contracts,mandates,upcoming,inflight,holds)


def view(db,ctx,d):
    ensure(ctx["role"] in finance.STAFF,"Finanzlisten sind der Studioleitung und der Finanzrolle vorbehalten.",
           code="ACCESS_DENIED",status=403)
    kind=_check(d)
    site=ctx["site"]
    if kind=="member":
        ensure(ctx["role"]=="admin","Mitgliedskonto nur für die Leitung.",code="ACCESS_DENIED",status=403)
    page=dict(version=1,kind=kind,site=site)
    result=dict(page=page,summary=_summary(db,site),today=today(),rules=finance.rules(db,site),
                invoices=[],attempts=[],messages=[],mandates=[],plan=[])
    if kind=="summary":return result
    if "snapshot" in d:
        token=_snapshot(db,site,d,result)
        changed=d["snapshot"] not in ("",token)
        page.update(snapshot=token,changed=changed)
        if changed:
            d=dict(d,offset=0,holdOffset=0)
    offset=d.get("offset",0)
    args=(site,)
    if kind in ("bills","member"):
        source=" FROM fin_invoices i WHERE i.site=?"
        if kind=="member":
            source+=" AND i.member_id=?"
            args+=(d["member"],)
            ensure(one(db,"SELECT id FROM members WHERE site=? AND id=?",args),"Mitglied nicht verfügbar.")
        elif d.get("filter")=="offen":
            source+=" AND i.amount>i.paid+i.credit"
        elif d.get("filter")=="prüfen":
            source+=""" AND (i.review!='' OR i.dispute OR EXISTS(SELECT 1 FROM fin_attempts a
                WHERE a.invoice_id=i.id AND a.status IN ('pending','unknown')) OR
                (i.amount>i.paid+i.credit AND EXISTS(SELECT 1 FROM meta WHERE key=?||i.id)))"""
            args+=(finance.HOLD,)
        result["invoices"]=_slice(db,page,"i.*",source,args,"i.due DESC,i.id DESC",offset)
    if kind in ("payments","invoice"):
        source=ATTEMPTS
        if kind=="invoice":
            args+=(d["invoice"],)
            item=one(db,"SELECT * FROM fin_invoices WHERE site=? AND id=?",args)
            ensure(item,"Beleg nicht verfügbar. Bitte die Liste aktualisieren.")
            result["invoices"]=[item]
            source+=" AND i.id=?"
        attempts=_slice(db,page,ATTEMPT,source,args,"a.id DESC",offset)
        result["attempts"]=attempts
        if kind=="payments" and attempts:
            ids=tuple({a["invoice_id"] for a in attempts})
            result["invoices"]=rows(db,"SELECT * FROM fin_invoices WHERE site=? AND id IN ("
                +",".join("?" for _ in ids)+") ORDER BY id DESC",(site,*ids))
    if kind=="dunning":
        source=MESSAGES
        if "invoice" in d:
            source+=" AND i.id=?"
            args+=(d["invoice"],)
        else:
            holds=rows(db,"""SELECT i.id,m.value FROM fin_invoices i JOIN meta m ON m.key=?||i.id
                WHERE i.site=? AND i.amount>i.paid+i.credit""",(finance.HOLD,site))
            ranked=sorted((strict_json(r["value"])["until"],r["id"]) for r in holds)
            start=min(d.get("holdOffset",0),max(0,len(ranked)-1)//LIMIT*LIMIT)
            page["holds"]=dict(offset=start,total=len(ranked),limit=LIMIT,
                               due=sum(date<=today() for date,_ in ranked))
            ids=tuple(k for _,k in ranked[start:start+LIMIT])
            if ids:
                result["invoices"]=rows(db,"SELECT * FROM fin_invoices WHERE site=? AND id IN ("
                    +",".join("?" for _ in ids)+") ORDER BY id",(site,*ids))
        order="m.id DESC"
        if "pilot" in d:
            # Nur die geprüfte ganzzahlige Laborreferenz beeinflusst die Sortierung.
            order=f"(m.invoice_id={d['pilot']}) DESC,"+order
        result["messages"]=_slice(db,page,"m.*",source,args,order,offset)
    if kind in ("mandates","member"):
        clause="site=?"+(" AND member_id=?" if kind=="member" else "")
        contracts=rows(db,"SELECT * FROM contracts WHERE "+clause,args)
        target=rows(db,"SELECT * FROM fin_mandates WHERE contract_id IN (SELECT id FROM contracts WHERE "
                    +clause+") ORDER BY id DESC",args)
        if kind=="mandates":result["mandates"]=target
        present=set(tuple(r) for r in db.execute("SELECT contract_id,period FROM fin_invoices WHERE "+clause,args))
        result["plan"]=finance.forecast(db,contracts,present,{r["contract_id"] for r in target if not r["revoked"]})
        if kind=="member":result["plan"]=result["plan"][:5]
    _enrich(db,site,result["invoices"],result["attempts"])
    return result
