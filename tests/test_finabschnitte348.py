"""Vollständiger Monatsabgleich mit temporären, sitzungsgebundenen Abschnitten."""
import base64
from contextlib import closing
import hashlib
import json
import unittest

from app import db, lab_store
from app.common import AppError, sim_time
from app.server import build
from scripts import mandatsprobe330 as seed
from tests import test_finanz319 as original
from tests import test_verwaltungsvertrag325 as http

HEADER = b'\xef\xbb\xbfstandort;buchungstag;referenz;beleg;vorgang;betrag_cent;gebuehr_cent;waehrung\r\n'
PART = 196608
LIMIT = 16 * 1024 * 1024


def sized(size, count):
    """Erlaubte UTF-8-Zeilen mit kontrollierter Länge inklusive Kopf und BOM."""
    width, extra = divmod(size-len(HEADER), count)
    return HEADER + b''.join(
        (f'Nord;2026-03-15;{i:064d};{"B"*(width-105+(i < extra))};beitrag;1000000;0;EUR\r\n').encode()
        for i in range(count))


class Abschnitte(unittest.TestCase):
    setUp = original.Finanzen319.setUp
    restart = original.Finanzen319.restart
    call = original.Finanzen319.call
    report = original.Finanzen319.report
    data = original.Finanzen319.data

    def send(self, raw, request, *, stop=None, user='admin'):
        ticket = ''
        for offset in range(0, len(raw) if stop is None else stop, PART):
            body = dict(**request, upload=ticket, size=len(raw), offset=offset,
                        chunk=base64.b64encode(raw[offset:offset+PART]).decode('ascii'))
            self.assertLess(len(json.dumps(body)), 300000)
            reply = self.call('finanz.chunk', user=user, **body)
            self.assertEqual(reply['received'], min(len(raw), offset+PART))
            if ticket:
                self.assertEqual(reply['upload'], ticket)
            ticket = reply['upload']
        return dict(upload=ticket)

    def test_december_independent_source_both_sites(self):
        count = 22010
        with sim_time(seed.CLOCK):
            for site in ('Nord', 'Sued'):
                seed.seed(self.service, site, count)
        with sim_time('2027-01-03T10:00'):
            for index, site in enumerate(('Nord', 'Sued')):
                # Fester Ausgabestand aus dem synthetischen Testplan, ohne Lesezugriff auf das Journal.
                first = 21+count*index
                raw = HEADER + b''.join(
                    (f'{site};2026-12-30;J{first+i};RE-{100000*(1+index)+i};beitrag;3490;0;EUR\r\n').encode()
                    for i in reversed(range(count)))
                state = self.report(site=site, month='2026-12')
                self.assertEqual((state['count'], state['issueCount'], state['revision']), (count, 0, 0))
                request = dict(site=site, month=state['month'], digest=state['digest'])
                self.assertGreater(len(raw), 1_000_000)
                answer = self.call('finanz.compare', **request, csv=self.send(raw, request))
                self.assertEqual(answer['report']['abweichungen'], 0)
                self.assertEqual(answer['source'], hashlib.sha256(raw[3:]).hexdigest())
                save = dict(**request, source=answer['source'], confirmed=True, revision=0)
                wrong = raw.replace(b';3490;', b';3491;', 1)
                diff = self.call('finanz.compare', **request, csv=self.send(wrong, request))
                self.assertEqual(diff['report']['abweichungen'], 1)
                self.assertRaises(AppError, self.call, 'finanz.close', **dict(save, source=diff['source']),
                                  csv=self.send(wrong, request))
                duplicate = raw.replace(f';J{first};'.encode(), f';J{first+count-1};'.encode())
                with self.assertRaisesRegex(AppError, 'doppelte Referenz'):
                    self.call('finanz.close', **save, csv=self.send(duplicate, request))
                with self.assertRaisesRegex(AppError, 'unvollständig'):
                    self.call('finanz.close', **save, csv=self.send(raw, request, stop=PART))
                self.assertEqual(self.report(site=site, month='2026-12')['revision'], 0)
                saved = self.call('finanz.close', **save, csv=self.send(raw, request))
                self.assertEqual((saved['count'], saved['revision']), (count, 1))
                self.assertRaises(AppError, self.call, 'finanz.close', **save, csv=self.send(raw, request))
                self.assertEqual(self.report(site=site, month='2026-12')['revision'], 1)
                self.assertEqual(self.service.journals.reserved, 0)

    def test_utf8_limits_including_bom(self):
        req = dict(month='2026-03', digest=self.report()['digest'])
        self.assertEqual(self.report()['limits'], dict(bytes=LIMIT, direct=1000000, part=PART, rows=100000))
        for limit, count in [(1000000, 6000), (LIMIT, 100000)]:
            for n in (limit-1, limit):
                raw = sized(n, count)
                self.assertEqual(len(raw), n)
                csv = self.send(raw, req) if n > 1000000 else raw.decode()
                answer = self.call('finanz.compare', **req, csv=csv)
                self.assertEqual(answer['report']['abweichungen'], count+10)
                self.assertEqual(len(answer['report']['details']), 50)
        self.assertRaisesRegex(AppError, '16 MiB', self.send, raw+b'\n', req)
        self.assertRaisesRegex(AppError, 'Direktübertragung', self.call, 'finanz.compare',
                               **req, csv=sized(1000001, 6000).decode())
        self.assertEqual(self.service.journals.reserved, 0)

    def test_ownership_expiry_abort_logout_and_restart(self):
        req = dict(month='2026-03', digest=self.report()['digest'])
        raw = b'A'*(PART+10)
        self.assertRaises(AppError, self.send, raw, req, user='service')
        ref = self.send(raw, req, stop=1)
        other = self.service.request(None, 'login', dict(login='admin'))['session']
        self.assertRaises(AppError, self.service.request, other, 'finanz.abort',
                          dict(**req, **ref, _site='Nord', site='Nord'))
        for wrong in [dict(user='finanzen'), dict(site='Sued'), dict(month='2026-02'), dict(digest='b'*64)]:
            self.assertRaises(AppError, self.call, 'finanz.compare', **dict(req, **wrong), csv=ref)
        self.assertEqual(self.service.journals.reserved, len(raw))
        self.call('finanz.abort', **req, **ref)
        self.assertEqual(self.service.journals.reserved, 0)
        ref = self.send(raw, req, stop=1)
        self.service.journals.pending[ref['upload']]['until'] = 0
        self.assertRaises(AppError, self.call, 'finanz.abort', **req, **ref)
        self.assertEqual(self.service.journals.reserved, 0)
        ref = self.send(raw, req, stop=1)
        self.call('logout')
        self.assertEqual(self.service.journals.reserved, 0)
        self.restart()
        self.assertRaises(AppError, self.call, 'finanz.compare', **req, csv=ref)

    def test_capacity_missing_middle_and_overlapping_part(self):
        req = dict(month='2026-03', digest=self.report()['digest'])
        body = dict(**req, size=LIMIT, chunk=base64.b64encode(b'A'*PART).decode())
        def begin():
            reply = self.call('finanz.chunk', **body, upload='', offset=0)
            return reply['upload']
        first, second = begin(), begin()
        self.assertRaisesRegex(AppError, 'Zu viele', begin)
        self.assertEqual(self.service.journals.reserved, 2*LIMIT)
        for ticket, pos in ((first, PART*2), (second, 0)):
            self.assertRaises(AppError, self.call, 'finanz.chunk', **body, upload=ticket, offset=pos)
            self.assertRaises(AppError, self.call, 'finanz.compare', **req, csv=dict(upload=ticket))
        self.assertEqual(self.service.journals.reserved, 0)

    def test_single_use_bad_encoding_no_source_on_disk(self):
        req = self.data()
        raw = req.pop('csv').encode()
        ref = self.send(raw, req)
        self.call('finanz.compare', **req, csv=ref)
        self.assertRaises(AppError, self.call, 'finanz.compare', **req, csv=ref)
        for invalid in [raw+b'\xff', raw.replace(b';J1;', b';J1!;')]:
            with self.assertRaisesRegex(AppError, 'Gegenjournal'):
                self.call('finanz.compare', **req, csv=self.send(invalid, req))
        marker = b'SYNTHETISCH_348'
        ref = self.send(raw.replace(b';J1;', b';'+marker+b';'), req, user='finanzen')
        report = self.call('finanz.compare', **req, user='finanzen', csv=ref)
        self.assertNotIn(marker.decode(), json.dumps(report))
        self.assertEqual(self.service.journals.reserved, 0)
        for path in self.path.parent.rglob('*'):
            if path.is_file():
                self.assertNotIn(marker, path.read_bytes())
                self.assertNotIn(ref['upload'].encode(), path.read_bytes())

    def test_closure_requires_preview_source_and_current_ledger(self):
        with sim_time('2026-04-04T12:00'):
            req = self.data()
            raw = req.pop('csv').encode()
            source = self.call('finanz.compare', **req, csv=self.send(raw, req))['source']
            save = dict(**req, source=source, confirmed=True, revision=0)
            other = raw.replace(b'\r\n', b'\n')
            self.assertRaisesRegex(AppError, 'Stand', self.call, 'finanz.close', **save, csv=self.send(other, req))
            ref = self.send(raw, req)
            with closing(db.connect(self.path)) as conn, conn:
                conn.execute("UPDATE fin_ledger SET created='2026-03-16T00:00:00Z' WHERE id=1")
            self.assertRaisesRegex(AppError, 'Stand', self.call, 'finanz.close', **save, csv=ref)
            self.assertEqual(self.service.journals.reserved, 0)
            self.assertEqual(self.report()['revision'], 0)

    def test_split_simulator_http_no_source_or_upload_in_artifacts(self):
        raw = sized(1000001, 6000).replace(b'2026-', b'1901-')
        path = lab_store.slot_path(2, self.path.parent)
        with build(path, simulator=True) as server, http.running(server):
            token = http.Contract.post(self, server, '/api/v1', 'login', login='admin')['session']
            def post(op, **fields):
                return http.Contract.post(self, server, '/api/v1', 'finanz.'+op, token,
                                     _site='Nord', site='Nord', month='1901-03', **fields)
            digest = post('summary')['digest']
            upload = ''
            for offset in range(0, len(raw), PART):
                chunk = base64.b64encode(raw[offset:offset+PART]).decode()
                upload = post('chunk', size=len(raw), digest=digest, offset=offset,
                              upload=upload, chunk=chunk)['upload']
            result = post('compare', digest=digest, csv=dict(upload=upload))
            self.assertEqual(result['report']['abweichungen'], 6000)
            self.assertEqual(post('summary')['revision'], 0)
        for item in self.path.parent.rglob('*'):
            if item.is_file():
                contents = item.read_bytes()
                for marker in (raw[:150], chunk[:150].encode(), upload.encode()):
                    self.assertNotIn(marker, contents, item.suffix)
