"""Loopback-Transport der Management-Adapter. Absolute URLs und Weiterleitungen sind ausgeschlossen."""
from http.server import BaseHTTPRequestHandler
import http.client
import json
import re
import secrets
import threading

from . import providers_local as lab, providers_wire as wire, providers_state as state
from .common import SITES, strict_json
from .diagnostics import measured_request
from . import wellpass_api, mollie_api
from .providers_local import require


class Webhook(BaseHTTPRequestHandler):
    """Eingang für klassische Mollie-ID. Das Ergebnis kommt erst aus GET nach dem HTTP-Ack."""
    def log_message(self, *args):
        pass

    def _accept(self):
        require(self.path == wire.HOOK_PATH and self.headers.get_all("Host") == [self.server.host]
                and not self.headers.get_all("Transfer-Encoding") and not self.headers.get_all("Origin")
                and self.headers.get_all("Content-Type") == ["application/x-www-form-urlencoded"])
        tokens = self.headers.get_all("X-Test-Key", [])
        require(len(tokens) == 1 and tokens[0].isascii())
        site = next((s for s in SITES if secrets.compare_digest(
            tokens[0], wire.credential(self.server.key, s, "hook"))), None)
        require(site and self.headers.get_all("Content-Length") == ["28"])
        payment = mollie_api.webhook_id(self.rfile.read(28), self.headers["Content-Type"])
        require(re.fullmatch(wire.PAYMENT_ID, payment))
        with self.server.lock:
            key = site, payment
            require(key in self.server.receipts)
            self.server.receipts[key] += 1

    def do_POST(self):
        try:
            self._accept()
        except ValueError:
            status = 400
        else:
            status = 200
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()


class Transport:
    def _listen(self):
        self._hooks = lab.Lab((wire.ADDRESS, 0), Webhook)
        self._hooks.host = wire.ADDRESS + ":" + str(self._hooks.server_port)
        self._hooks.receipts = {}
        self._hooks.lock = threading.Lock()
        self._hooks.key = self._key
        self._worker = threading.Thread(target=self._hooks.serve_forever, args=(.05,), daemon=True)
        self._worker.start()

    @measured_request
    def _http(self, method, path, headers, body=None, binary=False):
        if not self._connected:
            raise OSError("Testnetz beendet")
        if body is not None:
            body = json.dumps(body, separators=(",", ":"), allow_nan=False).encode("ascii")
            headers = {"Content-Type": "application/json", **headers}
        conn = http.client.HTTPConnection(wire.ADDRESS, self.port, timeout=.75 if path in ("/member-validation","/checkin-validation") else (3 if not binary else 30))
        try:
            conn.request(method, path, body, headers)
            response = conn.getresponse()
            limit = state.MAX_SNAPSHOT if binary else 4096
            if not binary and path.startswith(wire.ACCOUNTS) and method == "GET":
                limit = 512 * 1024
            count = response.getheader("Content-Length", "")
            require(re.fullmatch(r"[0-9]{1,9}", count) and 0 <= int(count) <= limit)
            raw = response.read(int(count))
            require(len(raw) == int(count))
            if binary:
                require(response.status == 200 and response.getheader("Content-Type") == "application/octet-stream")
                return raw
            require(response.getheader("Content-Type") == "application/json")
            if method == "PUT" and path.endswith("/rfids") and not raw:
                return response.status, None, response.getheader("Idempotent-Replayed") == "true"
            return response.status, strict_json(raw) if raw else {}, response.getheader("Idempotent-Replayed") == "true"
        finally:
            conn.close()

    def snapshot(self):
        """Serialisierte, konsistente Partnerdatenbank des aktiven Spielstands."""
        return self._http("POST", "/v1/snapshot", {"X-Test-Key": self._key}, {}, binary=True)

    def _control(self, path, request):
        code, result, _ = self._http("POST", path, {"X-Test-Key": self._key}, request)
        require(code == 200 and type(result) is dict)
        return result

    def passage(self, sample):
        try:
            result = self._control("/v1/passage", sample)
            state = result.get("status")
            if state in ("late", "missed", "offline") and set(result) == {"status"}:
                return result
            require(state in ("reported", "uncertain")
                    and set(result) == {"status","at","reader","source","count","confidence","direction"}
                    and all(result[key] == sample[key] for key in ("at","reader","source","count"))
                    and result["direction"] == ("entry" if state == "reported" else "unknown")
                    and (state != "reported" or sample["direction"] == "entry")
                    and lab.integer(result["confidence"], 0, 100))
            return result
        except (OSError, ValueError, http.client.HTTPException):
            return {"status": "offline"}

    @staticmethod
    def _answer(request, result, duplicate):
        return dict(v=lab.VERSION, digest=lab.signature(request), duplicate=duplicate, result=result)

    def _link(self, request):
        # Journalisiert den Auftrag. Eine erfolgreiche Verknüpfung erfordert zusätzlich
        # das Konto der Gegenstelle oder den Nachweis der bestehenden Zuordnung.
        result = self._control(lab.ENDPOINT, request)
        site, member = request["site"], request["data"]["member"]
        expected = wire.account(site, member)
        profile = wire.registration(site, member)
        try:
            account = self.wellpass_client(site).register(profile)
        except wellpass_api.Error as exc:
            if (exc.status, exc.code) != (409, "membershipExists"):
                raise
            # Kompatibilität zum lokalen Protokoll 3.2. Kein externer Fallback.
            account = self._control("/v1/linked", dict(site=site, member=member))["accountId"]
        require(account == expected)
        return result

    def wellpass_client(self,site):
        return wellpass_api.Client(self._http,wire.credential(self._key,site,"wellpass"))

    def _visit(self, request):
        site, data = request["site"], request["data"]
        # Nur die Spielsteuerung kennt das Störprofil.
        prepared = self._control("/v1/prepare", request)
        account = wire.account(site, data["member"])
        require(prepared["accountId"] == account)
        mode = data["scenario"]
        try:
            first = self.wellpass_client(site).admission(account)
        except wellpass_api.Error as exc:
            if exc.status == 403 and exc.code in wire.DENIALS:
                outcome = dict(status=wire.DENIALS[exc.code])
            elif exc.status == 500:
                outcome = dict(status="lost" if mode == "lost" else "interrupted")
            elif exc.status == 200 and exc.code == "invalidResponse":
                outcome = dict(status="malformed")
            else:
                raise
        else:
            outcome = dict(status="late" if mode == "late" else "ok",
                           firstAdmission=first, site="?" if mode == "wrong_site" else site,
                           network="?" if mode == "wrong_net" else "wellpass",
                           member=0 if mode == "wrong_account" else data["member"],
                           receipt=data["receipt"])
        return self._answer(request, outcome, prepared["duplicate"])

    def _mollie(self, site, path, body=None, key=None):
        headers = {"Authorization": wire.credential(self._key, site, "mollie")}
        if key:
            headers["Idempotency-Key"] = key
        return self._http("GET" if body is None else "POST", wire.PAYMENTS + path, headers, body)

    def mollie_client(self,site):
        def send(method,path,headers,body):
            require(path.startswith(wire.PAYMENTS))
            suffix = path[len(wire.PAYMENTS):]
            if method == "GET":
                return self._mollie(site,suffix)
            return self._mollie(site,suffix,body,headers["Idempotency-Key"])
        return mollie_api.Client(send,checkout_hosts=("studio.invalid",))

    def _money(self, request, mode):
        site, method, op = request["site"], request["provider"], request["op"]
        data = request["data"]
        ref = data["txn"]
        require(lab.reference(ref) and lab.integer(data["invoice"]) and lab.integer(data["amount"])
                and data["currency"] == "EUR" and method in wire.METHODS)
        if op != "replay":
            require(lab.integer(data["fee"], 0, data["amount"]))
        if op == "start":
            require(data["prior"] == "new" and data["target"] == "pending" and data["fee"] == 0)
        if op == "refund":
            require(data["prior"] == "paid" and data["target"] == "refunded" and data["fee"] == 0)
        payment_id = wire.payment_id(ref)
        client = self.mollie_client(site)
        order = mollie_api.Order(method, ref, data["invoice"], data["amount"])
        require(mode in wire.DELIVERIES)
        if op != "finish" or data["target"] not in ("paid", "failed"):
            mode = "normal"
        # Pro Vorgang ist das Empfangsfenster nur während einer erwarteten Meldung offen.
        fee = 0
        key = site, payment_id
        with self._hooks.lock:
            self._hooks.receipts[key] = 0
        try:
            if op == "start":
                options = (dict(customer_id="cst_" + ref[:12], mandate_id="mdt_" + ref[-12:])
                           if method == "sepa" else dict(redirect_url=wire.REDIRECT))
                if method=="sepa":
                    from .mandate_api import before_collection
                    before_collection(self,site,ref,options)
                payment = client.create(order,"pay-"+ref,webhook_url=wire.WEBHOOK,**options)
                require(payment.id == payment_id and payment.status == "pending")
                status, duplicate = payment.status, payment.duplicate
            else:
                fee = data.get("fee", 0)
                ready = True
                if op == "refund":
                    try:
                        before = client.get(order,payment_id)
                    except mollie_api.ApiError as exc:
                        if exc.status != 404:raise
                        self._control("/v1/legacy", request)
                    else:
                        require(before.status in ("paid", "refunded"))
                    refund = client.refund(order,payment_id,"refund-"+ref)
                    require(refund.status == "refunded")
                    duplicate = refund.duplicate
                elif op == "replay":
                    reply = self._control("/v1/redeliver", {"txn": ref, "site": site})
                    ready, duplicate = reply["ready"], False
                    require(type(ready) is bool)
                    fee = reply.get("fee", 0)
                else:
                    reply = self._control("/v1/outcome", dict(request, delivery=mode))
                    duplicate = reply["duplicate"]
                    require(type(duplicate) is bool)
                notices = self._hooks.receipts[key]
                if mode in ("late", "lost"):
                    require(not notices)
                    status = "unknown"
                elif not ready:
                    require(not notices)
                    status = "pending"
                else:
                    expected = 0 if data.get("target") == "unknown" else 2 if mode == "duplicate" else 1
                    require(notices == expected)
                    duplicate = duplicate or notices > 1
                    status = client.get(order,payment_id).status
            outcome = dict(status=status, txn=ref, invoice=data["invoice"], amount=data["amount"],
                           currency="EUR", fee=fee if status == "paid" else 0)
            return self._answer(request, outcome, duplicate)
        finally:
            with self._hooks.lock:
                self._hooks.receipts.pop(key, None)
