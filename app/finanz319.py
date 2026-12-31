"""Prüfung des privaten Nebenbuchs. Kein Bankzugriff und keine externe Zustellung."""
from collections import defaultdict
from contextlib import contextmanager, nullcontext
import base64
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import io
import json
import re
import secrets
import threading
import time

from scripts import monatsabgleich315 as comparison
from . import finance
from .common import (AppError, TZ, addmonths, audit, ensure, iso, now, one,
                     strict_json, today)

_LIMIT = 1_000_000
_FILE_LIMIT = 16 * 1024 * 1024
_PART = 192 * 1024
_LIFETIME = 120
_RESTART = 'Übertragung unvollständig, abgelaufen oder nicht zugeordnet. Gegenjournal erneut abgleichen.'
_MAX = 2 ** 53 - 1
_FORMAT = {
    'finanz.summary': {'site', 'month'},
    'finanz.export': {'site', 'month', 'digest'},
    'finanz.chunk': {'site', 'month', 'digest', 'upload', 'size', 'offset', 'chunk'},
    'finanz.abort': {'site', 'month', 'digest', 'upload'},
    'finanz.compare': {'site', 'month', 'digest', 'csv'},
    'finanz.close': {'site', 'month', 'digest', 'csv', 'source', 'revision', 'confirmed'},
    'finanz.manual': {'site', 'invoice_id', 'version', 'amount', 'reference', 'method', 'confirmed'},
    'finanz.refund': {'site', 'invoice_id', 'version', 'attempt_id', 'confirmed'},
    'finanz.hold': {'site', 'invoice_id', 'version', 'reason', 'until'},
}
_CODES = {'Erstbeitrag': 'beitrag', 'Folgebeitrag': 'beitrag',
          'Widerruf': 'gutschrift', 'Gutschrift': 'gutschrift',
          'Zahlung': 'zahlung', 'Rücklastschrift': 'rueckbuchung',
          'Erstattung': 'erstattung', 'Rückbuchung': 'rueckbuchung',
          'Rückbuchung aufgehoben': 'aufhebung'}
_REASON = ('Zahlungszusage', 'Rücksprache', 'Kulanz')
_STALE = 'Der Stand hat sich geändert. Bitte neu laden und erneut prüfen.'


def _version(i, d):
    ensure(type(d['version']) is int and i['version'] == d['version'], _STALE, code='FIN_STALE')


def _hold(db, ctx, d):
    i = finance._inv(db, ctx, d['invoice_id'])
    _version(i, d)
    active = finance.hold(db, i['id'])
    key = finance.HOLD + str(i['id'])
    reason = d['reason']
    if reason == 'Freigabe':
        ensure(active and d['until'] == '', 'Keine aktuelle Mahnsperre.')
        db.execute('DELETE FROM meta WHERE key=?', (key,))
    else:
        ensure(not active and finance._balance(i) > 0 and reason in _REASON,
               'Offene Forderung und Grund der Mahnsperre prüfen.')
        until = iso(d['until']).isoformat()
        ensure(today() <= until <= (date.fromisoformat(today()) + timedelta(days=365)).isoformat(),
               'Wiedervorlage ab heute bis höchstens 365 Tage in die Zukunft wählen.')
        db.execute('INSERT INTO meta VALUES (?,?)',
                   (key, json.dumps(dict(reason=reason, until=until, created=now()))))
    # Eine Mahnsperre ändert weder SEPA-Vorinformation noch Zahlungsauftrag.
    db.execute("UPDATE fin_mail SET status='storniert' WHERE invoice_id=? AND status='entwurf'", (i['id'],))
    db.execute('UPDATE fin_invoices SET version=version+1 WHERE id=?', (i['id'],))
    audit(db, ctx, 'finanz.hold', f"Beleg {i['id']} · {reason} {d['until']} · Version {i['version']+1}")
    return dict(invoice_id=i['id'], active=reason != 'Freigabe')


def _local(db, ctx):
    profile = one(db, "SELECT value FROM meta WHERE key='profile.v1'")
    ensure((not profile or (profile['value'] == 'server-local' and ctx.get('server315') is True))
           and not one(db, "SELECT 1 FROM meta WHERE key='sim.slot'") and not finance.providers.active(),
           'Manuelle Testeingänge nur im lokalen Studio oder der lokalen Zentrale.')


def _refund(db, ctx, d):
    _local(db, ctx)
    a, i = finance._attempt(db, ctx, d['attempt_id'])
    ensure(d['confirmed'] is True and a['method'] in finance.MANUAL and i['id'] == finance.number(d['invoice_id'])
           and a['status'] in ('paid', 'refunded'), 'Nur den bestätigten manuellen Testeingang auswählen.')
    result = dict(invoice_id=i['id'], attempt_id=a['id'], status='refunded')
    if a['status'] == 'refunded':
        return dict(**result, duplicate=True)
    _version(i, d)
    ensure(not finance._busy(db, i['id']) and not finance._notice(db, i['id']),
           'Vor der Rückzahlung laufende Zahlungen und SEPA-Ankündigung prüfen.')
    finance._finish(db, ctx, a['id'], 'refunded')
    audit(db, ctx, 'finanz.refund', f"Beleg {i['id']} · Vorgang {a['id']} · {a['amount']} Cent")
    return dict(**result, duplicate=False)


def _manual(db, ctx, d):
    _local(db, ctx)
    i = finance._inv(db, ctx, d['invoice_id'])
    ref = d['reference']
    method = d['method']
    ensure(d['confirmed'] is True and isinstance(method, str) and method in finance.MANUAL
           and isinstance(ref, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{5,39}', ref),
           'Testeingang bestätigen und eindeutige Testreferenz mit 6 bis 40 Zeichen angeben.')
    amount = finance.number(d['amount'], field='amount')
    # Der Doppelpunkt ist für frei vergebene IDs im normalen Zahlungsweg gesperrt.
    key = 'manual:' + ctx['site'] + ':' + ref.upper()
    old = one(db, 'SELECT * FROM fin_attempts WHERE request_id=?', (key,))
    if old:
        ensure((old['invoice_id'], old['method'], old['amount']) == (i['id'], method, amount),
               'Die Referenz ist bereits für einen anderen Eingang vergeben.')
        return dict(invoice_id=i['id'], attempt_id=old['id'], status=old['status'], duplicate=True)
    _version(i, d)
    ensure(not i['review'] and not i['dispute'] and amount <= finance._balance(i)
           and not finance._busy(db, i['id']) and not finance._notice(db, i['id']),
           'Offenen Betrag, Sperren, laufende Zahlungen und SEPA-Ankündigung prüfen.')
    stamp = now()
    aid = db.execute("""INSERT INTO fin_attempts(invoice_id,method,amount,status,request_id,created,updated)
                        VALUES(?,?,?,'paid',?,?,?)""", (i['id'], method, amount, key, stamp, stamp)).lastrowid
    finance._book(db, i['id'], 'Zahlung', -amount, aid)
    finance._update(db, i['id'], paid=i['paid'] + amount,
                    stage=0 if amount == finance._balance(i) else i['stage'])
    audit(db, ctx, 'finanz.manual', f"Beleg {i['id']} · Vorgang {aid} · {method} · {amount} Cent")
    return dict(invoice_id=i['id'], attempt_id=aid, status='paid', duplicate=False)


def _classify(row):
    code = row['code']
    base = re.sub(r' [1-9][0-9]*$', '', code)
    ensure(base in _CODES and (base == code or base in ('Rückbuchung', 'Rückbuchung aufgehoben', 'Erstattung')),
           'Unbekannte Buchungsart. Journal prüfen.')
    kind = _CODES[base]
    movement = kind not in ('beitrag', 'gutschrift')
    ensure(movement == (row['attempt_id'] is not None)
           and (not movement or (row['invoice_id'] == row['owner']
                                 and row['method'] in {**finance.METHODS, **finance.MANUAL}))
           and type(row['amount']) is int and 0 < row['amount'] * comparison.SIGN[kind] < 10**12,
           'Buchung, Zahlweg oder Vorzeichen unklar. Journal prüfen.')
    fee = row['fee'] if kind == 'zahlung' else 0
    ensure(isinstance(fee, int) and 0 <= fee <= abs(row['amount']), 'Gebühr prüfen.')
    return kind, fee


def _check_month(month):
    ensure(isinstance(month, str) and re.fullmatch(r'[0-9]{4}-(0[1-9]|1[0-2])', month)
           and '1900-01' <= month <= today()[:7], 'Monat bis einschließlich heute auswählen.')


def _month(db, site, month):
    _check_month(month)
    end = addmonths(date.fromisoformat(month+'-01'), 1)
    cutoff = datetime(end.year, end.month, 1, tzinfo=TZ).astimezone(
        timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    sums = dict(opening=0, closing=0, unpaid=0, credit=0, invoices=0, fees=0,
                manual=0, net=0, afterFees=0, **dict.fromkeys(comparison.SIGN, 0))
    per_bill = defaultdict(int)
    payments = defaultdict(int)
    last_movement = {}
    chronology = {}
    records = {}
    movements = 0
    hash_value = hashlib.sha256(f'319/{site}/{month}\n'.encode())
    for r in db.execute("""SELECT l.*,i.contract_id,a.method,a.fee,a.invoice_id owner,a.request_id
            FROM fin_ledger l JOIN fin_invoices i ON i.id=l.invoice_id
            LEFT JOIN fin_attempts a ON a.id=l.attempt_id
            WHERE i.site=? AND l.created<? ORDER BY l.id""", (site, cutoff)):
        kind, fee = _classify(r)
        try:
            stamp = datetime.fromisoformat(r['created'])
            ensure(stamp.tzinfo is not None, 'UTC-Uhrzeit prüfen.')
            day = stamp.astimezone(TZ).date().isoformat()
        except (TypeError, ValueError, OverflowError):
            raise AppError('Ungültiger Buchungszeitpunkt. Journal prüfen.') from None
        iid, amount = r['invoice_id'], r['amount']
        per_bill[iid] += amount
        if r['attempt_id'] is not None:
            aid = r['attempt_id']
            payments[aid] -= amount
            # Bei gleicher Sekunde entscheidet die Journalnummer. Eine Korrektur
            # braucht bereits im betrachteten Zeitraum einen früheren Eingang.
            previous = last_movement.get(aid)
            if (previous is None and kind != 'zahlung') or (previous is not None and stamp < previous):
                chronology[aid] = iid
            last_movement[aid] = stamp
        manual_id = r['request_id'] if r['method'] in finance.MANUAL else None
        line = (r['id'], r['created'], iid, r['contract_id'], r['attempt_id'],
                r['code'], amount, fee, r['method'], manual_id)
        hash_value.update((json.dumps(line)+'\n').encode())
        if day[:7] != month:
            sums['opening'] += amount
            continue
        records['J'+str(r['id'])] = (len(records)+2, (day, f'RE-{iid:05}', kind, amount, fee))
        sums[kind] += abs(amount)
        sums['fees'] += fee
        movements += amount
        if r['method'] in finance.MANUAL:
            sums['manual'] -= amount
    sums['closing'] = sum(per_bill.values())
    sums['unpaid'] = sum(n for n in per_bill.values() if n > 0)
    sums['invoices'] = sum(n > 0 for n in per_bill.values())
    sums['credit'] = -sum(n for n in per_bill.values() if n < 0)
    sums['net'] = sums['zahlung'] - sums['erstattung'] - sums['rueckbuchung'] + sums['aufhebung']
    sums['afterFees'] = sums['net'] - sums['fees']
    ensure(all(abs(n) <= _MAX for n in sums.values()) and sums['opening'] + movements == sums['closing'],
           'Monatssummen außerhalb des Prüfbereichs.')
    # Aktuelle Sperren bis zum Stichtag, unabhängig vom historischen Forderungssaldo.
    issues = [dict(invoice=iid, attempt=aid, reason='chronology') for aid, iid in chronology.items()]
    for a in db.execute("""SELECT a.id,a.invoice_id,a.status,a.amount,
            COALESCE(SUM(-l.amount),0) AS balance,
            COALESCE(SUM(CASE WHEN l.code='Zahlung' THEN -l.amount ELSE 0 END),0) AS income
            FROM fin_attempts a JOIN fin_invoices i ON i.id=a.invoice_id
            LEFT JOIN fin_ledger l ON l.attempt_id=a.id
            WHERE i.site=? AND a.created<? GROUP BY a.id ORDER BY a.id""",
                        (site, cutoff)):
        settled = a['status'] in ('paid', 'returned', 'refunded')
        if a['status'] in ('pending', 'unknown'):
            issues.append(dict(invoice=a['invoice_id'], attempt=a['id'], reason=a['status']))
        elif (a['status'] not in finance.RESULTS or a['income'] != (a['amount'] if settled else 0)
              or not 0 <= payments[a['id']] <= a['amount']
              or not 0 <= a['balance'] <= a['amount']
              or (a['balance'] > 0) != (a['status'] == 'paid')):
            issues.append(dict(invoice=a['invoice_id'], attempt=a['id'], reason='amount'))
    # Einmal je Beleg summieren. Der heutige Belegstand berücksichtigt auch
    # nach dem Monatswechsel gebuchte Zahlungen und Korrekturen.
    for i in db.execute("""WITH totals AS (
            SELECT l.invoice_id, SUM(l.amount) AS ledger,
                SUM(CASE WHEN l.attempt_id IS NOT NULL THEN -l.amount ELSE 0 END) AS payments,
                SUM(CASE WHEN l.attempt_id IS NULL AND l.amount>0 THEN l.amount ELSE 0 END) AS charges
            FROM fin_ledger l JOIN fin_invoices i ON i.id=l.invoice_id
            WHERE i.site=? AND i.created<? GROUP BY l.invoice_id)
            SELECT i.id,i.review,i.dispute,i.amount,i.paid,i.credit,t.ledger,t.payments,t.charges
            FROM fin_invoices i LEFT JOIN totals t ON t.invoice_id=i.id
            WHERE i.site=? AND i.created<? ORDER BY i.id""", (site, cutoff, site, cutoff)):
        if (i['ledger'] != finance._balance(i) or i['paid'] != i['payments'] or
                i['amount'] != i['charges']):
            issues.append(dict(invoice=i['id'], reason='balance'))
        if i['review'] or i['dispute']:
            issues.append(dict(invoice=i['id'], reason='dispute' if i['dispute'] else 'review'))
    prefix = f'finanz319.month.{site}.{month}.'
    history = [strict_json(r[0]) for r in db.execute(
        'SELECT value FROM meta WHERE key>=? AND key<? ORDER BY key DESC', (prefix, prefix+'~'))]
    digest = hash_value.hexdigest()
    state = ('changed' if history[0]['digest'] != digest else 'closed') if history else 'open'
    return dict(site=site, month=month, digest=digest, sums=sums, count=len(records),
                issues=issues[:50], issueCount=len(issues), state=state, history=history,
                revision=len(history), complete=month < today()[:7]), records, prefix


class JournalTransfers:
    """Einmalige, kurzlebige CSV-Puffer eines Managers. Keine Dateien oder DB-Einträge."""
    def __init__(self):
        self.lock = threading.Lock()
        self.pending = {}
        self.reserved = 0

    def _remove(self, ticket):
        pending = self.pending.pop(ticket)
        pending['timer'].cancel()
        pending['data'].close()
        self.reserved -= pending['size']

    def _expire(self, ticket):
        with self.lock:
            if ticket in self.pending:
                self._remove(ticket)

    def logout(self, session):
        with self.lock:
            for ticket, pending in list(self.pending.items()):
                if pending['owner'][0] == session:
                    self._remove(ticket)

    @staticmethod
    def _owner(ctx, d):
        return ctx['_journal'], ctx['site'], ctx['role'], d['month'], d['digest']

    def _find(self, ticket, ctx, d):
        pending = self.pending.get(ticket) if isinstance(ticket, str) else None
        ensure(pending and pending['owner'] == self._owner(ctx, d), _RESTART)
        if time.monotonic() >= pending['until']:
            self._remove(ticket)
            raise AppError(_RESTART)
        return pending

    def abort(self, ctx, d):
        with self.lock:
            self._find(d['upload'], ctx, d)
            self._remove(d['upload'])
        return {}

    def append(self, ctx, d):
        _check_month(d['month'])
        ticket, size, offset, part = d['upload'], d['size'], d['offset'], d['chunk']
        ensure(isinstance(d['digest'], str) and re.fullmatch('[a-f0-9]{64}', d['digest']), _STALE)
        ensure(type(size) is int and 0 < size <= _FILE_LIMIT,
               'Nicht leeres Gegenjournal mit höchstens 16 MiB wählen.')
        ensure(type(offset) is int and 0 <= offset < size and offset % _PART == 0
               and isinstance(part, str) and 0 < len(part) <= 4 * (_PART // 3), _RESTART)
        try:
            block = base64.b64decode(part, validate=True)
        except ValueError:
            raise AppError(_RESTART) from None
        ensure(len(block) == min(_PART, size-offset), _RESTART)
        with self.lock:
            if offset == 0 and ticket == '':
                ensure(len(self.pending) < 4 and self.reserved + size <= 2 * _FILE_LIMIT,
                       'Zu viele laufende Journalprüfungen. In zwei Minuten erneut versuchen.')
                ticket = secrets.token_hex(16)
                timer = threading.Timer(_LIFETIME, self._expire, (ticket,))
                timer.daemon = True
                timer.start()
                self.pending[ticket] = dict(owner=self._owner(ctx, d), size=size, data=io.BytesIO(),
                                            until=time.monotonic()+_LIFETIME, timer=timer)
                self.reserved += size
            pending = self._find(ticket, ctx, d)
            if pending['size'] != size or pending['data'].tell() != offset:
                self._remove(ticket)
                raise AppError(_RESTART)
            pending['data'].write(block)
        return dict(upload=ticket, received=offset+len(block))

    @contextmanager
    def consume(self, ctx, d):
        ticket = d['csv']['upload']
        with self.lock:
            pending = self._find(ticket, ctx, d)
            self.pending.pop(ticket)
            pending['timer'].cancel()
        try:
            with pending['data'] as stream:
                ensure(stream.tell() == pending['size'], _RESTART)
                stream.seek(0)
                yield stream
        finally:
            with self.lock:
                self.reserved -= pending['size']


def _compare(stream, result, records):
    with stream.getbuffer() as data:
        start = 3 if data[:3] == b'\xef\xbb\xbf' else 0
        source = hashlib.sha256(data[start:]).hexdigest()
    try:
        with io.TextIOWrapper(stream, encoding='utf-8-sig', newline='') as text:
            external = comparison.parse(text, 'Gegenjournal', result['site'], result['month'])
    except comparison.Invalid as exc:
        raise AppError(str(exc), code='FIN_CSV') from None
    diff = comparison.compare_records(external, records, result['site'], result['month'])
    return dict(report=diff, source=source)


def _journal(ctx, d, transfers):
    raw = d['csv']
    if isinstance(raw, dict):
        ensure(set(raw) == {'upload'} and transfers and '_journal' in ctx, _RESTART)
        return transfers.consume(ctx, d)
    ensure(isinstance(raw, str) and 0 < len(raw.encode('utf-8')) <= _LIMIT,
           'Direktübertragung bis 1 MB. Größere Gegenjournale in der Monatsprüfung auswählen.')
    return io.BytesIO(raw.encode('utf-8'))


def handle(db, ctx, op, d, *, transfers=None):
    ensure(ctx['role'] in finance.STAFF, 'Nur für Leitung und Finanzen.', code='ACCESS_DENIED', status=403)
    ensure(op in _FORMAT and set(d) == _FORMAT[op] and d['site'] == ctx['site'],
           'Standort und Felder des Auftrags prüfen.')
    if op == 'finanz.close':
        ensure(ctx['role'] == 'admin' and d['confirmed'] is True,
               'Die Leitung muss die Herkunft des Gegenjournals bestätigen.', status=403)
    if op == 'finanz.hold':
        return _hold(db, ctx, d)
    if op == 'finanz.manual':
        return _manual(db, ctx, d)
    if op == 'finanz.refund':
        return _refund(db, ctx, d)
    if op in ('finanz.chunk', 'finanz.abort'):
        ensure(transfers and '_journal' in ctx, _RESTART)
        return transfers.append(ctx, d) if op == 'finanz.chunk' else transfers.abort(ctx, d)
    with _journal(ctx, d, transfers) if 'csv' in d else nullcontext() as stream:
        info, records, prefix = _month(db, ctx['site'], d['month'])
        if op == 'finanz.summary':
            return dict(info, limits=dict(bytes=_FILE_LIMIT, direct=_LIMIT, part=_PART, rows=comparison.MAX_ROWS))
        ensure(d['digest'] == info['digest'], _STALE, code='FIN_STALE')
        if stream is not None:
            ensure(info['count'] <= comparison.MAX_ROWS, 'Höchstens 100.000 Buchungen je Monatsprüfung.')
            checked = _compare(stream, info, records)
    if op == 'finanz.export':
        buf = io.StringIO()
        out = csv.writer(buf, delimiter=';')
        out.writerow(comparison.HEADER)
        for key, (_, (day, bill, kind, amount, fee)) in records.items():
            out.writerow([ctx['site'], day, key, bill, kind, amount, fee, 'EUR'])
        audit(db, ctx, op, f"{info['month']} · {info['count']} Buchungen")
        return dict(csv='\ufeff'+buf.getvalue())
    if op == 'finanz.compare':
        return checked
    ensure(d['source'] == checked['source'] and type(d['revision']) is int and
           d['revision'] == info['revision'], _STALE, code='FIN_STALE')
    ensure(info['complete'] and info['count'] and not info['issueCount'] and
           checked['report']['abweichungen'] == 0 and info['state'] != 'closed',
           'Nur abgeschlossene, noch ungeprüfte Monate ohne Abweichungen und offene Klärfälle festhalten.')
    n = info['revision'] + 1
    entry = dict(revision=n, actor=ctx['user'], created=now(), digest=info['digest'],
                 source=checked['source'], count=info['count'], sums=info['sums'])
    db.execute('INSERT INTO meta VALUES (?,?)', (prefix+f'{n:08}', json.dumps(entry)))
    audit(db, ctx, op, f"{info['month']} · Stand {n} · {info['count']} Buchungen · {info['digest']}")
    return entry
