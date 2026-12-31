"""Expliziter Mollie-Testclient, strikt vom lokalen Rechnungsjournal getrennt."""
import argparse
import http.client
import json
import os
import re
import sys
from urllib import error, parse, request

from app.common import AppError, strict_json
from app.db import default_path
from app.diagnostics import event, trace

LIMIT = 512_000
REVIEW = ' Im Mollie-Testdashboard abgleichen. Keinen weiteren Auftrag auslösen.'
SCHEMA = 'Das Antwortformat weicht vom erwarteten Testformat ab.' + REVIEW


def fail(issue, message, step='validate', status=None):
    event('mollie', step, issue, status=status)
    raise AppError(message, code=issue) from None


def check(ok, message, issue='MOLLIE_INPUT'):
    if not ok:
        fail(issue, message)


def code(value, prefix, *, response=False):
    if not isinstance(value, str) or not re.fullmatch(prefix + r'[A-Za-z0-9_-]{1,60}', value):
        if response:
            fail('MOLLIE_SCHEMA', 'Die Testantwort enthält keine gültige Kennung.' + REVIEW)
        fail('MOLLIE_INPUT', f'Kennung mit {prefix} und 1 bis 60 Buchstaben, Ziffern, Bindestrichen oder Unterstrichen eingeben.')
    return value


def amount(cents):
    check(type(cents) is int and 1 <= cents <= 10000, 'Zulässig sind 1 bis 10.000 Test-Cent.')
    return {'currency': 'EUR', 'value': f'{cents//100}.{cents%100:02d}'}


def _https(url):
    if not isinstance(url, str) or any(c.isspace() or ord(c) < 32 for c in url):
        return None
    try:
        parts = parse.urlsplit(url)
        if (parts.scheme == 'https' and parts.hostname and parts.username is None and parts.password is None
                and parts.port != 0 and '\\' not in parts.netloc):
            return parts
    except ValueError:
        pass
    return None


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class TestClient:
    def __init__(self, key):
        check(isinstance(key, str) and re.fullmatch(r'test_[a-zA-Z0-9]{10,100}', key),
              'Bitte ausschließlich SHAPEMYGYM_MOLLIE_TEST_KEY mit test_-Schlüssel setzen.')
        self._key = key

    def _api(self, path, payload=None, key=None):
        headers = {'Authorization': 'Bearer ' + self._key, 'Accept': 'application/json'}
        if key:
            headers['Idempotency-Key'] = key
        body = None
        if payload is not None:
            body = json.dumps(payload).encode('utf-8')
            headers['Content-Type'] = 'application/json'
        req = request.Request('https://api.mollie.com/v2/' + path, data=body, headers=headers)
        try:
            with request.build_opener(NoRedirect()).open(req, timeout=12) as res:
                expected = getattr(res, 'length', None)
                raw = res.read(LIMIT + 1)
        except error.HTTPError as exc:
            with exc:
                hint = {
                    401: 'Testschlüssel prüfen.',
                    403: 'Freigaben im Testprofil prüfen.',
                    404: 'Die Testkennung wurde nicht gefunden.',
                    409: 'Der Testdienst meldet einen Konflikt mit dem bisherigen Auftragsstand.',
                    422: 'Zahlart und Pflichtangaben des Testauftrags prüfen.',
                    429: 'Das Anfragelimit wurde erreicht. Bitte warten.',
                }.get(exc.code, 'Der Testdienst konnte die Anfrage nicht verarbeiten.')
                fail('MOLLIE_HTTP', hint + REVIEW, 'response', exc.code)
        except (OSError, http.client.HTTPException, ValueError) as exc:
            if isinstance(exc, TimeoutError) or isinstance(getattr(exc, 'reason', None), TimeoutError):
                fail('MOLLIE_TIMEOUT', 'Der Testdienst hat nicht rechtzeitig geantwortet.' + REVIEW, 'request')
            fail('MOLLIE_NETWORK', 'Verbindung zum Testdienst fehlgeschlagen. Netzwerk prüfen.' + REVIEW, 'request')
        if len(raw) > LIMIT or (expected is not None and expected > LIMIT):
            fail('MOLLIE_SIZE', 'Die Testantwort ist größer als 500 KiB.' + REVIEW, 'response')
        if expected is not None and len(raw) != expected:
            fail('MOLLIE_NETWORK', 'Die Testantwort wurde unvollständig übertragen.' + REVIEW, 'response')
        try:
            result = strict_json(raw)
        except AppError:
            fail('MOLLIE_JSON', 'Die Testantwort ist kein gültiges UTF-8-JSON.' + REVIEW, 'decode')
        check(isinstance(result, dict), SCHEMA, 'MOLLIE_SCHEMA')
        if path.endswith('/mandates'):
            embedded = result.get('_embedded')
            mandates = embedded.get('mandates') if isinstance(embedded, dict) else None
            check(isinstance(mandates, list) and all(isinstance(m, dict) for m in mandates), SCHEMA, 'MOLLIE_SCHEMA')
            test_mode = all(m.get('mode') == 'test' for m in mandates)
        else:
            test_mode = result.get('mode') == 'test'
        check(test_mode, 'Testmodus nicht bestätigt. Antwort verworfen. Testprofil prüfen.', 'MOLLIE_MODE')
        return result

    def customer(self, ref):
        ref = code(ref, 'TEST-')
        result = self._api('customers', {'name': 'ShapeMyGym Testkunde'}, 'smg-customer-' + ref)
        return {'customer': code(result.get('id'), 'cst_', response=True)}

    def mandates(self, customer):
        customer = code(customer, 'cst_')
        result = self._api('customers/' + customer + '/mandates')
        # Ergebnisse enthalten sensible Felder. Nur technische Kennungen und Zustände weiterreichen.
        out = []
        for m in result['_embedded']['mandates']:
            check(m.get('method') in ('directdebit', 'creditcard', 'paypal')
                  and m.get('status') in ('valid', 'pending', 'invalid'), SCHEMA, 'MOLLIE_SCHEMA')
            out.append(dict(id=code(m.get('id'), 'mdt_', response=True), method=m['method'], status=m['status']))
        return out

    def _summary(self, payment, ref, cents):
        check(payment.get('mode') == 'test' and payment.get('amount') == amount(cents)
              and payment.get('metadata') == {'reference': ref},
              'Betrag, Testmodus oder Referenz weichen vom Auftrag ab.' + REVIEW, 'MOLLIE_MISMATCH')
        check(payment.get('status') in ('open', 'canceled', 'pending', 'authorized', 'expired', 'failed', 'paid'),
              'Der Zahlungsstatus fehlt oder ist unbekannt.' + REVIEW, 'MOLLIE_SCHEMA')
        out = dict(payment=code(payment.get('id'), 'tr_', response=True), status=payment['status'], reference=ref, cents=cents)
        links = payment.get('_links', {})
        check(isinstance(links, dict), SCHEMA, 'MOLLIE_SCHEMA')
        for link in ('checkout', 'changePaymentState'):
            if link in links:
                href = links[link].get('href') if isinstance(links[link], dict) else None
                parts = _https(href)
                check(parts and (parts.hostname == 'mollie.com' or parts.hostname.endswith('.mollie.com')),
                      'Unerwartete Weiterleitung in der Antwort des Testdienstes.' + REVIEW, 'MOLLIE_SCHEMA')
                out[link] = href
        for field in ('amountRefunded', 'amountChargedBack'):
            if field in payment:
                item = payment[field]
                check(isinstance(item, dict) and item.get('currency') == 'EUR' and isinstance(item.get('value'), str)
                      and re.fullmatch(r'[0-9]{1,8}\.[0-9]{2}', item['value']), SCHEMA, 'MOLLIE_SCHEMA')
                out[field] = {'currency': 'EUR', 'value': item['value']}
        return out

    def payment(self, ref, cents, method, redirect=None, customer=None, mandate=None):
        ref = code(ref, 'TEST-')
        body = dict(description='ShapeMyGym ' + ref, amount=amount(cents), metadata={'reference': ref})
        if method == 'sepa':
            customer = code(customer, 'cst_')
            mandate = code(mandate, 'mdt_')
            m = self._api('customers/' + customer + '/mandates/' + mandate)
            check(m.get('id') == mandate and m.get('method') == 'directdebit' and m.get('status') == 'valid',
                  'Gültiges SEPA-Testmandat für dieses Testkonto auswählen. Es wurde kein Einzug angefordert.', 'MOLLIE_MANDATE')
            body.update(customerId=customer, mandateId=mandate, sequenceType='recurring')
        else:
            check(method in ('creditcard', 'paypal', 'paybybank', 'ideal'), 'Testmethode nicht unterstützt.')
            check(_https(redirect), 'Eigene HTTPS-Rücksprungadresse ohne Zugangsdaten eingeben.')
            body.update(method=method, redirectUrl=redirect)
            if customer:
                body.update(customerId=code(customer, 'cst_'), sequenceType='first')
        result = self._api('payments', body, 'smg-pay-' + ref)
        return self._summary(result, ref, cents)

    def verify(self, payment, ref, cents):
        # Alle Eingaben prüfen, bevor eine Anfrage das Gerät verlässt.
        ref = code(ref, 'TEST-')
        amount(cents)
        result = self._api('payments/' + code(payment, 'tr_'))
        check(result.get('id') == payment, 'Zahlungs-ID stimmt nicht überein.' + REVIEW, 'MOLLIE_MISMATCH')
        return self._summary(result, ref, cents)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse würde sonst eventuell vertrauliche Parameter wiedergeben.
        fail('MOLLIE_INPUT', 'Aufruf prüfen. --help zeigt die Optionen. --cents erwartet eine ganze Zahl.')


def main():
    parser = _Parser(prog='ShapeMyGym Mollie', description='Mollie-Testprofil mit erfundenen Daten testen.')
    parser.add_argument('action', choices=['customer', 'mandates', 'payment', 'verify'])
    parser.add_argument('--ref', help='Eindeutig je Testvorgang, beginnend mit TEST-')
    parser.add_argument('--method', choices=['creditcard', 'paypal', 'paybybank', 'ideal', 'sepa'])
    parser.add_argument('--customer')
    parser.add_argument('--mandate')
    parser.add_argument('--payment')
    parser.add_argument('--cents', type=int)
    parser.add_argument('--redirect')
    with trace(default_path(), 'mollie.request') as t:
        try:
            a = parser.parse_args()
            c = TestClient(os.environ.get('SHAPEMYGYM_MOLLIE_TEST_KEY'))
            if a.action == 'customer':
                out = c.customer(a.ref)
            elif a.action == 'mandates':
                out = c.mandates(a.customer)
            elif a.action == 'verify':
                out = c.verify(a.payment, a.ref, a.cents)
            else:
                out = c.payment(a.ref, a.cents, a.method, a.redirect, a.customer, a.mandate)
            event('mollie', 'finish', 'MOLLIE_OK', level='INFO')
            print(json.dumps(out, indent=2))
            return 0
        except AppError as exc:
            message = str(exc)
        except Exception as exc:
            t.record('mollie', 'execute', 'UNEXPECTED', level='ERROR', exc=exc)
            message = 'Testauftrag konnte nicht geprüft werden.' + REVIEW
        support = f'Support-ID {t.ref}' if t.available else 'Diagnose konnte nicht gespeichert werden.'
        print(message, support, file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
