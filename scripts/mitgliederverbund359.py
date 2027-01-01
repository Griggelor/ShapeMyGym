"""Zwei unabhängige App-Prozesse auf einem Rechner, nur im temporären Prüfverbund."""
from contextlib import closing, contextmanager
import hashlib
import json
from pathlib import Path
import queue
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from app import mobile, team316
from app.common import AppError, ensure, one
from app.errors import SessionExpired
from app.server import LoginWindow, Service
from app.verbund329 import Coordinator, _verify, existing, require
from scripts import mitgliederdienst352 as profile, teamprofil316

DEVICES = "/v1/devices"
SCHEMA = """
CREATE TABLE grants359 (
    handle BLOB PRIMARY KEY, ref TEXT UNIQUE NOT NULL, peer BLOB NOT NULL,
    account TEXT NOT NULL, site TEXT NOT NULL, member INTEGER NOT NULL,
    version INTEGER NOT NULL, label TEXT NOT NULL, generation INTEGER NOT NULL,
    until REAL NOT NULL, idle REAL NOT NULL, UNIQUE(site,account,peer)
);
CREATE TABLE retired359 (
    site TEXT NOT NULL, account TEXT NOT NULL, peer BLOB NOT NULL,
    PRIMARY KEY (site,account,peer)
);
CREATE TABLE windows359 (
    scope TEXT NOT NULL, identity BLOB NOT NULL, stamp REAL NOT NULL
);
CREATE TABLE clock359 (id INTEGER PRIMARY KEY CHECK(id=1), stamp REAL NOT NULL);
INSERT INTO clock359 VALUES (1,0);
"""


def digest(value):
    return hashlib.sha256(value.encode("ascii")).digest()


def reserve(ctrl, scope, login, now):
    identity = digest(login.lower())
    count = ctrl.execute("SELECT COUNT(*) FROM windows359 WHERE scope=? AND identity=?",
                         (scope, identity)).fetchone()[0]
    ensure(count < 5 and ctrl.execute("SELECT COUNT(*) FROM windows359").fetchone()[0] < 1024,
           "Bitte eine Minute warten.", code="LOGIN_LIMIT", status=429)
    return ctrl.execute("INSERT INTO windows359 VALUES(?,?,?)", (scope, identity, now)).lastrowid


def expire(ctrl, generation, now):
    # Monotone Zeit ist auf demselben Rechner prozessübergreifend. Kein Wiederanlauf
    # über einen Rechnerneustart mit zurückgesetzter Uhr oder kopiertem Katalog.
    cursor = ctrl.execute("UPDATE clock359 SET stamp=? WHERE id=1 AND stamp<=?", (now, now))
    require(cursor.rowcount == 1)
    # Compare against the actual expiry. Subtracting from now can round below
    # the original stamp even when now is precisely stamp + 60.
    ctrl.execute("DELETE FROM windows359 WHERE stamp + 60 <= ?", (now,))
    ctrl.execute("DELETE FROM grants359 WHERE generation!=? OR until<=? OR idle<=?",
                 (generation, now, now))


def revoke(ctrl, site, account, ref, *, retire=True):
    ensure(type(ref) is str and re.fullmatch("[a-f0-9]{20}", ref), "Gerät auswählen.")
    if retire:
        ctrl.execute("INSERT INTO retired359 SELECT site,account,peer FROM grants359 "
                     "WHERE site=? AND account=? AND ref=?", (site, account, ref))
    result = ctrl.execute("DELETE FROM grants359 WHERE site=? AND account=? AND ref=?",
                          (site, account, ref))
    ensure(result.rowcount == 1, "Geräteliste aktualisieren.", code="DB_CONFLICT", status=409)


class MemberService(Service):
    """Sperrfolge wie beim Verwaltungsverbund. Einzelne Rechte gelten nur für das App-Profil."""
    def __init__(self, coord, clock=time.monotonic):
        self.coord = coord
        self.clock = clock
        with coord.transaction() as (ctrl, self.stand, _):
            self._init_service_context(coord.file(self.stand.name), False)
            with closing(existing(self.path)) as conn:
                _verify(conn, self.stand.installation, self.stand.name)
            expire(ctrl, self.stand.generation, clock())

    def request(self, *args, **kwargs):
        raise RuntimeError("Nur das geprüfte Mitgliederprofil verwenden.")

    def call(self, peer, key, op, data):
        ensure(type(peer) is bytes and len(peer) == 32)
        ensure(op in profile.ROUTES.values() or op == "devices.account")
        # Die Katalogsperre bleibt bis nach dem Fachabschluss bestehen. Kein
        # lokaler Sitzungs-Cache und kein Ersatz bei fehlendem Katalog.
        with self.guard, self.coord.transaction(self.stand) as (ctrl, _, _):
            with closing(existing(self.path)) as conn, conn:
                conn.execute("BEGIN IMMEDIATE")
                _verify(conn, self.stand.installation, self.stand.name)
                expire(ctrl, self.stand.generation, self.clock())
                try:
                    if op == "devices.signin":
                        result = self._issue(ctrl, conn, peer, key, data.copy())
                    else:
                        result = self._use(ctrl, conn, peer, key, op, data.copy())
                finally:
                    self.sessions.clear()
        # Eine abgelehnte persönliche Anmeldung zählt auch nach Prozesswechsel.
        if isinstance(result, AppError):
            raise result
        return result

    def _issue(self, ctrl, conn, peer, key, data):
        replacing = "replace" in data
        ref = data.pop("replace", None)
        mobile.check_signin(key, data)
        stamp = self.clock()
        window = ctrl.execute("SELECT COUNT(*) FROM windows359 WHERE scope='attempt'").fetchone()[0]
        ensure(window < 10, "Bitte eine Minute warten.", code="LOGIN_LIMIT", status=429)
        attempt = reserve(ctrl, "attempt", data["login"], stamp)
        # Authentifizierung über den Manager, die Fenster gehören dem Katalog.
        # Dieser kurzlebige Prüfer besitzt keine prozesslokale Vorgeschichte.
        self.member_logins = LoginWindow()
        self.failures.clear()
        try:
            answer = self.execute(conn, "", "login", dict(login=data["login"],
                                  password=data["password"], _member_login=True))
        except AppError as error:
            if error.code == "INVALID_LOGIN":
                return error
            raise
        ctrl.execute("DELETE FROM windows359 WHERE rowid=?", (attempt,))
        site = answer["site"]
        ctx = self.context(conn, answer["session"], site)
        ensure(ctx["role"] == "member" and ctx["member_id"] and not ctx["demo"])
        account, version, _ = self.sessions[answer["session"]]
        now = self.clock()
        expire(ctrl, self.stand.generation, now)
        ensure(not one(ctrl, "SELECT 1 FROM retired359 WHERE site=? AND account=? AND peer=?",
                       (site, account, peer)), "Gerätefreigabe zurückgenommen.", code="ACCESS_DENIED", status=403)
        if replacing:
            ensure(not one(ctrl, "SELECT 1 FROM grants359 WHERE site=? AND account=? AND peer=?",
                           (site, account, peer)), "Zum Ersatz ein neues Gerät wählen.", status=409)
            revoke(ctrl, site, account, ref)
        # Ein erneutes Anmelden desselben Geräts ersetzt seine eigene Anmeldung.
        ctrl.execute("DELETE FROM grants359 WHERE site=? AND account=? AND peer=?", (site, account, peer))
        count = ctrl.execute("SELECT COUNT(*) FROM grants359 WHERE site=? AND account=?", (site, account))
        ensure(count.fetchone()[0] < 5 and ctrl.execute("SELECT COUNT(*) FROM grants359").fetchone()[0] < 100,
               "Zuerst eine Verbindung trennen.")
        reserve(ctrl, "issue:"+site, account, now)
        token = secrets.token_urlsafe(32)
        ref = secrets.token_hex(10)
        ctrl.execute("INSERT INTO grants359 VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                     (digest(token), ref, peer, account, site, ctx["member_id"], version, data["label"].strip(),
                      self.stand.generation, now+mobile.DEVICE_TTL, now+mobile.IDLE_TTL))
        return dict(device=token, ttl=mobile.DEVICE_TTL, id=ref)

    def _use(self, ctrl, conn, peer, key, op, data):
        if not re.fullmatch("[0-9A-Za-z_-]{43}", key):
            raise SessionExpired()
        grant = one(ctrl, "SELECT * FROM grants359 WHERE handle=? AND peer=?", (digest(key), peer))
        if not grant:
            raise SessionExpired()
        account, site = grant["account"], grant["site"]
        if op == "devices.logout":
            ensure(not data)
            revoke(ctrl, site, account, grant["ref"], retire=False)
            return {}
        # Die reguläre Fachlogik prüft Kontoversion, Rolle und Standort unter Schreibsperre.
        session = secrets.token_urlsafe(32)
        self.sessions[session] = (account, grant["version"], time.monotonic()+mobile.IDLE_TTL)
        ctx = self.context(conn, session, site)
        if ctx["role"] != "member" or ctx["demo"] or ctx["member_id"] != grant["member"]:
            raise SessionExpired()
        if op == "devices.account":
            ensure(set(data) in ({"version"}, {"version","revoke"}) and type(data["version"]) is int
                   and data["version"] == 1)
            if "revoke" in data:
                ensure(data["revoke"] != grant["ref"], "Dieses Gerät bitte abmelden.")
                revoke(ctrl, site, account, data["revoke"])
            items = ctrl.execute("SELECT ref,label FROM grants359 WHERE site=? AND account=? ORDER BY ref",
                                 (site, account))
            result = dict(items=[dict(id=r, label=l, current=r == grant["ref"]) for r, l in items])
        else:
            result = self.execute(conn, session, op, dict(data, _site=site))
        now = self.clock()
        if now >= min(grant["idle"], grant["until"]):
            raise SessionExpired()
        if op != "devices.account":
            ctrl.execute("UPDATE grants359 SET idle=? WHERE handle=?",
                         (min(now+mobile.IDLE_TTL, grant["until"]), digest(key)))
        return result


class Handler(profile.MemberHandler):
    def _api(self, trace):
        ensure(self.path == DEVICES or self.path in profile.ROUTES, "Mitgliederweg nicht verfügbar.",
               code="OP_UNKNOWN", status=404)
        ensure(self.headers.get_all("Host") == [self.server.addr]
               and self.headers.get_all("Origin") == [self.server.origin]
               and not any(k in self.headers for k in ("X-Start","X-Session","Cookie","Authorization")),
               "Nur im lokalen App-Fenster öffnen.", code="ACCESS_DENIED", status=403)
        op = "devices.account" if self.path == DEVICES else profile.ROUTES[self.path]
        trace.op = op
        key, data = mobile.app_body(self, op, trace)
        cert = self.connection.getpeercert(binary_form=True)
        require(cert)
        result = self.server.service.call(hashlib.sha256(cert).digest(), key, op, data)
        trace.record("api", "finish", "OK", level="INFO", status=200)
        return result


def worker():
    profile.validate(dict(profile.PROFILE))
    folder = Path(json.loads(sys.stdin.readline()))
    tls = team316.context(folder/"Identität"/"Server", True)
    require(tls.verify_mode == profile.ssl.CERT_REQUIRED and tls.minimum_version >= profile.ssl.TLSVersion.TLSv1_3)
    service = MemberService(Coordinator(folder/"Labor"))
    with profile.MemberWindow((profile.HOST, 0), Handler) as server:
        server.addr = f"{profile.HOST}:{server.server_port}"
        server.origin = "https://" + server.addr
        server.tls = tls
        server.service = service
        thread = threading.Thread(target=server.serve_forever, args=(.05,))
        thread.start()
        try:
            print(server.server_port, flush=True)
            sys.stdin.readline()
        finally:
            server.shutdown()
            thread.join(5)


@contextmanager
def process(folder):
    with subprocess.Popen([sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()), "--dienst"],
                          cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8") as child:
        try:
            print(json.dumps(str(folder)), file=child.stdin, flush=True)
            ready = queue.Queue()
            threading.Thread(target=lambda: ready.put(child.stdout.readline()), daemon=True).start()
            yield int(ready.get(timeout=40))
        finally:
            child.stdin.close()
            try:
                child.wait(timeout=12)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
                raise
            require(child.returncode == 0)


@contextmanager
def laboratory():
    with tempfile.TemporaryDirectory(prefix="smg359-") as name:
        folder = Path(name).resolve()
        coord = Coordinator(folder/"Labor")
        stand = coord.initialize()
        with coord.transaction(stand) as (ctrl, _, _):
            for statement in SCHEMA.strip().split(";"):
                if statement.strip():
                    ctrl.execute(statement)
        accounts = profile.prepare(Service(coord.file(stand.name)))
        certs = folder/"Identität"
        teamprofil316.create(certs, number=3, days=1)
        teamprofil316.validate_pair(certs)
        devices = [team316.context(certs/f"Team-{i:02}", False) for i in range(1,4)]
        yield folder, coord, accounts, devices


if __name__ == "__main__":
    if sys.argv[1:] != ["--dienst"]:
        sys.exit("Prüfung mit python -B -m unittest -v tests.test_mitgliederverbund359 starten.")
    worker()
