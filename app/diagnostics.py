"""Technical traces only. Explicit enums on write and export. Never persist messages or payloads."""
import threading
import json
import re
import secrets
import sqlite3
import sys
import time
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

VERSION = "3.27.0"
LIMIT = 5000
KEEP_DAYS = 7
_ACTIVE = threading.local()  # One synchronous request per server thread.
OPS = set("unknown startup link.status link.attach link.detach link.command restore scheduler info setup login register logout state backup diagnostics client.report mcp.request mcp.startup mollie.request".split())
for module, names in {
    "leitung": "board create update",
    "vertrag": "preview apply parties legacyList legacyDetail legacySave",
    "finanz": "page summary export compare close hold manual refund",
    "remote": "board report ack handover close roster",
    "server": "status backup",
    "team": "grant revoke list",
    "ops": "deletionDecision photo removePhoto serviceLink draft drafts view devices mail signal release triage close plan complete stopPlan occupancy asset dossier assign analysis hours repair report publishReport postReply",
    "member": "privacy deletion exportData progress binding lockTickets receipt home calendar inbox booking message read followup workout logWorkout",
    "devices": "open signin account block list pair revoke activate logout",
    "sim": "twin rehearsal action config state play life tick trace catalog custom_catalog custom case",
    "studio": "brandRead brandSet brandPreview profileRead profileCatalog profileSet profilePreview password user toggle_user member tariff toggle_tariff contract change switch task task_page task_claim task_toggle note plan course book unbook lead convert coupon import",
    "incidents": "ask reply bill close",
    "finance": "export rules run mandate revoke_mandate finish return refund dispatch pay start probe refresh webhook mandateCheck dispute release cancel sepa_notice",
    "access": "issue link checkin scan kapri kapriProbe wpBenefit wpRecover wpExpiring wpRfid wpLookup resolve preview import settle",
    "ai": "infer configure stop issue revoke review read propose",
}.items():
    OPS.update(module+"."+name for name in names.split())
CLIENT_CODES = set("FORM_REQUIRED FORM_FORMAT FORM_RANGE FORM_LENGTH FORM_PASSWORD FORM_AMOUNT FILE_ENCODING FILE_SIZE FILE_READ UI_SCRIPT UI_PROMISE UI_REPLY UI_OFFLINE CAMERA".split())
CODES = CLIENT_CODES | set("""
MEMBER_NAME MEMBER_EMAIL MEMBER_BIRTH MEMBER_BIRTH_FUTURE MEMBER_GUARDIAN INPUT_TEXT INPUT_DATE INPUT_AMOUNT CSV_HEADER CSV_ROW_LIMIT CSV_COLUMNS CSV_ENCODING CSV_FORMAT CSV_EMPTY CSV_SIZE CSV_DUPLICATE CSV_CHANGED CSV_NO_NEW TARIFF_KIND TARIFF_TIME TARIFF_WINDOW TARIFF_U18 TARIFF_PARTNER TARIFF_PRICE COURSE_START COURSE_PAST COURSE_DST COURSE_CAPACITY USER_LOGIN USER_ROLE COUPON_VALUE COUPON_EXPIRED CONTRACT_START CONTRACT_END CONTRACT_ACTION PAUSE_TARIFF PAUSE_START PAUSE_END
PROVIDER_UNAVAILABLE PROVIDER_MISMATCH SIM_PAUSED SIM_INVALID SIM_LIMIT
OK HANDLED BUDGET_RESERVED START_BUSY START_PORT START_MODE START_VERSION START_BROWSER BEGIN COMMIT ROLLBACK ROLLBACK_FAILED REPLY_LOST SLOW CLIENT_REPORT START_FAILURE UNEXPECTED
RULE FIELD_MISSING FORMAT REQUIRED TEXT_LENGTH DATE_FORMAT CENT_FORMAT RECORD_ID
JSON_SYNTAX JSON_DUPLICATE JSON_FORMAT TEXT_ENCODING JSON_NUMBER JSON_OBJECT BAD_SIZE MEDIA_TYPE START_KEY API_VERSION SESSION
INVALID_LOGIN LOGIN_FORMAT LOGIN_LIMIT PASSWORD_FORMAT CONSENT BIRTH_REQUIRED ACCESS_DENIED OP_UNKNOWN
DB_BUSY DB_LOCKED DB_FULL DB_CONFLICT DB_MISSING DB_READONLY DB_CORRUPT DB_ERROR FILE_ACCESS FILE_ERROR TIMEOUT
LOGIN_TAKEN MEMBER_EXISTS DUPLICATE_ENTRY BOOKED COUPON_EXISTS
MODEL_OK MODEL_REFUSED MODEL_TIMEOUT MODEL_NETWORK MODEL_HTTP MODEL_SIZE MODEL_JSON MODEL_SCHEMA MODEL_SELECTION MODEL_ARGUMENTS MODEL_DENIED
MOLLIE_OK MOLLIE_CORRECTION MOLLIE_PAGINATION MOLLIE_INPUT MOLLIE_NETWORK MOLLIE_TIMEOUT MOLLIE_HTTP MOLLIE_SIZE MOLLIE_JSON MOLLIE_SCHEMA MOLLIE_MODE MOLLIE_MISMATCH MOLLIE_MANDATE
MCP_OK MCP_START MCP_SIZE MCP_JSON MCP_REQUEST MCP_ID MCP_PARAMS MCP_INIT MCP_METHOD MCP_ACCESS MCP_REJECTED MCP_DB MCP_INTERNAL
KAPRI_SIZE KAPRI_FIELDS KAPRI_TYPE KAPRI_READER KAPRI_AUTH KAPRI_QR QR_FORMAT QR_UNKNOWN QR_USED QR_EXPIRED
READER_OFFLINE CONTRACT_INACTIVE OUTSIDE_HOURS NO_CREDIT UNPAID SCAN_BLOCKED LINK_MISSING PARTNER_TIMEOUT PARTNER_LATE
CHECKIN_MISSING PARTNER_DENIED PARTNER_SCHEMA PARTNER_RECEIPT CONTACT_MISSING DOOR_CLOSED DOOR_ALARM SCAN_DENIED
PARTNER_ACCOUNT PARTNER_SITE PARTNER_NETWORK
REPORT_SIZE REPORT_HEADER REPORT_COLUMNS REPORT_SITE REPORT_PARTNER REPORT_MONTH REPORT_NUMBER REPORT_EXCLUDED REPORT_CONFLICT REPORT_LIMIT REPORT_SYNTAX REPORT_EMPTY
FIN_STALE FIN_CSV PAYMENT_AMOUNT PAYMENT_FEE PAYMENT_METHOD PAYMENT_REVIEW PAYMENT_BUSY PAYMENT_UNKNOWN PAYMENT_FAILED PAYMENT_RULES PAYMENT_STATUS
""".split())
FIELDS = set("""confirm id action coupon holder payer due role model port timeout daily monthly hour unit_cost max_cost login username password again birth consent email name site code csv token raw reader clock
eur amount fee method lead first_day second_day final_day automatic starts capacity price visits months
open_from open_to from to start end day guardian title coach kind cents expires contract_id member_id tariff_id
standort partner monat besuche ausgeschlossen gutgeschrieben satz_cent gutschrift_cent auszahlung_cent""".split())
SCRIPTS = set("reception.js altfaelle3222.js settings322.js aufgaben321.js leitung319.js vertrag319.js finanz319.js app319.js team316.js edge316.js alarm316.js server315.js remote315.js recovery.js member.js mail39.js workout.js devices.js main.js operations.js incidents.js shell.js access.js finance.js ai.js".split())
COMPONENTS = set("leitung vertrag finanz team alarm edge remote server member devices sim ops incidents api studio finance access ai database backup scheduler startup browser model mcp mollie restore".split())
STEPS = set("start connect request response decode validate select startup protocol access execute receive authorize commit rollback backup finish reply daily open export".split())
MODULES = set("app.webassets3223 app.storage3223 app.altfaelle3222 app.finanzlisten3221 app.settings322 app.lab_bridge322 app.parteien321 app.aufgaben321 app.leitung319 app.vertrag319 app.finanz319 app.app319 app.team316 app.alarm316 app.edge316 app.backup_openssl app.remote315 app.server_backup app.daemon315 app.branding app.member_session app.mobile app.workout app.member app.member_calendar app.sim_replay app.link_server app.link_manager app.link_protocol app.incidents app.passage app.lab app.manager_node app.lab_store app.sim_life app.sim_engine app.simulator app.sim_actions app.sim_billing app.providers app.server app.common app.db app.access app.studio app.finance app.ai app.scheduler app.finance_mollie app.mandate_api app.mollie_api app.mollie_journal app.providers_http app.partner_profile app.partner_webhook app.partner_manager app.wellpass_api app.wellpass_manager app.wellpass_local app.kapri_api app.kapri_probe app.aggregator_api app.aggregator_lab app.diagnostics restore mcp_stdio __main__".split())
ERROR_TYPES = set("""AppError ValueError TypeError OverflowError AttributeError IndexError KeyError PermissionError
OperationalError IntegrityError DatabaseError ProgrammingError InterfaceError IOError OSError ConnectionResetError BrokenPipeError
FileNotFoundError TimeoutError MemoryError RuntimeError AssertionError ZeroDivisionError NameError UnboundLocalError
UnicodeEncodeError UnicodeDecodeError RecursionError Exception""".split())


def choice(value, options, default=None):
    return value if type(value) is str and value in options else default


def clean_record(data):
    """Rebuild a record from permitted fields. Also applied to local files before export."""
    if type(data) is not dict:
        return None
    for name, pattern in (("ref",r"SMG-[A-F0-9]{12}"), ("utc",r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"),
                          ("version",r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}")):
        if type(data.get(name)) is not str or not re.fullmatch(pattern, data[name]):
            return None
    out = {k:data[k] for k in ("ref","version","utc")}
    for name, options, fallback in (
            ("op",OPS,"unknown"), ("component",COMPONENTS,"api"), ("step",STEPS,"execute"),
            ("level",{"INFO","WARN","ERROR"},"ERROR"), ("code",CODES,"UNEXPECTED"),
            ("field",FIELDS,None), ("exception",ERROR_TYPES,None), ("script",SCRIPTS,None)):
        value = choice(data.get(name), options, fallback)
        if value is not None:
            out[name] = value
    for name, lo, hi in (("status",100,599), ("ms",0,86400000), ("line",1,1500001), ("sqlite",0,65535)):
        value = data.get(name)
        if type(value) is int and lo <= value <= hi:
            out[name] = value
    frames = data.get("frames")
    if type(frames) is list:
        out["frames"] = [f for f in frames[:7] if type(f) is str and f.partition(":")[0] in MODULES
                         and re.fullmatch("[0-9]{1,5}", f.partition(":")[2])]
    return out


def store_path(path):
    path = Path(path)
    return path.parent/"Diagnose"/(path.name+".diagnose.sqlite3")


_TURN=threading.Condition()
_WAITING={}
_WAIT_SECONDS=1.5
_JOINABLE={}


@contextmanager
def _turn(target):
    """Diagnose je Datei in Ankunftsfolge. Keine globale Sperre während des Plattenzugriffs."""
    key=target.absolute()
    item=object()
    with _TURN:
        queue=_WAITING.setdefault(key,[])
        queue.append(item)
    try:
        with _TURN:
            if not _TURN.wait_for(lambda:queue[0] is item,timeout=_WAIT_SECONDS):
                raise TimeoutError("Diagnose momentan belegt.")
        yield
    finally:
        with _TURN:
            queue.remove(item)
            if not queue:
                del _WAITING[key]
            _TURN.notify_all()


@contextmanager
def _open(path):
    target = store_path(path)
    if target.parent.is_symlink() or target.is_symlink():
        raise OSError()
    target.parent.mkdir(mode=0o700, exist_ok=True)
    with _turn(target), closing(sqlite3.connect(target, timeout=0.25)) as db, db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, ts INTEGER, ref TEXT, record TEXT)")
        db.execute("CREATE INDEX IF NOT EXISTS age ON events(ts)")
        db.execute("DELETE FROM events WHERE ts<?", (int(time.time()) - 86400*KEEP_DAYS,))
        yield db


def _write(path, data):
    return _write_records(path,(data,))


class _Batch:
    """One writer opens SQLite. Concurrent arrivals can join until INSERT starts."""
    def __init__(self):
        self.items = {}
        self.sealed = False
        self.result = None

    def seal(self, key):
        # A later group may already be waiting for this same file at commit time.
        if not self.sealed:
            del _JOINABLE[key]
            self.sealed = True
            _TURN.notify_all()


def _store_rows(path, rows):
    key = store_path(path).absolute()
    ticket = object()
    with _TURN:
        batch = _JOINABLE.get(key)
        if batch is not None:
            batch.items[ticket] = rows
            try:
                if not _TURN.wait_for(lambda: batch.sealed, timeout=_WAIT_SECONDS):
                    return False
                # The transaction now owns these rows. Never report success before commit.
                _TURN.wait_for(lambda: batch.result is not None)
                return batch.result
            finally:
                if not batch.sealed:
                    del batch.items[ticket]
        batch = _Batch()
        batch.items[ticket] = rows
        _JOINABLE[key] = batch
    committed = False
    try:
        with _open(path) as db:
            with _TURN:
                batch.seal(key)
            db.executemany("INSERT INTO events(ts,ref,record) VALUES(?,?,?)",
                           (row for group in batch.items.values() for row in group))
            db.execute("DELETE FROM events WHERE seq <= (SELECT max(seq) FROM events)-?",(LIMIT,))
        committed = True
        return True
    finally:
        with _TURN:
            batch.seal(key)
            batch.result = committed
            _TURN.notify_all()


def _write_records(path, records):
    try:
        rows = [clean_record(data) for data in records]
        if not rows or any(row is None for row in rows):
            return False
        return _store_rows(path, [(int(time.time()), row["ref"], json.dumps(row,separators=(",",":")))
                                  for row in rows])
    except Exception:
        # Diagnostics must not roll back a completed payment or suppress the real error.
        return False


def report(path, ref="", *, only_issues=False, limit=500):
    if ref and (type(ref) is not str or not re.fullmatch("SMG-[0-9A-F]{12}", ref)):
        from .common import AppError
        raise AppError("Die Support-ID beginnt mit SMG- und hat danach zwölf Zeichen von 0 bis 9 oder A bis F.",
                       code="FORMAT")
    result, skipped, available = [], 0, True
    try:
        with _open(path) as db:
            sql = "SELECT record FROM events " + ("WHERE ref=? " if ref else "") + "ORDER BY seq DESC LIMIT ?"
            for (raw,) in db.execute(sql, (ref,LIMIT) if ref else (LIMIT,)):
                try:
                    row = clean_record(json.loads(raw)) if isinstance(raw,str) and len(raw)<4096 else None
                except (ValueError, TypeError, RecursionError):
                    row = None
                if row is None or (ref and row["ref"] != ref):
                    skipped += 1
                elif not only_issues or row["level"] != "INFO":
                    result.append(row)
                    if len(result) > limit:
                        break
    except (OSError, sqlite3.Error, ValueError):
        available = False
    return dict(version=VERSION, python=".".join(map(str, sys.version_info[:3])),
                platform=choice(sys.platform,{"linux","win32","darwin"},"other"),
                keep_days=KEEP_DAYS, max_rows=LIMIT, available=available, skipped=skipped,
                truncated=len(result)>limit, events=result[:limit])


class Trace:
    def __init__(self, path, operation):
        self.path = path
        self.op = choice(operation, OPS, "unknown")
        self.ref = "SMG-"+secrets.token_hex(6).upper()
        self.start = time.monotonic()
        self.available = True
        self._partner_reports = None
        self._pending_read = None
        self.step = "receive"

    def elapsed(self):
        return int((time.monotonic()-self.start)*1000)

    def record(self, component, step, code, *, level="WARN", status=None, duration_ms=None,
               field=None, line=None, exc=None, script=None, read_only_commit=False):
        row = dict(op=self.op, utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   version=VERSION, ref=self.ref, component=component, step=step, code=code, level=level,
                   status=status, ms=self.elapsed() if duration_ms is None else duration_ms, field=field, line=line,script=script)
        if exc is not None:
            row["exception"] = choice(type(exc).__name__, ERROR_TYPES, "Exception")
            if isinstance(exc, sqlite3.Error):
                row["sqlite"] = getattr(exc,"sqlite_errorcode",None)
            tb, frames = exc.__traceback__, []
            while tb:
                name = tb.tb_frame.f_globals.get("__name__")
                if name in MODULES:
                    frames.append(f"{name}:{tb.tb_lineno}")
                tb = tb.tb_next
            row["frames"] = frames[-7:]
        # Nur für unveränderte Datenbanken. BEGIN, Änderungen und Fehler bleiben sofort sichtbar.
        if (read_only_commit and self.op in ("server.status","remote.report","remote.board")
                and code=="COMMIT" and component=="database" and self._pending_read is None):
            self._pending_read=row
        elif self._pending_read is not None:
            pending,self._pending_read=self._pending_read,None
            if not _write_records(self.path,(pending,row)):
                self.available=False
        elif not _write(self.path,row):
            self.available = False

    def flush_read(self):
        if self._pending_read is not None:
            pending,self._pending_read=self._pending_read,None
            if not _write(self.path,pending):
                self.available=False


@contextmanager
def trace(path, operation):
    t = Trace(path, operation)
    previous = current()
    _ACTIVE.trace = t
    try:
        yield t
    finally:
        _ACTIVE.trace = previous
        t.flush_read()


def current():
    return getattr(_ACTIVE,"trace",None)


def event(component, step, code, *, level="WARN", status=None, duration_ms=None):
    t = current()
    if t:
        t.record(component, step, code, level=level, status=status, duration_ms=duration_ms)


def _partner_operation(method, path):
    """Nur feste Namen. Keine Pfade, Querys, Adressen oder externen Kennungen ins Protokoll."""
    if type(path) is not str or type(method) is not str:
        return None
    endpoint=path.partition("?")[0]
    if endpoint=="/member-validation":
        return "aggregator","mitglied"
    if endpoint=="/checkin-validation":
        return "aggregator","einlass"
    if endpoint=="/api/v2/accounts":
        return "wellpass","konto"
    if endpoint.startswith("/api/v2/accounts/"):
        if endpoint.endswith("/admissions"):
            return "wellpass","einlass"
        if endpoint.endswith("/rfids"):
            return "wellpass",{"POST":"karte","PUT":"kartenwechsel"}.get(method,"kartenliste")
        if endpoint.endswith("/corporate-fitness"):
            return "wellpass","leistungsende"
        return "wellpass","kontosuche"
    if endpoint.startswith("/v2/customers/") and "/mandates/" in endpoint:
        return "mollie","mandat"
    if endpoint=="/v2/payments":
        return "mollie","anlegen"
    if endpoint.startswith("/v2/payments/"):
        if "/refunds" in endpoint:
            return "mollie","erstattung" if "/refunds/" in endpoint or method=="POST" else "erstattungsliste"
        if "/chargebacks" in endpoint:
            return "mollie","rueckbuchung" if "/chargebacks/" in endpoint else "rueckbuchungsliste"
        return "mollie","zahlung"
    return None


COMPONENTS.update(("wellpass","aggregator"))
STEPS.update("mitglied einlass konto karte kartenwechsel kartenliste leistungsende kontosuche mandat anlegen erstattung erstattungsliste rueckbuchung rueckbuchungsliste zahlung".split())


@contextmanager
def defer_partner_reports():
    """Nur die Messwerte eines synchronen Partneraufrufs nach dessen Zeitprüfung schreiben."""
    active = current()
    if active is None or active._partner_reports is not None:
        yield
        return
    pending = active._partner_reports = []
    try:
        yield
    finally:
        active._partner_reports = None
        for fields, code, status, duration in pending:
            active.record(*fields, code, level="INFO" if code == "OK" else "WARN",
                          status=status, duration_ms=duration)


def measured_request(send):
    """HTTP-Ergebnis und Transportdauer unter der bestehenden Support-ID."""
    from functools import wraps
    @wraps(send)
    def measured(self,method,path,*args,**kwargs):
        trace=current()
        fields=_partner_operation(method,path) if trace else None
        if not fields:
            return send(self,method,path,*args,**kwargs)
        started=time.monotonic()
        status=None
        code="PROVIDER_UNAVAILABLE"
        try:
            answer=send(self,method,path,*args,**kwargs)
            status=answer[0]
            code="OK" if 200<=status<300 else "PARTNER_DENIED" if status in (403,404) else "PROVIDER_UNAVAILABLE"
            return answer
        except ValueError:
            code="PROVIDER_MISMATCH"
            raise
        finally:
            duration = max(0,round((time.monotonic()-started)*1000))
            if trace._partner_reports is not None:
                # Keine Nutzdaten, Kennungen, Adressen oder Ausnahmen in den Puffer.
                trace._partner_reports.append((fields, code, status, duration))
            else:
                trace.record(*fields,code,level="INFO" if code=="OK" else "WARN",status=status,
                             duration_ms=duration)
    return measured
