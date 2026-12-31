"""Geschlossene lokale Testkopien auf zwei neutrale Standorte oder aus 3.23.0 übertragen."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import db, facility, settings322 as settings, storage3223 as storage
from app.common import AppError, SITES, strict_json
import restore


def need(ok):
    if not ok:
        raise ValueError("Zuordnung, Schema oder Inhalt wird nicht unterstützt. Die Sicherung bleibt unverändert.")


def previous_format(folder):
    """Liest nur die Deklarationen der privaten Vorversion. Kein Import des alten Programms."""
    app=folder/"app"
    need(folder.is_dir() and not folder.is_symlink() and not app.is_symlink())
    def declared(filename, names):
        path=app/filename
        need(path.is_file() and not path.is_symlink() and path.stat().st_size <= 65536)
        lines=path.read_text(encoding="utf-8-sig").splitlines()
        for name in names:
            values=[line for line in lines if re.match(name+r"\s*=",line)]
            need(len(values)==1)
            match=re.fullmatch(name+r' = "([a-z0-9._/-]+)"',values[0])
            need(match)
            yield match[1]
    versions=declared("link_protocol.py",("SIM_VERSION","MANAGER_VERSION"))
    need(tuple(versions)==("3.23.0","0.22.0"))
    fmt,=declared("settings322.py",("FORMAT",))
    need(fmt!=settings.FORMAT and re.fullmatch(r"[a-z0-9_-]{1,48}\.standort/1",fmt))
    return fmt


def transform(conn, mapping, old_format=None):
    conn.execute("PRAGMA trusted_schema=OFF")
    need(restore._schema(conn)==restore._reference())
    need(conn.execute("PRAGMA application_id").fetchone()[0]==0)
    need(conn.execute("PRAGMA user_version").fetchone()[0]==0)
    # Das Referenzschema lässt SQLite-interne Namen aus. Keine zusätzlichen Objekte zulassen.
    need(not conn.execute("""SELECT 1 FROM sqlite_master WHERE name LIKE 'sqlite_%'
              AND NOT (type='index' AND name GLOB 'sqlite_autoindex_*' AND sql IS NULL) LIMIT 1""").fetchone())
    need([r[0] for r in conn.execute("PRAGMA integrity_check")]==["ok"])
    need(not conn.execute("PRAGMA foreign_key_check").fetchone())
    meta=dict(conn.execute("SELECT key,value FROM meta"))
    mode=meta.get("mode")
    need(mode in ("demo","leer") and meta.get("version")=="1")
    need({r[0] for r in conn.execute("SELECT DISTINCT site FROM tariffs")}==set(mapping))
    for table in ("ai_keys","ai_reports","ai_cases","access_tickets","access_proofs","access_links"):
        need(not conn.execute("SELECT 1 FROM "+table+" LIMIT 1").fetchone())
    # Nur die vom geprüften Referenzschema vorgegebenen Tabellen anfassen.
    tables=[r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    def totals():
        counts={t:conn.execute("SELECT COUNT(*) FROM "+t).fetchone()[0] for t in tables}
        return counts,conn.execute("SELECT COALESCE(SUM(amount),0) FROM fin_ledger").fetchone()[0]
    before=totals()
    scoped={t for t in tables if any(r[1]=="site" for r in conn.execute("PRAGMA table_info("+t+")"))}
    for table in scoped:
        present={r[0] for r in conn.execute("SELECT DISTINCT site FROM "+table)}
        need(present<=set(mapping)|({"*"} if table=="users" else set()))
        for _,_,parent,child_id,parent_id,*_ in conn.execute("PRAGMA foreign_key_list("+table+")"):
            if parent in scoped:
                # Nur Tabellen- und Spaltennamen des oben geprüften festen Schemas.
                need(not conn.execute(f"""SELECT 1 FROM {table} AS a JOIN {parent} AS b
                    ON a.{child_id}=b.{parent_id} WHERE a.site IS NOT b.site LIMIT 1""").fetchone())
    if old_format is None:
        for table in scoped:
            for old,new in mapping.items():
                conn.execute("UPDATE "+table+" SET site=? WHERE site=?",(new,old))
    for key,value in meta.items():
        if key in ("mode","version"):continue
        matched=False
        for old,new in mapping.items():
            if key==storage.PROFILE+old or key.startswith(storage.PROFILE_LOG+old+"."):
                item=strict_json(value)
                need(isinstance(item,dict) and isinstance(item.get("profile"),dict))
                p=item["profile"]
                need(p.get("site")==old and isinstance(p.get("format"),str)
                     and re.fullmatch(r"[a-z0-9_-]+\.standort/1",p["format"]))
                if old_format is not None:
                    # In 3.23.0 bleiben beide Standortschlüssel und sämtliche Anzeigenamen bestehen.
                    need(p["format"]==old_format)
                else:
                    if item.get("revision")==0:need(p.get("label")==old)
                    if p.get("label")==old:p["label"]=settings.DEFAULT_LABELS[new]
                p.update(site=new,format=settings.FORMAT)
                prefix=storage.PROFILE if key==storage.PROFILE+old else storage.PROFILE_LOG
                new_key=prefix+new+key[len(prefix)+len(old):]
                conn.execute("UPDATE meta SET key=?,value=? WHERE key=?",
                             (new_key,json.dumps(item,ensure_ascii=False),key))
                matched=True
                break
        need(matched)
    if mode=="demo":
        # Nur die zugehörige, eindeutig identifizierte zweite Demo-Rolle umbenennen.
        rows=conn.execute("SELECT login FROM users WHERE demo=1 AND role='service' AND site=?",(SITES[1],)).fetchall()
        need(len(rows)==1 and (rows[0][0]=="team2" or
             (old_format is None and rows[0][0]==list(mapping)[1][:2].lower())))
        if rows[0][0]!="team2":
            need(not conn.execute("SELECT 1 FROM audit WHERE actor=?",(rows[0][0],)).fetchone())
            conn.execute("UPDATE users SET login='team2' WHERE login=?",(rows[0][0],))
    need(before==totals())
    return restore.inspect_database(conn,mode)


def transfer(source, target, old_north, old_south):
    old=(old_north,old_south)
    need(len({name.casefold() for name in old})==2 and all(re.fullmatch(r"[A-Za-z0-9_-]{1,48}",s)
         and s.casefold() not in {slot.casefold() for slot in SITES} for s in old))
    return _copy(source,target,dict(zip(old,SITES)),None)


def transfer323(source, target, folder):
    return _copy(source,target,{s:s for s in SITES},previous_format(folder))


def _copy(source, target, mapping, old_format):
    def isolated():
        need(source.is_file() and not source.is_symlink() and not target.exists() and not target.is_symlink())
        need(target.parent.is_dir() and source.resolve()!=target.resolve())
        for p in (source,target):
            for ext in ("-wal","-shm","-journal",".run",".mcp.run"):
                item=Path(str(p)+ext)
                need(not item.exists() and not item.is_symlink())
        stat=source.stat()
        return stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns
    initial=isolated()
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        tmp=Path(temp)/"neu.sqlite3"
        tmp.touch(mode=0o600,exist_ok=False)
        with closing(restore._read_only(source)) as src, closing(sqlite3.connect(tmp)) as copy:
            src.backup(copy)
            copy.execute("PRAGMA journal_mode=DELETE")
            copy.execute("PRAGMA foreign_keys=ON")
            copy.execute("BEGIN IMMEDIATE")
            result=transform(copy,mapping,old_format)
            copy.row_factory=sqlite3.Row
            facility._distinct(facility.labels(copy,SITES).values())
            copy.commit()
        db._check_sites(tmp)
        need(initial==isolated())
        # Exklusiv veröffentlichen, ein zwischenzeitlich entstandenes Ziel bleibt erhalten.
        os.link(tmp,target)
        return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("quelle",type=Path)
    parser.add_argument("ziel",type=Path)
    parser.add_argument("--von-323",type=Path,metavar="PROGRAMMORDNER",
                        help="3.23.0 mit unveränderten Schlüsseln Nord und Sued übernehmen")
    args=parser.parse_args()
    try:
        if args.von_323 is not None:
            transfer323(args.quelle,args.ziel,args.von_323)
        else:
            transfer(args.quelle,args.ziel,input("Bisherige Kennung für Platz 1 ").strip(),
                     input("Bisherige Kennung für Platz 2 ").strip())
    except (OSError,ValueError,TypeError,KeyError,AppError,sqlite3.Error,EOFError):
        raise SystemExit("Keine Übernahme. Anleitung, Sicherung und Zuordnung prüfen.")
    print("Neue Kopie angelegt. Daten und Summen vor weiterer Verwendung fachlich prüfen.")
