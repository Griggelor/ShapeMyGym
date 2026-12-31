"""Private Beiträge, lokales Nebenbuch, Zahlungs- und Mahnsimulation.

Jeder Aufruf läuft in der Schreibtransaktion des Anwendungsdienstes.
Keine externe Kommunikation, keine Bankdaten, keine Adressaten.
"""
import csv
import io
import secrets
import re
from datetime import date, timedelta

from . import providers
from .common import now, today, ensure, audit, rows, one, eligible, addmonths, strict_json

STAFF = ('admin', 'finance')
SUB = ('monthly', 'flex', 'u18')
METHODS = {'paypal': 'PayPal', 'card': 'Kreditkarte', 'sepa': 'SEPA'}
MANUAL = {'cash': 'Bar', 'transfer': 'Überweisung'}
HOLD = 'finanz319.hold.'
RESULTS = ('pending', 'unknown', 'paid', 'failed', 'returned', 'refunded')
SQL = (
    """CREATE TABLE IF NOT EXISTS fin_invoices (
    id INTEGER PRIMARY KEY, site TEXT NOT NULL, member_id INTEGER REFERENCES members(id),
    contract_id INTEGER NOT NULL REFERENCES contracts(id), period TEXT NOT NULL, initial INTEGER NOT NULL,
    due TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount>0), paid INTEGER NOT NULL DEFAULT 0 CHECK(paid>=0),
    credit INTEGER NOT NULL DEFAULT 0 CHECK(credit>=0 AND credit<=amount),
    stage INTEGER DEFAULT 0, dispute INTEGER DEFAULT 0, review TEXT DEFAULT '',
    version INTEGER DEFAULT 1, created TEXT NOT NULL, UNIQUE(contract_id,period))""",
    "CREATE UNIQUE INDEX IF NOT EXISTS fin_initial ON fin_invoices(contract_id) WHERE initial=1",
    "CREATE INDEX IF NOT EXISTS fin_by_site ON fin_invoices(site,member_id)",
    """CREATE TABLE IF NOT EXISTS fin_attempts (
    id INTEGER PRIMARY KEY, invoice_id INTEGER NOT NULL REFERENCES fin_invoices(id),
    method TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount>0), status TEXT NOT NULL,
    fee INTEGER DEFAULT 0, request_id TEXT UNIQUE, created TEXT NOT NULL, updated TEXT NOT NULL)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS fin_busy ON fin_attempts(invoice_id)
    WHERE status IN ('pending','unknown')""",
    """CREATE TABLE IF NOT EXISTS fin_ledger (
    id INTEGER PRIMARY KEY, invoice_id INTEGER NOT NULL REFERENCES fin_invoices(id),
    code TEXT NOT NULL, amount INTEGER NOT NULL, attempt_id INTEGER REFERENCES fin_attempts(id),
    created TEXT NOT NULL, UNIQUE(attempt_id,code))""",
    """CREATE TABLE IF NOT EXISTS fin_mandates (
    id INTEGER PRIMARY KEY, contract_id INTEGER NOT NULL REFERENCES contracts(id),
    created TEXT NOT NULL, revoked TEXT NOT NULL DEFAULT '')""",
    "CREATE UNIQUE INDEX IF NOT EXISTS fin_active ON fin_mandates(contract_id) WHERE revoked=''",
    """CREATE TABLE IF NOT EXISTS fin_mail (
    id INTEGER PRIMARY KEY, invoice_id INTEGER REFERENCES fin_invoices(id), kind TEXT NOT NULL,
    version INTEGER NOT NULL, amount INTEGER NOT NULL, created TEXT NOT NULL, planned TEXT NOT NULL,
    mandate_id INTEGER REFERENCES fin_mandates(id), stage INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL, UNIQUE(invoice_id,version,kind,stage))""",
    """CREATE TABLE IF NOT EXISTS fin_rules (
    site TEXT PRIMARY KEY, lead INTEGER DEFAULT 14, first_day INTEGER DEFAULT 1,
    second_day INTEGER DEFAULT 7, final_day INTEGER DEFAULT 14, automatic INTEGER DEFAULT 0,
    last_run TEXT DEFAULT '')""",
)

def init(db):
    for sql in SQL:
        db.execute(sql)

def number(n, minimum=1, maximum=2**53-1, *, field=None):
    ensure(type(n) in (str,int) and re.fullmatch('[0-9]{1,16}', str(n))
           and minimum<=int(n)<=maximum,
           {"amount":"Den Zahlungsbetrag als positive ganze Zahl in Cent senden, zum Beispiel 3490 für 34,90 €.",
            "fee":"Die Gebühr in ganzen Cent eingeben. Sie darf den Zahlungsbetrag nicht überschreiten."}.get(field,
            "Bitte eine ganze Zahl von 0 bis 365 eingeben." if field else "Bitte einen gültigen Eintrag aus der aktuellen Liste wählen."),
           field=field,code={"amount":"PAYMENT_AMOUNT","fee":"PAYMENT_FEE"}.get(field,"FORMAT"))
    return int(n)

def rules(db,site):
    return one(db,'SELECT * FROM fin_rules WHERE site=?',(site,)) or dict(
        site=site,lead=14,first_day=1,second_day=7,final_day=14,automatic=0,last_run='')

def scope(ctx):
    ensure(ctx['role'] in STAFF+('member',), 'Keine Berechtigung für Finanzen.')
    if ctx['role']=='member':
        return 'site=? AND member_id=?',(ctx['site'],ctx['member_id'])
    return 'site=?',(ctx['site'],)

def _get(db,ctx,table,key):
    clause,args=scope(ctx)
    result=one(db,f'SELECT * FROM {table} WHERE {clause} AND id=?',(*args,number(key)))
    ensure(result,'Eintrag nicht verfügbar.')
    return result

def _inv(db,ctx,key):
    return _get(db,ctx,'fin_invoices',key)

def _balance(i):
    return i['amount']-i['paid']-i['credit']

def hold(db,iid):
    row=one(db,'SELECT value FROM meta WHERE key=?',(HOLD+str(iid),))
    return strict_json(row['value']) if row else None

def _book(db,iid,action,amount,attempt=None):
    db.execute('INSERT INTO fin_ledger(invoice_id,code,amount,attempt_id,created) VALUES(?,?,?,?,?)',
               (iid,action,amount,attempt,now()))

def _issue(db,c,period,first):
    amount=c['price']+(c['fee'] if first else 0)
    if amount==0:
        return None
    ensure(type(amount) is int and amount>0,'Ungültiger Rechnungsbetrag.')
    old=one(db,'SELECT id FROM fin_invoices WHERE contract_id=? AND period=?',(c['id'],period))
    if old:
        return old['id']
    iid=db.execute("""INSERT INTO fin_invoices(site,member_id,contract_id,period,initial,due,amount,created)
        VALUES(?,?,?,?,?,?,?,?)""",(c['site'],c['member_id'],c['id'],period,int(first),period,amount,now())).lastrowid
    _book(db,iid,'Erstbeitrag' if first else 'Folgebeitrag',amount)
    return iid

def issue_initial(db,ctx,contract_dict):
    ensure(contract_dict['site']==ctx['site'],'Falscher Standort.')
    return _issue(db,contract_dict,contract_dict['start'],True)

def paid_in_view(db,site,member,contracts):
    """Den Anfangsbeleg je Vertrag in einer standortgebundenen Abfrage lesen."""
    clause,args=(" AND member_id=?",(site,member)) if member is not None else ("",(site,))
    settled={r[0] for r in db.execute("""SELECT contract_id FROM fin_invoices
        WHERE initial=1 AND site=? AND amount=paid AND credit=0"""+clause,args)}
    return {c["id"] for c in contracts if c["status"]!="revoked" and
            (c["price"]+c["fee"]==0 or c["id"] in settled)}


def is_paid(db,contract_id):
    c=one(db,'SELECT * FROM contracts WHERE id=?',(contract_id,))
    if not c or c['status']=='revoked':
        return False
    if c['price']+c['fee']==0:
        return True
    item=one(db,'SELECT * FROM fin_invoices WHERE contract_id=? AND initial=1',(contract_id,))
    return bool(item and _balance(item)==0 and not item['credit'])

def _update(db,iid,**changes):
    # Nur interne, fest vorgegebene Spaltennamen. Jede Änderung entwertet frühere Vorlagen.
    db.execute("UPDATE fin_mail SET status='storniert' WHERE invoice_id=? AND status IN ('entwurf','angekündigt')",(iid,))
    parts=['version=version+1']+[k+'=?' for k in changes]
    db.execute('UPDATE fin_invoices SET '+','.join(parts)+' WHERE id=?',(*changes.values(),iid))
    if ('paid' in changes or 'credit' in changes) and hold(db,iid):
        if one(db,'SELECT id FROM fin_invoices WHERE id=? AND paid+credit>=amount',(iid,)):
            db.execute('DELETE FROM meta WHERE key=?',(HOLD+str(iid),))

def _busy(db,iid):
    return one(db,"SELECT * FROM fin_attempts WHERE invoice_id=? AND status IN ('pending','unknown')",(iid,))

def check_refund(db,iid):
    """Nur für neue Erstattungsaufträge. Bereits eingetretene Wirkungen weiter abgleichen."""
    ensure(not _busy(db,iid),'Vor der Erstattung die offene Zahlung dieses Belegs klären.',
           code='PAYMENT_BUSY')

def _fee(data,amount,previous=None):
    fee=number(data.get('fee',0),0,amount,field='fee')
    if 'fee' in data and previous and previous['status'] in ('paid','returned','refunded'):
        ensure(fee==previous['fee'],'Die Gebühr weicht vom bestätigten Eingang ab. Zahlung prüfen.',
               code='DB_CONFLICT',status=409,field='fee')
    return fee

def _mandate(db,cid):
    return one(db,"SELECT * FROM fin_mandates WHERE contract_id=? AND revoked=''",(cid,))

def _can_grant_mandate(contract,day):
    # Vorinformationen dürfen vor Vertragsbeginn vorbereitet werden. Deshalb
    # gilt hier das Vertragsende und nicht die heutige Zutrittsberechtigung.
    return (contract['kind'] in SUB and contract['status'] in ('active','cancelled')
            and (not contract['end'] or day<=contract['end']))

def _invoice_mandate(db,i,cache=None,active=None):
    """Neue Mandate gelten nur für Belege der aktuellen Vertragsparteien."""
    from .parteien321 import sepa_limit
    cid=i['contract_id']
    if cache is None:
        cache={}
    if cid not in cache:
        m=active.get(cid) if active is not None else _mandate(db,cid)
        cache[cid]=(m,sepa_limit(db,i['site'],cid,m['id'],cache) if m else None)
    m,limit=cache[cid]
    return m if limit is not None and i['id']>limit else None

def _notice(db,iid):
    return one(db,"SELECT * FROM fin_mail WHERE invoice_id=? AND status='angekündigt'",(iid,))

def _release(db,i,reason):
    if i['credit']==i['amount']:
        return
    _book(db,i['id'],reason,-(i['amount']-i['credit']))
    review='Zahlung klären' if _busy(db,i['id']) else ('Erstattung prüfen' if i['paid'] else '')
    _update(db,i['id'],credit=i['amount'],review=review,stage=0,dispute=0)

def revoke(db,ctx,contract_dict):
    ensure(contract_dict['site']==ctx['site'],'Falscher Standort.')
    cid=contract_dict['id']
    db.execute("UPDATE fin_mandates SET revoked=? WHERE contract_id=? AND revoked=''",(now(),cid))
    for i in rows(db,'SELECT * FROM fin_invoices WHERE contract_id=?',(cid,)):
        _release(db,i,'Widerruf')

def reschedule(db,ctx,contract_dict):
    ensure(contract_dict['site']==ctx['site'],'Falscher Standort.')
    for i in rows(db,"SELECT * FROM fin_invoices WHERE contract_id=? AND credit=0 AND review=''",(contract_dict['id'],)):
        if not eligible(contract_dict,i['period']) or (not i['initial'] and i['amount']!=contract_dict['price']):
            _update(db,i['id'],review='Vertragsänderung prüfen')

def _attempt(db,ctx,aid):
    a=one(db,'SELECT * FROM fin_attempts WHERE id=?',(number(aid),))
    ensure(a,'Vorgang nicht verfügbar.')
    return a,_inv(db,ctx,a['invoice_id'])

def _create(db,i,method,amount,request_id=None):
    ensure(method in METHODS,'Zahlart prüfen.')
    if request_id is not None:
        ensure(type(request_id) is str and re.fullmatch('[a-zA-Z0-9_-]{1,100}',request_id),'Vorgangsnummer prüfen.')
        old=one(db,'SELECT * FROM fin_attempts WHERE request_id=?',(request_id,))
        if old:
            ensure((old['invoice_id'],old['method'],old['amount'])==(i['id'],method,amount),
                   'Diese Vorgangsnummer ist bereits vergeben.')
            return old['id']
    ensure(not i['review'] and not i['dispute'],'Der Beleg ist gesperrt. Bitte zuerst die Prüfung oder den Widerspruch klären.',code='PAYMENT_REVIEW')
    ensure(0<amount<=_balance(i),'Der Betrag muss größer als null sein und darf den offenen Rest nicht überschreiten. Bitte den Beleg prüfen.',code='PAYMENT_AMOUNT',field='amount')
    ensure(not _busy(db,i['id']),'Für diesen Beleg gibt es eine offene Zahlung. Vor einem neuen Versuch den Status unter Zahlungen klären.',code='PAYMENT_BUSY')
    if method=='sepa':
        m=_invoice_mandate(db,i)
        n=_notice(db,i['id'])
        ensure(m and n and n['mandate_id']==m['id'] and n['planned']<=today() and n['amount']==amount,
               'Für SEPA sind Mandat und fällige Vorankündigung erforderlich.')
    if providers.active() and request_id is None:
        request_id="auto-"+secrets.token_hex(16)
    stamp=now()
    aid=db.execute("""INSERT INTO fin_attempts(invoice_id,method,amount,status,request_id,created,updated)
        VALUES(?,?,?,'pending',?,?,?)""",(i['id'],method,amount,request_id,stamp,stamp)).lastrowid
    if providers.active():
        attempt=one(db,"SELECT * FROM fin_attempts WHERE id=?",(aid,))
        if providers.payment(i['site'],attempt,'pending')=='unknown':
            db.execute("UPDATE fin_attempts SET status='unknown' WHERE id=?",(aid,))
    if method=='sepa':
        db.execute("UPDATE fin_mail SET status='ausgeführt' WHERE invoice_id=? AND status='angekündigt'",(i['id'],))
    _update(db,i['id'])
    return aid

def _finish(db,ctx,aid,result,fee=0):
    a,i=_attempt(db,ctx,aid)
    ensure(result in RESULTS[1:],'Unbekannter Zahlungsstatus.')
    if a['status']==result or (a['status'] in ('returned','refunded') and result=='paid'):
        return a
    if result in ('returned','refunded'):
        ensure(a['status']=='paid','Nur bestätigte Zahlungen können zurückgebucht werden.')
        ensure(result!='returned' or a['method']=='sepa','Rücklastschrift nur für SEPA.')
        if result=='refunded':
            check_refund(db,i['id'])
        result=providers.payment(i['site'],a,result)
        _book(db,i['id'],'Rücklastschrift' if result=='returned' else 'Erstattung',a['amount'],a['id'])
        changes={'paid':i['paid']-a['amount'],'stage':0}
        if i['credit']:
            changes['review']='Erstattung prüfen' if changes['paid'] else ''
        elif result=='refunded':
            changes['review']='Forderung nach Erstattung prüfen'
    else:
        ensure(a['status'] in ('pending','unknown'),'Zahlung ist bereits abgeschlossen.')
        changes={}
        if result=='paid':
            ensure(0<=fee<=a['amount'],'Gebühr prüfen.')
        result=providers.payment(i['site'],a,result,fee)
        if result==a['status']:
            return a
        if result=='paid':
            _book(db,i['id'],'Zahlung',-a['amount'],a['id'])
            changes['paid']=i['paid']+a['amount']
            if i['credit']:
                changes['review']='Erstattung prüfen'
            elif _balance(i)==a['amount']:
                changes['stage']=0
        elif result=='failed' and i['credit']:
            changes['review']='Erstattung prüfen' if i['paid'] else ''
    db.execute('UPDATE fin_attempts SET status=?,updated=?,fee=? WHERE id=?',
               (result,now(),fee if result=='paid' else a['fee'],a['id']))
    _update(db,i['id'],**changes)
    return one(db,'SELECT * FROM fin_attempts WHERE id=?',(a['id'],))

def _periods(c,end,db=None):
    start=date.fromisoformat(c['start'])
    if c['kind'] not in SUB or c['status']=='revoked' or start>end:
        return
    if c['end']:
        end=min(end,date.fromisoformat(c['end']))
    past=()
    if db is not None:
        from .vertrag319 import previous_pauses
        past=previous_pauses(db,c)
    for n in range(1,(end.year-start.year)*12+end.month-start.month+1):
        d=addmonths(start,n)
        period=d.isoformat()
        if d<=end and eligible(c,period) and not any(a<=period<=b for a,b in past):
            yield period

def _notify(db,i,kind,planned,stage=0,mid=None):
    db.execute("""INSERT OR IGNORE INTO fin_mail(invoice_id,kind,amount,version,created,planned,stage,mandate_id,status)
        VALUES(?,?,?,?,?,?,?,?,?)""",(i['id'],kind,_balance(i),i['version'],now(),planned,stage,mid,
                                        'angekündigt' if mid else 'entwurf'))

def _stage(i,r):
    days=(date.fromisoformat(today())-date.fromisoformat(i['due'])).days
    return sum(days>=r[k] for k in ('first_day','second_day','final_day'))

def _run(db,ctx):
    site=ctx['site']
    r=rules(db,site)
    limit=date.fromisoformat(today())+timedelta(days=r['lead'])
    out={'issued':0,'notices':0,'drafts':0,'debits':0}
    for c in rows(db,"SELECT * FROM contracts WHERE site=? AND status!='revoked'",(site,)):
        existing={i['period'] for i in rows(db,'SELECT period FROM fin_invoices WHERE contract_id=?',(c['id'],))}
        for period in _periods(c,limit,db):
            if period not in existing and _issue(db,c,period,False):
                out['issued']+=1
    limits={}
    failed_sepa=None
    for i in rows(db,'SELECT * FROM fin_invoices WHERE site=? AND paid+credit<amount',(site,)):
        if i['review'] or i['dispute'] or _busy(db,i['id']):
            continue
        m=_invoice_mandate(db,i,limits)
        n=_notice(db,i['id'])
        if m and failed_sepa is None:
            # Der Lauf besucht jeden offenen Beleg genau einmal. Frühere Fehlschläge
            # und Rückgaben nur einmal je Standort in derselben Transaktion lesen.
            failed_sepa={row[0] for row in db.execute("""SELECT a.invoice_id FROM fin_attempts a
                JOIN fin_invoices i ON i.id=a.invoice_id WHERE i.site=? AND i.paid+i.credit<i.amount
                AND a.method='sepa' AND a.status IN ('returned','failed')""",(site,))}
        if m and (i['id'] not in failed_sepa or n) and (i['due']<=limit.isoformat() or n):
            if not n:
                _notify(db,i,'SEPA-Vorinformation',max(i['due'],limit.isoformat()),mid=m['id'])
                out['notices']+=1
                n=_notice(db,i['id'])
            if n and n['planned']<=today():
                aid=_create(db,i,'sepa',n['amount'])
                if _attempt(db,ctx,aid)[0]['status']=='pending':
                    settled=_finish(db,ctx,aid,'paid')
                    out['debits']+=int(settled['status']=='paid')
            continue
        stage=i['stage']+1
        if stage<=_stage(i,r) and not hold(db,i['id']) and not one(db,"SELECT id FROM fin_mail WHERE invoice_id=? AND status='entwurf'",(i['id'],)):
            # Kein Überspringen einer Stufe und kein mehrfaches Mahnen am selben Tag.
            last=one(db,"SELECT planned FROM fin_mail WHERE invoice_id=? AND status='Testpostfach' ORDER BY id DESC",(i['id'],))
            if not last or last['planned']<today():
                _notify(db,i,('Erinnerung','Erste Mahnung','Letzte Mahnung')[stage-1],today(),stage)
                out['drafts']+=1
    db.execute("UPDATE fin_rules SET last_run=? WHERE site=?",(today(),site))
    return out

def daily(db,ctx):
    if ctx['role'] in STAFF:
        r=rules(db,ctx['site'])
        if r['automatic'] and r['last_run']!=today():
            result=_run(db,ctx)
            audit(db,ctx,'finance.daily',str(result))
            return result
    return {}

def seed(db,site):
    db.execute('INSERT OR IGNORE INTO fin_rules(site) VALUES(?)',(site,))
    ctx={'site':site,'role':'admin','user':'demo','member_id':None}
    for c in rows(db,'SELECT * FROM contracts WHERE site=? ORDER BY id',(site,)):
        iid=issue_initial(db,ctx,c)
        if iid is None or c['id']%10==7:
            continue
        i=_inv(db,ctx,iid)
        was_return=c['id']%10==2
        if was_return:
            # Historischer Testfall, längst bestätigter Beleg aus dem Demo-Bestand.
            mid=db.execute("INSERT INTO fin_mandates(contract_id,created) VALUES(?,?)",
                           (c['id'],c['start']+'T00:00:00Z')).lastrowid
            _notify(db,i,'SEPA-Vorinformation',c['start'],mid=mid)
        aid=_create(db,i,'sepa' if was_return else 'card',i['amount'])
        _finish(db,ctx,aid,'paid')
        if was_return:
            _finish(db,ctx,aid,'returned')
            db.execute("UPDATE fin_mandates SET revoked=? WHERE id=?",(now(),mid))

def _export(db,ctx):
    buf=io.StringIO()
    w=csv.writer(buf,delimiter=';')
    w.writerow(['Standort','Buchung','Datum UTC','Rechnung','Vertrag','Periode',
                'Vorgang','Zahlart','Soll minus Haben in Cent','Gebühr in Cent','Währung','Zahlungsweg'])
    total=fees=0
    for b in rows(db,"""SELECT l.*, i.contract_id,i.period,a.method,a.fee
            FROM fin_ledger l JOIN fin_invoices i ON i.id=l.invoice_id
            LEFT JOIN fin_attempts a ON a.id=l.attempt_id WHERE i.site=? ORDER BY l.id""",(ctx['site'],)):
        total+=b['amount']
        fee=b['fee'] if b['code']=='Zahlung' else 0
        fees+=fee
        channel=('Manuell' if b['method'] in MANUAL else 'PayPal' if b['method']=='paypal' else 'Zahlungsdienst') if b['method'] else ''
        w.writerow([ctx['site'],b['id'],b['created'],b['invoice_id'],b['contract_id'],b['period'],
                    b['code'],METHODS.get(b['method'],MANUAL.get(b['method'],'')),b['amount'],fee,'EUR',channel])
    w.writerow([ctx['site'],'Kontrollsumme','','','','','','',total,fees,'EUR',''])
    return {'csv':chr(0xfeff)+buf.getvalue(),'balance':total,'fees':fees}

def decorate(db,items,byid,mandates,upcoming,inflight,holds):
    limits={}
    for i in items:
        i['open']=max(_balance(i),0)
        if holds is not None and i['open']:
            i['hold']=holds.get(i['id'])
        i['refund']=max(-_balance(i),0)
        i['mandate']=bool(_invoice_mandate(db,i,limits,mandates))
        i['announced']=upcoming.get(i['id'],'')
        i['pending']=i['id'] in inflight
        i['tariff']=byid[i['contract_id']]['tariff_name']
        i['status']=('Prüfung' if i['review'] else 'Widerspruch' if i['dispute'] else
                     'In Klärung' if i['pending'] else 'Gutgeschrieben' if i['credit'] else
                     'Bezahlt' if not i['open'] else 'Angekündigt' if i['announced'] else
                     'Teilzahlung' if i['paid'] else 'Überfällig' if i['due']<today() else 'Offen')


def forecast(db,contracts,present,mandates):
    plan=[]
    window=date.fromisoformat(today())+timedelta(days=95)
    for c in contracts:
        for period in _periods(c,window,db):
            if (c['id'],period) not in present:
                plan.append(dict(contract_id=c['id'],member_id=c['member_id'],period=period,
                                 tariff=c['tariff_name'],amount=c['price'],mandate=c['id'] in mandates))
    return sorted(plan,key=lambda e:e['period'])


def view(db,ctx):
    if ctx['role'] not in STAFF+('member',):
        return {}
    clause,args=scope(ctx)
    base='SELECT id FROM fin_invoices WHERE '+clause
    items=rows(db,'SELECT * FROM fin_invoices WHERE '+clause+' ORDER BY due DESC,id DESC',args)
    contracts=rows(db,'SELECT * FROM contracts WHERE '+clause,args)
    byid={c['id']:c for c in contracts}
    target=rows(db,"SELECT * FROM fin_mandates WHERE contract_id IN (SELECT id FROM contracts WHERE "+clause+") ORDER BY id DESC",args)
    mandates={m['contract_id']:m for m in target if not m['revoked']}
    attempts=rows(db,"SELECT id,invoice_id,method,amount,status,fee,created,updated FROM fin_attempts WHERE invoice_id IN ("+base+") ORDER BY id DESC",args)
    mail=rows(db,"SELECT * FROM fin_mail WHERE invoice_id IN ("+base+") ORDER BY id DESC",args)
    upcoming={n['invoice_id']:n['planned'] for n in mail if n['status']=='angekündigt'}
    inflight={a['invoice_id']:a for a in attempts if a['status'] in ('pending','unknown')}
    summary={'open':0,'overdue':0,'paid':0,'refund':0,'fees':0,'paypal':0,'provider':0,'manual':0,'drafts':0}
    staff=ctx['role'] in STAFF
    if staff:
        holds={iid:strict_json(value) for iid,value in db.execute(
            """SELECT i.id,m.value FROM fin_invoices i JOIN meta m ON m.key=?||i.id
               WHERE i.site=? AND i.paid+i.credit<i.amount""",(HOLD,ctx['site']))}
        references={aid:ref.split(':')[-1] for aid,ref in db.execute(
            """SELECT a.id,a.request_id FROM fin_attempts a JOIN fin_invoices i ON i.id=a.invoice_id
               WHERE i.site=? AND a.method IN ('cash','transfer') AND a.request_id IS NOT NULL""",
            (ctx['site'],))}
    decorate(db,items,byid,mandates,upcoming,inflight,holds if staff else None)
    for i in items:
        summary['open']+=i['open']
        summary['refund']+=i['refund']
        summary['overdue']+=int(i['open']>0 and i['due']<today())
        summary['paid']+=i['paid']
    for a in attempts:
        if a['status']=='paid':
            summary['manual' if a['method'] in MANUAL else 'paypal' if a['method']=='paypal' else 'provider']+=a['amount']
        if staff and a['method'] in MANUAL:
            a['reference']=references.get(a['id'],'')
        summary['fees']+=a['fee']
    summary['drafts']=sum(m['status']=='entwurf' for m in mail) if staff else 0
    present={(i['contract_id'],i['period']) for i in items}
    plan=forecast(db,contracts,present,mandates)
    return dict(invoices=items,summary=summary,attempts=attempts,mandates=target,
                plan=plan,today=today(),
                messages=mail if staff else [m for m in mail if m['status'] in ('Testpostfach','angekündigt','ausgeführt')],
                rules=rules(db,ctx['site']) if staff else {})

def _handle(db,ctx,op,d):
    staff=ctx['role'] in STAFF
    ensure(staff or (ctx['role']=='member' and op in ('pay','mandate','revoke_mandate')),
           'Für diesen Vorgang fehlen Rechte.')
    if op=='export':
        return _export(db,ctx)
    if op=='rules':
        ensure(ctx['role']=='admin','Einstellungen nur für die Leitung.')
        names=('lead','first_day','second_day','final_day')
        values=[number(d.get(k),0,365,field=k) for k in names]
        ensure(values[0]<=60,'Den SEPA-Vorlauf auf 0 bis 60 Tage setzen.',code='PAYMENT_RULES',field='lead')
        previous=0
        for field,value in zip(names[1:],values[1:]):
            ensure(value>previous,'Die Mahnfristen müssen ab Tag 1 aufsteigend sein, zum Beispiel 1, 7 und 14 Tage.',
                   code='PAYMENT_RULES',field=field)
            previous=value
        ensure(str(d.get('automatic',0)) in ('0','1'),'Bitte für den Tageslauf manuell oder automatisch wählen.',
               code='PAYMENT_RULES',field='automatic')
        auto=int(d.get('automatic',0))
        old=rules(db,ctx['site'])
        if any(old[key]!=value for key,value in zip(names[1:],values[1:])):
            # Für geänderte Fristen ist eine neue Vorlage aus dem Beitragslauf erforderlich.
            for entry in rows(db,"""SELECT DISTINCT i.id FROM fin_invoices i JOIN fin_mail m
                    ON m.invoice_id=i.id WHERE i.site=? AND m.status='entwurf'""",(ctx['site'],)):
                _update(db,entry['id'])
        db.execute("""INSERT INTO fin_rules(site,lead,first_day,second_day,final_day,automatic)
            VALUES(?,?,?,?,?,?) ON CONFLICT(site) DO UPDATE SET lead=excluded.lead,
            first_day=excluded.first_day,second_day=excluded.second_day,final_day=excluded.final_day,
            automatic=excluded.automatic""",(ctx['site'],*values,auto))
        return rules(db,ctx['site'])
    if op=='run':
        return _run(db,ctx)
    if op in ('mandate','revoke_mandate'):
        c=_get(db,ctx,'contracts',d.get('contract_id'))
        previous=_mandate(db,c['id'])
        if op=='mandate':
            ensure(_can_grant_mandate(c,today()),'Mandat nur für private Abos bis zum letzten Vertragstag.')
            ensure(not previous,'Dieses Mandat besteht bereits.')
            db.execute("INSERT INTO fin_mandates(contract_id,created) VALUES(?,?)",(c['id'],now()))
        else:
            ensure(previous,'Kein aktives Mandat.')
            db.execute("UPDATE fin_mandates SET revoked=? WHERE contract_id=? AND revoked=''",(now(),c['id']))
        limits={}
        active={c['id']:previous} if op=='revoke_mandate' else None
        for i in rows(db,'SELECT id,site,contract_id FROM fin_invoices WHERE contract_id=? AND amount>paid+credit',(c['id'],)):
            if _invoice_mandate(db,i,limits,active):
                _update(db,i['id'])
        return {'contract_id':c['id'],'active':op=='mandate'}
    if op in ('finish','return','refund'):
        a,i=_attempt(db,ctx,d.get('attempt_id'))
        ensure(a['method'] not in MANUAL, 'Den manuellen Eingang im Zahlungsprotokoll prüfen.')
        result={'return':'returned','refund':'refunded'}.get(op,d.get('result'))
        ensure(op!='finish' or result in ('unknown','paid','failed'),'Als Zahlungsstatus unknown, paid oder failed senden. Unklare Zahlungen zuerst abgleichen.',code='PAYMENT_STATUS')
        fee=_fee(d,a['amount'],a if result=='paid' else None)
        final=_finish(db,ctx,a['id'],result,fee)
        return {'attempt_id':a['id'],'status':final['status'],'invoice_id':i['id']}
    if op=='dispatch':
        n=one(db,'SELECT * FROM fin_mail WHERE id=?',(number(d.get('message_id')),))
        ensure(n and n['status']=='entwurf','Kein aktueller Entwurf.')
        i=_inv(db,ctx,n['invoice_id'])
        ensure(_balance(i)==n['amount']>0 and n['version']==i['version'] and
               not _busy(db,i['id']) and not _notice(db,i['id']) and not i['review']
               and not i['dispute'] and not hold(db,i['id']) and n['planned']<=today()
               and not one(db,"SELECT id FROM fin_mail WHERE invoice_id=? AND status='Testpostfach' AND planned>=?",(i['id'],today()))
               and i['stage']+1==n['stage']<=_stage(i,rules(db,ctx['site'])),
               'Freigabe gesperrt. Aktuellen Stand prüfen.')
        db.execute("UPDATE fin_mail SET status='Testpostfach',planned=? WHERE id=?",(today(),n['id']))
        _update(db,i['id'],stage=n['stage'])
        return {'invoice_id':i['id'],'stage':n['stage']}
    ensure(op in ('pay','start','dispute','release','cancel','sepa_notice'),'Unbekannter Finanzvorgang.')
    i=_inv(db,ctx,d.get('invoice_id'))
    iid=i['id']
    if op in ('dispute','release','cancel','sepa_notice') and 'version' in d:
        ensure(type(d['version']) is int and d['version']==i['version'],
               'Der Beleg hat sich geändert. Bitte neu laden.',code='FIN_STALE')
    if op in ('pay','start'):
        method=d.get('method')
        ensure(isinstance(method,str) and method in METHODS,'Bitte eine verfügbare Zahlart aus der Liste wählen.',code='PAYMENT_METHOD',field='method')
        key=d.get('request_id')
        default=_balance(i)
        old=None
        if isinstance(key,str):
            old=one(db,'SELECT amount,status,fee FROM fin_attempts WHERE invoice_id=? AND request_id=?',(iid,key))
            if old:
                default=old['amount']
        amount=number(d.get('amount',default),field='amount')
        fee=_fee(d,amount,old) if staff and op=='pay' else 0
        aid=_create(db,i,method,amount,key)
        latest=_attempt(db,ctx,aid)[0]
        if op=='pay' and not old and latest['status']=='pending':
            status=providers.automatic_payment(method)
            if status!='pending':
                latest=_finish(db,ctx,aid,status,fee)
        return {'attempt_id':aid,'invoice_id':iid,'status':latest['status']}
    if op=='dispute':
        ensure(_balance(i)>0,'Kein offener Betrag.')
        _update(db,iid,dispute=1-i['dispute'])
    elif op=='cancel':
        ensure(not _busy(db,iid) and not i['credit'],'Zahlung prüfen oder bereits gutgeschrieben.')
        _release(db,i,'Gutschrift')
    elif op=='release':
        ensure(i['review'] and not i['credit'] and not _busy(db,iid),'Freigabe nicht möglich.')
        _update(db,iid,review='')
    elif op=='sepa_notice':
        m=_invoice_mandate(db,i)
        ensure(m and _balance(i)>0 and not i['dispute'] and not i['review'] and
               not _busy(db,iid) and not _notice(db,iid),'Mandat und offene Forderung prüfen.')
        planned=(date.fromisoformat(today())+timedelta(days=rules(db,ctx['site'])['lead'])).isoformat()
        _update(db,iid)
        _notify(db,_inv(db,ctx,iid),'SEPA-Vorinformation',max(i['due'],planned),mid=m['id'])
    return {'invoice_id':iid}

def handle(db,ctx,op,d):
    out=_handle(db,ctx,op,d)
    keys=('invoice_id','attempt_id','contract_id','status','stage','issued','debits','drafts','notices')
    audit(db,ctx,'finance.'+op,' '.join(k+'='+str(out[k]) for k in keys if k in out))
    return out
