"""Offline-Wiederherstellung der lokalen Testbestände und Spielstände.

Kein Netz, keine freien Zielpfade in der Bedienoberfläche. Nur vertrauenswürdige
Sicherungen aus dem laufenden Projektordner verwenden.
"""
from __future__ import annotations

import os
import hashlib
import re
import json
import sqlite3
import tempfile
from pathlib import Path
from contextlib import contextmanager, closing

from app import db
from app.betriebsschutz331 import private_directory, private_opener
from app.common import now, ensure, SITES, AppError, strict_json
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
    private_directory(target.parent, windows_mode=0o777)
    name = Path(str(target) + ".run")
    ensure(not name.is_symlink(), "Sperrdatei darf keine Verknüpfung sein.")
    with open(name, "a+b", buffering=0, opener=private_opener) as stream:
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


# Bisherige Namen für die Übernahme- und Archivwerkzeuge beibehalten.
_schema = db.schema
_reference = db.reference_schema


def check_site_links(conn):
    """Gültige Fremdschlüssel können trotzdem auf den falschen Standort zeigen."""
    ensure(_schema(conn)==_reference(),"Standortverweise erfordern das bekannte Datenbankschema.")
    db.check_site_links(conn)


def inspect_database(conn, mode):
    ensure(mode in ("demo","leer"), "Unbekannter Startmodus.", code="START_MODE")
    db.inspect_contents(conn,preparing_restore=True,mode=mode)
    ensure([r[0] for r in conn.execute("PRAGMA integrity_check")] == ["ok"],
           "Die Sicherung ist beschädigt.")
    from app.altfaelle3222 import verify_history as verify_cases
    verify_cases(conn)
    return {t: conn.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]
            for t in ("members", "contracts", "fin_invoices")}


def _target(path):
    p = Path(path)
    ensure(not p.is_symlink() and p.name in DATABASES, "Unzulässiges Datenbankziel.")
    return p.resolve()


def _folder(path):
    folder = path.parent / "Sicherungen"
    ensure(not folder.is_symlink(), "Sicherungsordner darf keine Verknüpfung sein.")
    private_directory(folder, windows_mode=0o777)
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
    folder.mkdir(mode=0o700 if os.name == "posix" else 0o777, exist_ok=True)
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


def _inventory(conn):
    """Alle App-Nachrichten samt eindeutiger Zuordnung zu Index und Bild."""
    from app import operations as op, message_photo
    result = {site: {} for site in SITES}
    for site, items in result.items():
        expected = set()
        for key, raw in conn.execute("SELECT key,value FROM meta WHERE key GLOB ?",
                                     (op._key(site,"mail","*"),)):
            mail = strict_json(raw)
            if "appMember" not in mail:
                continue
            mid, owner = mail["id"], mail["appMember"]
            ensure(type(mid) is int and mid>0 and type(owner) is int and owner>0
                   and type(mail["member_id"]) is int and mail["member_id"]==owner
                   and key==op._key(site,"mail",mid)
                   and conn.execute("SELECT 1 FROM members WHERE id=? AND site=?", (owner,site)).fetchone(),
                   "Postfach oder Mitglied nicht eindeutig zugeordnet.")
            inbox = op._key(site,"appInbox."+str(owner),f"{mid:020d}")
            ref = conn.execute("SELECT value FROM meta WHERE key=?", (inbox,)).fetchone()
            ensure(ref and ref[0]==str(mid), "Postfachindex fehlt oder widerspricht dem Hinweis.")
            expected.add(inbox)
            photo = mail.get("photo",False)
            ensure(type(photo) is bool, "Unklarer Bildstatus.")
            stamp = hashlib.sha256(raw.encode())
            if photo:
                image = op._key(site,message_photo._family(owner),mid)
                data = conn.execute("SELECT value FROM meta WHERE key=?", (image,)).fetchone()
                ensure(data, "Hinweisbild fehlt.")
                stamp.update(data[0].encode())
                expected.add(image)
            items[str(mid)] = dict(mitglied=owner, foto=photo, stand=stamp.hexdigest(), entscheidung="")
        for family in ("appInbox",message_photo.FAMILY):
            for (key,) in conn.execute("SELECT key FROM meta WHERE key GLOB ?", (op._key(site,family,"*"),)):
                ensure(key in expected, "Verwaister Postfach- oder Bildeintrag.")
                expected.remove(key)
        ensure(not expected, "Unvollständiges Postfach.")
    return result


def _mark_review(conn, target):
    if target.name.startswith("spiel-"):
        return
    items = _inventory(conn)
    if any(items.values()):
        record = dict(ziel=target.name, vorgang=os.urandom(16).hex(), stand=_digest(items))
        conn.execute("INSERT INTO meta(key,value) VALUES(?,?)",(db.RESTORE_PENDING,json.dumps(record)))


def _digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()


def _plan(conn, target):
    row = conn.execute("SELECT value FROM meta WHERE key=?", (db.RESTORE_PENDING,)).fetchone()
    ensure(row, "Kein offener Postfachabgleich.")
    record = strict_json(row[0])
    ensure(type(record) is dict and set(record)=={"ziel","vorgang","stand"}
           and isinstance(record["vorgang"],str) and re.fullmatch("[0-9a-f]{32}",record["vorgang"]),
           "Ungültige Rückspielkennung.")
    items = _inventory(conn)
    ensure(record["ziel"]==target.name and record["stand"]==_digest(items),
           "Rückspiel oder Postfach seit der Auswahl geändert.")
    return dict(**record, bestaetigt=False, studios=items)


def review_plan(path):
    target = _target(path)
    with lock_database(target), lock_mcp(target, shared=False):
        _check_alone(target)
        with closing(_read_only(target)) as conn:
            inspect_database(conn, DATABASES[target.name][0])
            return _plan(conn,target)


def _apply_site(conn, site, items):
    from app import operations as op, message_photo
    for ident, item in items.items():
        action = item["entscheidung"]
        if action=="behalten":
            continue
        mid, owner = int(ident), item["mitglied"]
        mail = op._get(conn,site,"mail",mid)
        if action=="foto":
            ensure(item["foto"], "Kein Bild zum Entfernen vorhanden.")
            message_photo.remove(conn,dict(site=site),mail,dict(id=mid,confirmed=True))
            continue
        ensure(action=="entfernen" and mail["state"]=="new" and mail["task_id"] is None
               and not mail.get("note") and not any(k in mail for k in ("history","published","requestType"))
               and not op._get(conn,site,"draft",mid),
               "Nur neue Einzelhinweise ohne Verlauf, Aufgabe oder Antrag vollständig entfernen.")
        keys = [("mail",mid), ("appInbox."+str(owner),f"{mid:020d}")]
        if item["foto"]:
            keys.append((message_photo._family(owner),mid))
        for family, key in keys:
            changed = conn.execute("DELETE FROM meta WHERE key=?", (op._key(site,family,key),))
            ensure(changed.rowcount==1, "Unvollständiger Hinweis.")


def _verify_applied(conn, studios):
    actual = _inventory(conn)
    for site,items in studios.items():
        remaining = actual[site]
        for mid,item in items.items():
            action = item["entscheidung"]
            if action=="entfernen":
                ensure(mid not in remaining, "Hinweis weiterhin abrufbar.")
                continue
            observed = remaining.pop(mid,None)
            ensure(observed and observed["mitglied"]==item["mitglied"]
                   and (not observed["foto"] if action=="foto" else observed["stand"]==item["stand"]),
                   "Postfach weicht von der bestätigten Entscheidung ab.")
        ensure(not remaining, "Unerwartete Nachricht nach Abgleich.")


def reconcile(path, raw, expected):
    """Offline unter beiden Sperren. Die Leitung bestätigt die aktuelle Liste separat."""
    target = _target(path)
    ensure(type(raw) is bytes and raw and hashlib.sha256(raw).hexdigest()==expected,
           "Freigabe fehlt oder weicht von der bestätigten Prüfsumme ab.")
    approved = strict_json(raw)
    with lock_database(target), lock_mcp(target, shared=False):
        ensure(target.is_file(), "Rückspiel fehlt.")
        with closing(db.connect(target)) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            mode = DATABASES[target.name][0]
            inspect_database(conn,mode)
            plan = _plan(conn,target)
            plan["bestaetigt"] = True
            for site, items in plan["studios"].items():
                for mid,item in items.items():
                    try:
                        action = approved["studios"][site][mid]["entscheidung"]
                    except (KeyError,TypeError):
                        raise AppError("Freigabe für beide Studios unvollständig.") from None
                    ensure(action in ("behalten","foto","entfernen"), "Entscheidung fehlt oder ist unbekannt.")
                    item["entscheidung"] = action
            ensure(_digest(approved)==_digest(plan), "Freigabe passt nicht zum aktuellen Rückspiel.")
            for site, items in plan["studios"].items():
                _apply_site(conn,site,items)
                conn.execute("""INSERT INTO audit(created,site,actor,action,detail)
                             VALUES(?,?,'offline','Postfachabgleich',?)""",(now(),site,expected))
            _verify_applied(conn,plan["studios"])
            conn.execute("DELETE FROM meta WHERE key=?", (db.RESTORE_PENDING,))
            db.inspect_contents(conn,mode=mode)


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
            with closing(sqlite3.connect(staged, timeout=1)) as out, out:
                _mark_review(out,target)
            _check_alone(staged)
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


def _review_dialog(target, read):
    plan = review_plan(target)
    filename = target.parent / ("Postfach-" + plan["vorgang"] + ".json")
    ensure(not filename.is_symlink(), "Freigabe darf keine Verknüpfung sein.")
    if not filename.exists():
        with open(filename,"x",encoding="utf-8",opener=private_opener) as stream:
            json.dump(plan,stream,indent=2)
    print("Postfachabgleich für Nord und Sued erforderlich. Start bleibt bis zur Freigabe gesperrt.")
    print("Prüfliste:",filename)
    print("Leitung prüft je Eintrag behalten, foto (nur Bild entfernen) oder entfernen.")
    print("Nur nach Abgleich mit den getrennt aufbewahrten Entscheidungen bestätigen.")
    checksum = read("SHA-256 der von der Leitung freigegebenen Liste, Enter zum Vertagen: ").strip()
    if checksum:
        ensure(filename.is_file() and not filename.is_symlink(), "Prüfliste fehlt.")
        reconcile(target, filename.read_bytes(), checksum.lower())
        print("Postfachabgleich abgeschlossen.")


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
    print("PD = Postfachabgleich Demo    PA = Postfachabgleich Arbeitsbereich")
    option=read("Auswahl, Enter zum Abbrechen: ").strip().upper()
    if not option:
        return
    if option in ("PD","PA"):
        target=data / ("studio.sqlite3" if option=="PD" else "arbeitsbereich.sqlite3")
        return _offline(target,_review_dialog,read)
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
    with closing(_read_only(target)) as conn:
        if conn.execute("SELECT 1 FROM meta WHERE key=?", (db.RESTORE_PENDING,)).fetchone():
            print("Start gesperrt. Postfachabgleich mit PD (Demo) oder PA (Arbeitsbereich) durchführen.")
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
