"""Wiederanlauf der eingerichteten Zentrale, lokale Dienstprüfung und systemd-Lebenszeichen."""
from contextlib import closing, ExitStack
import http.client
import os
from pathlib import Path
import re
import socket
import sqlite3
import time

from . import archiv317, aufsicht317, betrieb317, monitor317, server_backup, zentrale318
from .alarm316 import address, private_file, private_folder
from .common import AppError, ensure, strict_json
from restore import lock_database

SIGNAL = "anlauf320.json"
FRESH = 12
CHECKS = ("center", "manager", "supervision", "maintenance", "monitor", "profile")
INVALID = "Wiederanlauf ausgesetzt. Ursprüngliches Profil, Alarmbestand und Sicherung prüfen."


def expected(root):
    """Auch eine entfernte Konfiguration darf einen laufenden Prüfverbund nicht ausblenden."""
    for name in (zentrale318.CONFIG, zentrale318.SIGNAL, SIGNAL):
        path = root / name
        if path.exists() or path.is_symlink():
            return True
    return False


def _existing(path):
    ensure(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1
           and path.stat().st_size > 0, INVALID)


def _paths(root):
    for sub in ("bestand", "alarm", "sicherungen"):
        private_folder(root / sub)
        ensure(not getattr(root / sub, "is_junction", lambda: False)(), INVALID)
    for name in ("bestand/manager.sqlite3", "bestand/partner.sqlite3", "alarm/empfang.sqlite3", "server.key"):
        _existing(root / name)
    marker = root / "alarm" / "eingerichtet"
    ensure(marker.is_file() and not marker.is_symlink(), INVALID)
    ensure(strict_json(private_file(root / "sicherung.aktiv", 32)) is True, INVALID)
    ident = private_file(root / "profil.id", 16).decode("ascii")
    ensure(re.fullmatch("[a-f0-9]{16}", ident), INVALID)
    return ident


def _db(path):
    # rw erlaubt SQLite nach einem Prozessabbruch sein eigenes Journal abzuarbeiten.
    # Eine fehlende Datei wird nie angelegt. Fachlich erfolgen nur Lesezugriffe.
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=2, isolation_level=None)
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    return db


def resume_check(root):
    """Verhindert Erstinstallation oder stille Ersatzschlüssel beim automatischen Start."""
    try:
        ident = _paths(root)
        with ExitStack() as locks:
            for name in ("betrieb", "bestand", "alarm"):
                locks.enter_context(lock_database(root / name))
            server_backup.check_key(root / "server.key")
            with closing(_db(root / "bestand" / "manager.sqlite3")) as db:
                server_backup._inspect(db)
                ensure(db.execute("SELECT value FROM meta WHERE key='profile.instance'").fetchone()
                       == (ident,), INVALID)
                ensure(db.execute("""SELECT 1 FROM users WHERE role='admin' AND enabled=1 AND
                                   demo=0 AND site='*' AND length(password_hash)>0""").fetchone(),
                       "Vor dem automatischen Start die Studioleitung in der Zentrale einrichten.")
            with closing(_db(root / "bestand" / "partner.sqlite3")) as db:
                server_backup._inspect(db, partner=True)
            with closing(_db(root / "alarm" / "empfang.sqlite3")) as db:
                ensure(db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
                       and db.execute("PRAGMA user_version").fetchone() == (1,), INVALID)
                db.execute("SELECT id FROM notice LIMIT 0")
                bindings = db.execute("SELECT profile FROM binding").fetchall()
                ensure(not bindings or bindings == [(ident,)], INVALID)
            # Ein beliebiger technisch gültiger Schlüssel genügt nicht. Bei einer
            # beschädigten jüngsten Kopie bleibt ein früherer Nachweis zulässig.
            for path in reversed(archiv317.inventory(root)[-12:]):
                try:
                    with ExitStack() as memory:
                        _, (snapshot, _) = server_backup._read_archive(path, root / "server.key", memory)
                        if snapshot.execute("SELECT value FROM meta WHERE key='profile.instance'").fetchone() == (ident,):
                            return
                except server_backup.BackupError:
                    continue
            raise AppError("Keine passende lokale Sicherung gefunden. Archiv und Originalschlüssel prüfen.")
    except AppError:
        raise
    except (OSError, sqlite3.Error, ValueError, server_backup.BackupError):
        raise AppError(INVALID) from None


def preflight(root, settings, stop, *, resume=False, wait_seconds=0):
    """Nur bei belegten Ports, noch fehlender Adresse oder auslaufenden Sperren warten."""
    ensure(type(wait_seconds) is int and 0 <= wait_seconds <= 180,
           "Eine Wartezeit von 0 bis 180 Sekunden wählen.")
    end = time.monotonic() + wait_seconds
    delay = 1
    while not stop.is_set():
        try:
            zentrale318.preflight(root, settings)
            if resume:
                resume_check(root)
            return True
        except AppError as exc:
            if exc.code != "START_BUSY":
                raise
            left = end - time.monotonic()
            if left <= 0:
                raise
            stop.wait(min(delay, left))
            delay = min(delay * 2, 5)
    return False


def manager_ready(root, pid=None):
    """Aktive HTTP-Prüfung nur von der Aufsicht oder über die Konsole."""
    try:
        info = address(root)
        if pid is not None and info.get("pid") != pid:
            return False
        with closing(http.client.HTTPConnection("127.0.0.1", info["port"], timeout=1)) as conn:
            conn.request("GET", "/health/ready")
            reply = conn.getresponse()
            return (reply.status == 200 and strict_json(reply.read(128)) == {"status": "ready"}
                    and address(root) == info)
    except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException):
        return False


def _checks(root, manager, settings=None):
    center = zentrale318.redacted(root) or {}
    watch = aufsicht317.status(root)
    ops = betrieb317.state(root)
    monitor = monitor317.status(root)
    try:
        config = zentrale318.load(root)
        _paths(root)
        profile = settings is None or config["value"] == settings
    except (OSError, ValueError, TypeError):
        profile = False
    return dict(center=center.get("active", False), manager=manager, supervision=watch["ok"],
                maintenance=ops["active"] and not betrieb317.maintenance_fault(root),
                monitor=monitor["enabled"], profile=profile)


def report(root, *, probe=False):
    """Nur freigegebene Felder, keine Adressen oder Zugangsdaten. Im Manager ohne HTTP."""
    root = Path(root)
    if not expected(root) and not probe:
        return None
    try:
        data = strict_json(private_file(root / SIGNAL, 1024))
        ensure(isinstance(data, dict) and data.keys() == {"stamp","resume","started","checks"})
        ensure(type(data["stamp"]) is int and type(data["resume"]) is bool and type(data["started"]) is bool)
        age = int(time.time()) - data["stamp"]
        last = data["checks"]
        ensure(0 <= age < FRESH and type(last) is dict and last.keys() == set(CHECKS)
               and all(type(v) is bool for v in last.values()))
        current = _checks(root, manager_ready(root) if probe else True)
        checks = {k: current[k] and last[k] for k in CHECKS}
        ready = all(checks.values())
        return dict(ready=ready, phase="ready" if ready else "degraded" if data["started"] else "waiting",
                    age=age, resume=data["resume"], checks=checks)
    except (ValueError, KeyError, OSError, TypeError, OverflowError, RecursionError):
        return dict(ready=False, phase="degraded", age=None, resume=False, checks=dict.fromkeys(CHECKS, False))


class Notify:
    """Nur der Hauptprozess sendet an den lokalen Benachrichtigungssocket seiner Unit."""
    def __init__(self, enabled=False):
        self.target = None
        self.started = False
        self.last = None
        if enabled:
            path = os.environ.get("NOTIFY_SOCKET", "")
            owner = os.environ.get("WATCHDOG_PID")
            ensure(hasattr(socket, "AF_UNIX") and path.startswith(("/", "@")) and len(path) > 1
                   and (not owner or owner == str(os.getpid())),
                   "Dienstbenachrichtigung erfordert den passenden lokalen systemd-Socket.")
            self.target = "\0" + path[1:] if path.startswith("@") else path

    def send(self, message):
        if self.target is None:
            return True
        try:
            with closing(socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)) as sock:
                sock.settimeout(.3)
                sock.sendto(message.encode("utf-8"), self.target)
            return True
        except OSError:
            return False

    def tick(self, ready, alive):
        if ready and alive and not self.started:
            self.started = self.send("READY=1\nSTATUS=Dienst bereit")
            self.last = self.started
        if self.started:
            if ready != self.last and self.send("STATUS=" + ("Dienst bereit" if ready else "Betrieb prüfen")):
                self.last = ready
            if alive:
                self.send("WATCHDOG=1")

    def stopping(self):
        self.send("STOPPING=1\nSTATUS=Dienst wird beendet")


class Startup:
    def __init__(self, root, resume, notify):
        self.root = root
        self.settings = zentrale318.load(root)["value"]
        self.resume = resume
        self.notify = notify
        self.started = False

    def tick(self, manager):
        root = self.root
        ok = manager.poll() is None and manager_ready(root, manager.pid)
        checks = _checks(root, ok, self.settings)
        ready = all(checks.values())
        self.started |= ready
        archiv317.write_report(root / SIGNAL, dict(stamp=int(time.time()), resume=self.resume,
                                                    started=self.started, checks=checks))
        # Ein gesperrter Leser bleibt ein einzelner Betriebsfehler. Ein Stillstand
        # der Aufsicht oder ihrer Prüfprozesse darf dagegen den Watchdog auslösen.
        alive = (aufsicht317.status(root)["fresh"] and betrieb317.state(root)["active"]
                 and monitor317.status(root)["enabled"])
        self.notify.tick(ready, alive)
        return ready
