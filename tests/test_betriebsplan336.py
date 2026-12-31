"""Rein lesende Betriebsmessung in temporären Serverprofilen mit zwei Standorten."""
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest

from app import archiv317, archiv320, betrieb317, daemon315, db, erneuerung318, facility
from app import message_photo, providers_state, recovery317, server_backup, settings322, storage3223, zentrale318
from app.alarm316_receiver import Inbox
from app.betriebsschutz331 import write_new
from app.common import now, SITES
from scripts import betriebsplan336 as plan
from scripts.teamprofil316 import native_supported, executable
from tests.ersatz import environment, substitute


def snapshot(folder):
    # SQLite hält in einer aktiven Transaktion auf Windows Teile des SHM-Bereichs gesperrt.
    result = {}
    for path in (folder, *folder.rglob("*")):
        info = path.lstat()
        content = path.is_file() and not (os.name == "nt" and path.name.endswith("-shm"))
        result[path] = (info.st_mtime_ns, info.st_ino, info.st_size,
                        hashlib.sha256(path.read_bytes()).digest() if content else None)
    return result


class Betriebsplan(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.secret = "TestinhaltZurueckhalten"
        self.root = self.base / self.secret
        self.vault = self.root / "sicherungen"
        self.target = self.base / "Extern"
        for folder in (self.root, self.root / "alarm", self.vault, self.target):
            folder.mkdir(mode=0o700)
        self.data = self.root / "bestand"
        self.path = self.data / "manager.sqlite3"
        db.setup(self.path, False, profile="server-local")
        providers_state.open_journal(self.data / "partner.sqlite3").close()
        Inbox(self.root)
        with closing(db.connect(self.path)) as conn, conn:
            conn.execute("BEGIN")
            ident = conn.execute("SELECT value FROM meta WHERE key='profile.instance'").fetchone()[0]
            self.ident = ident
            for index, site in enumerate(SITES, start=1):
                ctx = dict(user="admin", role="admin", site=site, member_id=index)
                profile = dict(settings322.defaults(site), label=self.secret + site,
                               photoLimits=dict(site=index + 1, member=1))
                facility.handle(conn, ctx, "profileSet", dict(profile=profile, revision=0,
                                request_id="betrieb-standort-" + site, confirmed=True))
                for _ in range(index):
                    conn.execute("INSERT INTO docs(site,body) VALUES(?,?)", (site, self.secret))
                message_photo.attach(conn, ctx, dict(id=index), dict(width=1, height=1, rgb="QUJD"))
        write_new(self.root / "profil.id", ident.encode("ascii"))
        write_new(self.root / "sicherung.aktiv", b"true")
        write_new(self.root / "server.key", self.secret.encode("ascii"))  # nur ein Größenmarker
        self.revision = secrets.token_hex(12)
        self.setup_config()
        archiv317.bind(self.root, self.target)
        # Die Übersicht liest nur Dateimetadaten. Eine Attrappe ist kein Rückspielnachweis.
        self.archive = self.vault / (self.secret + ".studioarchiv")
        self.archive.write_bytes(self.secret.encode())
        self.second = self.target / "Ablage.studioarchiv"
        shutil.copyfile(self.archive, self.second)

    def setup_config(self):
        archiv317.write_report(self.root / zentrale318.CONFIG,
                               dict(value=zentrale318.DEFAULTS, revision=self.revision))

    def test_sites_and_catalog_are_read_only(self):
        before = snapshot(self.base)
        with environment({"SHAPEMYGYM_DB": self.secret, "SHAPEMYGYM_APP_KEY": self.secret}):
            result = plan.report(self.root, self.target)
        self.assertEqual(snapshot(self.base), before)
        self.assertTrue(result["filesPresent"] and result["setupValid"])
        self.assertEqual(tuple(result["sites"]), SITES)
        for index, site in enumerate(SITES, start=1):
            entry = result["sites"][site]
            areas = entry["areas"]
            self.assertEqual(entry["revision"], 1)
            self.assertEqual(areas["documents"], dict(count=index, bytes=index * len(self.secret)))
            self.assertEqual(areas["photos"]["limit"], index + 1)
            self.assertEqual(areas["photos"]["memberLimit"], 1)
            self.assertEqual(areas["photos"]["remaining"], index)
            self.assertEqual(entry["measuredBytes"], sum(area["bytes"] for area in areas.values()))
        fields = result["catalog"]["fields"]
        self.assertTrue(fields["SHAPEMYGYM_APP_KEY"]["presentHere"])
        self.assertEqual(fields["profileBytes"]["limit"], settings322.PROFILE_BYTES)
        self.assertEqual(result["space"]["center"]["minimumBytes"], zentrale318.MIN_FREE)
        self.assertEqual(result["space"]["data"]["minimumBytes"], daemon315.MIN_FREE)
        self.assertEqual(result["space"]["target"]["minimumBytes"], archiv317.MIN_FREE + len(self.secret))
        self.assertIn("SAME", result["issues"])
        self.assertIn("RECOVERY", result["issues"])
        self.assertIn("COPY", result["issues"])
        self.assertFalse(result["accepted"])
        output = json.dumps(result) + plan.display(result)
        for hidden in (self.secret, self.ident, self.revision, str(self.root), self.second.name,
                       (self.target / archiv317.TAG).read_text(encoding="ascii"), "QUJD", ".sqlite3"):
            self.assertNotIn(hidden, output)

    def test_limits_and_changed_revision(self):
        with closing(db.connect(self.path)) as conn, conn:
            conn.execute("BEGIN")
            profile = dict(settings322.defaults("Nord"), photoLimits=dict(site=1, member=1))
            facility.handle(conn, dict(site="Nord", user="admin", role="admin"), "profileSet",
                            dict(profile=profile, request_id="betrieb-zweite-version", revision=1, confirmed=True))
        with substitute(server_backup, "_MAX_DB", 1):
            large = plan.report(self.root)
        self.assertIn("SIZE", large["issues"])
        self.assertIsNone(large["sites"])
        result = plan.report(self.root)
        self.assertIn("PHOTOS", result["issues"])
        self.assertEqual([entry["revision"] for entry in result["sites"].values()], [2, 1])
        self.assertEqual(result["sites"]["Nord"]["areas"]["photos"]["remaining"], 0)

    def test_missing_overlap_unbound_and_unreadable(self):
        foreign = self.base / "Ungebunden"
        foreign.mkdir(mode=0o700)
        for target, code in ((None, "MISSING"), (self.base / "Fehlt", "MISSING"),
                             (self.root, "OVERLAP"), (self.vault, "OVERLAP"),
                             (self.base, "OVERLAP"), (foreign, "BINDING")):
            with self.subTest(code=code):
                result = plan.report(self.root, target)
                self.assertIn(code, result["issues"])
                self.assertIsNone(result["target"])
                self.assertFalse(result["accepted"])
        self.assertFalse((self.base / "Fehlt").exists())
        self.assertEqual(plan.report(self.base / "neu")["issues"], ["ROOT"])
        self.assertFalse((self.base / "neu").exists())
        def unreadable(*args):
            raise PermissionError(self.secret)
        with substitute(archiv320, "_inventory", unreadable):
            result = plan.report(self.root, self.target)
        self.assertTrue({"ARCHIVE", "TARGET"} <= set(result["issues"]))
        self.assertNotIn(self.secret, json.dumps(result))

    def test_links_do_not_count(self):
        alias = self.base / "Verweis"
        try:
            alias.symlink_to(self.target, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Verzeichnisverknüpfungen hier nicht verfügbar")
        self.assertIn("TARGET", plan.report(self.root, alias)["issues"])
        self.assertIn("ROOT", plan.report(alias)["issues"])
        self.second.unlink()
        self.second.symlink_to(self.archive)
        self.assertIn("TARGET", plan.report(self.root, self.target)["issues"])
        indirect = self.base / "Indirekt"
        indirect.symlink_to(self.base, target_is_directory=True)
        self.assertIn("TARGET", plan.report(self.root, indirect / self.target.name)["issues"])

    def test_active_wal_and_damaged_profile_are_not_presented_as_current(self):
        with closing(db.connect(self.path)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            before = snapshot(self.base)
            result = plan.report(self.root, self.target)
            self.assertIn("BUSY", result["issues"])
            self.assertIsNone(result["sites"])
            self.assertEqual(snapshot(self.base), before)
            conn.rollback()
            conn.execute("UPDATE meta SET value=? WHERE key=?", (self.secret, storage3223.profile("Sued")))
        broken = plan.report(self.root)
        self.assertIn("DATABASE", broken["issues"])
        self.assertNotIn(self.secret, json.dumps(broken))
        self.assertIsNone(broken["sites"])

    def _signal(self, age=0):
        archiv317.write_report(self.root / betrieb317.SIGNAL, dict(
            stamp=int(time.time()) - age, mirror=True, port=0, task="idle"))

    @contextmanager
    def _writer(self, *, load=False, spill=False):
        # Getrennter Prozess wie im Betrieb. Jede Transaktion fügt erst in Nord,
        # dann in Sued einen gleich großen Eintrag hinzu.
        source = """
from pathlib import Path
import sqlite3, sys, time
path, stop, mode = sys.argv[1:]
db = sqlite3.connect(path, isolation_level=None)
try:
    db.execute("PRAGMA wal_autocheckpoint=0")
    def write():
        db.execute("BEGIN")
        db.execute("INSERT INTO docs(site,body) VALUES('Nord','Test')")
        time.sleep(.035)
        db.execute("INSERT INTO docs(site,body) VALUES('Sued','Test')")
        db.commit()
    write()
    if mode == "load":
        print("ready", flush=True)
        until = time.monotonic() + 30
        while not Path(stop).exists() and time.monotonic() < until:
            write()
    else:
        if mode == "spill":
            db.execute("PRAGMA cache_size=8")
            db.execute("BEGIN")
            db.execute("INSERT INTO docs(site,body) VALUES('Nord',zeroblob(131072))")
        print("ready", flush=True)
        for line in sys.stdin:
            action = line.strip()
            if action in ("restart", "append"):
                db.rollback()
                if action == "restart":
                    db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
                write()
                print(action, flush=True)
finally:
    db.rollback()
    db.close()
"""
        stop = self.base / "Fertig"
        self._signal()
        with subprocess.Popen([sys.executable, "-B", "-c", source, str(self.path), str(stop),
                               "load" if load else "spill" if spill else "once"], text=True, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as writer:
            try:
                self.assertEqual(writer.stdout.readline().strip(), "ready")
                self._signal()
                yield writer
            finally:
                stop.touch()
                try:
                    _, errors = writer.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    writer.kill()
                    writer.wait()
                    raise
                self.assertEqual(writer.returncode, 0, errors)

    def test_live_cli_sees_only_committed_pair_and_never_touches_originals(self):
        with self._writer(spill=True):
            before = snapshot(self.base)
            old = plan.report(self.root, self.target)
            self.assertIn("BUSY", old["issues"])
            self.assertIsNone(old["sites"])
            self.assertNotIn("snapshot", old)
            proc = subprocess.run([sys.executable, "-B", str(Path(plan.__file__)), "--root", str(self.root),
                                   "--target", str(self.target), "--live", "--json"],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
            self.assertEqual(proc.stderr, b"")
            self.assertEqual(proc.returncode, 1)  # ungeprüfte Testarchive
            result = json.loads(proc.stdout)
            self.assertEqual(snapshot(self.base), before)
            self.assertEqual(tuple(result["sites"]), SITES)
            for index, site in enumerate(SITES, start=1):
                docs = result["sites"][site]["areas"]["documents"]
                self.assertEqual(docs, dict(count=index + 1, bytes=index * len(self.secret) + 4))
            snap = result["snapshot"]
            self.assertEqual(snap["mode"], "WAL")
            self.assertGreater(snap["commitFrame"], 0)
            self.assertEqual(snap["maxAgeMs"], daemon315.CHECK_SECONDS * 1000)
            self.assertLessEqual(snap["ageMs"], snap["maxAgeMs"])
            self.assertFalse(snap["newerCommits"])
            self.assertIsNone(result["shared"]["diagnosticsBytes"])
            self.assertIn("WAL-Momentaufnahme", plan.display(result))
            for hidden in (self.secret, self.ident, self.revision, str(self.root), ".sqlite3", "QUJD"):
                self.assertNotIn(hidden, proc.stdout.decode() + plan.display(result))
        self.assertIn("WAL", plan.report(self.root, live=True)["issues"])
        self.assertEqual(plan.report(self.root)["sites"]["Nord"]["areas"]["documents"]["count"], 2)

    def test_live_consistency_under_committed_writes(self):
        with self._writer(load=True):
            counts = []
            for _ in range(10):
                result = plan.report(self.root, self.target, live=True)
                if result["sites"] is None:
                    self.assertIn("WAL", result["issues"])
                    self.assertNotIn("snapshot", result)
                else:
                    north, south = (result["sites"][site]["areas"]["documents"] for site in SITES)
                    self.assertEqual(north["count"] + 1, south["count"])
                    self.assertEqual(north["bytes"] + len(self.secret), south["bytes"])
                    self.assertEqual(north["bytes"], len(self.secret) + 4 * (north["count"] - 1))
                    counts.append(north["count"])
                time.sleep(.03)
            self.assertEqual(counts, sorted(counts))
            self.assertGreaterEqual(len(set(counts)), 2, counts)

    def _workspace(self):
        # Auch die Verzeichniszeiten des gesamten Testbaums gehören zum Vergleich.
        work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve(strict=True)
        self.assertFalse(work.is_relative_to(self.base) or self.base.is_relative_to(work))
        return work

    def test_live_guards_time_space_and_temporary_files(self):
        work = self._workspace()
        with self._writer(), substitute(tempfile, "tempdir", str(work)):
            self._signal(60)
            self.assertIn("STALE", plan.report(self.root, live=True)["issues"])
            self._signal()
            for folder in (self.root, self.data, self.target):
                with environment({"TMPDIR": str(folder)}):
                    blocked = plan.report(self.root, self.target, live=True)
                self.assertIn("WAL", blocked["issues"])
                self.assertIsNone(blocked["sites"])
            with substitute(shutil, "disk_usage", lambda _: SimpleNamespace(free=0)):
                self.assertIn("SPACE", plan.report(self.root, live=True)["issues"])
            clock = [0]
            original = plan.walstand340._read

            def late(*args):
                result = original(*args)
                clock[0] = daemon315.CHECK_SECONDS * 1_000_000_000 + 1
                return result

            with substitute(plan.walstand340, "monotonic_ns", lambda: clock[0]), \
                    substitute(plan.walstand340, "_read", late):
                stale = plan.report(self.root, live=True)
            self.assertIn("STALE", stale["issues"])
            self.assertIsNone(stale["sites"])
            self.assertNotIn("snapshot", stale)
            self.assertEqual(list(work.iterdir()), [])

    def test_live_later_commit_is_marked_separately(self):
        with self._writer() as writer:
            original = plan.walstand340._read

            def append(*args):
                result = original(*args)
                writer.stdin.write("append\n")
                writer.stdin.flush()
                self.assertEqual(writer.stdout.readline().strip(), "append")
                return result

            with substitute(plan.walstand340, "_read", append):
                older = plan.report(self.root, live=True)
            self.assertTrue(older["snapshot"]["newerCommits"])
            self.assertIn("weitere Änderungen", plan.display(older))
            newer = plan.report(self.root, live=True)
            for index, site in enumerate(SITES, start=1):
                self.assertEqual(older["sites"][site]["areas"]["documents"]["count"], index + 1)
                self.assertEqual(newer["sites"][site]["areas"]["documents"]["count"], index + 2)

    def test_live_rejects_lost_commit_and_changed_generation(self):
        work = self._workspace()
        with self._writer() as writer, substitute(tempfile, "tempdir", str(work)):
            before = snapshot(self.base)
            original = plan.walstand340._read
            copies = []

            def check_copy(copy):
                for suffix in ("", "-wal"):
                    file = Path(str(copy) + suffix).resolve(strict=True)
                    self.assertTrue(file.is_relative_to(work))
                    self.assertFalse(file.is_relative_to(self.base))
                    self.assertFalse(file.samefile(Path(str(self.path) + suffix)))
                copies.append(copy)

            def incomplete(copy, *args):
                check_copy(copy)
                with Path(str(copy) + "-wal").open("r+b") as stream:
                    stream.truncate(32)  # Nur die Wegwerfkopie. SQLite kann den älteren Stand noch lesen.
                return original(copy, *args)

            with substitute(plan.walstand340, "_read", incomplete):
                result = plan.report(self.root, self.target, live=True)
            self.assertEqual(len(copies), 1)
            self.assertEqual(list(work.iterdir()), [])
            self.assertIn("WAL", result["issues"])
            self.assertIsNone(result["sites"])
            self.assertEqual(snapshot(self.base), before)

            def restart(copy, *args):
                check_copy(copy)
                result = original(copy, *args)
                writer.stdin.write("restart\n")
                writer.stdin.flush()
                self.assertEqual(writer.stdout.readline().strip(), "restart")
                return result

            with substitute(plan.walstand340, "_read", restart):
                changed = plan.report(self.root, self.target, live=True)
            self.assertEqual(len(copies), 2)
            self.assertIn("WAL", changed["issues"])
            self.assertIsNone(changed["sites"])
            self.assertEqual(list(work.iterdir()), [])
            recovered = plan.report(self.root, self.target, live=True)
            for index, site in enumerate(SITES, start=1):
                self.assertEqual(recovered["sites"][site]["areas"]["documents"]["count"], index + 2)
            self.assertEqual(list(work.iterdir()), [])

    def test_low_and_unknown_space(self):
        original = shutil.disk_usage
        for location in (self.root, self.data, self.root / "alarm", self.vault, self.target):
            for value in (0, None):
                def available(path):
                    if path != location:
                        return original(path)
                    if value is None:
                        raise OSError(self.secret)
                    return SimpleNamespace(free=value)
                with self.subTest(location=location, free=value), substitute(shutil, "disk_usage", available):
                    result = plan.report(self.root, self.target)
                    self.assertIn("SPACE", result["issues"])
                    gaps = [area for area in result["space"].values() if not area["sufficient"]]
                    self.assertTrue(any(area["shortfallBytes"] == (area["minimumBytes"] if value == 0 else None)
                                        for area in gaps))
                    self.assertFalse(result["accepted"])
                    self.assertNotIn(self.secret, plan.display(result))

    @unittest.skipUnless(server_backup.available(), "Lokale Sicherungsbibliothek erforderlich")
    def test_encrypted_copy_and_missing_file(self):
        key = self.root / "server.key"
        for path in (key, self.archive, self.second):
            path.unlink()  # ausschließlich die temporären Größenmarker ersetzen
        server_backup.create_key(key)
        with closing(db.connect(self.path)) as conn:
            conn.execute("INSERT INTO users(login,role,site,password_hash) VALUES('admin','admin','*',?)",
                         (db.pw_hash(secrets.token_urlsafe(27)),))
        server_backup.create_backup(self.data, self.archive, key)
        summary = archiv317.replicate(self.root, self.target)
        self.assertTrue(summary["ok"])
        archiv317.write_report(self.root / betrieb317.SIGNAL, dict(stamp=int(time.time()), mirror=True,
                                                                  port=0, task="idle"))
        before = snapshot(self.base)
        result = plan.report(self.root, self.target)
        self.assertEqual(snapshot(self.base), before)
        self.assertTrue(result["copyCurrent"])
        self.assertEqual(result["target"]["bytes"], summary["bytes"])
        self.assertEqual(result["target"]["bytes"], result["archive"]["bytes"])
        next(self.target.glob("*.studioarchiv")).unlink()
        missing = plan.report(self.root, self.target)
        self.assertFalse(missing["copyCurrent"])
        self.assertIn("COPY", missing["issues"])

    def test_configuration_and_inventory_only_report_known_codes(self):
        archiv317.write_report(self.root / zentrale318.CONFIG, {"revision": self.secret})
        with substitute(archiv320, "LIMIT", 0):
            result = plan.report(self.root, self.target)
        self.assertFalse(result["setupValid"])
        self.assertTrue({"ARCHIVE", "CONFIG", "TARGET"} <= set(result["issues"]))
        self.assertNotIn(self.secret, json.dumps(result))
        self.assertIsNone(result["archive"])
        self.assertIsNone(result["target"])

    @unittest.skipUnless(native_supported() or executable(), "Lokale Testzertifikate erforderlich")
    def test_current_reports_do_not_confirm_physical_separation(self):
        (self.root / zentrale318.CONFIG).unlink()
        erneuerung318.ensure_profiles(self.root)
        self.setup_config()
        # Simulierte Zustandsmeldungen. Kein Zugriff auf Dienste oder andere Rechner.
        stamp = now()
        recovery317._publish(self.root, self.ident, dict(recovery317._report(), code="BACKUP_OK",
                              ok=True, ready=True, checked=1, createdAt=stamp))
        archiv317.write_report(self.root / betrieb317.SIGNAL, dict(stamp=int(time.time()), mirror=True,
                                                                port=0, task="idle"))
        copy = dict(code="OK", ok=True, at=stamp, latest=stamp, sameDevice=False, freeMiB=1,
                    total=1, copied=1, unchanged=0, rejected=0, empty=0, kept=1, bytes=len(self.secret))
        archiv317.write_report(self.root / archiv317.INFO, copy)
        before = snapshot(self.base)
        with substitute(plan, "_same_device", lambda *_: False), \
                substitute(shutil, "disk_usage", lambda *_: SimpleNamespace(free=2**32)):
            result = plan.report(self.root, self.target)
            self.assertEqual(snapshot(self.base), before)
            self.assertEqual(result["issues"], [])
            self.assertTrue(result["recoveryCurrent"] and result["copyCurrent"])
            self.assertEqual(result["status"], "ON_SITE")
            self.assertFalse(result["accepted"])
            archiv317.write_report(self.root / archiv317.INFO, dict(copy, at="2000-01-01T00:00:00Z"))
            self.assertIn("COPY", plan.report(self.root, self.target)["issues"])

    def test_cli_fails_without_disclosing_arguments(self):
        def run(*args):
            return subprocess.run([sys.executable, "-B", str(Path(plan.__file__)), *map(str, args)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        proc = run("--root", self.root, "--target", self.target, "--json")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stderr, b"")
        self.assertIn("SAME", json.loads(proc.stdout)["issues"])
        self.assertNotIn(self.secret.encode(), proc.stdout)
        invalid = run("--" + self.secret)
        self.assertEqual(invalid.returncode, 2)
        self.assertNotIn(self.secret.encode(), invalid.stdout + invalid.stderr)


if __name__ == "__main__":
    unittest.main()
