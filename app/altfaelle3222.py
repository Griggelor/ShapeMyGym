"""Historische Abschlüsse fachlich prüfen. Keine Änderung der ursprünglichen Referenz."""
from collections import defaultdict
from datetime import date, datetime, timedelta
import json
import re
import sqlite3

from .common import SITES, TZ, audit, ensure, now, strict_json, today
from .parteien321 import authorize
from .storage3223 import CASES as PREFIX
from .vertrag319 import revision

ACTION = "Altfall bearbeitet"
BROKEN = "Der Klärverlauf ist unvollständig. Bitte die Sicherung und das Journal prüfen."
STALE = "Der Fall hat sich geändert. Bitte erneut öffnen und die Unterlagen prüfen."
PAGE = 15
FIELDS = set("site contract version action owner due actor at basis request payload document invoice".split())


def _digest(value):
    return isinstance(value, str) and bool(re.fullmatch("[a-f0-9]{64}",value))


def legacy(request, raw):
    if not isinstance(request,str) or not request.strip():
        return False
    try:
        return not _digest(strict_json(raw) if isinstance(raw,str) else None)
    except ValueError:
        return True


def _valid_date(value, start):
    try:
        day = date.fromisoformat(value)
        return day.isoformat()==value and 0 <= (day-start).days <= 365
    except (ValueError,TypeError):
        return False


def _check(ok):
    ensure(ok,BROKEN,code="DB_CONFLICT",status=409)


def _note(e):
    return f"V-{e['contract']} · {e['version']} · {revision(e)}"


def _id(value):
    return type(value) is int and 0 < value < 2**63


def verify_history(db):
    """Prüft auch entfernte Einträge gegen das Journal. Funktioniert mit Archivverbindungen."""
    entries,history = {},defaultdict(list)
    for key,raw in db.execute("SELECT key,value FROM meta WHERE key GLOB ?",(PREFIX+'*',)):
        try:
            e = strict_json(raw)
            _check(type(e) is dict and e.keys()==FIELDS and e['site'] in SITES
                   and all(_digest(e[k]) for k in ('basis','request','payload'))
                   and key==PREFIX+e['site']+'.'+e['request']
                   and all(_id(e[k]) for k in ('contract','version'))
                   and all(isinstance(e[k],str) and e[k].strip() for k in ('actor','owner','at'))
                   and e['action'] in ('assign','defer','close','reopen'))
            day = datetime.fromisoformat(e['at']).astimezone(TZ).date()
            _check(e['at'].endswith('Z') and len(e['at'])==20)
            if e['action']=='close':
                _check(e['due']=='' and _id(e['document']) and (e['invoice'] is None or _id(e['invoice'])))
            else:
                _check(e['document'] is None and e['invoice'] is None and _valid_date(e['due'],day))
            entries[_note(e)] = e
        except (ValueError,TypeError,KeyError,OverflowError):
            _check(False)
    contracts = dict(db.execute("SELECT id,site FROM contracts")) if entries else {}
    for site,actor,note in db.execute("SELECT site,actor,detail FROM audit WHERE action=? ORDER BY id",(ACTION,)):
        e = entries.pop(note,None)
        _check(e and e['actor']==actor and e['site']==site==contracts.get(e['contract']))
        chain = history[site,e['contract']]
        prev = chain[-1] if chain else None
        _check(e['version']==len(chain)+1)
        closed = prev and prev['action']=='close' and prev['basis']==e['basis']
        _check(bool(closed)==(e['action']=='reopen'))
        if e['action'] in ('close','defer'):
            _check(prev and prev['owner']==e['owner']==actor)
        chain.append(e)
    _check(not entries)
    return history


# Anhand der vorliegenden Unterlagen neu bewerten, auch beim Rückspiel ohne laufenden Dienst.
_QUERY = """SELECT c.id,c.member_id,c.start,c.tariff_id,c.tariff_name,c.price,c.fee,c.request_id,
    c.kind,c.created,c.terms,c.original_price,c.discount,m.name,p.holder,p.payer,x.value proof,
    d.id document,d.body,d.member_id dm,d.created issued,g.copies,
    i.id invoice,i.member_id im,i.amount,i.period,i.review,i.dispute,i.paid,i.credit,i.version,
    EXISTS(SELECT 1 FROM fin_attempts a WHERE a.invoice_id=i.id AND a.status IN ('unknown','pending')) busy,
    j.balance,j.charge
    FROM contracts c LEFT JOIN members m ON m.id=c.member_id AND m.site=c.site
    LEFT JOIN participants p ON p.contract_id=c.id
    LEFT JOIN meta x ON x.key='vertrag.v1.abschluss.'||c.id
    LEFT JOIN (SELECT contract_id,MIN(id) first,COUNT(*) copies FROM docs
               WHERE kind='Abschluss' AND site=?1 GROUP BY contract_id) g ON g.contract_id=c.id
    LEFT JOIN docs d ON d.id=g.first
    LEFT JOIN fin_invoices i ON i.contract_id=c.id AND i.site=c.site AND i.initial=1
    LEFT JOIN (SELECT l.invoice_id,SUM(l.amount) balance,
               SUM(CASE WHEN l.code='Erstbeitrag' AND l.amount=f.amount THEN 1 ELSE 0 END) charge
               FROM fin_ledger l JOIN fin_invoices f ON f.id=l.invoice_id
               WHERE f.site=?1 AND f.initial=1 GROUP BY l.invoice_id) j ON j.invoice_id=i.id
    WHERE c.site=?1 AND c.request_id IS NOT NULL"""


def _errors(r):
    errors = []
    if not all(isinstance(r[k],str) and r[k].strip() for k in ('name','holder','payer')):
        errors.append("Mitglied oder Vertragsparteien unvollständig.")
    if r['proof'] is not None:
        errors.append("Der gespeicherte technische Nachweis ist fehlerhaft. Bestand prüfen.")
    if r['copies']!=1 or r['dm']!=r['member_id'] or not isinstance(r['body'],str) or not r['body'].strip():
        errors.append("Ein eindeutiges Abschlussdokument zum Mitglied fehlt.")
    if not all(type(r[k]) is int and r[k]>=0 for k in ('fee','price')):
        errors.append("Vertragsbetrag prüfen.")
    elif r['price']+r['fee'] or r['invoice'] is not None:
        if (r['im']!=r['member_id'] or r['amount']!=r['price']+r['fee']
                or r['period']!=r['start'] or r['charge']!=1 or not r['amount']
                or r['balance']!=r['amount']-r['paid']-r['credit']):
            errors.append("Erstbeleg, Vertragsbetrag und Journal stimmen nicht überein.")
        if r['busy'] or r['review'] or r['dispute']:
            errors.append("Offene Zahlung oder Belegprüfung zuerst im Finanzbereich klären.")
    return errors


def _cases(db,site,history,cid=None,poll=lambda:None):
    cur = db.cursor()
    cur.row_factory = sqlite3.Row
    sql,args = (_QUERY,(site,)) if cid is None else (_QUERY+" AND c.id=?2",(site,cid))
    for row in cur.execute(sql,args):
        poll()
        if not legacy(row['request_id'],row['proof']):
            continue
        r = dict(row)
        key = r['id']
        chain = history.get((site,key),[])
        last = chain[-1] if chain else {}
        errors = _errors(r)
        basis = revision([site,r])
        done = last.get('action')=='close' and not errors and last['basis']==basis and all(
            last[k]==r[k] for k in ('document','invoice'))
        yield dict(contract=key,owner=last.get('owner',''),due=last.get('due',''),version=len(chain),
                   done=done,changed=bool(last and last['basis']!=basis),basis=basis,errors=errors,
                   history=chain,data=r)


def reviewed(db,site,poll):
    history = verify_history(db)
    if not any(loc==site and chain[-1]['action']=='close' for (loc,_),chain in history.items()):
        return 0
    return sum(c['done'] for c in _cases(db,site,history,poll=poll))


def _public(case):
    return {k:case[k] for k in ('contract','owner','due','version','done','changed')}


def _list(db,site,history,data):
    status = data.get('status','open')
    page = data.get('page',1)
    ensure(data.keys() <= {'status','page','snapshot'} and status in ('open','due','done','all') and _id(page)
           and ('snapshot' not in data or _digest(data['snapshot'])))
    day = today()
    items = []
    counts = dict(open=0,due=0,done=0,all=0)
    for case in _cases(db,site,history):
        item = _public(case)
        item['urgent'] = not item['done'] and (not item['due'] or item['due']<=day)
        item['blocked'] = bool(case['errors'])
        flags = ('all','done' if item['done'] else 'open') + (('due',) if item['urgent'] else ())
        for flag in flags:
            counts[flag] += 1
        if status in flags:
            items.append(item)
    items.sort(key=lambda i:(i['done'],i['due'],i['contract']))
    snapshot = revision([site,status,counts,items])
    ensure(data.get('snapshot',snapshot)==snapshot,
           "Die Fallliste hat sich geändert. Bitte ab Seite 1 neu prüfen.", status=409)
    pages = max(1,(len(items)+PAGE-1)//PAGE)
    page = min(page,pages)
    return dict(site=site,counts=counts,page=page,pages=pages,status=status,snapshot=snapshot,
                items=items[(page-1)*PAGE:page*PAGE])


def _detail(case,owners,user):
    r = case['data']
    fields = 'name start tariff_name price fee holder payer document body issued invoice amount period paid credit'
    detail = {k:r[k] for k in fields.split()}
    if r['dm']!=r['member_id']:
        detail.update(document=None,body=None,issued=None)
    if r['im']!=r['member_id']:
        detail.update(invoice=None,amount=None,period=None,paid=None,credit=None)
    day = date.fromisoformat(today())
    return dict(_public(case),revision=revision([case['basis'],case['version']]),errors=case['errors'],
                evidence=detail,owners=owners,user=user,today=str(day),limit=str(day+timedelta(days=365)),
                history=[{k:e[k] for k in ('at','action','owner','due','actor','version')}
                         for e in reversed(case['history'])])


def _receipt(e,replay):
    return dict(contract=e['contract'],version=e['version'],action=e['action'],replay=replay)


def handle(db,ctx,op,d):
    authorize(db,ctx)
    site,user = ctx['site'],ctx['user']
    history = verify_history(db)
    if op=='vertrag.legacyList':
        return _list(db,site,history,d)
    cid = d.get('contract')
    ensure(_id(cid))
    write = op=='vertrag.legacySave'
    if write:
        act = d.get('action')
        fields = {'document','invoice','confirmed'} if act=='close' else {'owner','due'}
        ensure(act in ('assign','defer','close','reopen') and
               d.keys()==fields|{'action','contract','revision','request_id'} and _digest(d['revision']) and
               isinstance(d['request_id'],str) and re.fullmatch('[a-zA-Z0-9_-]{12,96}',d['request_id']))
        request = revision([site,d['request_id']])
        payload = revision([user,d])
        key = PREFIX+site+'.'+request
        previous = db.execute("SELECT value FROM meta WHERE key=?",(key,)).fetchone()
        if previous:
            prior = strict_json(previous[0])
            ensure(prior['payload']==payload,STALE,code="DB_CONFLICT",status=409)
            return _receipt(prior,True)
    else:
        ensure(op=='vertrag.legacyDetail' and d.keys()=={'contract'})
    case = next(_cases(db,site,history,cid),None)
    ensure(case is not None,"Dieser Altfall ist hier nicht verfügbar.",code="DB_CONFLICT",status=409)
    owners = [x[0] for x in db.execute("""SELECT login FROM users WHERE role='admin' AND enabled=1
                                         AND site IN ('*',?) ORDER BY login""",(site,))]
    if not write:
        return _detail(case,owners,user)
    ensure(revision([case['basis'],case['version']])==d['revision'] and case['done']==(act=='reopen'),
           STALE,code="DB_CONFLICT",status=409)
    if act in ('close','defer'):
        ensure(case['owner']==user,"Nur die zuständige Leitung darf das erledigen.",code="ACCESS_DENIED",status=403)
    at = now()
    e = dict(site=site,contract=cid,version=case['version']+1,action=act,actor=user,at=at,
             request=request,payload=payload,basis=case['basis'],owner=user,due='',document=None,invoice=None)
    if act=='close':
        r = case['data']
        ensure(not case['errors'] and d['confirmed'] is True and _id(d['document']) and
               (d['invoice'] is None or _id(d['invoice'])) and
               (d['document'],d['invoice'])==(r['document'],r['invoice']),
               "Unterlagen und Erstbeleg prüfen und die Zuordnung bestätigen.")
        e.update(document=d['document'],invoice=d['invoice'])
    else:
        ensure(d['owner'] in owners and (act!='defer' or d['owner']==user),
               "Bitte eine aktive Leitung dieses Studios wählen.")
        ensure(_valid_date(d['due'],datetime.fromisoformat(at).astimezone(TZ).date()),
               "Wiedervorlage ab heute innerhalb der nächsten 365 Tage wählen.")
        e.update(owner=d['owner'],due=d['due'])
    db.execute("INSERT INTO meta(key,value) VALUES(?,?)",(key,json.dumps(e,sort_keys=True)))
    audit(db,ctx,ACTION,_note(e))
    return _receipt(e,False)
