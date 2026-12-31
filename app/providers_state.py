"""Private SQLite-Ablage des Partnerprozesses. Nur dessen HTTP-Thread schreibt."""
import json
from pathlib import Path
import sqlite3

from .betriebsschutz331 import private_directory, reserve_database
from .common import strict_json

APPLICATION_ID = 1162231888
SCHEMA = 1
MAX_SNAPSHOT = 128 * 1024 * 1024


def open_journal(path=None):
    """Erstinstallation aus 2.0 beginnt leer. Fremde Bestände niemals initialisieren."""
    if path:
        path = Path(path)
        if path.is_symlink() or not path.is_absolute():
            raise ValueError("Partnerpfad")
        private_directory(path.parent, windows_mode=0o777)
    fresh = not path or (not path.exists() and reserve_database(path))
    db = sqlite3.connect(path or ":memory:", timeout=1, check_same_thread=False)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        if fresh:
            with db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("""CREATE TABLE journal(
                    bucket TEXT NOT NULL, ident TEXT NOT NULL, payload TEXT NOT NULL,
                    UNIQUE(bucket,ident))""")
                db.execute(f"PRAGMA application_id={APPLICATION_ID}")
                db.execute(f"PRAGMA user_version={SCHEMA}")
        if (db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
                or db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA
                or db.execute("PRAGMA quick_check").fetchone()[0] != "ok"
                or db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
                != [("table", "journal")]):
            raise ValueError("Fremde oder beschädigte Partnerdaten")
        db.execute("SELECT bucket,ident,payload FROM journal LIMIT 0")
        return db
    except BaseException:
        db.close()
        raise


def snapshot(db):
    if not db.execute("PRAGMA database_list").fetchone()[2] or db.in_transaction:
        raise ValueError("Keine Partnerdatei verfügbar")
    pages = db.execute("PRAGMA page_count").fetchone()[0]
    if pages * db.execute("PRAGMA page_size").fetchone()[0] > MAX_SNAPSHOT:
        raise ValueError("Partnerdatei zu groß")
    # Kein WAL, keine unbestätigten Vorgänge. Auch auf Runtimes ohne serialize().
    if hasattr(db, "serialize"):
        return db.serialize()
    with db:
        db.execute("BEGIN IMMEDIATE")
        return Path(db.execute("PRAGMA database_list").fetchone()[2]).read_bytes()


def _json(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False)


class Bucket:
    def __init__(self, db, name):
        self.db = db
        self.name = name

    def get(self, key, fallback=None):
        row = self.db.execute("SELECT payload FROM journal WHERE bucket=? AND ident=?",
                              (self.name, _json(key))).fetchone()
        return strict_json(row[0]) if row else fallback

    def put(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO journal(bucket,ident,payload) VALUES(?,?,?)",
                        (self.name, _json(key), _json(value)))

    def __contains__(self, key):
        return self.get(key) is not None

    def __getitem__(self, key):
        value = self.get(key)
        if value is None:
            raise KeyError(key)
        return value


def revoke_checkins(peer):
    """Nur beim Offline-Rückspiel. Keine übernommenen Nachweise am Partner einlösbar."""
    with peer:
        peer.execute("DELETE FROM journal WHERE bucket IN ('checkins','latest')")


def migrate_legacy(path, manager):
    """Einmaliger Offline-Import aus der geprüften Verwaltungskopie eines 2.0-Spielstands."""
    from contextlib import closing
    from .common import SITES, ensure
    from . import providers_wire as wire

    path, manager = Path(path), Path(manager)
    ensure(not path.exists() and not manager.is_symlink() and manager.is_file(),
           "Für die Übernahme wird ein freies Partnerziel und eine Verwaltungskopie benötigt.")
    with closing(sqlite3.connect(manager.absolute().as_uri() + "?mode=ro", uri=True)) as source:
        source.execute("PRAGMA trusted_schema=OFF")
        source.row_factory = sqlite3.Row
        check = dict(source.execute("SELECT key,value FROM meta WHERE key IN ('mode','sim.slot')"))
        ensure(check == {"mode": "demo", "sim.slot": manager.name}, "Keine passende Labor-Verwaltungskopie.")
        with closing(open_journal(path)) as peer, peer:
            peer.execute("BEGIN IMMEDIATE")
            payments, ids, fees = (Bucket(peer, name) for name in ("payments", "ids", "settlements"))
            for attempt in source.execute("""SELECT i.site,a.id,a.invoice_id,a.method,a.amount,
                       a.status,a.fee,a.request_id,a.created FROM fin_attempts a
                       LEFT JOIN fin_invoices i ON i.id=a.invoice_id"""):
                site, method, status = attempt["site"], attempt["method"], attempt["status"]
                cents, invoice, fee = attempt["amount"], attempt["invoice_id"], attempt["fee"]
                ensure(site in SITES and method in wire.METHODS and type(invoice) is int and invoice > 0
                       and type(cents) is int and cents > 0 and type(fee) is int and 0 <= fee <= cents
                       and status in ("pending", "unknown", "paid", "failed", "returned", "refunded"),
                       "Nicht übernehmbarer Testzahlungsstand.")
                ref = wire.transaction(site, attempt)
                key = site, wire.payment_id(ref)
                ensure(key not in ids, "Mehrdeutige Zahlungsreferenz im Altbestand.")
                ids.put(key, ref)
                payments.put((site, ref), (method, invoice, cents, status))
                if status == "paid":
                    fees.put((site, ref), fee)
            accounts, admitted = Bucket(peer, "accounts"), Bucket(peer, "admitted")
            for site, member in source.execute("""SELECT site,member_id FROM access_links
                                                WHERE network='wellpass'"""):
                ensure(site in SITES and type(member) is int and member > 0, "Ungültige Testkonto-Zuordnung.")
                account = wire.account(site, member)
                accounts.put((site, member), account)
                accounts.put((site, account), member)
            for site, member in source.execute("""SELECT DISTINCT site,member_id FROM access_events
                       WHERE kind='wellpass' AND (decision='granted' OR
                             (decision='unclear' AND pending=0 AND first_visit IN (0,1)))"""):
                ensure(site in SITES and type(member) is int and member > 0, "Ungültiger Testbesuch.")
                admitted.put((site, "wellpass", member), True)
