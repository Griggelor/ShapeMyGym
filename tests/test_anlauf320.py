"""Kaltstart und Verlust der Aufsicht. Nur lokale Wegwerfprofile und eigene Kindprozesse."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest

from app import anlauf320 as boot, zentrale318 as center, betrieb317 as ops
from app import aufsicht317 as watch, monitor317 as monitor, archiv317, recovery317, server_backup
from app.common import AppError, SITES
from app.erneuerung318 import inspect_profiles
from betrieb316 import child, finish, ROOT
from scripts.serverprobe315 import ready, exchange
from scripts.verbundprobe318 import config
from scripts.betriebsprobe317 import wait
from scripts.teamprofil316 import native_supported, executable


@contextmanager
def replace(obj, name, value):
    old = getattr(obj, name)
    try:
        setattr(obj, name, value)
        yield
    finally:
        setattr(obj, name, old)


def invoke(root, *args):
    return subprocess.run([sys.executable, "-B", "zentrale318.py", "--root", str(root), *args],
                          cwd=ROOT, timeout=30, stdin=subprocess.DEVNULL, capture_output=True)


def boot_diagnosis(root, last):
    """Nur bekannte Statusbegriffe ausgeben, auch bei unvollständigen Berichten."""
    def read(reader):
        try:
            data = reader(root)
            return data if type(data) is dict else {}
        except (OSError, ValueError, TypeError, KeyError):
            return {}

    def known(value, choices):
        return value if type(value) is str and value in choices else "-"

    phase = known(last.get("phase"), ("ready", "waiting", "degraded"))
    age = last.get("age")
    age = age if type(age) is int and 0 <= age < boot.FRESH else "-"
    checks = last.get("checks")
    missing = [k for k in boot.CHECKS if type(checks) is not dict or checks.get(k) is not True]
    services = []
    rows = read(watch.status).get("services")
    for row in rows[:len(watch.NAMES)] if type(rows) is list else ():
        if type(row) is dict and row.get("name") in watch.NAMES and row.get("state") != "running":
            state = known(row.get("state"), watch.STATES)
            reason = known(row.get("reason"), watch.REASONS)
            services.append(f"{row['name']}={state}/{reason}")
    task = known(read(ops.state).get("task"), ("idle", "restore", "copy", "failure", "waiting"))
    recovery = known(read(recovery317.status).get("code"), recovery317.MESSAGES)
    return (f"Phase={phase} Alter={age} Fehlend={','.join(missing) or '-'} "
            f"Dienste={','.join(services) or '-'} Wartung={task} Rückspiel={recovery}")


def wait_boot(label, process, root, *, probe=False):
    # Der Manager kann bereits antworten, bevor die Zentrale alle Dienste gestartet hat.
    deadline = time.monotonic() + 75
    last = {}
    while (code := process.poll()) is None and time.monotonic() < deadline:
        try:
            report = boot.report(root, probe=probe)
        except (OSError, ValueError):
            report = None
        if report:
            last = report
            if report.get("ready") is True:
                code = process.poll()
                if code is None:
                    return report
                break
        time.sleep(.25)
    reason = "Zeitlimit" if code is None else f"Prozessende={code}"
    raise AssertionError(f"{label} · {reason} · {boot_diagnosis(root, last)}")


def check_stopped(process, root):
    signals = ("laufend.json", boot.SIGNAL, center.SIGNAL, watch.FILE, ops.SIGNAL, monitor.SIGNAL)
    if process.poll() != 0 or any((root / name).exists() for name in signals):
        raise AssertionError("Zentrale nicht regulär beendet oder Statusdateien verblieben.")


class Control(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.cfg = config(center.LOCAL)
        self.stop = threading.Event()

    def test_wait_boot_stops_on_exit_even_with_a_ready_report(self):
        for calls in ((2,), (None, 0)):
            process = SimpleNamespace(poll=iter(calls).__next__)
            with self.subTest(calls=calls), replace(boot, "report", lambda *a, **k: dict(ready=True)), \
                    replace(time, "sleep", lambda n: self.fail("Prozess bereits beendet")), \
                    self.assertRaisesRegex(AssertionError, f"Prozessende={calls[-1]}"):
                wait_boot("Start", process, self.root)

    def test_wait_boot_returns_confirmed_snapshot_with_requested_probe(self):
        final = dict(ready=True, resume=True)
        replies = iter((None, dict(ready=False), final))
        sleeps = []
        def report(root, *, probe):
            self.assertEqual(root, self.root)
            self.assertTrue(probe)
            return next(replies)
        with replace(boot, "report", report), replace(time, "sleep", sleeps.append):
            result = wait_boot("Start", SimpleNamespace(poll=lambda: None), self.root, probe=True)
        self.assertIs(result, final)
        self.assertEqual(sleeps, [.25, .25])

    def test_wait_boot_timeout_keeps_only_known_fields(self):
        clock = [0]
        def sleep(seconds):
            clock[0] += seconds
        private = str(self.root)
        def report(*args, **kwargs):
            if clock[0]:
                raise OSError(private)
            checks = dict.fromkeys(boot.CHECKS, True)
            checks.update(supervision=False, maintenance=False)
            checks[private] = False
            return dict(ready=False, phase="waiting", age=2, checks=checks, detail=private)
        services = [dict(name="Nord", state="blocked", reason="limit", detail=private),
                    dict(name=private, state="waiting", reason="exit"),
                    dict(name="Sued", state=private, reason=private)]
        with replace(time, "monotonic", lambda: clock[0]), replace(time, "sleep", sleep), \
                replace(boot, "report", report), replace(watch, "status", lambda root: dict(services=services)), \
                replace(ops, "state", lambda root: dict(task="restore", port=12345)), \
                replace(recovery317, "status", lambda root: dict(code="BACKUP_START", path=private)), \
                self.assertRaises(AssertionError) as timeout:
            wait_boot("Start", SimpleNamespace(poll=lambda: None), self.root)
        self.assertEqual(clock[0], 75)
        self.assertEqual(str(timeout.exception), "Start · Zeitlimit · Phase=waiting Alter=2 "
                         "Fehlend=supervision,maintenance Dienste=Nord=blocked/limit,Sued=-/- "
                         "Wartung=restore Rückspiel=BACKUP_START")

    def test_completed_shutdown_required_before_copy(self):
        process = SimpleNamespace(poll=lambda: 0)
        check_stopped(process, self.root)
        with self.assertRaises(AssertionError):
            check_stopped(SimpleNamespace(poll=lambda: 1), self.root)
        for name in ("laufend.json", boot.SIGNAL, center.SIGNAL, watch.FILE, ops.SIGNAL, monitor.SIGNAL):
            marker = self.root / name
            marker.touch()
            with self.subTest(marker=name), self.assertRaises(AssertionError):
                check_stopped(process, self.root)
            marker.unlink()

    def test_wait_for_loopback_port_then_continue(self):
        with closing(socket.socket()) as busy:
            busy.bind((center.LOCAL, self.cfg["team"]))
            busy.listen()
            with self.assertRaises(AppError) as err:
                boot.preflight(self.root, self.cfg, self.stop)
            self.assertEqual(err.exception.code, "START_BUSY")
            release = threading.Timer(.25, busy.close)
            release.start()
            try:
                self.assertTrue(boot.preflight(self.root, self.cfg, self.stop, wait_seconds=4))
            finally:
                release.join()

    def test_wait_deadline_without_busy_loop(self):
        now = [0]
        sleeps = []
        def blocked(*args):
            raise AppError("Dienst belegt", code="START_BUSY")
        def advance(n):
            sleeps.append(n)
            now[0] += n
        with replace(center, "preflight", blocked), replace(boot.time, "monotonic", lambda: now[0]), \
                replace(self.stop, "wait", advance), self.assertRaises(AppError):
            boot.preflight(self.root, self.cfg, self.stop, wait_seconds=13)
        self.assertEqual(sleeps, [1, 2, 4, 5, 1])

    def test_stop_during_wait_and_invalid_settings(self):
        with closing(socket.socket()) as busy:
            busy.bind((center.LOCAL, self.cfg["monitor"]))
            busy.listen()
            with replace(self.stop, "wait", lambda seconds: self.stop.set()):
                self.assertFalse(boot.preflight(self.root, self.cfg, self.stop, wait_seconds=60))
        self.stop.clear()
        for value in (True, 181, -1):
            with self.assertRaises(AppError):
                boot.preflight(self.root, self.cfg, self.stop, wait_seconds=value)
        with replace(self.stop, "wait", lambda n: self.fail("Konfigurationsfehler wiederholt")):
            with self.assertRaises(AppError):
                boot.preflight(self.root, dict(self.cfg, team=1), self.stop, wait_seconds=90)

    def test_no_current_status_on_missing_corrupt_or_future_heartbeat(self):
        root = self.root
        self.assertIsNone(boot.report(root))
        (root / center.CONFIG).touch()
        path = root / boot.SIGNAL
        for age in (boot.FRESH + 1, -70):
            archiv317.write_report(path, dict(stamp=int(time.time()) - age, resume=True,
                                              started=True, checks=dict.fromkeys(boot.CHECKS, True)))
            self.assertFalse(boot.report(root)["ready"])
            self.assertIsNone(boot.report(root)["age"])
        archiv317.write_report(path, {"checks": {"unexpected": "forbidden"}})
        self.assertNotIn("forbidden", json.dumps(boot.report(root)))
        self.assertFalse(boot.report(root)["ready"])
        path.unlink()
        self.assertFalse(boot.report(root)["ready"])
        checked = invoke(root, "--check")
        self.assertEqual(checked.returncode, 1)
        self.assertFalse(json.loads(checked.stdout)["ready"])

    def test_external_observation_does_not_ignore_missing_signals(self):
        root = self.root
        (root / center.CONFIG).touch()
        with replace(monitor, "board", lambda path: dict(status="ready", checked=int(time.time()))):
            self.assertTrue(ops.maintenance_fault(root))
            self.assertEqual(monitor.condition(root), "unready")
            with replace(ops, "maintenance_fault", lambda path: False):
                self.assertEqual(monitor.condition(root), "unready")

    def test_notifications_wait_for_ready_and_monitor_the_supervisor(self):
        note = boot.Notify()
        messages = []
        note.send = lambda m: messages.append(m) or True
        note.tick(False, True)
        note.tick(True, False)
        self.assertFalse(messages)
        note.tick(True, True)
        note.tick(False, True)  # Leser gesperrt, die übergeordnete Schleife lebt.
        self.assertEqual(sum(m.startswith("READY=1") for m in messages), 1)
        self.assertEqual(messages.count("WATCHDOG=1"), 2)
        note.tick(False, False)
        self.assertEqual(messages.count("WATCHDOG=1"), 2)
        note.tick(True, True)
        note.stopping()
        self.assertEqual(sum(m.startswith("READY=1") for m in messages), 1)
        self.assertEqual(messages.count("WATCHDOG=1"), 3)
        self.assertTrue(messages[-1].startswith("STOPPING=1"))

    def test_notify_invalid_target_and_wrong_pid(self):
        for env in ({}, {"NOTIFY_SOCKET": "example.org"}, {"NOTIFY_SOCKET": "/tmp/test", "WATCHDOG_PID": "-1"}):
            with replace(boot.os, "environ", env), self.assertRaises(AppError):
                boot.Notify(True)

    @unittest.skipUnless(hasattr(socket, "AF_UNIX"), "Lokale systemd-Adressierung unter Linux")
    def test_notify_datagram_format_and_retry(self):
        sent = []
        class Local:
            def settimeout(self, value):
                self.timeout = value

            def sendto(self, packet, endpoint):
                sent.append((packet, endpoint))
                if len(sent) == 1:
                    raise OSError("vorübergehend blockiert")

            def close(self):
                pass

        def create(family, kind):
            self.assertEqual((family, kind), (socket.AF_UNIX, socket.SOCK_DGRAM))
            return Local()

        with replace(boot.os, "environ", {"NOTIFY_SOCKET": "@startprobe"}), \
                replace(boot.socket, "socket", create):
            note = boot.Notify(True)
            note.tick(True, True)
            self.assertFalse(note.started)
            note.tick(True, True)
            self.assertTrue(note.started)
        self.assertEqual(sent[0], sent[1])
        self.assertEqual(sent[2], (b"WATCHDOG=1", "\0startprobe"))

    def test_templates_reuse_existing_profile_only(self):
        folder = ROOT / "deploy" / "betrieb320"
        for name in ("shapemygym320.service", "kontrolle320.service"):
            unit = (folder / name).read_text(encoding="utf-8")
            self.assertIn("Type=notify", unit)
            self.assertIn("WatchdogSec=", unit)
            self.assertIn("NotifyAccess=main", unit)
            self.assertNotIn("--local-init", unit)
            self.assertIn("IPAddressAllow=localhost", unit)
        self.assertIn("--resume-only", (folder / "shapemygym320.service").read_text(encoding="utf-8"))
        self.assertIn("--resume-only", (folder / "zweitkopie.conf.example").read_text(encoding="utf-8"))


@unittest.skipUnless(server_backup.available() and (native_supported() or executable()),
                     "Für die Verbundprobe sind die lokalen Sicherungs- und Zertifikatsbibliotheken nötig.")
class Restart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.initial = Path(temp.name).resolve() / "Vorlage"
        cls.cfg = config(center.LOCAL)
        center.save(cls.initial, cls.cfg, None)
        first = child("zentrale318.py", "--root", cls.initial, quiet=True)
        try:
            info = ready(first, cls.initial)
            cls.password = secrets.token_urlsafe(27)
            cls.old = exchange(info, "setup", password=cls.password)["session"]
            cls.cases = {}
            for site in SITES:
                cls.cases[site] = exchange(info, "remote.report", cls.old, site, kind="help",
                                            request_id="anlauf-320-" + site)["case"]["id"]
            wait_boot("Erster Start", first, cls.initial)
        finally:
            finish(first)
        check_stopped(first, cls.initial)
        boot.resume_check(cls.initial)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.root = self.folder / "Start mit Umlaut Ä"
        shutil.copytree(self.initial, self.root)

    def test_resume_rejects_empty_but_configured_profile(self):
        for name in ("profil.id", "server.key", "sicherung.aktiv"):
            (self.root / name).unlink()
        for name in ("bestand", "alarm", "sicherungen"):
            shutil.rmtree(self.root / name)
        attempt = invoke(self.root, "--resume-only", "--wait-seconds", "0")
        self.assertEqual(attempt.returncode, 2)
        self.assertFalse((self.root / "bestand").exists())
        self.assertFalse((self.root / "server.key").exists())

    def test_no_recreation_of_missing_profile_files(self):
        for relative in ("profil.id", "sicherung.aktiv", "server.key", "bestand/manager.sqlite3",
                         "bestand/partner.sqlite3", "alarm/empfang.sqlite3", "alarm/eingerichtet"):
            with self.subTest(path=relative):
                file = self.root / relative
                other = file.with_suffix(".missing")
                file.rename(other)
                with self.assertRaises(AppError):
                    boot.resume_check(self.root)
                self.assertFalse(file.exists())
                other.rename(file)

    def test_wrong_profile_and_foreign_key(self):
        marker = self.root / "profil.id"
        old = marker.read_bytes()
        marker.write_bytes(b"f" * 16)
        with self.assertRaises(AppError):
            boot.resume_check(self.root)
        marker.write_bytes(old)
        key = self.root / "server.key"
        key.unlink()
        server_backup.create_key(key)
        with self.assertRaisesRegex(AppError, "Sicherung"):
            boot.resume_check(self.root)

    def test_no_retry_with_no_local_medium_or_invalid_journal(self):
        vault = self.root / "sicherungen"
        vault.rename(self.root / "offline")
        with self.assertRaises(AppError):
            boot.resume_check(self.root)
        self.assertFalse(vault.exists())
        (self.root / "offline").rename(vault)
        journal = self.root / "bestand" / "partner.sqlite3"
        journal.write_bytes(b"kein Journal")
        with self.assertRaises(AppError):
            boot.resume_check(self.root)
        self.assertEqual(journal.read_bytes(), b"kein Journal")

    @unittest.skipIf(os.name == "nt", "POSIX-Dateirechte")
    def test_permission_and_directory_link(self):
        marker = self.root / "profil.id"
        marker.chmod(0o644)
        with self.assertRaises(AppError):
            boot.resume_check(self.root)
        marker.chmod(0o600)
        db = self.root / "bestand"
        db.rename(self.root / "fremd")
        db.symlink_to(self.root / "fremd", target_is_directory=True)
        with self.assertRaises(AppError):
            boot.resume_check(self.root)

    def test_previous_copy_still_proves_the_key(self):
        bad = self.root / "sicherungen" / "zz-fehler.studioarchiv"
        bad.write_bytes(b"Test")
        boot.resume_check(self.root)
        self.assertEqual(bad.read_bytes(), b"Test")

    def test_interrupted_transaction_keeps_last_committed_record(self):
        manager = self.root / "bestand" / "manager.sqlite3"
        script = """import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("PRAGMA cache_size=2")
db.execute("INSERT INTO meta VALUES('probe320','vorher')")
db.commit()
db.execute("UPDATE meta SET value='abgebrochen' WHERE key='probe320'")
db.execute("INSERT INTO meta VALUES('probe320-puffer',zeroblob(524288))")
os._exit(17)
"""
        child_result = subprocess.run([sys.executable, "-B", "-c", script, str(manager)],
                                      cwd=ROOT, timeout=10)
        self.assertEqual(child_result.returncode, 17)
        boot.resume_check(self.root)
        with closing(sqlite3.connect(manager)) as db:
            self.assertEqual(db.execute("SELECT value FROM meta WHERE key LIKE 'probe320%'").fetchall(),
                             [("vorher",)])

    def test_missing_individual_signals_block_the_check_and_control(self):
        root = self.root
        ts = int(time.time())
        center.announce(root, self.cfg, inspect_profiles(root), False)
        monitor.publish(root / monitor.SIGNAL, dict(seen=ts, last=None))
        statuses = [dict(name=name, state="running", reason="ok", retry=0, restarts=0)
                    for name in watch.NAMES]
        archiv317.write_report(root / watch.FILE, dict(at=ts, services=statuses))
        archiv317.write_report(root / ops.SIGNAL, dict(stamp=ts, task="restore", mirror=False,
                                                        port=self.cfg["monitor"]))
        archiv317.write_report(root / boot.SIGNAL, dict(stamp=ts, resume=True, started=True,
                                                        checks=dict.fromkeys(boot.CHECKS, True)))
        with replace(monitor, "board", lambda path: dict(status="ready", checked=int(time.time()))), \
                replace(boot, "manager_ready", lambda *args: self.fail("Anzeige ruft Manager auf")):
            self.assertTrue(ops.overview(root)["startup"]["ready"])
            self.assertEqual(monitor.condition(root), "ready")
            for name in (watch.FILE, ops.SIGNAL, monitor.SIGNAL, center.SIGNAL, boot.SIGNAL, center.CONFIG):
                with self.subTest(signal=name):
                    target = root / name
                    saved = target.with_suffix(".offline")
                    target.rename(saved)
                    self.assertFalse(boot.report(root)["ready"])
                    self.assertEqual(monitor.condition(root), "unready")
                    saved.rename(target)

    def test_restart_after_controller_crash_with_delayed_control(self):
        original = inspect_profiles(self.root)["generation"]
        process = child("zentrale318.py", "--root", self.root, "--resume-only", quiet=True)
        self.addCleanup(finish, process)
        info = ready(process, self.root)
        self.assertTrue(wait_boot("Wiederanlauf", process, self.root)["resume"])
        self.assertFalse(monitor.status(self.root)["connected"])
        check = invoke(self.root, "--check")
        self.assertEqual(check.returncode, 0)
        snapshot = json.loads(check.stdout)
        self.assertTrue(all(snapshot["checks"].values()))
        self.assertNotIn(str(self.root), json.dumps(snapshot))
        self.assertNotIn(info["start"].encode("ascii"), check.stdout)
        self.assertNotEqual(invoke(self.root, "--resume-only", "--wait-seconds", "0").returncode, 0)
        exchange(info, "server.status", self.old, want=401)
        token = exchange(info, "login", login="admin", password=self.password)["session"]
        state = exchange(info, "server.status", token)["operations"]
        self.assertTrue(state["startup"]["ready"])
        process.kill()
        process.wait(timeout=10)
        again = child("zentrale318.py", "--root", self.root, "--resume-only", "--wait-seconds", "25", quiet=True)
        self.addCleanup(finish, again)
        after = ready(again, self.root, old=info)
        wait_boot("Verbund wieder bereit", again, self.root, probe=True)
        self.assertEqual(inspect_profiles(self.root)["generation"], original)
        exchange(after, "server.status", token, want=401)
        new = exchange(after, "login", login="admin", password=self.password)["session"]
        for site in SITES:
            cases = exchange(after, "remote.board", new, site)["cases"]
            self.assertEqual([x["id"] for x in cases], [self.cases[site]])
        with monitor.observer(self.folder / "Kontrollstelle", self.root / "Pruefprofile" / "Team-01",
                              self.cfg["monitor"]) as control:
            wait("Verspätete Kontrollstelle", lambda: monitor.status(self.root)["connected"]
                 and control.inbox.board()["status"] == "ready")
        finish(again)
        check_stopped(again, self.root)
        self.assertEqual(invoke(self.root, "--check").returncode, 1)
        self.assertFalse((self.root / boot.SIGNAL).exists())


if __name__ == "__main__":
    unittest.main()
