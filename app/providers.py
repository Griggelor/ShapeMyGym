"""Adaptergrenze für die geschlossene Testumgebung. Kein produktiver Transport."""
from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time

from . import providers_local as lab
from .providers_http import Transport
from .providers_wire import transaction as _transaction
from .common import AppError, SITES, ensure, one, strict_json
from .diagnostics import defer_partner_reports, event

_CTX = threading.local()
_OFFLINE = "Das lokale Testnetz antwortet nicht. Spielstand prüfen und den Simulator neu starten."
_MISMATCH = "Der Vorgang passt nicht zur Antwort des Testnetzes. Vor dem Wiederholen den gespeicherten Stand prüfen."


class PartnerHost:
    """Der Simulator besitzt den Testpartner und gibt nur lokale Verbindungsdaten weiter."""

    def __init__(self, path, callback_port):
        lab.require(lab.integer(callback_port, 1, 65535))
        config = dict(path=str(Path(path).absolute()) if path is not None else None,
                      callback=callback_port)
        options = (dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name == "nt"
                   else dict(start_new_session=True))
        self._process = subprocess.Popen(
            [sys.executable, "-X", "utf8", "-B", "-m", "app.providers_local"],
            cwd=Path(__file__).resolve().parents[1], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, **options)
        self.pid = self._process.pid
        try:
            self._start(config)
        except BaseException:
            self.close()
            raise

    def _start(self, config):
        self._process.stdin.write(json.dumps(config).encode("ascii") + b"\n")
        self._process.stdin.flush()
        hello = queue.Queue(maxsize=1)

        def read_ready():
            try:
                hello.put(self._process.stdout.readline(256))
            except (OSError, ValueError):
                hello.put(b"")

        try:
            threading.Thread(target=read_ready, daemon=True).start()
            data = strict_json(hello.get(timeout=10))
            if (not isinstance(data, dict) or not lab.integer(data.get("port"), 1, 65535)
                    or not lab.reference(data.get("key"))):
                raise ValueError
            self.port, self.key = data["port"], data["key"]
        except (queue.Empty, ValueError):
            raise OSError("Das lokale Testnetz konnte nicht gestartet werden. Partnerstand prüfen.") from None

    @property
    def alive(self):
        return self._process.poll() is None

    def close(self):
        proc = self._process
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2)
        finally:
            proc.stdout.close()


class LinkedBackend(Transport):
    """Manager-Adapter. Der Partnerprozess und seine Datenbank gehören dem Simulator."""

    def __init__(self):
        self._key = os.urandom(32).hex()
        self._exchange_lock = threading.RLock()
        self._closed = False
        self.port = None
        self._listen()
        self.callback_port = self._hooks.server_port

    def attach(self, port, key):
        """Eine einmalige Bindung an die vom Simulator zugewiesene Instanz."""
        with self._exchange_lock:
            lab.require(not self._closed and self.port is None
                        and lab.integer(port, 1, 65535) and port != self.callback_port
                        and lab.reference(key))
            self.port, self._key = port, key
            try:
                self._probe()
            except BaseException:
                self.port, self._key = None, self._hooks.key
                raise
            self._hooks.key = key

    def _probe(self):
        # Reine Leseprobe ohne synthetischen Testbesuch oder Veränderung des Journals.
        response = self._control("/v1/ready", {})
        lab.require(set(response) == {"v", "callback"}
                    and lab.integer(response["v"], lab.VERSION, lab.VERSION)
                    and lab.integer(response["callback"], self.callback_port, self.callback_port))

    @property
    def _connected(self):
        return not self._closed and self.port is not None and self._worker.is_alive()

    @property
    def alive(self):
        with self._exchange_lock:
            if not self._connected:
                return False
            try:
                self._probe()
            except (OSError, ValueError, http.client.HTTPException):
                return False
            return True

    def close(self):
        with self._exchange_lock:
            if self._closed:
                return
            self._closed = True
            if self._worker.is_alive():
                self._hooks.shutdown()
                self._worker.join(timeout=2)
            self._hooks.server_close()

    def exchange(self, request):
        with self._exchange_lock:
            if not self._connected:
                raise OSError("Testnetz beendet")
            lab.message_fields(request)
            if request.get("provider")=="epassi" and request.get("op") in ("link","admission"):
                from .aggregator_lab import exchange
                with defer_partner_reports():
                    return exchange(self,request)
            if request.get("op") == "link" and request.get("provider") == "wellpass":
                return self._link(request)
            if request.get("op") == "admission" and request.get("provider") == "wellpass":
                return self._visit(request)
            if request.get("op") in ("start", "finish", "return", "refund", "replay"):
                return self._money(request, _option("webhook", "normal"))
            return self._control(lab.ENDPOINT, request)


class Backend(LinkedBackend):
    """Komplettstart mit eigenem Testpartner im bisherigen Labor."""

    def __init__(self, path=None):
        super().__init__()
        self._host = None
        try:
            self._host = PartnerHost(path, self.callback_port)
            self.pid = self._host.pid
            self.attach(self._host.port, self._host.key)
        except BaseException:
            self.close()
            raise

    @property
    def _connected(self):
        return super()._connected and self._host is not None and self._host.alive

    @property
    def alive(self):
        return self._connected

    def close(self):
        try:
            super().close()
        finally:
            if self._host is not None:
                self._host.close()


@contextmanager
def use(backend, site, callback=None, config=None, *, rehearsal=False):
    """Pro Thread und Transaktion. None ist nur für isolierte lokale Prüffälle gedacht."""
    previous = getattr(_CTX, "active", None)
    previous_rehearsal = getattr(_CTX, "rehearsal", False)
    if backend is not None:
        ensure(site in SITES, "Standort des Testnetzes prüfen.")
    _CTX.rehearsal = rehearsal and backend is not None
    _CTX.active = None if backend is None else (backend, site, callback, dict(config or {}))
    try:
        yield
    finally:
        _CTX.active = previous
        _CTX.rehearsal = previous_rehearsal


def reply_time(start, scenario, observed):
    """Nur die isolierte Schichtprobe hat eine vollständig vorgegebene Partnerlaufzeit."""
    planned = start + (2.1 if scenario == "late" else .1)
    if getattr(_CTX, "rehearsal", False):
        return planned
    return max(observed, planned)


def active():
    return getattr(_CTX, "active", None) is not None


def _option(key, default):
    return _CTX.active[3].get(key, default) if active() else default


def _call(site, op, provider, identity, data, validate):
    """Am Antwortweg ausschließlich geprüfte Zustände in die Geschäftsschicht lassen."""
    backend, scope, callback, _ = _CTX.active
    ensure(scope == site and site in SITES, "Der Anbieter gehört zu einem anderen Standort.",
           code="PROVIDER_MISMATCH")
    key = lab.signature([site, op, identity])
    request = dict(v=lab.VERSION, site=site, op=op, provider=provider, id=key, data=data)
    start = time.monotonic()
    status, duplicate = "mismatch", False
    component = "access" if provider in lab.NETWORKS else "finance"
    try:
        reply = backend.exchange(request)
        lab.require(type(reply) is dict and set(reply) == {"v", "digest", "duplicate", "result"})
        lab.require(lab.integer(reply["v"], lab.VERSION, lab.VERSION) and reply["digest"] == lab.signature(request))
        lab.require(type(reply["duplicate"]) is bool and type(reply["result"]) is dict)
        result = reply["result"]
        lab.require(validate(result))
        duplicate, status = reply["duplicate"], result["status"]
        if op == "admission" and status == "ok" and data["scenario"].startswith("wrong_"):
            status = data["scenario"]
        return result
    except (OSError, http.client.HTTPException):
        status = "offline"
        event(component, "connect", "PROVIDER_UNAVAILABLE")
        raise AppError(_OFFLINE, code="PROVIDER_UNAVAILABLE") from None
    except (KeyError, TypeError, ValueError, RecursionError, OverflowError):
        event(component, "response", "PROVIDER_MISMATCH")
        raise AppError(_MISMATCH, code="PROVIDER_MISMATCH") from None
    finally:
        if callback is not None:
            info = dict(op=op, provider=provider, status=status,
                        ms=max(0, round((time.monotonic()-start)*1000)),
                        duplicate=duplicate, ref=key[:12])
            if op == "return_plan" and status in ("scheduled", "cleared"):
                info["delay"] = result["delay"]
            mode = _option("webhook", "normal")
            if op == "finish" and mode in ("late", "lost", "duplicate") and data["target"] in ("paid", "failed"):
                info["scenario"] = "webhook_" + mode
            callback("provider", info)


def _proof(c, issued):
    return lab.signature([c["site"], c["kind"], c["member_id"], c["id"], issued])


def verify(c, op, issued=None):
    if not active():
        return
    identity = [c["kind"], c["member_id"]]
    data = dict(member=c["member_id"])
    if op == "checkin":
        data.update(contract=c["id"], proof=_proof(c, issued))
        identity.append(data["proof"])
    _call(c["site"], op, c["kind"], identity, data,
          lambda result: result == {"status": "ok"})


def scenario(network, selected):
    if selected != "normal":
        return selected
    value = _option(network, "normal")
    ensure(value in lab.FAULTS, "Partner-Testfall prüfen.")
    return value


def _admission_data(c, proof, first, selected):
    return dict(scenario=selected if selected in lab.FAULTS else "normal", first=first,
                member=c["member_id"], receipt=proof["id"] if proof else 0, contract=c["id"],
                proof=_proof(c, proof["issued"]) if proof else "")


def admission_reference(c, proof, first, selected, digest):
    """Nur reguläre Wellpass-Anfragen im lokalen Labor können den Erstbesuch verbuchen."""
    if not active() or not proof or c["kind"]!="wellpass":
        return None
    data = _admission_data(c,proof,first,selected)
    if data["scenario"]!="normal":
        return None
    key = lab.signature([c["site"],"admission",digest])
    request = dict(v=lab.VERSION,site=c["site"],op="admission",provider=c["kind"],id=key,data=data)
    return dict(key=key,digest=lab.signature(request),first=first)


def read_admission(entry, original):
    """Vorhandene lokale Quittung abgleichen. Der Prüfweg löst keinen Besuch aus."""
    message = ("Partnerquittung zum ursprünglichen Check-in fehlt oder widerspricht dem Vorgang. "
               "Den zugehörigen lokalen Partnerbestand prüfen. Der Zugang bleibt gesperrt.")
    ensure(active() and entry["kind"]=="wellpass" and type(original) is dict
           and set(original)=={"key","digest","first"} and type(original["first"]) is bool
           and lab.reference(original["key"]) and lab.reference(original["digest"]),
           message,code="PROVIDER_MISMATCH")

    def valid(result):
        return result=={"status":"missing"} or (
            set(result)=={"status","site","network","member","receipt","firstAdmission"}
            and result["status"]=="ok" and result["site"]==entry["site"]
            and result["network"]==entry["kind"] and result["firstAdmission"] is original["first"]
            and lab.integer(result["member"]) and result["member"]==entry["member_id"]
            and lab.integer(result["receipt"]) and result["receipt"]==entry["proof_id"])

    try:
        result = _call(entry["site"],"admission_check","wellpass",original["key"],
                       dict(key=original["key"],digest=original["digest"]),valid)
    except AppError as exc:
        raise AppError(message,code=exc.code) from exc
    return result.get("firstAdmission")


def admission(c, proof, first, selected, digest):
    data = _admission_data(c,proof,first,selected)

    def valid(result):
        if result.get("status") in ("ok", "late"):
            return (set(result) == {"status", "site", "member", "receipt", "network", "firstAdmission"}
                    and type(result["firstAdmission"]) is bool and type(result["member"]) is int
                    and type(result["receipt"]) is int and type(result["site"]) is str
                    and type(result["network"]) is str)
        return set(result) == {"status"} and result["status"] in (
            "interrupted", "lost", "missing", "malformed", "denied", "stale")

    if active():
        try:
            result = _call(c["site"], "admission", c["kind"], digest, data, valid)
        except AppError:
            raise TimeoutError from None
    else:
        result = lab.admission(c["site"], c["kind"], data)
    status = result["status"]
    if status in ("interrupted", "lost"):
        raise TimeoutError
    if status == "stale":
        return {"status": "stale"}
    if status == "malformed":
        return {"firstAdmission": "false"}
    if status == "missing":
        return {"status": "App-Check-in fehlt"}
    if status == "denied":
        return {"status": "Partnerstatus abgelehnt"}
    if status == "late" and selected != "late":
        raise TimeoutError
    return dict(result, status="ok")


def automatic_payment(method):
    status = "paid" if method == "sepa" else _option("payment", "paid")
    ensure(status in ("pending", "paid", "unknown", "failed"), "Testantwort für die Zahlung prüfen.")
    return status


def payment(site, attempt, target, fee=0):
    """Normale Zahlungsanforderung, Rückmeldung und Folgebuchung sind getrennte Schritte."""
    if not active():
        return target
    ensure(site == _CTX.active[1], "Standort des Zahlungsvorgangs prüfen.", code="PROVIDER_MISMATCH")
    prior = "new" if target == "pending" else attempt["status"]
    op = {"pending": "start", "returned": "return", "refunded": "refund"}.get(target, "finish")
    txn = _transaction(site, attempt)
    data = dict(txn=txn, invoice=attempt["invoice_id"], currency="EUR",
                amount=attempt["amount"], fee=fee if target == "paid" else 0,
                prior=prior, target=target)

    if op in ("refund", "return") and attempt["request_id"] is None:
        data["historic"] = True  # Vorgegebene Zahlungsbeispiele aus der lokalen Ersteinrichtung.
    verified = getattr(_CTX, "reconciled", None)
    if verified is not None:
        ensure(verified == (site, attempt["id"], attempt["method"], data),
               _MISMATCH, code="PROVIDER_MISMATCH")
        _CTX.reconciled = None
        return target

    def valid(result):
        deferred = (op == "finish" and _option("webhook", "normal") in ("late", "lost")
                    and target in ("paid", "failed"))
        return (set(result) == {"status", "txn", "amount", "fee", "invoice", "currency"}
                and result["txn"] == txn and result["currency"] == "EUR"
                and lab.integer(result["invoice"]) and result["invoice"] == data["invoice"]
                and lab.integer(result["amount"]) and result["amount"] == data["amount"]
                and lab.integer(result["fee"], 0) and result["fee"] == (0 if deferred else data["fee"])
                and result["status"] == ("unknown" if deferred else target))

    try:
        return _call(site, op, attempt["method"], [txn, prior], data, valid)["status"]
    except AppError:
        if op in ("return", "refund"):
            raise
        # Eine verlorene Bestätigung ist kein gescheiterter Zahlungsvorgang.
        event("finance", "response", "PAYMENT_UNKNOWN")
        return "unknown"


def replay_webhooks(db, ctx):
    """Erneute Zustellung und Statusabgleich über dieselbe Finanzfunktion wie im Normalfall."""
    from . import finance
    site = ctx.get("site")
    ensure(active() and _CTX.active[1] == site and ctx.get("demo") is True
           and db.in_transaction and ctx.get("role") in finance.STAFF
           and one(db, "SELECT 1 FROM meta WHERE key='sim.slot'"),
           "Abgleich erfordert Finanzrechte und einen aktiven Spielstand.")
    attempts = db.execute("""SELECT a.* FROM fin_attempts a JOIN fin_invoices i ON i.id=a.invoice_id
                             WHERE i.site=? AND a.status IN ('pending','unknown') ORDER BY a.id""",
                          (site,)).fetchall()
    result = dict(checked=len(attempts), booked=0, pending=0)
    for attempt in attempts:
        txn = _transaction(site, attempt)
        data = dict(txn=txn, invoice=attempt["invoice_id"], amount=attempt["amount"],
                    currency="EUR", prior=attempt["status"])

        def valid(reply):
            return (set(reply) == {"status", "txn", "amount", "fee", "invoice", "currency"}
                    and reply["txn"] == txn and reply["currency"] == "EUR"
                    and lab.integer(reply["amount"]) and reply["amount"] == data["amount"]
                    and lab.integer(reply["invoice"]) and reply["invoice"] == data["invoice"]
                    and reply["status"] in ("pending", "paid", "failed")
                    and lab.integer(reply["fee"], 0, data["amount"] if reply["status"] == "paid" else 0))

        reply = _call(site, "replay", attempt["method"], [txn, attempt["status"]], data, valid)
        if reply["status"] == "pending":
            result["pending"] += 1
            continue
        # Der GET-Befund gilt für genau einen Aufruf mit identischer Zuordnung.
        # Das Management bucht. Der Adapter löst keine weitere Statusänderung beim Anbieter aus.
        data.update(target=reply["status"], fee=reply["fee"])
        _CTX.reconciled = site, attempt["id"], attempt["method"], data
        try:
            done = finance.handle(db, ctx, "finish", dict(attempt_id=attempt["id"],
                                                         result=reply["status"], fee=reply["fee"]))
            ensure(done["status"] == reply["status"] and _CTX.reconciled is None,
                   _MISMATCH, code="PROVIDER_MISMATCH")
            result["booked"] += 1
        finally:
            _CTX.reconciled = None
    return result


def return_delay(site, seed, debits, rate, forced):
    """Die Bank entscheidet über den Rücklauf. Ohne Antwort bleibt die Prüfung ausstehend."""
    data = dict(seed=seed, debits=debits, rate=rate, forced=forced)
    if not active():
        return lab.return_plan(site, data)["delay"]

    def valid(result):
        return (set(result) == {"status", "delay"} and lab.integer(result["delay"], 0, 3)
                and result["status"] == ("scheduled" if result["delay"] else "cleared"))

    result = _call(site, "return_plan", "sepa", [seed, debits, rate, forced], data, valid)
    return result["delay"]


def settle_month(db, ctx, period, discrepancy=False):
    """Erzeugt zwei Testberichte über bestätigte Bewegungen. Keine automatische Klärung."""
    from . import access
    ensure(db.in_transaction and ctx["role"] in access.BILLING and ctx.get("demo") is True
           and one(db, "SELECT 1 FROM meta WHERE key='sim.slot'"),
           "Testberichte erfordern Finanzrechte und einen separaten Spielstand.")
    site = ctx["site"]
    ensure(site in SITES and type(period) is str and re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])", period)
           and type(discrepancy) is bool, "Standort, Berichtsmonat und Testfall prüfen.")
    lines = [";".join(access.COLUMNS)]
    out = dict(new=0, duplicates=0, differences=0, visits=0)
    pending = one(db,"""SELECT COUNT(*) AS n FROM access_events WHERE site=? AND pending=1
                         AND kind IN ('epassi','wellpass') AND substr(day,1,7)=?""",(site,period))["n"]
    if pending:
        out["pending"] = pending
    for network in lab.NETWORKS:
        if one(db, "SELECT id FROM access_reports WHERE site=? AND partner=? AND period=?",
               (site, network, period)):
            out["duplicates"] += 1
            continue
        count = one(db, f"""SELECT count(*) AS visits FROM access_events WHERE site=? AND kind=?
                       AND substr(day,1,7)=? AND {access.VISIT_SQL}""",
                    (site, network, period))["visits"]
        data = dict(period=period, visits=count, discrepancy=discrepancy)
        fields = ("visits", "excluded", "credited", "unit", "credit", "payout")

        def valid(result):
            return (set(result) == {*fields, "period", "status"} and result["period"] == period
                    and result["status"] in ("ok", "difference") and result["visits"] == count
                    and all(lab.integer(result[k], 0, 999999999) for k in fields))

        if active():
            result = _call(site, "statement", network, [network, period, count, discrepancy], data, valid)
        else:
            result = lab.statement(data)
        out["visits"] += count
        out["differences"] += int(result["status"] == "difference")
        lines.append(";".join([site, network, period] + [str(result[k]) for k in fields]))
    if len(lines) > 1:
        out["new"] = access.handle(db, ctx, "import", {"csv": "\n".join(lines)})["new"]
    return out
