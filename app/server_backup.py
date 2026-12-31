"""Geschützte Sicherung für das lokale Serverprofil, ohne Netz und ohne Spielstand.

Der Aufrufer hält den Schreibstopp während stage_backup(). Die beiden SQLite-
Kopien liegen im Speicher. Erst danach folgen Bereinigung, Prüfung und AES-GCM.
"""
from __future__ import annotations

from contextlib import closing, contextmanager, ExitStack
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import struct
import subprocess
import sys
import tempfile
import time

from . import operations, providers_state
from .common import SITES, now, strict_json
from restore import _schema, inspect_database

DEFAULT_INTERVAL = 900


def is_archive(path):
    """Gemeinsame Dateiauswahl vor den getrennten Inhalts- und Profilprüfungen."""
    return path.suffix.lower() == ".studioarchiv"


_FORMAT = "shapemygym.server/1"
_MAGIC = _FORMAT.encode("ascii") + b"\0"
_KEY_MAGIC = b"shapemygym.key/1\0"
_HEADER = struct.Struct(">QIII")  # UTC, ausgeschlossene Bilder, Größe beider Datenbanken
_FILES = ("manager.sqlite3", "partner.sqlite3")
_MAX_DB = 64 * 1024 * 1024
_MAX_ARCHIVE = len(_MAGIC) + 12 + _HEADER.size + 2 * _MAX_DB + 16
_WINDOWS_PACKAGE = os.name == "nt" and Path(sys.executable).absolute().parent == (
    Path(__file__).absolute().parents[1] / "runtime")
_MESSAGES = {
    "BACKUP_LIBRARY": "AES-GCM nicht verfügbar. Windows-Paket oder Python mit cryptography prüfen.",
    "BACKUP_SQLITE": "Diese Python-Laufzeit unterstützt keine SQLite-Speicherabbilder. Paketlaufzeit verwenden.",
    "BACKUP_KEY": "Schlüsseldatei, Leseberechtigung und Dateischutz prüfen.",
    "BACKUP_EXISTS": "Das Ziel ist bereits belegt. Einen neuen Namen wählen.",
    "BACKUP_PROFILE": "Kein vollständiger, passender Server-Testbestand. Daten und Betriebsart prüfen.",
    "BACKUP_BUSY": "Datenbank belegt. Zeitpunkt und Schreibpause prüfen.",
    "BACKUP_LIMIT": "Datenbestand überschreitet die Grenze der Serversicherung.",
    "BACKUP_INVALID": "Sicherung oder Schlüssel passt nicht. Originaldatei und Schlüssel prüfen.",
    "BACKUP_IO": "Speicherort, freien Platz und Dateirechte prüfen.",
}


class BackupError(Exception):
    """Feste Texte ohne Pfade, Schlüssel, Datenbankwerte oder Fehlermeldungen Dritter."""
    def __init__(self, code):
        self.code = code
        super().__init__(_MESSAGES[code])


def _require(ok, code):
    if not ok:
        raise BackupError(code)


@contextmanager
def _guard(code):
    try:
        yield
    except BackupError:
        raise
    except FileExistsError:
        raise BackupError("BACKUP_EXISTS") from None
    except (MemoryError, OverflowError):
        raise BackupError("BACKUP_LIMIT") from None
    except (OSError, ValueError, TypeError, sqlite3.Error, struct.error, RuntimeError):
        raise BackupError(code) from None


# Das eingebettete Python bleibt isoliert. Der optionale Helfer erhält ausschließlich
# Binärdaten über Pipes. Der Programmtext ist konstant, jede Befehlszeile schlüsselfrei.
_HELPER = """
import sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
op = sys.argv[1]
if op == 'check':
    AESGCM.generate_key(bit_length=256)
    sys.stdout.buffer.write(b'OK')
    sys.exit(0)
key = sys.stdin.buffer.read(32)
nonce = sys.stdin.buffer.read(12)
data = sys.stdin.buffer.read()
cipher = AESGCM(key)
try:
    fn = cipher.encrypt if op == 'seal' else cipher.decrypt
    sys.stdout.buffer.write(fn(nonce, data, sys.argv[2].encode('ascii')))
except InvalidTag:
    sys.exit(8)
"""


def _external(op, raw):
    configured = os.environ.get("SHAPEMYGYM_BACKUP_PYTHON")
    exe = Path(configured if configured is not None else
               ("/usr/bin/python3" if sys.platform.startswith("linux") else ""))
    try:
        _require(exe.is_absolute() and exe.is_file(), "BACKUP_LIBRARY")
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
        proc = subprocess.run([str(exe), "-I", "-B", "-c", _HELPER, op, _FORMAT],
                              input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              env=env, timeout=30, check=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        raise BackupError("BACKUP_LIBRARY") from None
    _require(proc.returncode != 8, "BACKUP_INVALID")
    _require(proc.returncode == 0, "BACKUP_LIBRARY")
    return proc.stdout


def _cipher(op, key=b"", nonce=b"", payload=b""):
    if "SHAPEMYGYM_BACKUP_PYTHON" not in os.environ:
        if _WINDOWS_PACKAGE:
            try:
                from . import backup_openssl
                provider = backup_openssl.bundled()
            except Exception:
                raise BackupError("BACKUP_LIBRARY") from None
            try:
                return provider.apply(op, key, nonce, payload, _FORMAT.encode("ascii"))
            except backup_openssl.InvalidTag:
                raise BackupError("BACKUP_INVALID") from None
            except MemoryError:
                raise BackupError("BACKUP_LIMIT") from None
            except Exception:
                raise BackupError("BACKUP_LIBRARY") from None
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            from cryptography.exceptions import InvalidTag
        except (ImportError, OSError):
            pass
        else:
            try:
                if op == "check":
                    AESGCM.generate_key(bit_length=256)
                    return b""
                cipher = AESGCM(key)
                fn = cipher.encrypt if op == "seal" else cipher.decrypt
                return fn(nonce, payload, _FORMAT.encode("ascii"))
            except InvalidTag:
                raise BackupError("BACKUP_INVALID") from None
            except Exception:
                raise BackupError("BACKUP_LIBRARY") from None
    result = _external(op, key + nonce + payload)
    if op == "check":
        _require(result == b"OK", "BACKUP_LIBRARY")
        return b""
    delta = {"seal": 16, "open": -16}[op]
    _require(len(result) == len(payload) + delta, "BACKUP_LIBRARY")
    return result


def _runtime():
    _require(all(hasattr(sqlite3.Connection, k) for k in ("serialize", "deserialize")), "BACKUP_SQLITE")


def available():
    try:
        _runtime()
        _cipher("check")
        return True
    except BackupError:
        return False


def _input(path, limit, code, *, private=False):
    with _guard(code):
        path = Path(path)
        _require(not path.is_symlink() and path.is_file(), code)
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
        with os.fdopen(fd, "rb") as f:
            s = os.fstat(fd)
            _require(stat.S_ISREG(s.st_mode), code)
            if private and os.name == "posix":
                _require(s.st_uid == os.geteuid() and not s.st_mode & 0o077 and s.st_nlink == 1, code)
            _require(s.st_size <= limit, code)
            raw = f.read(limit + 1)
            _require(len(raw) == s.st_size, code)
            return raw


def _key(key_path):
    size = len(_KEY_MAGIC) + 64
    raw = _input(key_path, size, "BACKUP_KEY", private=True)
    _require(len(raw) == size and raw.startswith(_KEY_MAGIC)
             and secrets.compare_digest(hashlib.sha256(raw[:-32]).digest(), raw[-32:]), "BACKUP_KEY")
    return raw[len(_KEY_MAGIC):-32]


def check_key(key_path):
    _runtime()
    _key(key_path)
    _cipher("check")


def _new(path):
    path = Path(path).absolute()
    _require(not path.exists() and not path.is_symlink(), "BACKUP_EXISTS")
    _require(path.parent.is_dir() and not path.parent.is_symlink(), "BACKUP_IO")
    return path


def _sync_dir(path):
    if os.name == "posix":
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _write(f, raw):
    f.write(raw)
    f.flush()
    os.fsync(f.fileno())


def _publish(path, raw, verify=None):
    """Vollständig schreiben und prüfen. Ein konkurrierendes Ziel nie ersetzen."""
    with _guard("BACKUP_IO"):
        path = _new(path)
        fd, tmp = tempfile.mkstemp(prefix=".shapemygym-", suffix=".part", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                _write(stream, raw)
            if verify:
                verify(Path(tmp))
            os.link(tmp, path)
        finally:
            os.unlink(tmp)
        _sync_dir(path.parent)


def create_key(key_path):
    _runtime()
    _cipher("check")
    data = _KEY_MAGIC + secrets.token_bytes(32)
    _publish(key_path, data + hashlib.sha256(data).digest())


def _memory():
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA temp_store=MEMORY")
    db.execute("PRAGMA secure_delete=ON")
    return db


def _inspect(db, partner=False):
    db.execute("PRAGMA trusted_schema=OFF")
    if partner:
        with closing(providers_state.open_journal()) as model:
            _require(_schema(db) == _schema(model)
                     and db.execute("PRAGMA application_id").fetchone()[0] == providers_state.APPLICATION_ID
                     and db.execute("PRAGMA user_version").fetchone()[0] == providers_state.SCHEMA
                     and db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "BACKUP_PROFILE")
        for key, value in db.execute("SELECT ident,payload FROM journal"):
            strict_json(key)
            strict_json(value)
    else:
        _require(db.execute("PRAGMA application_id").fetchone()[0] == 0, "BACKUP_PROFILE")
        inspect_database(db, "leer")
        fields = dict(db.execute("SELECT key,value FROM meta WHERE key IN ('profile.v1','profile.instance','sim.slot')"))
        _require(fields.get("profile.v1") == "server-local" and "sim.slot" not in fields
                 and re.fullmatch("[0-9a-f]{16}", fields.get("profile.instance", "")), "BACKUP_PROFILE")


class _Stage:
    """Kurzlebige Kopien. Vorzeitiger Abbruch erfordert close()."""
    def __init__(self, directory):
        self.stack = ExitStack()
        self.directory = directory
        self.created = int(time.time())
        self.copies = []

    def close(self):
        self.stack.close()
        self.copies.clear()


def stage_backup(profile_dir):
    """Nur innerhalb der gemeinsamen Schreibpause für beide Datenbanken aufrufen."""
    _runtime()
    with _guard("BACKUP_PROFILE"):
        directory = Path(profile_dir).absolute()
        _require(directory.is_dir() and not directory.is_symlink(), "BACKUP_PROFILE")
        stage = _Stage(directory.resolve())
        deadline = time.monotonic() + 5

        def progress(status, remaining, total):
            _require(time.monotonic() <= deadline, "BACKUP_BUSY")

        try:
            for file in _FILES:
                path = directory / file
                _require(path.is_file() and not path.is_symlink(), "BACKUP_PROFILE")
                copy = stage.stack.enter_context(closing(_memory()))
                uri = path.resolve().as_uri() + "?mode=ro"
                with closing(sqlite3.connect(uri, uri=True, timeout=.5)) as source:
                    source.execute("PRAGMA trusted_schema=OFF")
                    source.execute("BEGIN")
                    pages = source.execute("PRAGMA page_count").fetchone()[0]
                    size = source.execute("PRAGMA page_size").fetchone()[0]
                    _require(0 < pages * size <= _MAX_DB, "BACKUP_LIMIT")
                    source.backup(copy, pages=128, progress=progress, sleep=.025)
                stage.copies.append(copy)
            return stage
        except BaseException:
            stage.close()
            raise


def _remove_photos(db):
    # Nur die Kopie ändern. Verweise aus den Maildaten entfernen und freie
    # SQLite-Seiten vor der Serialisierung per VACUUM vollständig auslassen.
    removed = 0
    with db:
        for site in SITES:
            prefix = operations._key(site, "photo1", "")
            removed += db.execute("DELETE FROM meta WHERE key GLOB ?", (prefix + "*",)).rowcount
            rows = db.execute("SELECT key,value FROM meta WHERE key GLOB ?",
                              (operations._key(site, "mail", "*"),)).fetchall()
            for key, raw in rows:
                item = strict_json(raw)
                _require(type(item) is dict, "BACKUP_PROFILE")
                if "photo" in item:
                    del item["photo"]
                    db.execute("UPDATE meta SET value=? WHERE key=?", (operations._dump(item), key))
    _require(not db.execute("SELECT 1 FROM meta WHERE key GLOB 'ops.v1.*.photo1.*'").fetchone(), "BACKUP_PROFILE")
    return removed


def _serialize(db):
    # Ein WAL-Abbild wäre ohne Begleitdateien nicht portabel deserialisierbar.
    db.execute("VACUUM")
    raw = db.serialize()
    _require(0 < len(raw) <= _MAX_DB, "BACKUP_LIMIT")
    return raw


def seal_backup(snapshot, archive_path, key_path):
    """Nach Freigabe der Schreibpause aufrufen. Verbraucht die Kopien auch bei Fehlern."""
    with closing(snapshot), _guard("BACKUP_PROFILE"):
        _require(len(snapshot.copies) == 2, "BACKUP_PROFILE")
        _require(not Path(key_path).resolve().is_relative_to(snapshot.directory), "BACKUP_KEY")
        archive = _new(archive_path)
        key = _key(key_path)
        manager, partner = snapshot.copies
        _inspect(manager)
        _inspect(partner, True)
        removed = _remove_photos(manager)
        first = _serialize(manager)
        second = _serialize(partner)
        header = _HEADER.pack(snapshot.created, removed, len(first), len(second))
        snapshot.close()
        nonce = secrets.token_bytes(12)
        raw = _MAGIC + nonce + _cipher("seal", key, nonce, header + first + second)
        del first, second
        report = {}

        def verify(path):
            report.update(verify_backup(path, key_path))

        _publish(archive, raw, verify)
        return report


def create_backup(profile_dir, archive_path, key_path):
    """Komplettaufruf nur bei gestopptem Server oder gemeinsamer Schreibpause."""
    return seal_backup(stage_backup(profile_dir), archive_path, key_path)


def _read_archive(archive_path, key_path, stack):
    _runtime()
    with _guard("BACKUP_INVALID"):
        key = _key(key_path)
        raw = _input(archive_path, _MAX_ARCHIVE, "BACKUP_INVALID")
        pos = len(_MAGIC)
        _require(raw.startswith(_MAGIC) and len(raw) >= pos + 12 + _HEADER.size + 16, "BACKUP_INVALID")
        payload = _cipher("open", key, raw[pos:pos+12], raw[pos+12:])
        stamp, removed, first, second = _HEADER.unpack_from(payload)
        _require(0 < first <= _MAX_DB and 0 < second <= _MAX_DB
                 and len(payload) == _HEADER.size + first + second, "BACKUP_INVALID")
        result = dict(format=_FORMAT, profile="server-local", bytes=len(raw), photosExcluded=removed,
                      createdAt=datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        pos = _HEADER.size
        dbs = []
        for n, length in enumerate((first, second)):
            db = stack.enter_context(closing(_memory()))
            db.deserialize(payload[pos:pos+length])
            _inspect(db, partner=n == 1)
            dbs.append(db)
            pos += length
        _require(not dbs[0].execute("SELECT 1 FROM meta WHERE key GLOB 'ops.v1.*.photo1.*'").fetchone(),
                 "BACKUP_PROFILE")
        return result, dbs


def verify_backup(archive_path, key_path):
    with ExitStack() as stack:
        info, _ = _read_archive(archive_path, key_path, stack)
        return info


def _revoke(manager, partner):
    with manager:
        manager.execute("DELETE FROM meta WHERE key GLOB 'alarm.1.*' OR key GLOB 'team.1.*'")
        manager.execute("UPDATE ai_keys SET active=0")
        manager.execute("UPDATE ai_cases SET status='expired' WHERE status='pending'")
        manager.execute("UPDATE access_tickets SET used=1")
        manager.execute("UPDATE access_proofs SET used=1")
        manager.execute("UPDATE fin_rules SET automatic=0")
        manager.execute("DELETE FROM meta WHERE key IN ('server.1.backup.pending','server.1.backup.last')")
        for site in SITES:
            manager.execute("""INSERT INTO audit(created,site,actor,action,detail)
                VALUES(?,?,'offline','Wiederherstellung','MCP, QR und Besuchsnachweise entwertet. Beitragsautomatik aus.')""",
                (now(), site))
    providers_state.revoke_checkins(partner)


def restore_backup(archive_path, target_dir, key_path):
    """Nur auf einen freien neuen Zielnamen zurückspielen. Original unangetastet lassen."""
    with _guard("BACKUP_IO"):
        target = _new(target_dir)
        with ExitStack() as stack:
            report, dbs = _read_archive(archive_path, key_path, stack)
            _revoke(*dbs)
            with tempfile.TemporaryDirectory(prefix=".shapemygym-restore-", dir=target.parent) as temp:
                staging = Path(temp)
                for n, file in enumerate(_FILES):
                    path = staging / file
                    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
                    with os.fdopen(fd, "wb") as stream:
                        _write(stream, _serialize(dbs[n]))
                    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                        _inspect(db, partner=n == 1)
                _sync_dir(staging)
                _new(target)
                staging.rename(target)
                _sync_dir(target.parent)
        return report
