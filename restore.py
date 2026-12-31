"""Offline-Wiederherstellung der lokalen Testbestände und Spielstände.

Kein Netz, keine freien Zielpfade in der Bedienoberfläche. Nur vertrauenswürdige
Sicherungen aus dem laufenden Projektordner verwenden.
"""
from __future__ import annotations

import os
import json
import sqlite3
import tempfile
from pathlib import Path
from contextlib import contextmanager, closing
from functools import lru_cache

from app import db, finance, access, ai
from app.common import now, ensure, SITES, AppError
from app.diagnostics import Trace
from app.errors import describe

DATABASES = {
    **{f"spiel-{n}.sqlite3": ("demo", f"Spielstand {n}") for n in range(1,10)},
    "studio.sqlite3": ("demo", "Demo"),
    "arbeitsbereich.sqlite3": ("leer", "Arbeitsbereich"),
}


def lock_database(path):
    """Exklusive Studio-Sperre auf Byte 0 der Datei <Datenbank>.run."""
    return _lock(Path(path).resolve(), shared=False, size=1)


def lock_mcp(path, shared=True):
    """MCP-Prozesse teilen sich eine zweite Sperre. Nur das Offline-Werkzeug sperrt exklusiv."""
    return _lock(Path(str(Path(path).resolve()) + ".mcp"), shared=shared, size=64)


@contextmanager
def _lock(target, shared, size):
    target.parent.mkdir(parents=True, exist_ok=True)
    name = Path(str(target) + ".run")
    ensure(not name.is_symlink(), "Sperrdatei darf keine Verknüpfung sein.")
    with name.open("a+b", buffering=0) as stream:
        try:
            if not os.fstat(stream.fileno()).st_size:
                stream.write(b"0" * size)
            if os.name == "nt":
                # Die Windows-Laufzeit hat keine geteilte Lesesperre. Pro MCP-Host
                # ein freies Byte sperren, bei Wiederherstellung alle gleichzeitig.
                import msvcrt
                length = 1 if shared else size
                for pos in range(size if shared else 1):
                    stream.seek(pos)
                    try:
                        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, length)
                        break
                    except OSError:
                        if pos + 1 == (size if shared else 1):
                            raise
            else:
                import fcntl
                kind = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
                fcntl.flock(stream.fileno(), kind | fcntl.LOCK_NB)
        except OSError as exc:
            raise AppError("Datenbank belegt. Studio und MCP-Anwendungen zuerst beenden.",code="START_BUSY") from exc
        try:
            yield
        finally:
            if os.name == "nt":
                stream.seek(pos)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, length)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def _schema(conn):
    sql = """SELECT type,name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'
             ORDER BY type, name"""
    return [(kind, name, ' '.join(text.split()) if text else '') for kind, name, text in conn.execute(sql)]


@lru_cache(maxsize=1)
def _reference():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(db.SQL)
        for mod in (finance, access, ai):
            mod.init(conn)
        return _schema(conn)


def check_site_links(conn):
    """Gültige Fremdschlüssel können trotzdem auf den falschen Standort zeigen."""
    ensure(_schema(conn)==_reference(),"Standortverweise erfordern das bekannte Datenbankschema.")
    scoped = {name for kind,name,_ in _reference() if kind=="table" and
              any(c[1]=="site" for c in conn.execute("PRAGMA table_info("+name+")"))}
    for table in sorted(scoped):
        for _,_,parent,child_id,parent_id,*_ in conn.execute("PRAGMA foreign_key_list("+table+")"):
            if parent not in scoped:
                continue
            # Namen nur aus dem geprüften Referenzschema. Fehlende Standortangaben
            # prüft die Startregel einschließlich entwerteter Altzugänge separat.
            bad = conn.execute(f"""SELECT 1 FROM {table} AS a JOIN {parent} AS b
                ON a.{child_id}=b.{parent_id}
                WHERE a.site IS NOT NULL AND a.site IS NOT b.site LIMIT 1""").fetchone()
            ensure(not bad,"Ein Datenverweis gehört zu einem anderen Standort.",code="START_VERSION")


def inspect_database(conn, mode):
    conn.execute("PRAGMA trusted_schema=OFF")
    ensure(_schema(conn) == _reference(), "Fremde Datei oder abweichende Datenbankstruktur.")
    db.check_site_keys(conn,preparing_restore=True)
    check_site_links(conn)
    ensure([r[0] for r in conn.execute("PRAGMA integrity_check")] == ["ok"],
           "Die Sicherung ist beschädigt.")
    ensure(not conn.execute("PRAGMA foreign_key_check").fetchone(), "Fehlerhafte Datenverweise.")
    meta = dict(conn.execute("SELECT key,value FROM meta"))
    ensure(meta.get("mode") == mode and meta.get("version") == "1",
           "Falscher Datenbestand oder unbekannte Datenbankversion.")
    from app.settings322 import verify_history
    verify_history(conn)
    from app.altfaelle3222 import verify_history as verify_cases
    verify_cases(conn)
    if mode == "leer":
        ensure(not conn.execute("SELECT 1 FROM users WHERE demo!=0").fetchone(),
               "Demokonto im Arbeitsbereich erkannt.")
    return {t: conn.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]
            for t in ("members", "contracts", "fin_invoices")}


def _target(path):
    p = Path(path)
    ensure(not p.is_symlink() and p.name in DATABASES, "Unzulässiges Datenbankziel.")
    return p.resolve()


def _folder(path):
    folder = path.parent / "Sicherungen"
    ensure(not folder.is_symlink(), "Sicherungsordner darf keine Verknüpfung sein.")
    folder.mkdir(exist_ok=True, parents=True)
    ensure(folder.resolve().parent == path.parent.resolve(), "Unzulässiger Sicherungsordner.")
    return folder


def _check_alone(path):
    for suffix in ("-wal", "-shm", "-journal"):
        extra = Path(str(path) + suffix)
        ensure(not extra.exists() and not extra.is_symlink(),
               "SQLite-Begleitdateien vorhanden. Alle Prozesse beenden und den Bestand prüfen.")


def _source(path, snapshot):
    backup = Path(snapshot)
    ensure(not backup.is_symlink() and backup.is_file() and backup.resolve().parent == _folder(path)
           and backup.name.startswith(path.stem + "-") and backup.suffix == ".sqlite3",
           "Sicherung gehört nicht zu diesem Ziel.")
    _check_alone(backup)
    return backup


def _read_only(snapshot):
    conn = sqlite3.connect(snapshot.resolve().as_uri() + "?mode=ro&immutable=1", uri=True, timeout=1)
    conn.execute("PRAGMA query_only=ON")
    return conn


def _check_slot(conn, target):
    slot=conn.execute("SELECT value FROM meta WHERE key='sim.slot'").fetchone()
    expected=target.name if target.name.startswith("spiel-") else None
    ensure((slot[0] if slot else None)==expected,"Sicherung und Spielstand passen nicht zusammen.")


def inspect_backup(path, snapshot):
    path = _target(path)
    src = _source(path, snapshot)
    with closing(_read_only(src)) as conn:
        info=inspect_database(conn, DATABASES[path.name][0])
        _check_slot(conn,path)
        return info


def _write_snapshot(conn, folder, prefix, mode):
    folder.mkdir(exist_ok=True)
    fd, filename = tempfile.mkstemp(prefix=prefix, suffix=".part", dir=folder)
    os.close(fd)
    tmp = Path(filename)
    try:
        with closing(sqlite3.connect(tmp, timeout=1)) as dst:
            conn.backup(dst)
            dst.execute("PRAGMA journal_mode=DELETE")
            inspect_database(dst, mode)
        _check_alone(tmp)
        return tmp
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _safety_copy(path, prepare_replacement=False):
    ensure(path.is_file(), "Datenbank noch nicht angelegt.")
    mode = DATABASES[path.name][0]
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True, timeout=1)) as conn:
        inspect_database(conn, mode)
        _check_slot(conn,path)
        if prepare_replacement:
            if conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal":
                ensure(conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] == 0,
                       "Datenbank noch in Benutzung.")
            ensure(conn.execute("PRAGMA journal_mode=DELETE").fetchone()[0].lower() == "delete",
                   "WAL kann nicht sicher abgeschlossen werden.")
        tmp = _write_snapshot(conn, _folder(path), path.stem + "-" + now().replace(":", "") + "-", mode)
    dest = tmp.with_suffix(".sqlite3")
    try:
        ensure(not dest.exists(), "Kollision im Sicherungsordner.")
        tmp.rename(dest)
    finally:
        tmp.unlink(missing_ok=True)
    return dest


def create_backup(path):
    target = _target(path)
    with lock_database(target), lock_mcp(target, shared=False):
        return _safety_copy(target)


def restore_backup(path, snapshot, expected=None):
    target = _target(path)
    with lock_database(target), lock_mcp(target, shared=False):
        src = _source(target, snapshot)
        mode = DATABASES[target.name][0]
        with closing(_read_only(src)) as source:
            inspect_database(source, mode)
            _check_slot(source,target)
            staged = _write_snapshot(source, target.parent, ".restore-", mode)
        try:
            ensure(expected is None or expected == _identity(src),
                   "Sicherung seit der Auswahl geändert. Bitte nochmals auswählen.")
            # Nie gespeicherte Freigaben, Zutrittscodes oder automatische Läufe reaktivieren.
            with closing(sqlite3.connect(staged, timeout=1)) as out:
                out.execute("PRAGMA trusted_schema=OFF")
                out.execute("PRAGMA foreign_keys=ON")
                with out:
                    out.execute("UPDATE ai_keys SET active=0")
                    out.execute("UPDATE ai_cases SET status='expired' WHERE status='pending'")
                    out.execute("UPDATE access_tickets SET used=1")
                    out.execute("UPDATE access_proofs SET used=1")
                    out.execute("UPDATE fin_rules SET automatic=0")
                    for site in SITES:
                        gamekey="sim.game2."+site
                        previous=out.execute("SELECT value FROM meta WHERE key=?",(gamekey,)).fetchone()
                        if previous:
                            paused=json.loads(previous[0])
                            paused["running"]=False
                            out.execute("UPDATE meta SET value=? WHERE key=?",(json.dumps(paused),gamekey))
                        saved=out.execute("SELECT value FROM meta WHERE key=?",("sim.v1."+site,)).fetchone()
                        if saved:
                            data=json.loads(saved[0])
                            data["config"]["bridge"]=False
                            data["revision"]+=1
                            out.execute("UPDATE meta SET value=? WHERE key=?",(json.dumps(data),"sim.v1."+site))
                        out.execute("""INSERT INTO audit(created,site,actor,action,detail)
                            VALUES(?,?,'offline','Wiederherstellung','MCP und QR entwertet, Tageslauf aus')""",
                                    (now(),site))
                inspect_database(out, mode)
            _check_alone(staged)
            # Erst nach der Entwertung älterer Zugänge ohne Zuordnung gelten
            # sämtliche Startregeln. Vor dem Austausch muss die Kopie sie erfüllen.
            db._check_sites(staged)
            safety = _safety_copy(target, prepare_replacement=True) if target.exists() else None
            _check_alone(target)
            os.replace(staged,target)
            return safety
        finally:
            staged.unlink(missing_ok=True)


def list_backups(folder):
    pairs=[]
    for name in DATABASES:
        target=_target(Path(folder)/name)
        pairs.extend((target,src) for src in _folder(target).glob(target.stem+"-*.sqlite3")
                     if src.is_file() and not src.is_symlink())
    return sorted(pairs,key=lambda p:p[1].stat().st_mtime_ns,reverse=True)


def _identity(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _offline(path, fn, *args, **kwargs):
    t=Trace(path,"restore")
    try:
        answer=fn(path,*args,**kwargs)
        t.record("restore","finish","OK",level="INFO")
        return answer
    except Exception as exc:
        issue=describe(exc,t.op)
        t.record("restore","execute",issue.code,level="ERROR",exc=exc)
        print("Support-ID",t.ref) if t.available else print("Diagnose konnte nicht gespeichert werden.")
        raise


def main(root=None, read=input):
    data = Path(root) if root is not None else db.ROOT / "daten"
    print("ShapeMyGym · Offline-Sicherung und Wiederherstellung")
    print("Bereich:",data.resolve())
    print("Studio und MCP zuerst beenden. Nur eigene lokale Testbestände auswählen.")
    pairs = list_backups(data)
    for n,(target,src) in enumerate(pairs,1):
        print(f"  {n:>3}   {DATABASES[target.name][1]:<16} {src.name}")
    if not pairs:
        print("Noch keine Sicherungen vorhanden.")
    print("D = Demo sichern   A = Arbeitsbereich sichern   Zahl = Sicherung auswählen")
    print("S1 bis S9 = jeweiligen Spielstand sichern")
    option=read("Auswahl, Enter zum Abbrechen: ").strip().upper()
    if not option:
        return
    if option in {f"S{n}" for n in range(1,10)}:
        print("Gesichert:",create_backup(data/f"spiel-{option[1]}.sqlite3"))
        return
    if option in ("D","A"):
        target=data / ("studio.sqlite3" if option=="D" else "arbeitsbereich.sqlite3")
        print("Gesichert:",_offline(target,create_backup))
        return
    ensure(option.isascii() and option.isdigit() and 1<=int(option)<=len(pairs), "Ungültige Nummer.")
    target,src=pairs[int(option)-1]
    ident=_identity(src)
    info=_offline(target,inspect_backup,src)
    print("Quelle:",src.resolve())
    print("Ziel:",target)
    print("Personen:",info["members"],"  Verträge:",info["contracts"],"  Belege:",info["fin_invoices"])
    print("Der bisherige Zielbestand wird vor dem Austausch automatisch gesichert.")
    if read("Zur Bestätigung WIEDERHERSTELLEN eingeben: ").strip()!="WIEDERHERSTELLEN":
        print("Abgebrochen.")
        return
    old=_offline(target,restore_backup,src,expected=ident)
    if old:
        print("Bisheriger Stand gesichert unter",old)
    print("Wiederhergestellt. Rechte und Salden prüfen. MCP-Zugänge und QR neu ausstellen.")
    print("Der automatische Beitragslauf bleibt bis zur manuellen Aktivierung aus.")


if __name__=="__main__":
    try:
        main()
    except (KeyboardInterrupt,EOFError):
        print("Abgebrochen.")
        raise SystemExit(1)
    except Exception as exc:
        print("Abbruch.",describe(exc,"restore"))
        raise SystemExit(1)
