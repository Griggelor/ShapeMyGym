"""Dritter Standort ausschließlich in einer wegwerfbaren, synthetischen Datenkopie."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import restore
from app import db, finance, settings322
from app.common import AppError, SITES, now, sim_time, today
from app.server import Service


NEW_ROWS = {"members","users","tariffs","contracts","participants","docs",
            "courses","bookings","fin_invoices","fin_ledger"}


def _require(ok):
    if not ok:
        raise ValueError("Standortprobe abgebrochen. Zuordnung, Inhalte oder Rückweg weichen ab.")


def _identifier(site):
    _require(type(site) is str and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,31}",site)
             and site.casefold() not in {"all",*(s.casefold() for s in SITES)})


def _original(path):
    service = Service(path)
    token = service.request("","login",dict(login="admin"))["session"]
    for index,site in enumerate(SITES):
        profile = dict(settings322.defaults(site),photoLimits=dict(site=10+index,member=2))
        service.request(token,"studio.profileSet",dict(_site=site,request_id="probe-standort-"+site,
                        revision=0,confirmed=True,profile=profile))
    with closing(db.connect(path)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        for site in SITES:
            conn.execute("""INSERT INTO docs(site,member_id,contract_id,kind,created,body)
                SELECT site,member_id,id,'Vertrag',?,? FROM contracts WHERE site=? ORDER BY id LIMIT 1""",
                (now(),"Unveränderlicher Testbeleg "+site,site))


def _add_site(conn,site):
    """Nur synthetische Neudaten. Keine Altzeile und keine Freigabe kopieren."""
    _identifier(site)
    _require(conn.in_transaction and conn.execute("PRAGMA foreign_keys").fetchone()[0]==1)
    member = conn.execute("""INSERT INTO members(site,name,email,created) VALUES(?,?,?,?)""",
                          (site,"Test Drei","drei@example.invalid",now())).lastrowid
    conn.execute("INSERT INTO users(login,role,site,member_id,enabled,demo) VALUES(?,?,?,?,0,1)",
                 ("probe-drei","member",site,member))
    tariff = conn.execute("""INSERT INTO tariffs(site,name,kind,price,fee,months,visits,open_from,open_to)
                            VALUES(?,'Testtarif Drei','monthly',2100,0,12,-1,'06:00','22:00')""",(site,)).lastrowid
    contract = conn.execute("""INSERT INTO contracts(site,member_id,tariff_id,tariff_name,kind,price,fee,
                            start,visits,open_from,open_to,created,original_price)
                            SELECT site,?,id,name,kind,price,fee,?,visits,open_from,open_to,?,price
                            FROM tariffs WHERE site=? AND id=?""",(member,today(),now(),site,tariff)).lastrowid
    conn.execute("INSERT INTO participants VALUES(?,'Test Drei','Test Drei')",(contract,))
    conn.execute("""INSERT INTO docs(site,member_id,contract_id,kind,created,body)
                    VALUES(?,?,?,'Vertrag',?,'Testbeleg Drei')""",(site,member,contract,now()))
    current = conn.execute("SELECT * FROM contracts WHERE site=? AND id=?",(site,contract)).fetchone()
    finance.issue_initial(conn,dict(site=site),dict(current))
    course = conn.execute("""INSERT INTO courses(site,title,coach,starts,capacity,kind)
                          VALUES(?,'Testkurs Drei','Team Drei',?,4,'Kurs')""",(site,today()+"T18:00")).lastrowid
    conn.execute("INSERT INTO bookings(site,member_id,course_id,created) VALUES(?,?,?,?)",
                 (site,member,course,now()))


def _snapshot(conn):
    """Die vollständigen Zeilen bleiben nur während des Vergleichs im Speicher."""
    restore.check_site_links(conn)
    _require([r[0] for r in conn.execute("PRAGMA integrity_check")]==["ok"])
    _require(conn.execute("PRAGMA foreign_key_check").fetchone() is None)
    return {name:Counter(tuple(row) for row in conn.execute("SELECT * FROM "+name))
            for kind,name,_ in restore._reference() if kind=="table"}


def _totals(conn,site):
    def one(sql):
        return conn.execute(sql,(site,)).fetchone()[0]
    return dict(members=one("SELECT COUNT(*) FROM members WHERE site=?"),
                documents=one("SELECT COUNT(*) FROM docs WHERE site=?"),
                invoices=one("SELECT COUNT(*) FROM fin_invoices WHERE site=?"),
                invoicedCents=one("SELECT COALESCE(SUM(amount),0) FROM fin_invoices WHERE site=?"),
                ledgerCents=one("""SELECT COALESCE(SUM(l.amount),0) FROM fin_ledger l
                                 JOIN fin_invoices i ON i.id=l.invoice_id WHERE i.site=?"""))


def _verify_candidate(conn,before,site):
    after = _snapshot(conn)
    for name,old in before.items():
        _require(not (old-after[name]))
        extra = after[name]-old
        _require(sum(extra.values())==int(name in NEW_ROWS))
        if not extra:
            continue
        columns = [c[1] for c in conn.execute("PRAGMA table_info("+name+")")]
        row = dict(zip(columns,next(iter(extra))))
        if name=="participants":
            assigned = conn.execute("SELECT site FROM contracts WHERE id=?",(row["contract_id"],)).fetchone()[0]
        elif name=="fin_ledger":
            assigned = conn.execute("SELECT site FROM fin_invoices WHERE id=?",(row["invoice_id"],)).fetchone()[0]
        else:
            assigned = row["site"]
        _require(assigned==site)
    third = _totals(conn,site)
    _require(third==dict(members=1,documents=1,invoices=1,invoicedCents=2100,ledgerCents=2100))
    return third


def _blocked(action):
    try:
        action()
    except AppError as error:
        _require(error.code=="START_VERSION")
        return
    _require(False)


def probe(site="West"):
    _identifier(site)
    with tempfile.TemporaryDirectory(prefix="ShapeMyGym-Standortprobe-") as folder, sim_time("2026-12-27T09:00"):
        root = Path(folder)
        active = root/"quelle"/"studio.sqlite3"
        _original(active)
        saved = restore.create_backup(active)
        unchanged = saved.read_bytes()
        candidate = saved.with_name("studio-drei.sqlite3")
        with closing(restore._read_only(saved)) as source,closing(db.connect(candidate)) as conn:
            before = _snapshot(source)
            totals = {s:_totals(source,s) for s in SITES}
            _require(all(t["documents"] and t["invoices"] for t in totals.values()))
            _require(not any(_totals(source,site).values()))
            source.backup(conn)
            conn.execute("PRAGMA journal_mode=DELETE")
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                _add_site(conn,site)
                third = _verify_candidate(conn,before,site)
        with closing(restore._read_only(candidate)) as conn:
            _require(third==_verify_candidate(conn,before,site))
            _require(totals=={s:_totals(conn,s) for s in SITES})
        # Den Kandidaten ausschließlich prüfen. Keine Inbetriebnahme mit der Zweistandortversion.
        _blocked(lambda:db._check_sites(candidate))
        _blocked(lambda:restore.inspect_backup(active,candidate))
        recovery = root/"rueckweg"/"studio.sqlite3"
        transfer = recovery.parent/"Sicherungen"/saved.name
        transfer.parent.mkdir(parents=True)
        shutil.copyfile(saved,transfer)
        _require(restore.restore_backup(recovery,transfer) is None)
        db._check_sites(recovery)
        with closing(db.connect(recovery)) as conn:
            restored = _snapshot(conn)
            added = restored["audit"]-before["audit"]
            _require(Counter((r[2],r[3],r[4]) for r in added.elements())==
                     Counter((s,"offline","Wiederherstellung") for s in SITES))
            restored["audit"] -= added
            _require(restored==before and not any(_totals(conn,site).values()))
        _require(saved.read_bytes()==unchanged==transfer.read_bytes())
        with closing(db.connect(active)) as conn:
            _require(_snapshot(conn)==before)
        return dict(synthetic=True,existing=totals,additional={site:third},tablesChecked=len(before),
                    originalUnchanged=True,restored=True,activationBlocked=True)


if __name__=="__main__":
    if len(sys.argv)!=1:
        sys.exit("Die Probe verwendet nur eigene Wegwerfdaten und akzeptiert keine Dateien.")
    print(json.dumps(probe(),indent=2))
