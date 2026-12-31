"""Bestätigte SQLite-Momentaufnahme der laufenden Testzentrale. Nur aus separatem Prozess."""
from collections import namedtuple
from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import sys
import tempfile
from time import monotonic_ns

from app import archiv317, archiv320, betrieb317, daemon315, server_backup, zentrale318
from app.betriebsschutz331 import write_new
from app.common import ensure


_Seal = namedtuple("_Seal", "root folder profile ident main wal shm commit")
_Commit = namedtuple("_Commit", "frame marker generation")


class Unavailable(Exception):
    """Fester Befund für den Betriebsplan. Keine Pfade oder Systemfehler."""


def _age(start):
    elapsed = monotonic_ns() - start
    if not 0 <= elapsed <= daemon315.CHECK_SECONDS * 1_000_000_000:
        raise Unavailable("STALE")
    return (elapsed + 999_999) // 1_000_000


def _regular(path):
    meta = archiv320._identity(path)
    ensure(stat.S_ISREG(meta[2]) and meta[3] == 1 and meta[4] > 0)
    return meta


def _index(shm):
    """Nur Vergleich der SQLite-Commitmarken. Rekonstruktion und Prüfung führt SQLite aus."""
    _regular(shm)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(shm, flags), "rb", buffering=0) as stream:
        # Nur die doppelte Veröffentlichung, keine Windows-Sperrbytes lesen.
        data = stream.read(96)
    ensure(len(data) == 96 and data[:48] == data[48:])
    ensure(int.from_bytes(data[:4], sys.byteorder) == 3007000 and data[12] == 1)
    frame = int.from_bytes(data[16:20], sys.byteorder)
    ensure(frame > 0)
    # WalIndexHdr 3007000. Die lokale Änderungsnummer ist nach Wiederaufbau neu.
    # Verglichen werden Seitengröße, Commitframe, Seitenzahl, Frame-Prüfsumme und Generation.
    return _Commit(frame, data[12:40], data[32:40])


def _seal(root, main, wal, shm):
    state = betrieb317.state(root)
    if not state["active"] or state["task"] == "failure":
        raise Unavailable("STALE")
    try:
        Path(str(main) + "-journal").lstat()
    except FileNotFoundError:
        pass
    else:
        raise Unavailable("WAL")
    folder = zentrale318.directory(main.parent)
    data, log = _regular(main), _regular(wal)
    if max(data[4], log[4]) > server_backup._MAX_DB:
        raise Unavailable("SIZE")
    return _Seal(archiv320._identity(root)[:2], archiv320._identity(folder)[:2],
                 _regular(root / "profil.id"), archiv317.identity(root), data, log,
                 _regular(shm), _index(shm))


def _capture(root, paths, start):
    # Kurze Paralleländerung darf einen neuen Versuch auslösen. Keine Schreibpause.
    for _ in range(3):
        _age(start)
        try:
            before = _seal(root, *paths)
            raw = server_backup._input(paths[0], before.main[4], "BACKUP_INVALID")
            log = server_backup._input(paths[1], before.wal[4], "BACKUP_INVALID")
            if before == _seal(root, *paths):
                return before, raw, log
            del raw, log
        except (ValueError, server_backup.BackupError):
            continue
    raise Unavailable("WAL")


def _read(copy, commit, ident, reader, start):
    # SHM wird ausschließlich hier von SQLite neu aufgebaut. mode=ro verhindert
    # auch auf der Kopie das Einspielen von Seiten in die Hauptdatei beim Schließen.
    with closing(sqlite3.connect(copy.as_uri() + "?mode=ro", uri=True, timeout=0)) as conn:
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("BEGIN")
        ensure(conn.execute("PRAGMA journal_mode").fetchone() == ("wal",))
        pages = conn.execute("PRAGMA page_count").fetchone()[0]
        size = conn.execute("PRAGMA page_size").fetchone()[0]
        if not 0 < pages * size <= server_backup._MAX_DB:
            raise Unavailable("SIZE")
        ensure(_index(Path(str(copy) + "-shm")) == commit)
        _age(start)
        deadline = start + daemon315.CHECK_SECONDS * 1_000_000_000
        conn.set_progress_handler(lambda: monotonic_ns() > deadline, 2000)
        try:
            ensure(conn.execute("PRAGMA quick_check(1)").fetchall() == [("ok",)])
            _age(start)
            result = reader(conn, ident)
        except sqlite3.OperationalError:
            _age(start)
            raise
        # Im temporären Ordner ist die Diagnose der laufenden Instanz nicht vorhanden.
        result["shared"]["diagnosticsBytes"] = None
        return result


def measure(root, main, target, reader):
    """Keine SQLite-Verbindung zu den Originalen, auch keine SHM-Lesemarken."""
    start = monotonic_ns()
    at = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    if target is not None:
        target = Path(target).absolute()
        ensure(".." not in target.parts and not target.anchor.startswith(("//", "\\\\")))
    base = archiv320._scratch(root, target)
    paths = (main, Path(str(main) + "-wal"), Path(str(main) + "-shm"))
    before, raw, log = _capture(root, paths, start)
    commit = before.commit
    _age(start)
    if shutil.disk_usage(base).free < len(raw) + len(log) + archiv320.MIN_FREE:
        raise Unavailable("SPACE")
    with tempfile.TemporaryDirectory(prefix="smg-wal-", dir=base) as tmp:
        copy = zentrale318.directory(Path(tmp)) / main.name
        write_new(copy, raw)
        write_new(Path(str(copy) + "-wal"), log)
        del raw, log
        _age(start)
        result = _read(copy, commit, before.ident, reader, start)
    # Erst nach dem Entfernen der Kopie freigeben. Spätere Anhänge derselben
    # Generation sind erlaubt. Wechsel und Rücklauf verwerfen die Messung.
    after = _seal(root, *paths)
    ensure(after[:5] == before[:5] and after.wal[:4] == before.wal[:4]
           and after.shm[:4] == before.shm[:4] and after.wal[4] >= before.wal[4])
    last = after.commit
    ensure(last == commit or (last.frame > commit.frame and last.generation == commit.generation))
    result["snapshot"] = dict(mode="WAL", sampledAt=at, ageMs=_age(start),
                              maxAgeMs=daemon315.CHECK_SECONDS * 1000, commitFrame=commit.frame,
                              newerCommits=last != commit, walBytes=before.wal[4])
    return result
