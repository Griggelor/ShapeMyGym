"""Privates Testnetz. Eigene Datenbank, kein Zugriff auf Studio, Management oder externe Dienste."""
from contextlib import closing
import http.client
from hashlib import sha256
from .loopback_http import LoopbackHandler
from socketserver import TCPServer
import json
import re
import secrets
import sqlite3
import sys
import threading

from .common import SITES, strict_json, now
from . import providers_state as state, providers_wire as wire
from .providers_wire import signature, Conflict

VERSION = 1
ENDPOINT = "/v1/exchange"
NETWORKS = ("epassi", "wellpass")
METHODS = ("card", "paypal", "sepa")
FAULTS = ("normal", "lost", "late", "malformed", "interrupted", "denied",
          "wrong_site", "wrong_account", "wrong_net")


def require(ok):
    if not ok:
        raise ValueError("Format")


def integer(value, minimum=1, maximum=2**53-1):
    return type(value) is int and minimum <= value <= maximum


def reference(value):
    return type(value) is str and re.fullmatch("[a-f0-9]{64}", value)


def remember(table, key, value):
    table.put(key, value)


def admission(site, provider, data):
    """Gemeinsames Testformat des Prüfkatalogs und des getrennten Prozesses."""
    require(set(data) == {"scenario", "first", "member", "receipt", "contract", "proof"})
    require(integer(data["contract"]) and (reference(data["proof"]) if data["receipt"] else data["proof"] == ""))
    mode = data["scenario"]
    require(mode in FAULTS and type(data["first"]) is bool)
    require(integer(data["member"]) and integer(data["receipt"], 0))
    if mode in ("interrupted", "lost", "malformed"):
        return {"status": mode}
    if not data["receipt"]:
        return {"status": "missing"}
    if mode == "denied":
        return {"status": "denied"}
    return dict(status="late" if mode == "late" else "ok", firstAdmission=data["first"],
                site=site if mode != "wrong_site" else "?",
                member=data["member"] if mode != "wrong_account" else 0,
                network=provider if mode != "wrong_net" else "?", receipt=data["receipt"])


def statement(data):
    require(set(data) == {"period", "visits", "discrepancy"})
    require(type(data["period"]) is str and re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])", data["period"]))
    visits = data["visits"]
    require(integer(visits, 0, 1999999) and type(data["discrepancy"]) is bool)
    credited = visits - int(visits > 0 and data["discrepancy"])
    return dict(status="difference" if credited < visits else "ok", period=data["period"],
                visits=visits, excluded=0, credited=credited, unit=500,
                credit=credited*500, payout=credited*500)


def return_plan(site, data):
    """Einen deterministischen Bankrücklauf in virtuellen Tagen vormerken."""
    require(site in SITES and set(data) == {"seed", "debits", "rate", "forced"})
    seed, debits = data["seed"], data["debits"]
    require(integer(seed, 1, 999999) and integer(debits) and integer(data["rate"], 0, 100))
    require(type(data["forced"]) is bool)
    key = f"{seed}/{site}/{debits}".encode("ascii")
    roll = int.from_bytes(sha256(key).digest()[:8], "big")
    delay = 1 if data["forced"] else (1 + (roll // 100) % 3 if roll % 100 < data["rate"] else 0)
    return dict(status="scheduled" if delay else "cleared", delay=delay)


def message_fields(request):
    require(type(request) is dict and set(request) == {"v", "site", "op", "provider", "id", "data"})
    site, op, provider, key, data = (request[k] for k in ("site", "op", "provider", "id", "data"))
    require(integer(request["v"], VERSION, VERSION) and site in SITES and reference(key))
    require(type(op) is str and type(data) is dict)
    return site, op, provider, key, data


def _api_link(pid, suffix=""):
    path = wire.PAYMENTS + "/" + pid + ("/" + suffix if suffix else "")
    return {"href":"https://studio.invalid" + path, "type":"application/hal+json"}


class Engine:
    """Der Partnerdienst besitzt alle Zustände unabhängig vom Verwaltungsvorgang."""

    def __init__(self, db=None):
        self.db = db or state.open_journal()
        self.persistent = bool(self.db.execute("PRAGMA database_list").fetchone()[2])
        for name in ("replies", "payments", "checkins", "accounts", "latest",
                     "admitted", "idempotency", "ids", "settlements", "corrections"):
            setattr(self, name, state.Bucket(self.db, name))
        # Die Vorbereitung eines Tests ist auf die aktuelle Instanz beschränkt.
        self.prepared = {}

    def exchange(self, request):
        site, op, provider, key, data = message_fields(request)
        digest = signature(request)
        if provider=="wellpass" and op=="admission_check":
            # Das Labor liest ausschließlich die ursprüngliche Antwort. Weder
            # den Check-in erneut einlösen noch eine zweite Quittung anlegen.
            require(set(data)=={"key","digest"} and reference(data["key"]) and reference(data["digest"]))
            previous = self.replies.get((site,data["key"]))
            require(previous and previous["digest"]==data["digest"])
            result = previous["result"]
            if result["status"] in ("missing","denied","stale"):
                result = {"status":"missing"}
            else:
                require(result["status"]=="ok" and result.get("network")==provider
                        and result.get("site")==site and integer(result.get("member"))
                        and self.admitted.get((site,provider,result["member"])) is True)
            return dict(v=VERSION,digest=digest,duplicate=False,result=result)
        message = (site, key)
        if message in self.replies:
            previous = self.replies[message]
            if previous["digest"] != digest:
                raise Conflict
            return dict(previous, duplicate=True)
        if provider in NETWORKS:
            if op == "link":
                require(set(data) == {"member"} and integer(data["member"]))
                result = {"status": "ok"}
            elif op == "checkin":
                require(set(data) == {"member", "contract", "proof"} and integer(data["member"]))
                require(integer(data["contract"]) and reference(data["proof"]))
                account = site, provider, data["member"], data["contract"]
                remember(self.checkins, account, data["proof"])
                if provider == "wellpass":
                    self.latest.put((site, data["member"]), data["contract"])
                result = {"status": "ok"}
            elif op == "statement":
                result = statement(data)
            else:
                require(op == "admission")
                result = admission(site, provider, data)
                if data["receipt"]:
                    account = site, provider, data["member"], data["contract"]
                    # Nur die flüchtige 2.0-Probe übernimmt einen früheren Nachweis.
                    fallback = None if self.persistent else data["proof"]
                    if self.checkins.get(account, fallback) != data["proof"]:
                        result = {"status": "stale"}
                    elif data["scenario"] == "normal":
                        if provider == "wellpass":
                            user = site, provider, data["member"]
                            result["firstAdmission"] = user not in self.admitted and (self.persistent or data["first"])
                            self.admitted.put(user, True)
                        remember(self.checkins, account, "")
                    else:
                        remember(self.checkins, account, data["proof"])
        elif provider == "sepa" and op == "return_plan":
            result = return_plan(site, data)
        else:
            require(provider in METHODS)
            result = self._payment(site, op, provider, data)
        response = dict(v=VERSION, digest=digest, duplicate=False, result=result)
        remember(self.replies, message, response)
        return response

    def _payment(self, site, op, provider, data):
        if op == "return" and data.get("historic") is True:
            self.restore_legacy(site, data, provider)
            data = dict(data)
            del data["historic"]
        require(set(data) == {"txn", "invoice", "currency", "amount", "fee", "prior", "target"})
        require(reference(data["txn"]) and integer(data["invoice"]) and data["currency"] == "EUR")
        amount, prior, target = data["amount"], data["prior"], data["target"]
        require(integer(amount) and integer(data["fee"], 0, amount))
        require(target == "paid" or not data["fee"])
        require((op == "start" and prior == "new" and target == "pending") or
                (op == "finish" and prior in ("pending", "unknown") and target in ("unknown", "paid", "failed")) or
                (op == "return" and prior == "paid" and target == "returned" and provider == "sepa") or
                (op == "refund" and prior == "paid" and target == "refunded"))
        key = site, data["txn"]
        if key in self.corrections:
            raise Conflict
        if self.persistent and op != "start" and key not in self.payments:
            raise Conflict
        if key in self.payments:
            method, invoice, value, state = self.payments[key]
            if (method != provider or invoice != data["invoice"] or value != amount
                    or (state == target == "paid" and data["fee"] != self.settlements.get(key, 0))
                    or (prior != state and not (prior == "unknown" and state in ("pending", target)))):
                raise Conflict
        remember(self.payments, key, (provider, data["invoice"], amount, target))
        self.ids.put((site, wire.payment_id(data["txn"])), data["txn"])
        if target == "paid":
            self.settlements.put(key, data["fee"])
        if target in ("refunded","returned"):
            self.corrections.put(key,dict(status=target,amount=amount,createdAt=now(),reversedAt=None))
        return dict(status=target, txn=data["txn"], invoice=data["invoice"], currency="EUR",
                    amount=amount, fee=data["fee"])

    def register(self, site, payload):
        marker = payload["membership"]["membershipId"]
        require(type(marker) is str and re.fullmatch(r"WP-[1-9][0-9]{0,15}", marker))
        member = int(marker[3:])
        require(integer(member) and payload == wire.registration(site, member))
        account = wire.account(site, member)
        if (site, member) in self.accounts:
            return 409, {"errorCode": "membershipExists"}
        self.accounts.put((site, member), account)
        self.accounts.put((site, account), member)
        del payload["membership"]["verificationTAN"]
        return 201, dict(payload, accountId=account)

    def prepare_admission(self, request):
        site, op, provider, _, data = message_fields(request)
        require(provider == "wellpass" and op == "admission")
        admission(site, "wellpass", data)  # Simulationsparameter vor dem Ablegen prüfen
        account = wire.account(site, data["member"])
        self.prepared[site, account] = request
        return dict(accountId=account, duplicate=(site, request["id"]) in self.replies)

    def visit(self, site, account):
        request = self.prepared.pop((site, account), None)
        if not request:
            from .wellpass_local import denial
            reason = denial(self, site, account)
            if reason:
                return 403, {"errorCode": reason}
            # Auch eine direkte, authentisierte Protokollprobe ohne Testfallsteuerung
            # kann den zuletzt gemeldeten App-Check-in genau einmal einlösen.
            member = self.accounts.get((site, account))
            if member is None:
                return 404, {"errorCode": "notFound", "metadata": {"entity": "ACCOUNT"}}
            contract = self.latest.get((site, member))
            proof = self.checkins.get((site, "wellpass", member, contract))
            if not proof:
                return 403, {"errorCode": "admissionDeniedInAppCheckinRequired"}
            request = dict(v=VERSION, site=site, op="admission", provider="wellpass",
                           id=signature(["direct", site, proof]),
                           data=dict(member=member, contract=contract, proof=proof,
                                     first=True, receipt=1, scenario="normal"))
        outcome = self.exchange(request)["result"]
        status = outcome["status"]
        if status == "malformed":
            return 200, {"firstAdmission": "false"}
        if status in ("interrupted", "lost"):
            return 500, {}
        if status in ("missing", "denied", "stale"):
            code = {"missing": "admissionDeniedInAppCheckinRequired", "denied": "corporateFitnessMembershipExpired",
                    "stale": "forbiddenAction"}[status]
            return 403, {"errorCode": code}
        return 200, {"firstAdmission": outcome["firstAdmission"]}

    def correct(self, request):
        """Lokale Teststeuerung für genau eine Korrektur pro Karte oder PayPal-Zahlung."""
        require(set(request)=={"site","txn","invoice","method","amount","target","correction"})
        site, ref, target = request["site"], request["txn"], request["target"]
        cents = request["correction"]
        require(site in SITES and reference(ref) and request["method"] in ("card","paypal")
                and integer(request["invoice"]) and integer(request["amount"])
                and target in ("refunded","returned","reversed") and integer(cents,1,request["amount"]))
        key = site, ref
        record = self.payments.get(key)
        if record != [request["method"],request["invoice"],request["amount"],"paid"]:
            raise Conflict
        previous = self.corrections.get(key)
        if previous:
            if previous["amount"] != cents:
                raise Conflict
            if target == "reversed" and previous["status"] == "returned":
                if not previous["reversedAt"]:
                    self.corrections.put(key,dict(previous,reversedAt=now()))
            elif previous["status"] != target or previous["reversedAt"]:
                raise Conflict
        elif target == "reversed":
            raise Conflict
        else:
            self.corrections.put(key,dict(status=target,amount=cents,createdAt=now(),reversedAt=None))
        return {"ok":True}

    def public_payment(self, site, payment_id):
        txn = self.ids.get((site, payment_id))
        if not txn:
            return None
        method, invoice, cents, status = self.payments[site, txn]
        value = wire.money(cents)
        example = state.Bucket(self.db,"test.orders").get((site,txn)) is True
        result = dict(resource="payment", id=payment_id, amount=value, mode="test",
                      metadata=dict(reference=txn, invoice=invoice), method=wire.METHODS[method],
                      description=f"ShapeMyGym {invoice}", webhookUrl=wire.TEST_WEBHOOK if example else wire.WEBHOOK,
                      status={"pending": "open", "unknown": "pending", "returned": "paid",
                              "refunded": "paid"}.get(status, status))
        correction = self.corrections.get((site,txn))
        if correction:
            status = correction["status"]
            value = wire.money(correction["amount"])
        if status == "refunded":
            result["amountRefunded"] = value
            result["_links"] = {"refunds": _api_link(payment_id, "refunds")}
        elif status == "returned":
            if not correction or not correction["reversedAt"]:
                result["amountChargedBack"] = value
            result["_links"] = {"chargebacks": _api_link(payment_id, "chargebacks")}
        if status == "pending" and method != "sepa":
            href="https://checkout.mollie.com/checkout/test-example" if example else wire.REDIRECT
            result["_links"] = {"checkout": {"href": href, "type": "text/html"}}
        return result

    def public_correction(self, site, payment_id, kind, child):
        payment = self.public_payment(site, payment_id)
        if not payment:
            return None
        ref = payment["metadata"]["reference"]
        rows = []
        is_refund = kind == "refunds"
        if kind in payment.get("_links",{}):
            ident = ("re_" if is_refund else "chb_") + ref[:22]
            # Der Zeitstempel fehlt in übernommenen Daten bis 3.3.
            correction = self.corrections.get((site,ref))
            created = correction["createdAt"] if correction else "2026-01-01T00:00:00Z"
            value = wire.money(correction["amount"]) if correction else payment["amount"]
            item = dict(resource=kind[:-1], id=ident, amount=value, paymentId=payment_id,
                        createdAt=created, _links={"self":_api_link(payment_id,kind+"/"+ident),
                                                  "payment":_api_link(payment_id)})
            if is_refund:
                item.update(status="refunded",mode="test",description="",metadata=None)
            else:
                item.update(reversedAt=correction["reversedAt"] if correction else None)
            rows.append(item)
        if child:
            return rows[0] if rows and rows[0]["id"]==child else None
        return dict(count=len(rows), _embedded={kind:rows},
                    _links={"self":_api_link(payment_id,kind),"next":None,"previous":None})

    def _order(self, site, payload):
        ref = payload["metadata"]["reference"]
        invoice = payload["metadata"]["invoice"]
        require(reference(ref) and integer(invoice))
        value = payload["amount"]["value"]
        require(type(value) is str and re.fullmatch(r"(?:0|[1-9][0-9]{0,13})[.][0-9]{2}", value))
        cents = int(value.replace(".", ""))
        payment_id = wire.payment_id(ref)
        method = {"creditcard": "card", "paypal": "paypal", None: "sepa"}[payload.get("method")]
        expected=wire.order(method,ref,invoice,cents)
        example=method!="sepa" and payload==dict(expected,redirectUrl=wire.TEST_RETURN,webhookUrl=wire.TEST_WEBHOOK)
        require(integer(cents) and (payload==expected or example))
        if (site, payment_id) in self.ids:
            raise Conflict
        self._payment(site, "start", method,
                      dict(txn=ref, invoice=invoice, amount=cents, currency="EUR",
                           fee=0, prior="new", target="pending"))
        if example:
            state.Bucket(self.db,"test.orders").put((site,ref),True)
        return self.public_payment(site, payment_id)

    def _refund(self, site, payload, payment_id):
        ref = self.ids[site, payment_id]
        method, invoice, cents, _ = self.payments[site, ref]
        require(payload == {"amount": wire.money(cents)})
        self._payment(site, "refund", method,
                      dict(txn=ref, invoice=invoice, amount=cents, currency="EUR",
                           fee=0, prior="paid", target="refunded"))
        return self.public_correction(site,payment_id,"refunds","re_"+ref[:22])

    def create(self, site, key, payload, payment_id):
        require(type(key) is str and re.fullmatch("[a-zA-Z0-9_-]{1,100}", key))
        digest = signature([payment_id, payload])
        existing = self.idempotency.get((site, key))
        if existing:
            require(existing["digest"] == digest)
            return existing["result"], True
        result = (self._refund(site, payload, payment_id) if payment_id else self._order(site, payload))
        self.idempotency.put((site, key), dict(digest=digest, result=result))
        return result, False

    def restore_legacy(self, site, data, method):
        # Nur die historischen Beispiele aus der Ersteinrichtung sowie flüchtige 2.0-Proben.
        require(not self.persistent or data.get("historic") is True)
        ref, invoice, amount = data["txn"], data["invoice"], data["amount"]
        require(site in SITES and method in METHODS and reference(ref) and integer(invoice) and integer(amount))
        payment_id = wire.payment_id(ref)
        require(data["prior"] == "paid")
        if (site, payment_id) not in self.ids:
            self.ids.put((site, payment_id), ref)
            self.payments.put((site, ref), (method, invoice, amount, "paid"))
        require(self.payments[site, ref][:3] == [method, invoice, amount])


class Handler(LoopbackHandler):
    # Kurze Antworten im Loopback sofort senden.
    disable_nagle_algorithm = True

    def log_message(self, *args):
        pass

    def _reply(self, status, result=None):
        binary = isinstance(result, bytes)
        data = result if binary else (json.dumps(result, separators=(",", ":")).encode("ascii") if result is not None else b"")
        self.send_response(status)
        self.send_header("Content-Type", "application/octet-stream" if binary else "application/json")
        if self.replayed:
            self.send_header("Idempotent-Replayed", "true")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        if data:
            self.wfile.write(data)

    def _credential(self, header, value):
        key = self.headers.get(header, "")
        return (self.headers.get_all(header) == [key] and key.isascii() and secrets.compare_digest(key, value))

    def _site(self, service):
        header = "x-api-key" if service in ("wellpass","aggregator") else "Authorization"
        return next((site for site in SITES if self._credential(
            header, wire.credential(self.server.key, site, service))), None)

    def _body(self, method="POST"):
        require(self.command == method)
        types = self.headers.get_all("Content-Type")
        require(types == ["application/json"] or (
            self.path in ("/member-validation","/checkin-validation") and types==["application/json; charset=utf-8"]))
        length = self.headers.get("Content-Length", "")
        limit = 16384 if method == "PUT" else 4096
        require(self.headers.get_all("Content-Length") == [length]
                and re.fullmatch(r"[1-9][0-9]{0,4}", length) and int(length) <= limit)
        body = self.rfile.read(int(length))
        require(len(body) == int(length))
        obj = strict_json(body)
        require(type(obj) is dict)
        return obj

    def _control(self):
        engine = self.server.engine
        if not self._credential("X-Test-Key", self.server.key):
            return 403, None
        request = self._body()
        if self.path == "/v1/correction":
            return 200,engine.correct(request)
        if self.path == "/v1/mandate":
            from .mandate_api import path
            site,ref=request["site"],request["txn"]
            require(set(request)=={"site","txn"} and site in SITES and reference(ref))
            state.Bucket(engine.db,"mandates").put((site,path("cst_"+ref[:12],"mdt_"+ref[-12:])),True)
            return 200,{"prepared":True}
        if self.path == "/v1/aggregator":
            from .aggregator_lab import prepare
            return 200, prepare(engine, request)
        if self.path == "/v1/ready":
            require(not request)
            return 200, dict(v=VERSION, callback=self.server.callback)
        if self.path == ENDPOINT:
            return 200, engine.exchange(request)
        if self.path == "/v1/passage":
            from .passage import analyze
            return 200, analyze(request)
        if self.path == "/v1/snapshot":
            return 200, state.snapshot(engine.db)
        if self.path == "/v1/linked":
            site, member = request["site"], request["member"]
            require(site in SITES and integer(member))
            return 200, {"accountId": engine.accounts[site, member]}
        if self.path == "/v1/prepare":
            return 200, engine.prepare_admission(request)
        if self.path == "/v1/wpBenefit":
            from .wellpass_local import configure
            return configure(engine, request)
        if self.path == "/v1/legacy":
            engine.restore_legacy(request["site"], request["data"], request["provider"])
            return 200, {"ok": True}
        if self.path == "/v1/redeliver":
            site, ref = request["site"], request["txn"]
            require(site in SITES and reference(ref))
            saved = engine.payments.get((site, ref))
            if not saved or saved[3] not in ("paid", "failed"):
                return 200, {"ready": False}
            self.notice = (site, wire.payment_id(ref), "normal")
            return 200, dict(ready=True, fee=engine.settlements.get((site, ref), 0))
        if self.path == "/v1/outcome":
            op, mode = request["op"], request.pop("delivery")
            require(op in ("finish", "return") and mode in wire.DELIVERIES)
            result = engine.exchange(request)
            if result["result"]["status"] in ("paid", "failed", "returned"):
                self.notice = (request["site"], wire.payment_id(request["data"]["txn"]), mode)
            return 200, {"duplicate": result["duplicate"]}
        return 404, None

    def _dispatch(self):
        if self.path.startswith("/v2/customers/"):
            from . import mandate_api
            site=self._site("mollie")
            if not site:return 401,{"status":401,"title":"Unauthorized"}
            if not mandate_api.ROUTE.fullmatch(self.path):return 404,None
            if self.command!="GET":return 405,None
            require(self.headers.get_all("Content-Length") in (None,["0"]))
            return mandate_api.reply(self.server.engine,site,self.path)
        if self.path in ("/member-validation","/checkin-validation"):
            from .aggregator_lab import answer
            if self.command!="POST":
                return 405,None
            site=self._site("aggregator")
            if not site:
                return 401,None
            return answer(self.server.engine,site,self.path,self._body())
        if self.path.startswith("/v1/"):
            return self._control()
        empty = self.headers.get_all("Content-Length") in (None, ["0"])
        if self.path.startswith(wire.ACCOUNTS) or self.path == wire.ACCOUNTS.rstrip("/"):
            site = self._site("wellpass")
            if not site:
                return (403 if "x-api-key" in self.headers else 401), {"errorCode": "missingPermission"}
            from .wellpass_local import handle
            return handle(self, site, empty)
        require(self.command in ("GET", "POST"))
        m = re.fullmatch(wire.PAYMENTS + r"(?:/(" + wire.PAYMENT_ID +
                         r")(?:/(refunds|chargebacks)(?:/((?:re_|chb_)[A-Za-z0-9_-]{1,128}))?)?)?", self.path)
        if not m:
            return 404, None
        site = self._site("mollie")
        if not site:
            return 401, {"status": 401, "title": "Unauthorized"}
        if self.command == "GET":
            require(m[1] and empty)
            data = (self.server.engine.public_correction(site,m[1],m[2],m[3]) if m[2] else
                    self.server.engine.public_payment(site,m[1]))
            return (200, data) if data else (404, {"status": 404, "title": "Not Found"})
        require(not m[1] or (m[2]=="refunds" and not m[3]))
        keys = self.headers.get_all("Idempotency-Key", [])
        require(len(keys) == 1)
        payload = self._body()
        result, self.replayed = self.server.engine.create(site, keys[0], payload, m[1])
        if m[1]:
            self.notice = (site, m[1], "normal")
        return 201, result

    def _notify(self, site, payment_id, mode):
        if mode in ("late", "lost"):
            return
        for _ in range(2 if mode == "duplicate" else 1):
            # Keine Weiterleitungen oder frei wählbare URLs. Port stammt aus der anonymen Startpipe.
            conn = http.client.HTTPConnection(wire.ADDRESS, self.server.callback, timeout=1.5)
            try:
                conn.request("POST", wire.HOOK_PATH, ("id=" + payment_id).encode("ascii"),
                             {"Content-Type": "application/x-www-form-urlencoded",
                              "X-Test-Key": wire.credential(self.server.key, site, "hook")})
                response = conn.getresponse()
                require(response.status == 200 and not response.read(1))
            finally:
                conn.close()

    def do_POST(self):
        self.replayed, self.notice = False, None
        if (self.headers.get_all("Host") != [self.server.host]
                or self.headers.get_all("Transfer-Encoding") or self.headers.get_all("Origin")):
            return self._reply(403)
        try:
            with self.server.engine.db:
                status, result = self._dispatch()
            # Erst festschreiben, dann benachrichtigen. Ein verlorener Callback rollt kein Geld zurück.
            if self.notice:
                self._notify(*self.notice)
        except Conflict:
            return self._reply(409)
        except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
            return self._reply(400)
        except (OSError, sqlite3.Error, http.client.HTTPException):
            return self._reply(500)
        self._reply(status, result)

    do_GET = do_POST
    do_PUT = do_POST


class Lab(TCPServer):
    def server_bind(self):
        super().server_bind()
        self.server_name, self.server_port = self.server_address

    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(1.5)
        return sock, addr

    def handle_error(self, request, client_address):
        pass


def serve():
    if sys.stdin.isatty() or sys.stdout.isatty():
        raise SystemExit("Das Testnetz wird von der Studioanwendung gestartet.")
    config = strict_json(sys.stdin.buffer.readline(32768))
    require(integer(config["callback"], 1, 65535))
    with closing(state.open_journal(config["path"])) as db, Lab((wire.ADDRESS, 0), Handler) as server:
        if config["path"]:
            # Eine Verbindung je Testpartner. Bei häufigen Einzelbuchungen
            # das Rollback-Journal leeren, statt die Datei pro Antwort neu
            # anzulegen und zu löschen. Commit und Synchronisation bleiben
            # vor der Antwort, die Momentaufnahme bleibt eine einzelne DB.
            db.execute("PRAGMA journal_mode=TRUNCATE").fetchone()
        server.key = secrets.token_hex(32)
        server.callback = config["callback"]
        server.host = wire.ADDRESS + ":" + str(server.server_port)
        server.engine = Engine(db)
        worker = threading.Thread(target=server.serve_forever, args=(.05,), daemon=True)
        worker.start()
        print(json.dumps({"port": server.server_port, "key": server.key}), flush=True)
        sys.stdin.buffer.read(1)  # EOF auch bei Abbruch des Elternprozesses
        server.shutdown()
        worker.join(timeout=2)


if __name__ == "__main__":
    serve()
