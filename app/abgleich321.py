"""Vergleich zweier bereits geöffneter Managerbestände. Kein Schreiben und keine Freigabe.

Nur zwei feste Standorte, Kennzahlen und Feldnamen verlassen das Modul.
Beide Kopien müssen aus demselben Profil stammen. Die Archivschicht prüft das Profil.
"""
from collections import Counter, defaultdict
from datetime import date, datetime
import re
import sqlite3

from . import altfaelle3222
from .common import SITES, strict_json
from .mollie_api import _token

METRIC_LABELS = dict(
    members='Mitglieder', contracts='Verträge', oldReferences='Abschlüsse ohne technischen Nachweis',
    legacyReviewed='Davon fachlich geprüft',
    missingPartners='Vertragspartner oder Zahlende fehlen', pauses='Pausen im Vertrag',
    pastPauses='Historische Pausen', partyChanges='Parteienkorrekturen',
    invoices='Belege', invoiceCent='Forderungen brutto', paidCent='Bezahlt nach Korrekturen',
    creditCent='Gutschriften', openCent='Offene Forderungen', refundCent='Guthaben',
    journalCent='Journalsaldo', feeCent='Gebühren', attempts='Zahlungsvorgänge',
    pending='In Bearbeitung', pendingCent='Betrag in Bearbeitung', unknown='Unklare Zahlungen',
    unknownCent='Unklarer Betrag', unassigned='Offen ohne Anbieterzuordnung',
    individualDifferences='Abweichende Belegsalden', attemptDifferences='Abweichende Zahlungsvorgänge',
    holds='Mahnsperren', stages='Belege mit Mahnstufe', drafts='Mahnentwürfe',
    disputes='Widersprüche', reviews='Offene Belegprüfungen', tasks='Aufgaben',
    openTasks='Offene Aufgaben', urgentTasks='Dringende offene Aufgaben',
    partnerChecks='Offene Partnerprüfungen', incomplete='Unvollständige Angaben',
    orphaned='Fehlende oder fremde Zuordnungen')
METRICS = tuple(METRIC_LABELS)
BLOCKER_LABELS = dict(
    CHANGED='Fachdaten unterscheiden sich', LEDGER='Beleg und Journal stimmen nicht überein',
    PAYMENT='Zahlungsstatus und Buchungen passen nicht zusammen', PENDING='Zahlung in Bearbeitung',
    UNKNOWN='Zahlungsausgang unklar', UNASSIGNED='Anbieterzuordnung fehlt',
    LEGACY='Altfall wartet auf fachliche Prüfung', PARTNERS='Vertragsparteien unvollständig',
    PARTNER_CHECK='Partnerprüfung ausstehend', INCOMPLETE='Angaben oder Nachweise unvollständig',
    ORPHAN='Zuordnung fehlt oder ist standortfremd', DISPUTE='Widerspruch offen', REVIEW='Belegprüfung offen')
_REVIEW = dict(individualDifferences='LEDGER',attemptDifferences='PAYMENT',pending='PENDING',
               unknown='UNKNOWN',unassigned='UNASSIGNED',oldReferences='LEGACY',
               missingPartners='PARTNERS',partnerChecks='PARTNER_CHECK',incomplete='INCOMPLETE',
               orphaned='ORPHAN',disputes='DISPUTE',reviews='REVIEW')
GROUP_LABELS = dict(
    members='Mitglieder', tariffs='Tarife', contracts='Verträge und Parteien',
    documents='Vertragsdokumente', invoices='Belege', journal='Buchungsjournal',
    attempts='Zahlungsvorgänge', holds='Mahnsperren', pauses='Historische Pausen',
    partyChanges='Parteienkorrekturen', partyAudit='Nachweise der Parteienkorrekturen',
    mail='Mahnungen und SEPA-Hinweise',
    mandates='Testmandate', tasks='Aufgaben', partnerChecks='Offene Partneraufträge',
    partnerLinks='Partnerzuordnungen', partnerReports='Partnerabrechnungen',
    partnerEvents='Zutrittsereignisse', closings='Monatsprüfungen', facility='Standortprofil', profileHistory='Profilverlauf',
    legacyHistory='Klärverlauf alter Abschlüsse')
FIELD_LABELS = dict(actor='Bearbeitendes Konto',detail='Bestätigte Version',
    name='Name', email='E-Mail', birth='Geburtstag', guardian='Vertretung', created='Erstellt',
    kind='Art', price='Preis', fee='Gebühr', months='Monate', visits='Besuche',
    open_from='Zutritt ab', open_to='Zutritt bis', enabled='Aktivierung', member_id='Mitgliedszuordnung',
    tariff_id='Tarifzuordnung', tariff_name='Tarifname', start='Beginn', end='Ende',
    pause_from='Pausenbeginn', pause_to='Pausenende', status='Status', original_price='Originalpreis',
    discount='Rabatt', terms='Bedingungen', request_id='Vorgangsreferenz', holder='Vertragspartner',
    payer='Zahlende Person', proof='Abschlussnachweis', contract_id='Vertragszuordnung',
    body='Dokumentinhalt', period='Periode', initial='Erstbeleg', due='Fälligkeit', amount='Betrag',
    paid='Gezahlt', credit='Gutschrift', stage='Mahnstufe', dispute='Widerspruch', review='Prüfvermerk',
    version='Version', invoice_id='Belegzuordnung', code='Buchungsart', attempt_id='Zahlungszuordnung',
    method='Zahlart', updated='Letzte Änderung', provider='Anbieterzuordnung', corrections='Gegenbuchungen',
    data='Gespeicherte Angaben', planned='Plantermin', mandate_id='Mandatszuordnung', revoked='Widerruf',
    title='Titel', owner='Zuständigkeit', task_info='Aufgabenstand und Dringlichkeit',
    reference='Partnerreferenz', partner='Partner', excluded='Ausgeschlossen', expected='Erwartet',
    credited='Gutgeschrieben', difference='Abweichung', unit='Einzelwert', payout='Auszahlung',
    resolution='Klärung', reader='Leser', day='Tag', instant='Zeitpunkt', decision='Entscheidung',
    reason='Grund', door='Türstatus', called='Partnerabfrage', spent='Verbrauch', proof_id='Nachweiszuordnung',
    pending='Prüfung offen', first_visit='Erstbesuch')
_MAX = 2**53-1
_ERRORS = ('CANCELLED','SCHEMA','DATA','LIMIT','IO','CHANGED')


class ComparisonError(ValueError):
    def __init__(self,code):
        self.code = code if code in _ERRORS else 'DATA'
        super().__init__(self.code)


def _require(ok, code='DATA'):
    if not ok:
        raise ComparisonError(code)


def _poll(cancel):
    if cancel is not None and cancel():
        raise ComparisonError('CANCELLED')


def _integer(value):
    return type(value) is int and abs(value) <= _MAX


def _amount(value):
    _require(type(value) is int)
    _require(_integer(value), 'LIMIT')
    return value


def _text(value):
    return type(value) is str and bool(value.strip())


def _date(value):
    try:
        return type(value) is str and len(value)==10 and date.fromisoformat(value).isoformat()==value
    except ValueError:
        return False


def _stamp(value):
    try:
        return (type(value) is str and len(value)==20 and value.endswith('Z')
                and datetime.fromisoformat(value).isoformat() == value[:-1]+'+00:00')
    except ValueError:
        return False


def _decode(raw):
    try:
        return strict_json(raw) if type(raw) is str else None
    except ValueError:
        return None


# Die erste Spalte ist der technische Schlüssel. Der Bericht enthält nur Spaltennamen
# aus dieser festen Liste. Die Zuordnung zu einem Standort erfolgt im Ausgangsbestand.
_QUERIES = dict(
    members="SELECT id,name,email,birth,guardian,created FROM members WHERE site=?",
    tariffs="SELECT id,name,kind,price,fee,months,visits,open_from,open_to,enabled FROM tariffs WHERE site=?",
    contracts="""SELECT c.id,c.member_id,c.tariff_id,c.tariff_name,c.kind,c.price,c.fee,c.start,c.end,
                 c.pause_from,c.pause_to,c.status,c.visits,c.open_from,c.open_to,c.created,c.original_price,
                 c.discount,c.terms,c.request_id,p.holder,p.payer,m.value AS proof
                 FROM contracts c LEFT JOIN participants p ON p.contract_id=c.id
                 LEFT JOIN meta m ON m.key='vertrag.v1.abschluss.'||c.id WHERE c.site=?""",
    documents="SELECT id,member_id,contract_id,kind,created,body FROM docs WHERE site=?",
    invoices="""SELECT id,member_id,contract_id,period,initial,due,amount,paid,credit,stage,dispute,
                review,version,created FROM fin_invoices WHERE site=?""",
    journal="""SELECT l.id,l.invoice_id,l.code,l.amount,l.attempt_id,l.created FROM fin_ledger l
               JOIN fin_invoices i ON i.id=l.invoice_id WHERE i.site=?""",
    attempts="""SELECT a.id,a.invoice_id,a.method,a.amount,a.status,a.fee,a.request_id,a.created,a.updated,
                m.value AS provider,k.value AS corrections FROM fin_attempts a
                JOIN fin_invoices i ON i.id=a.invoice_id LEFT JOIN meta m ON m.key='mollie.id.'||a.id
                LEFT JOIN meta k ON k.key='mollie.corrections.'||a.id WHERE i.site=?""",
    holds="""SELECT i.id,m.value AS data FROM fin_invoices i
             JOIN meta m ON m.key='finanz319.hold.'||i.id WHERE i.site=?""",
    pauses="SELECT key,value AS data FROM meta WHERE key GLOB ('vertrag.v1.pausen.'||?||'.*')",
    partyChanges="SELECT key,value AS data FROM meta WHERE key GLOB ('vertrag.v1.parteien.'||?||'.*')",
    partyAudit="""SELECT id,actor,detail,created FROM audit
                  WHERE site=? AND action='Vertragsparteien korrigiert'""",
    mail="""SELECT m.id,m.invoice_id,m.kind,m.version,m.amount,m.created,m.planned,m.mandate_id,m.stage,m.status
            FROM fin_mail m JOIN fin_invoices i ON i.id=m.invoice_id WHERE i.site=?""",
    mandates="""SELECT m.id,m.contract_id,m.created,m.revoked FROM fin_mandates m
                JOIN contracts c ON c.id=m.contract_id WHERE c.site=?""",
    tasks="""SELECT t.id,t.title,t.member_id,t.due,t.status,t.created,t.owner,m.value AS task_info
             FROM tasks t LEFT JOIN meta m ON m.key='ops.v1.'||t.site||'.task319.'||t.id WHERE t.site=?""",
    partnerChecks="""SELECT key,value AS data FROM meta WHERE key GLOB ('wp.link.'||?1||'.*')
                     OR key GLOB ('wp.card.'||?1||'.*')""",
    partnerLinks="SELECT member_id||':'||network,reference,created FROM access_links WHERE site=?",
    partnerReports="""SELECT id,partner,period,visits,excluded,expected,credited,difference,unit,credit,payout,
                      status,created,resolution FROM access_reports WHERE site=?""",
    partnerEvents="""SELECT id,member_id,contract_id,kind,reader,created,day,instant,decision,reason,door,
                     called,spent,proof_id,pending,resolution,first_visit FROM access_events WHERE site=?""",
    facility="SELECT key,value AS data FROM meta WHERE key='facility.1.'||?",
    legacyHistory="SELECT key,value AS data FROM meta WHERE key GLOB ('altfall3222.'||?||'.*')",
    profileHistory="SELECT key,value AS data FROM meta WHERE key GLOB ('settings322.facility.'||?||'.*')",
    closings="SELECT key,value AS data FROM meta WHERE key GLOB ('finanz319.month.'||?||'.*')")
# Nur statisch definierte Namen für die Validierung auf der Ausgabeseite.
_FIELDS = {name:tuple(field.strip().split()[-1].split('.')[-1]
                       for field in query.split(' FROM ')[0][7:].split(',')[1:])
           for name,query in _QUERIES.items()}

def _cursor(db, sql, args=()):
    cursor = db.cursor()
    cursor.row_factory = None
    return cursor.execute(sql, args)


def _mapping(db):
    """Nicht zuordenbare Zeilen dürfen nicht unbemerkt aus beiden Standortfiltern fallen."""
    for table in ('members','tariffs','contracts','docs','fin_invoices','tasks',
                  'access_events','access_reports','access_links'):
        _require(not _cursor(db, f"SELECT 1 FROM {table} WHERE site IS NULL OR site NOT IN (?,?) LIMIT 1",
                             SITES).fetchone())
    for child, field, parent in (('participants','contract_id','contracts'),
                                 ('fin_mandates','contract_id','contracts'),
                                 ('fin_mail','invoice_id','fin_invoices'),
                                 ('fin_attempts','invoice_id','fin_invoices'),
                                 ('fin_ledger','invoice_id','fin_invoices')):
        _require(not _cursor(db, f"""SELECT 1 FROM {child} x LEFT JOIN {parent} p
                         ON x.{field}=p.id WHERE p.id IS NULL LIMIT 1""").fetchone())
    for prefix,parent in (('vertrag.v1.abschluss.', 'contracts'), ('finanz319.hold.', 'fin_invoices'),
                          ('mollie.id.', 'fin_attempts'), ('mollie.corrections.', 'fin_attempts')):
        _require(not _cursor(db, f"""SELECT 1 FROM meta m LEFT JOIN {parent} p
                 ON p.id=CAST(substr(m.key,?) AS INTEGER)
                 WHERE m.key GLOB ? AND (p.id IS NULL OR m.key!=?||p.id) LIMIT 1""",
                 (len(prefix)+1,prefix+'*',prefix)).fetchone())
    for prefix in ('vertrag.v1.pausen.','vertrag.v1.parteien.','finanz319.month.','wp.link.','wp.card.'):
        _require(not _cursor(db, """SELECT 1 FROM meta WHERE key GLOB ? AND key NOT GLOB ?
                 AND key NOT GLOB ? LIMIT 1""", (prefix+'*', *(prefix+s+'.*' for s in SITES))).fetchone())
    _require(not _cursor(db, """SELECT 1 FROM meta m LEFT JOIN tasks t ON
        t.id=CAST(substr(m.key,instr(m.key,'.task319.')+9) AS INTEGER)
        WHERE m.key GLOB 'ops.v1.*.task319.*' AND (t.id IS NULL OR
        m.key!='ops.v1.'||t.site||'.task319.'||t.id) LIMIT 1""").fetchone())
    _require(not _cursor(db, """SELECT 1 FROM audit WHERE action='Vertragsparteien korrigiert'
                 AND (site IS NULL OR site NOT IN (?,?)) LIMIT 1""", SITES).fetchone())


def _party(item):
    return (type(item) is dict and item.keys()=={'holder','payer'}
            and all(_text(v) and len(v)<=100 for v in item.values()))


def _positive_id(value):
    return (type(value) is str and re.fullmatch('[1-9][0-9]{0,18}',value)
            and int(value) <= _MAX)


def _reason(code, amount, attempt):
    if not _text(code):
        return False
    if attempt is None:
        return (code in ('Erstbeitrag','Folgebeitrag') and amount>0
                or code in ('Gutschrift','Widerruf') and amount<0)
    if code == 'Zahlung':
        return amount<0
    if code == 'Rücklastschrift' or re.fullmatch(r'(?:Erstattung|Rückbuchung)(?: [1-9][0-9]*)?',code):
        return amount>0
    return amount<0 and bool(re.fullmatch('Rückbuchung aufgehoben [1-9][0-9]*',code))


def _corrections(raw, status, amount, postings):
    """Auch gegenläufige Centfehler in mehreren Teilrückzahlungen erkennen."""
    data = _decode(raw)
    if not (type(data) is dict and data):
        return False
    expected=Counter()
    chargeback=False
    for key,value in data.items():
        if not (_integer(value) and 0<abs(value)<=amount):
            return False
        if _token(key,'re_') and value>0:
            expected['Erstattung',value]+=1
        elif _token(key,'chb_'):
            expected['Rückbuchung',abs(value)]+=1
            if value<0:
                expected['Rückbuchung aufgehoben',value]+=1
            else:
                chargeback=True
        else:
            return False
    total=sum(max(0,v) for v in data.values())
    target='paid' if total<amount else ('returned' if chargeback else 'refunded')
    return total<=amount and status==target and expected==postings


def _closing(item, revision):
    if not (type(item) is dict and _stamp(item.get('created')) and _text(item.get('actor')) and
            _integer(item.get('count')) and item['count']>0 and
            _integer(item.get('revision')) and item['revision']==revision and
            all(type(item.get(f)) is str and re.fullmatch('[0-9a-f]{64}',item[f])
                for f in ('digest','source'))):
        return False
    sums=item.get('sums')
    positive=('beitrag','zahlung','gutschrift','erstattung','rueckbuchung','aufhebung',
              'unpaid','credit','invoices','fees')
    return (type(sums) is dict and all(_integer(sums.get(k)) and sums[k]>=0 for k in positive)
            and all(_integer(sums.get(k)) for k in ('opening','closing','net','afterFees','manual'))
            and sums['closing']==sums['unpaid']-sums['credit']
                ==sums['opening']+sums['beitrag']-sums['gutschrift']-sums['net']
            and sums['net']==sums['zahlung']-sums['erstattung']-sums['rueckbuchung']+sums['aufhebung']
            and sums['afterFees']==sums['net']-sums['fees'])


class _State:
    """Nur die für Gegenkontrollen benötigten Verknüpfungen leben über eine Zeile hinaus."""
    def __init__(self,db,site):
        self.site = site
        profile = dict(_cursor(db,"SELECT key,value FROM meta WHERE key IN ('mode','profile.v1')"))
        self.demo = profile.get('mode')=='demo'
        self.provider = profile.get('profile.v1') in ('server-local','sandbox','local')
        self.n = dict.fromkeys(METRICS,0)
        self.members = set()
        self.tariffs = set()
        self.contracts = {}
        self.documents = set()
        self.pauses = defaultdict(list)
        self.changes = defaultdict(dict)
        self.party_log = defaultdict(list)
        self.bills = {}
        self.initial = Counter()
        self.mandates = {}
        self.mail = []
        self.busy = set()
        self.held = set()
        self.provider_ids = set()
        self.balances = defaultdict(Counter)
        self.transactions = defaultdict(Counter)
        self.corrections = defaultdict(Counter)
        self.closings = Counter()
        self.bad_bills = set()

    def check(self, condition, key='incomplete'):
        if not condition:
            self.n[key] += 1

    def contract(self,k,r):
        self.n['contracts'] += 1
        self.contracts[k] = r
        self.check(r['member_id'] in self.members and r['tariff_id'] in self.tariffs,'orphaned')
        self.check(_text(r['holder']) and _text(r['payer']),'missingPartners')
        if _text(r['request_id']):
            self.check(not altfaelle3222.legacy(r['request_id'],r['proof']),'oldReferences')
        else:
            self.check(self.demo and r['proof'] is None)
        valid = (_date(r['start']) and (r['end']=='' or _date(r['end']) and r['end']>=r['start'])
                 and r['status'] in ('active','cancelled','revoked') and _text(r['kind'])
                 and _integer(r['price']) and r['price']>=0 and _integer(r['fee']) and r['fee']>=0)
        self.check(valid)
        a,b = r['pause_from'],r['pause_to']
        if a or b:
            self.n['pauses'] += int(bool(a and b))
            self.interval(k,a,b)

    def interval(self,cid,a,b):
        c = self.contracts.get(cid)
        if c is None:
            self.n['orphaned'] += 1
            return
        if not (_date(a) and _date(b) and a<=b and _date(c['start']) and a>=c['start']
                and (c['end']=='' or _date(c['end']) and b<=c['end'])):
            self.n['incomplete'] += 1
            return
        self.pauses[cid].append((a,b))

    def history(self,group,key,raw):
        self.n['pastPauses' if group=='pauses' else 'partyChanges'] += 1
        parts = key.split('.')
        item = _decode(raw)
        if len(parts)!=6 or not _positive_id(parts[4]):
            self.n['incomplete'] += 1
            return
        cid = int(parts[4])
        if group=='pauses':
            if type(item) is not list or len(item)!=2 or item[0]!=parts[5]:
                self.n['incomplete'] += 1
            else:
                self.interval(cid,*item)
            return
        if cid not in self.contracts:
            self.n['orphaned'] += 1
            return
        if not (_positive_id(parts[5]) and type(item) is dict and
                item.keys()=={'site','contract_id','version','actor','at','before','after','reason',
                             'invoiceThrough','mandateThrough'} and item['site']==self.site and
                _integer(item['contract_id']) and item['contract_id']==cid and
                _integer(item['version']) and item['version']==int(parts[5]) and
                _stamp(item['at']) and _text(item['actor']) and _party(item['before']) and
                _party(item['after']) and item['before']!=item['after'] and
                item['reason'] in ('Schreibfehler','Namensänderung','Zuordnung korrigiert') and
                all(_integer(item[f]) and item[f]>=0 for f in ('invoiceThrough','mandateThrough'))):
            self.n['incomplete'] += 1
            return
        self.changes[cid][item['version']] = item

    def invoice(self,iid,r):
        n = self.n
        self.bills[iid] = r
        c = self.contracts.get(r['contract_id'])
        self.check(c and c['member_id']==r['member_id'],'orphaned')
        if r['initial']==1:
            self.initial[r['contract_id']] += 1
        amount,paid,credit = (_amount(r[f]) for f in ('amount','paid','credit'))
        balance = amount-paid-credit
        self.check(amount>0 and paid>=0 and 0<=credit<=amount and r['stage'] in (0,1,2,3)
                   and r['initial'] in (0,1) and r['dispute'] in (0,1)
                   and _date(r['period']) and _date(r['due']) and _integer(r['version']) and r['version']>0)
        n['invoices'] += 1
        n['invoiceCent'] += amount
        n['paidCent'] += paid
        n['creditCent'] += credit
        n['openCent'] += max(balance,0)
        n['refundCent'] += max(-balance,0)
        n['stages'] += int(_integer(r['stage']) and r['stage']>0)
        n['disputes'] += int(r['dispute']==1)
        n['reviews'] += int(bool(r['review']))

    def journal(self,r):
        iid,aid,amount = r['invoice_id'],r['attempt_id'],_amount(r['amount'])
        self.n['journalCent'] += amount
        if not _reason(r['code'],amount,aid):
            self.bad_bills.add(iid)
        entry = self.balances[iid]
        if aid is None:
            if amount>0:
                entry['charges'] += 1
                entry['amount'] += amount
            else:
                entry['credit'] -= amount
            return
        entry['paid'] -= amount
        action = self.transactions[aid]
        if action['invoice'] and action['invoice']!=iid:
            action['invalid'] += 1
        action['invoice'] = iid
        action['paid'] -= amount
        if r['code']=='Zahlung':
            action['amount'] -= amount
            action['entries'] += 1
        elif _text(r['code']):
            label=re.sub(' [0-9]+$','',r['code'])
            self.corrections[aid][label,amount]+=1

    def attempt(self,aid,r):
        n = self.n
        iid,mode,status = r['invoice_id'],r['method'],r['status']
        fee,amount = _amount(r['fee']),_amount(r['amount'])
        n['attempts'] += 1
        n['feeCent'] += fee
        pending = status in ('pending','unknown')
        settled = status in ('paid','returned','refunded')
        provider = r['provider']
        if pending:
            self.busy.add(iid)
            n[status] += 1
            n[status+'Cent'] += amount
            n['unassigned'] += int(mode in ('card','paypal') and not _token(provider,'tr_'))
        if provider is not None:
            self.check(_token(provider,'tr_') and provider not in self.provider_ids)
            self.provider_ids.add(provider)
        if mode in ('cash','transfer'):
            self.check(_text(r['request_id']) and re.fullmatch('manual:'+self.site+':[A-Z0-9][A-Z0-9_-]{5,39}',r['request_id'])
                       and status in ('paid','refunded') and not fee)
        if self.provider and mode in ('card','paypal') and not (self.demo and settled and r['request_id'] is None):
            self.check(_text(r['request_id']) and (not settled or _text(provider)))
        t = self.transactions.pop(aid,Counter())
        postings = self.corrections.pop(aid,Counter())
        ok = (amount>0 and 0<=fee<=amount and mode in ('card','paypal','sepa','cash','transfer')
              and not t['invalid'] and (not t or t['invoice']==iid))
        if settled:
            ok = ok and t['entries']==1 and t['amount']==amount
            if r['corrections'] is not None:
                ok = ok and _corrections(r['corrections'],status,amount,postings)
            elif status=='paid':
                ok = ok and not postings
            else:
                kind = 'Rücklastschrift' if status=='returned' else 'Erstattung'
                ok = ok and postings=={(kind,amount):1} and (status!='returned' or mode=='sepa')
            ok = ok and (0<t['paid']<=amount if status=='paid' else t['paid']==0)
        else:
            ok = ok and not t and not fee and (pending or status=='failed') and r['corrections'] is None
        self.check(ok,'attemptDifferences')

    def visit(self,group,k,r):
        n = self.n
        if group=='members':
            self.members.add(k)
            n['members'] += 1
            self.check(_text(r['name']) and _text(r['email']))
        elif group=='tariffs':
            self.tariffs.add(k)
        elif group=='contracts':
            self.contract(k,r)
        elif group=='documents':
            c=self.contracts.get(r['contract_id'])
            self.check(c and c['member_id']==r['member_id'],'orphaned')
            self.check(_text(r['body']) and _text(r['kind']))
            if r['kind']=='Abschluss':
                self.documents.add(r['contract_id'])
        elif group=='invoices':
            self.invoice(k,r)
        elif group=='journal':
            self.journal(r)
        elif group=='attempts':
            self.attempt(k,r)
        elif group=='holds':
            self.held.add(k)
            n['holds'] += 1
            item = _decode(r['data'])
            i = self.bills[k]
            self.check(type(item) is dict and item.get('reason') in ('Zahlungszusage','Rücksprache','Kulanz')
                       and _date(item.get('until')) and _stamp(item.get('created'))
                       and i['amount']>i['paid']+i['credit'])
        elif group in ('pauses','partyChanges'):
            self.history(group,k,r['data'])
        elif group=='partyAudit':
            match = re.fullmatch(r'V-([1-9][0-9]{0,18}) · Version ([1-9][0-9]{0,18})',r['detail'] or '')
            if match:
                self.party_log[int(match[1])].append((int(match[2]),r['actor']))
            else:
                n['incomplete'] += 1
        elif group=='mail':
            n['drafts'] += int(r['status']=='entwurf')
            self.mail.append(r)
        elif group=='mandates':
            self.mandates[k]=r['contract_id']
        elif group=='tasks':
            n['tasks'] += 1
            n['openTasks'] += int(r['status']=='Offen')
            self.check(r['member_id'] is None or r['member_id'] in self.members,'orphaned')
            self.check(_text(r['title']) and r['status'] in ('Offen','Erledigt')
                       and (r['due'] in (None,'') or _date(r['due'])))
            if r['task_info'] is not None:
                item = _decode(r['task_info'])
                if (type(item) is dict and _integer(item.get('id')) and item['id']==k and
                    type(item.get('urgent')) is bool and _integer(item.get('n')) and item['n']>0):
                    n['urgentTasks'] += int(item['urgent'] and r['status']=='Offen')
                else:
                    n['incomplete'] += 1
        elif group=='partnerChecks':
            n['partnerChecks'] += 1
            c=self.contracts.get(int(r['data'])) if _positive_id(r['data']) else None
            self.check(c and c['kind']=='wellpass' and str(c['member_id'])==k.rsplit('.',1)[-1],'orphaned')
        elif group=='partnerLinks':
            mid=k.partition(':')[0]
            self.check(_positive_id(mid) and int(mid) in self.members,'orphaned')
            self.check(_text(r['reference']))
        elif group=='partnerReports':
            n['partnerChecks'] += int(r['status']=='open')
            self.check(r['status'] in ('open','ok','resolved'))
        elif group=='partnerEvents':
            n['partnerChecks'] += int(r['pending']==1 and r['kind'] in ('epassi','wellpass'))
        elif group=='closings':
            month,_,suffix=k.rpartition('.')
            self.closings[month]+=1
            revision=self.closings[month]
            self.check(_date(month.rsplit('.',1)[-1]+'-01') and k.count('.')==4 and
                       suffix==f'{revision:08}' and _closing(_decode(r['data']),revision))

    def finish(self,cancel):
        self.n['orphaned'] += len(self.transactions)
        for cid,c in self.contracts.items():
            _poll(cancel)
            if _integer(c['price']) and _integer(c['fee']) and c['price']+c['fee']>0:
                self.check(self.initial[cid]==1)
            if _text(c['request_id']):
                self.check(cid in self.documents)
            intervals=sorted(self.pauses.get(cid,()))
            for (_,b),(a,_) in zip(intervals,intervals[1:]):
                self.check(b<a)
        for cid in self.changes.keys() | self.party_log.keys():
            _poll(cancel)
            history = self.changes.get(cid,{})
            self.check(self.party_log.get(cid,[])==[(v,history[v]['actor']) for v in sorted(history)])
            if not history:
                continue
            previous=None
            for index,version in enumerate(sorted(history),1):
                _poll(cancel)
                change=history[version]
                iid,mid=change['invoiceThrough'],change['mandateThrough']
                self.check(index==version and (previous is None or
                          (previous['after']==change['before'] and previous['invoiceThrough']<=iid and
                           previous['mandateThrough']<=mid)))
                self.check((not iid or self.bills.get(iid,{}).get('contract_id')==cid) and
                           (not mid or self.mandates.get(mid)==cid),'orphaned')
                previous=change
            self.check(all(previous['after'][k]==self.contracts[cid][k] for k in ('holder','payer')))
        sent,active=set(),set()
        for r in self.mail:
            _poll(cancel)
            iid=r['invoice_id']
            bill=self.bills[iid]
            self.check(r['status'] in ('Testpostfach','storniert','entwurf','angekündigt','ausgeführt')
                       and _date(r['planned']) and _integer(r['amount']) and r['amount']>0)
            if r['mandate_id'] is not None:
                self.check(self.mandates.get(r['mandate_id'])==bill['contract_id'],'orphaned')
                self.check(r['stage']==0 and r['kind']=='SEPA-Vorinformation'
                           and r['status'] in ('angekündigt','ausgeführt','storniert'))
            else:
                stages=('Erinnerung','Erste Mahnung','Letzte Mahnung')
                self.check(_integer(r['stage']) and r['stage'] in (1,2,3) and r['kind']==stages[r['stage']-1]
                           and r['status'] in ('Testpostfach','entwurf','storniert'))
            if r['status'] in ('entwurf','angekündigt'):
                self.check(iid not in active)
                active.add(iid)
            if r['status']=='Testpostfach':
                sent.add((iid,r['stage']))
            if r['status']=='entwurf':
                self.check(iid not in self.busy and iid not in self.held and not bill['review']
                           and not bill['dispute'] and _integer(bill['stage']) and r['stage']==bill['stage']+1
                           and r['version']==bill['version'] and r['amount']==bill['amount']-bill['paid']-bill['credit'])
        for iid,i in self.bills.items():
            _poll(cancel)
            posted=self.balances[iid]
            self.check(iid not in self.bad_bills and posted['charges']==1 and
                       all(posted[k]==i[k] for k in ('amount','paid','credit')),'individualDifferences')
            if i['stage']:
                self.check((iid,i['stage']) in sent)
        _require(all(_integer(v) for v in self.n.values()),'LIMIT')
        return self.n


def _scan(db,state,name,cancel):
    fields = _FIELDS[name]
    rows = _cursor(db,_QUERIES[name]+' ORDER BY 1',(state.site,))
    _require(tuple(col[0] for col in rows.description[1:])==fields,'SCHEMA')
    previous=None
    for row in rows:
        _poll(cancel)
        key=row[0]
        _require((type(key) is int and key>0 or _text(key)) and
                 (previous is None or type(previous) is type(key) and previous<key))
        previous=key
        state.visit(name,key,dict(zip(fields,row[1:])))
        yield row


def _merge(left,right,fields):
    a,b=next(left,None),next(right,None)
    counts=dict(added=0,removed=0,changed=0)
    changed=Counter()
    while a is not None or b is not None:
        if b is None or a is not None and a[0]<b[0]:
            counts['removed']+=1
            a=next(left,None)
        elif a is None or b[0]<a[0]:
            counts['added']+=1
            b=next(right,None)
        else:
            different=[k for k,x,y in zip(fields,a[1:],b[1:]) if type(x) is not type(y) or x!=y]
            if different:
                counts['changed']+=1
                changed.update(different)
            a,b=next(left,None),next(right,None)
    return counts,dict(changed)


def _entry(before,after,records,fields):
    _require(all(value>=0 or key=='journalCent' for item in (before,after) for key,value in item.items()))
    delta={k:after[k]-before[k] for k in METRICS if before[k]!=after[k]}
    _require(all(_integer(v) for v in delta.values()),'LIMIT')
    unchanged=not (delta or records)
    review=[k for k in _REVIEW if any(d[k] > (d['legacyReviewed'] if k=='oldReferences' else 0)
                                      for d in (before,after))]
    blockers=([] if unchanged else ['CHANGED'])+[_REVIEW[k] for k in review]
    return dict(unchanged=unchanged,before=before,after=after,delta=delta,records=records,fields=fields,
                review=review,blockers=blockers)


def _site(left,right,site,cancel):
    a,b=_State(left,site),_State(right,site)
    records,fields={},{}
    for name in _QUERIES:
        _poll(cancel)
        counts,modified=_merge(_scan(left,a,name,cancel),_scan(right,b,name,cancel),_FIELDS[name])
        if any(counts.values()):
            records[name]=counts
        if modified:
            fields[name]=modified
    for state,db in ((a,left),(b,right)):
        state.n['legacyReviewed']=altfaelle3222.reviewed(db,site,lambda: _poll(cancel))
    return _entry(a.finish(cancel),b.finish(cancel),records,fields)


def _version(db):
    return (_cursor(db,'PRAGMA data_version').fetchone()[0], db.total_changes, db.in_transaction)


def compare(left,right,*,cancel=None):
    """Liest die fachlichen Tabellen. Bestehende Lesestände und Transaktionen bleiben erhalten."""
    try:
        _poll(cancel)
        versions=(_version(left),_version(right))
        for db in (left,right):
            _poll(cancel)
            _mapping(db)
            from .settings322 import verify_history
            verify_history(db)
        report={site:_site(left,right,site,cancel) for site in SITES}
        _poll(cancel)
        _require(versions==(_version(left),_version(right)),'CHANGED')
        return report
    except ComparisonError:
        raise
    except KeyboardInterrupt:
        raise ComparisonError('CANCELLED') from None
    except sqlite3.Error as exc:
        code='SCHEMA' if getattr(exc,'sqlite_errorcode',None)==sqlite3.SQLITE_ERROR else 'IO'
        raise ComparisonError(code) from None
    except (MemoryError,OverflowError,RecursionError):
        raise ComparisonError('LIMIT') from None
    except (AttributeError,TypeError,KeyError,ValueError,IndexError):
        raise ComparisonError('DATA') from None
    except (OSError,RuntimeError):
        raise ComparisonError('IO') from None


def _numbers(values,keys):
    _require(type(values) is dict and values.keys()==set(keys))
    _require(all(_integer(n) and (n>=0 or k=='journalCent') for k,n in values.items()))
    return {k:values[k] for k in keys}


def _short(entry):
    _require(type(entry) is dict)
    before,after=(_numbers(entry[f],METRICS) for f in ('before','after'))
    for data in (before,after):
        _require(data['legacyReviewed']<=data['oldReferences'] and
                 data['urgentTasks']<=data['openTasks']<=data['tasks'] and
                 data['unassigned']<=data['pending']+data['unknown']<=data['attempts'] and
                 max(data[k] for k in ('oldReferences','missingPartners','pauses'))<=data['contracts'] and
                 max(data[k] for k in ('individualDifferences','reviews','disputes','stages','holds'))<=data['invoices'] and
                 data['attemptDifferences']<=data['attempts'])
        _require(data['openCent']-data['refundCent']==data['invoiceCent']-data['paidCent']-data['creditCent'])
        if not data['individualDifferences']:
            _require(data['openCent']-data['refundCent']==data['journalCent'])
        if not data['attemptDifferences']:
            _require(all(bool(data[k])==bool(data[k+'Cent']) and data[k]<=data[k+'Cent']
                         for k in ('unknown','pending')))
    records,fields={},{}
    r,f=entry['records'],entry['fields']
    _require(type(r) is dict and r.keys()<=GROUP_LABELS.keys() and type(f) is dict and f.keys()<=r.keys())
    for name in GROUP_LABELS:
        if name not in r:
            continue
        row=_numbers(r[name],('added','removed','changed'))
        _require(any(row.values()) and (name in f)==bool(row['changed']))
        records[name]=row
        if row['changed']:
            columns=f[name]
            _require(type(columns) is dict and columns.keys()<=set(_FIELDS[name]))
            _require(all(_integer(n) and 0<n<=row['changed'] for n in columns.values())
                     and sum(columns.values())>=row['changed'])
            fields[name]={k:columns[k] for k in _FIELDS[name] if k in columns}
    for group,key in (('members','members'),('contracts','contracts'),('invoices','invoices'),
                      ('attempts','attempts'),('tasks','tasks'),('holds','holds'),
                      ('pauses','pastPauses'),('partyChanges','partyChanges')):
        changes=records.get(group,{})
        removed,added,changed=(changes.get(k,0) for k in ('removed','added','changed'))
        _require(after[key]-before[key]==added-removed and removed+changed<=before[key]
                 and added+changed<=after[key])
    clean=_entry(before,after,records,fields)
    _require(type(entry['delta']) is dict and all(_integer(v) for v in entry['delta'].values())
             and entry['delta']==clean['delta'] and entry['unchanged'] is clean['unchanged']
             and entry['review']==clean['review'] and entry['blockers']==clean['blockers'])
    return clean


def compact(report):
    """Nur feste Standort-, Kennzahlen- und Feldnamen ausgeben. Nie Eingabeobjekte durchreichen."""
    try:
        _require(type(report) is dict and report.keys()==set(SITES))
        return {site:_short(report[site]) for site in SITES}
    except (ComparisonError,TypeError,KeyError,ValueError,RecursionError,OverflowError):
        return None
