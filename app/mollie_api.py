"""Mollie Payments v2. Reiner Fachadapter für EUR, ohne Netz- oder Laborsteuerung."""
from dataclasses import dataclass, field
from datetime import datetime
import http.client
import re
from urllib.parse import parse_qsl, urlsplit

PAYMENTS = "/v2/payments"
METHODS = {"card": "creditcard", "paypal": "paypal", "sepa": "directdebit"}
PAYMENT_STATES = {"open": "pending", "pending": "unknown", "authorized": "pending",
                  "paid": "paid", "failed": "failed", "expired": "failed", "canceled": "failed"}
REFUND_STATES = ("queued", "pending", "processing", "refunded", "failed", "canceled")
MAX_NUMBER = 2 ** 53 - 1


class ApiError(ValueError):
    """Ausschließlich feste Hinweise. Fremde Antworttexte können vertrauliche Daten enthalten."""

    def __init__(self, code, status=None):
        self.code, self.status = code, status
        super().__init__("Mollie · " + code + (f" · HTTP {status}" if status is not None else ""))


def _check(condition, code="MOLLIE_SCHEMA"):
    if not condition:
        raise ApiError(code)


def _token(value, prefix="", limit=128):
    return (type(value) is str and value.startswith(prefix) and 1 <= len(value)-len(prefix) <= limit
            and re.fullmatch(r"[a-zA-Z0-9_-]+", value[len(prefix):]) is not None)


def _https(url, hosts=None):
    if not (type(url) is str and 0 < len(url) <= 2048 and url.isascii()
            and all(32 < ord(c) < 127 for c in url) and "\\" not in url):
        return False
    try:
        parts = urlsplit(url)
        return bool(parts.scheme == "https" and parts.hostname and parts.username is None
                    and parts.password is None and not parts.fragment and parts.port in (None, 443)
                    and re.fullmatch(r"[A-Za-z0-9.-]+(?::443)?", parts.netloc)
                    and (hosts is None or parts.hostname in hosts))
    except ValueError:
        return False


def _eur(cents):
    return {"currency": "EUR", "value": f"{cents // 100}.{cents % 100:02d}"}


def webhook_id(body, content_type):
    """Nur die Kennung auslesen. Ein Webhook darf allein niemals eine Zahlung bestätigen."""
    _check(type(content_type) is str and re.fullmatch(
        r'application/x-www-form-urlencoded(?:[ \t]*;[ \t]*charset=(?:utf-8|"utf-8"))?',
        content_type, re.I) is not None, "MOLLIE_WEBHOOK")
    _check(type(body) is bytes and 0 < len(body) <= 512, "MOLLIE_WEBHOOK")
    try:
        fields = parse_qsl(body.decode("ascii"), strict_parsing=True, errors="strict",
                           keep_blank_values=True, max_num_fields=1)
    except ValueError:
        raise ApiError("MOLLIE_WEBHOOK") from None
    _check(len(fields) == 1 and fields[0][0] == "id" and _token(fields[0][1], "tr_"), "MOLLIE_WEBHOOK")
    return fields[0][1]


@dataclass(frozen=True)
class Order:
    method: str
    reference: str
    invoice: int
    cents: int

    def __post_init__(self):
        _check(type(self.method) is str and self.method in METHODS and _token(self.reference)
               and type(self.invoice) is int and 1 <= self.invoice <= MAX_NUMBER
               and type(self.cents) is int and 1 <= self.cents <= MAX_NUMBER, "MOLLIE_INPUT")

    def metadata(self):
        return {"reference": self.reference, "invoice": self.invoice}


@dataclass(frozen=True)
class Payment:
    id: str
    status: str
    duplicate: bool
    provider_status: str
    checkout: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Refund:
    id: str
    status: str
    duplicate: bool
    payment_id: str


class Client:
    """request(method, path, headers, body) liefert (HTTP-Code, JSON, Wiederholung).

    Der Transport ergänzt den standortgebundenen API-Schlüssel. Nur relative, vom
    Adapter konstruierte Pfade werden angefordert. Keine automatische Wiederholung.
    """
    def __init__(self, request, mode="test", checkout_hosts=("www.mollie.com", "checkout.mollie.com"),
                 *, profile_id=None):
        _check(callable(request) and mode in ("test", "live"), "MOLLIE_INPUT")
        _check(type(checkout_hosts) in (tuple, list, set, frozenset) and checkout_hosts
               and all(type(host) is str and re.fullmatch(r"[a-z0-9.-]+", host)
                       for host in checkout_hosts), "MOLLIE_INPUT")
        _check(profile_id is None or _token(profile_id, "pfl_"), "MOLLIE_INPUT")
        self.request, self.mode = request, mode
        self.checkout_hosts, self.profile_id = frozenset(checkout_hosts), profile_id

    def _invoke(self, path, body=None, key=None):
        headers = {}
        if body is not None:
            _check(_token(key, limit=100), "MOLLIE_INPUT")
            headers["Idempotency-Key"] = key
        try:
            answer = self.request("GET" if body is None else "POST", path, headers, body)
        except ApiError:
            raise
        except (OSError, http.client.HTTPException):
            raise OSError("Mollie nicht erreichbar. Den Auftrag vor erneuter Ausführung abgleichen.") from None
        except (ValueError, TypeError, RecursionError, OverflowError):
            raise ApiError("MOLLIE_SCHEMA") from None
        _check(type(answer) is tuple and len(answer) == 3)
        code, payload, duplicate = answer
        _check(type(code) is int and 100 <= code <= 599)
        if code != (200 if body is None else 201):
            raise ApiError("MOLLIE_HTTP", code)
        _check(type(duplicate) is bool and type(payload) is dict and "error" not in payload)
        return payload, duplicate

    def create(self, order, key, *, webhook_url, redirect_url=None, customer_id=None, mandate_id=None):
        _check(type(order) is Order and _https(webhook_url), "MOLLIE_INPUT")
        body = dict(description=f"ShapeMyGym {order.invoice}", amount=_eur(order.cents),
                    metadata=order.metadata(), webhookUrl=webhook_url)
        if order.method == "sepa":
            _check(redirect_url is None and _token(customer_id, "cst_")
                   and _token(mandate_id, "mdt_"), "MOLLIE_INPUT")
            body.update(sequenceType="recurring", customerId=customer_id, mandateId=mandate_id)
        else:
            _check(customer_id is None and mandate_id is None and _https(redirect_url), "MOLLIE_INPUT")
            body.update(method=METHODS[order.method], redirectUrl=redirect_url)
        payload, duplicate = self._invoke(PAYMENTS, body, key)
        if order.method == "sepa":
            for name in ("customerId", "mandateId"):
                _check(name not in payload or payload[name] == body[name], "MOLLIE_MISMATCH")
        payment = self.verify(order, payload, payload.get("id"), duplicate)
        if order.method != "sepa" and payment.provider_status == "open":
            _check(payment.checkout is not None, "MOLLIE_CHECKOUT")
        return payment

    def get(self, order, payment_id):
        _check(type(order) is Order and _token(payment_id, "tr_"), "MOLLIE_INPUT")
        payload, duplicate = self._invoke(PAYMENTS + "/" + payment_id)
        return self.verify(order, payload, payment_id, duplicate)

    def verify(self, order, payload, payment_id, duplicate=False):
        _check(type(order) is Order and type(duplicate) is bool, "MOLLIE_INPUT")
        _check(type(payload) is dict and payload.get("resource") == "payment")
        _check(payload.get("mode") == self.mode, "MOLLIE_MODE")
        metadata = payload.get("metadata")
        _check(_token(payment_id, "tr_") and payload.get("id") == payment_id
               and payload.get("method") == METHODS[order.method]
               and payload.get("amount") == _eur(order.cents)
               and type(metadata) is dict and type(metadata.get("invoice")) is int
               and metadata == order.metadata(), "MOLLIE_MISMATCH")
        if self.profile_id is not None:
            _check(payload.get("profileId") == self.profile_id, "MOLLIE_MISMATCH")
        if "sequenceType" in payload:
            expected = "recurring" if order.method == "sepa" else "oneoff"
            _check(payload["sequenceType"] == expected, "MOLLIE_MISMATCH")
        raw = payload.get("status")
        _check(type(raw) is str and raw in PAYMENT_STATES)
        status = PAYMENT_STATES[raw]
        for name, result in (("amountRefunded", "refunded"), ("amountChargedBack", "returned")):
            if name in payload and payload[name] != _eur(0):
                # Nur genau eine Vollkorrektur ist im Studiojournal zulässig.
                _check(status == "paid" and payload[name] == _eur(order.cents), "MOLLIE_CORRECTION")
                status = result
        links = payload.get("_links", {})
        _check(type(links) is dict)
        checkout = None
        if "checkout" in links:
            item = links["checkout"]
            _check(type(item) is dict and _https(item.get("href"), self.checkout_hosts), "MOLLIE_CHECKOUT")
            if raw == "open" and order.method != "sepa":
                checkout = item["href"]
        return Payment(payment_id, status, duplicate, raw, checkout)

    def refund(self, order, payment_id, key):
        """Eine vollständige Rückzahlung anfordern, den eigenen Erstattungsstatus erhalten."""
        _check(type(order) is Order and _token(payment_id, "tr_"), "MOLLIE_INPUT")
        payload, duplicate = self._invoke(PAYMENTS + "/" + payment_id + "/refunds",
                                          {"amount": _eur(order.cents)}, key)
        return self._refund(order, payload, payment_id, payload.get("id"), duplicate)

    def get_refund(self, order, payment_id, refund_id):
        _check(type(order) is Order and _token(payment_id, "tr_")
               and _token(refund_id, "re_"), "MOLLIE_INPUT")
        payload, duplicate = self._invoke(PAYMENTS + "/" + payment_id + "/refunds/" + refund_id)
        return self._refund(order, payload, payment_id, refund_id, duplicate)

    def _refund(self, order, payload, payment_id, refund_id, duplicate):
        _check(payload.get("resource") == "refund" and payload.get("status") in REFUND_STATES)
        _check(payload.get("mode") == self.mode, "MOLLIE_MODE")
        _check(_token(refund_id, "re_") and payload.get("id") == refund_id
               and payload.get("paymentId") == payment_id
               and payload.get("amount") == _eur(order.cents), "MOLLIE_MISMATCH")
        return Refund(refund_id, payload["status"], duplicate, payment_id)

    def _correction(self, order, payment_id, kind, payload, expected_id=None):
        """Die API hat unterschiedliche Felder für Erstattung und Chargeback."""
        refund = kind == "refunds"
        _check(type(payload) is dict and payload.get("resource") == kind[:-1])
        item_id = payload.get("id")
        _check(_token(item_id, "re_" if refund else "chb_") and
               (expected_id is None or item_id == expected_id) and
               payload.get("paymentId") == payment_id, "MOLLIE_MISMATCH")
        amount = _cents(payload.get("amount"))
        _check(0 < amount <= order.cents, "MOLLIE_CORRECTION")
        _check(payload.get("mode", None if refund else self.mode) == self.mode, "MOLLIE_MODE")
        created = _instant(payload.get("createdAt"))
        if refund:
            status = payload.get("status")
            _check(status in REFUND_STATES)
        else:
            reversed_at = payload.get("reversedAt")
            _check(reversed_at is None or _instant(reversed_at) >= created)
            status = "returned" if reversed_at is None else "reversed"
        return Correction(item_id, payment_id, amount, status, created)

    def _detail(self, order, payment_id, kind, item_id):
        _check(type(order) is Order and _token(payment_id, "tr_")
               and kind in ("refunds", "chargebacks")
               and _token(item_id, "re_" if kind == "refunds" else "chb_"), "MOLLIE_INPUT")
        payload, _ = self._invoke(f"{PAYMENTS}/{payment_id}/{kind}/{item_id}")
        return self._correction(order, payment_id, kind, payload, item_id)

    def get_chargeback(self, order, payment_id, chargeback_id):
        return self._detail(order, payment_id, "chargebacks", chargeback_id)

    def refund_detail(self, order, payment_id, refund_id):
        """Enthält auch Teilbeträge, im Gegensatz zum Vollerstattungsauftrag des Spiels."""
        return self._detail(order, payment_id, "refunds", refund_id)

    def list_refunds(self, order, payment_id):
        return self._list(order, payment_id, "refunds")

    def list_chargebacks(self, order, payment_id):
        return self._list(order, payment_id, "chargebacks")

    def _list(self, order, payment_id, kind):
        _check(type(order) is Order and _token(payment_id, "tr_")
               and kind in ("refunds", "chargebacks"), "MOLLIE_INPUT")
        base = f"{PAYMENTS}/{payment_id}/{kind}"
        prefix = "re_" if kind == "refunds" else "chb_"
        path, items, cursor = base, {}, None
        for _ in range(4):
            page, _duplicate = self._invoke(path)
            links, embedded = page.get("_links"), page.get("_embedded")
            _check(type(links) is dict and type(embedded) is dict)
            rows = embedded.get(kind)
            _check(type(rows) is list and type(page.get("count")) is int
                   and len(rows) == page["count"] <= 250)
            if cursor:
                _check(rows and type(rows[0]) is dict and rows[0].get("id") == cursor)
            for raw in rows:
                item = self._correction(order, payment_id, kind, raw)
                _check(item.id not in items, "MOLLIE_MISMATCH")
                items[item.id] = item
            if links.get("next") is None:
                return tuple(items.values())
            # Niemals eine vom Provider gelieferte URL versenden. Nur den Cursor übernehmen.
            nxt = links["next"]
            _check(rows and type(nxt) is dict and _https(nxt.get("href"), {"api.mollie.com"}))
            link = urlsplit(nxt["href"])
            _check(link.path == base)
            query = link.query.split("&")
            _check(1 <= len(query) <= 2 and all(re.fullmatch(
                r"from=[A-Za-z0-9_-]+|limit=[1-9][0-9]{0,2}", q) for q in query))
            args = dict(q.split("=") for q in query)
            cursor = args.get("from")
            _check(len(args) == len(query) and _token(cursor, prefix) and cursor not in items
                   and int(args.get("limit", "50")) <= 250)
            path = base + "?from=" + cursor + ("&limit=" + args["limit"] if "limit" in args else "")
        raise ApiError("MOLLIE_PAGINATION")

    def reconcile(self, order, payment_id, previous=None):
        """Lesender Abgleich. Eine Korrektur erfordert konsistente Summen, Liste und Detail."""
        _check(type(order) is Order and _token(payment_id, "tr_"), "MOLLIE_INPUT")
        payload, duplicate = self._invoke(PAYMENTS + "/" + payment_id)
        payment = self.verify(order, {k:v for k,v in payload.items() if k not in
                                     ("amountRefunded", "amountChargedBack")}, payment_id, duplicate)
        seen = {}
        for kind, field, prefix, final in (("refunds", "amountRefunded", "re_", "refunded"),
                                           ("chargebacks", "amountChargedBack", "chb_", "returned")):
            total = _cents(payload.get(field, _eur(0)))
            if not (total or (payment.status=="paid" and kind in payload.get("_links", {})) or
                    any(key.startswith(prefix) for key in previous or {})):
                continue
            _check(payment.status == "paid" and total <= order.cents, "MOLLIE_CORRECTION")
            items = self._list(order, payment_id, kind)
            _check(sum(i.cents for i in items if i.status == final) == total, "MOLLIE_CORRECTION")
            for item in items:
                if item.status in (final, "reversed"):
                    _check(len(seen) < 8, "MOLLIE_CORRECTION")
                    detail = self._detail(order, payment_id, kind, item.id)
                    _check(item == detail, "MOLLIE_MISMATCH")
                    seen[item.id] = -item.cents if item.status == "reversed" else item.cents
        _check(sum(max(v, 0) for v in seen.values()) <= order.cents, "MOLLIE_CORRECTION")
        for key, old in (previous or {}).items():
            _check(seen.get(key) == old or (key.startswith("chb_") and old > 0 and
                    seen.get(key) == -old), "MOLLIE_MISMATCH")
        return payment, seen


@dataclass(frozen=True)
class Correction:
    id: str
    payment_id: str
    cents: int
    status: str
    created: datetime


def _instant(value):
    _check(type(value) is str and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:[.][0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})", value))
    try:
        return datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError:
        raise ApiError("MOLLIE_SCHEMA") from None


def _cents(amount):
    _check(type(amount) is dict and set(amount) == {"currency", "value"} and amount["currency"] == "EUR")
    raw = amount["value"]
    _check(type(raw) is str and re.fullmatch(r"(?:0|[1-9][0-9]{0,13})[.][0-9]{2}", raw))
    cents = int(raw.replace(".", ""))
    _check(cents <= MAX_NUMBER)
    return cents


def read_path(path):
    """Erlaubt nur vom eigenen GET-Adapter erzeugte Pfade ohne fremde URL-Parameter."""
    value = r"[A-Za-z0-9_-]{1,128}"
    base = rf"/v2/payments/tr_{value}"
    if re.fullmatch(base, path):
        return True
    for kind, prefix in (("refunds", "re_"), ("chargebacks", "chb_")):
        pattern = base + "/" + kind + rf"(?:/{prefix}{value}|\?from={prefix}{value}(?:&limit=([1-9][0-9]{{0,2}}))?)?"
        matched = re.fullmatch(pattern, path)
        if matched:
            return not matched[1] or int(matched[1]) <= 250
    return False
