"""Übertragung einer automatisch erzeugten Übungskopie zwischen zwei Testrechnern."""
import base64
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import restore
from app import db, settings322
from app.common import sim_time, SITES
from app.server import Service

CLOCK = "2026-12-30T12:30"
MAX_FILE = 1_048_576
MAX_TEXT = 26000
TABLES = ("bookings", "courses", "docs", "fin_invoices", "fin_attempts", "fin_ledger",
          "members", "contracts", "meta")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def journal(file):
    """Vergleich auf Zeilenebene. Kein Ausgleich gegenläufiger Betragsänderungen."""
    with closing(restore._read_only(file)) as conn:
        counts = {}
        for table in TABLES:
            records = conn.execute("SELECT * FROM " + table + " ORDER BY 1").fetchall()
            counts[table] = (len(records), digest(json.dumps(records, allow_nan=False).encode()))
        return digest(json.dumps(counts, sort_keys=True).encode())


def apply_orders(path, repeat):
    service = Service(path)
    admin = service.request("", "login", {"login":"admin"})["session"]
    receipts = []
    for i, site in enumerate(SITES):
        profile = dict(settings322.defaults(site), photoLimits=dict(site=10+i, member=2))
        profile_result = service.request(admin, "studio.profileSet", dict(
            _site=site, request_id="wechsel-profil-"+site, revision=0, confirmed=True, profile=profile))
        payment = service.request(admin, "finance.pay", dict(
            _site=site, invoice_id=2+5*i, amount=4490, method="card", request_id="wechsel-beleg-"+site))
        require(payment["status"] == "paid", "Lokaler Testbeleg unbestätigt.")
        user = service.request("", "login", {"login":"probe"+str(i)})["session"]
        booking = service.request(user, "member.booking", dict(
            _site=site, version=1, id=i+1, revision=0, intent="book", request_id="wechsel-kurs-"+site))
        require(booking.pop("duplicate", False) is repeat, "Buchung fehlt oder wurde erneut ausgeführt.")
        receipts.append([site, profile_result["revision"], payment, booking])
    return digest(json.dumps(receipts, sort_keys=True).encode())


def produce():
    # Kein Eingabepfad und keine vorhandenen Profile. Die gesamte Quelle ist kurzlebig.
    with sim_time(CLOCK), tempfile.TemporaryDirectory(prefix="smg-quelle-") as tmp:
        path = Path(tmp) / "studio.sqlite3"
        db.setup(path, demo=True)
        with closing(db.connect(path)) as conn, conn:
            for i, site in enumerate(SITES):
                conn.execute("INSERT INTO users(login,role,site,member_id,demo) VALUES(?,'member',?,?,1)",
                             ("probe"+str(i), site, 10*i+1))
        receipts = apply_orders(path, False)
        # Erwartung aus dem tatsächlich bestätigten Bestand, vor dem Sicherungsvorgang.
        with closing(db.connect(path)) as conn:
            require(conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] == 0,
                    "Übungsbestand noch in Benutzung.")
        state = journal(path)
        snapshot = restore.create_backup(path)
        require(journal(snapshot) == state, "Abweichung bereits auf dem ersten Rechner.")
        blob = snapshot.read_bytes()
        encoded = base64.b64encode(zlib.compress(blob, 9)).decode("ascii")
        require(len(blob) <= MAX_FILE and len(encoded) <= MAX_TEXT, "Übungskopie zu groß.")
        return dict(snapshot=encoded, checksum=digest(blob), journal=state, receipts=receipts)


def unpack(packet):
    encoded = packet["snapshot"]
    require(type(encoded) is str and 0 < len(encoded) <= MAX_TEXT, "Übertragung unvollständig.")
    codec = zlib.decompressobj()
    raw = codec.decompress(base64.b64decode(encoded, validate=True), MAX_FILE + 1)
    require(len(raw) <= MAX_FILE and codec.eof and not codec.unused_data and not codec.unconsumed_tail
            and digest(raw) == packet["checksum"], "Übertragung weicht von der Quelle ab.")
    return raw


def consume(packet):
    start = time.monotonic()
    with sim_time(CLOCK), tempfile.TemporaryDirectory(prefix="smg-ziel-") as tmp:
        path = Path(tmp) / "studio.sqlite3"
        backup = restore._folder(path) / "studio-wechsel.sqlite3"
        backup.write_bytes(unpack(packet))
        restore.inspect_backup(path, backup)
        require(journal(backup) == packet["journal"], "Vergleich vor dem Rückspiel fehlgeschlagen.")
        require(restore.restore_backup(path, backup) is None, "Ziel ist nicht neu.")
        require(journal(path) == packet["journal"], "Rückspiel hat fachliche Daten verändert.")
        require(apply_orders(path, True) == packet["receipts"], "Übernommene Quittungen weichen ab.")
        with closing(db.connect(path)) as conn:
            require(conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] == 0, "Ziel noch in Benutzung.")
            for site in SITES:
                require(conn.execute("SELECT COUNT(*) FROM bookings WHERE site=?", (site,)).fetchone()[0] == 1,
                        "Buchungsanzahl weicht ab.")
                check = conn.execute("SELECT COUNT(*),SUM(amount) FROM fin_attempts WHERE request_id=? AND status='paid'",
                                     ("wechsel-beleg-"+site,)).fetchone()
                require(tuple(check) == (1,4490), "Zahlungsanzahl oder Betrag weicht ab.")
        require(journal(path) == packet["journal"], "Wiederholung hat weitere Änderungen ausgelöst.")
        return dict(standorte=list(SITES), tabellen=len(TABLES), buchungen=2, testzahlungen_cent=8980,
                    rueckspiel_und_abgleich_ms=round((time.monotonic()-start)*1000), bestanden=True)


def main(args):
    if not args:
        result = consume(produce())
    elif args == ["--quelle"] and os.environ.get("GITHUB_ACTIONS") == "true":
        packet = produce()
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            for key, value in packet.items():
                print(key+"="+value, file=out)
        result = dict(quelle="synthetisch", standorte=list(SITES), tabellen=len(TABLES))
    elif args == ["--ziel"] and os.environ.get("GITHUB_ACTIONS") == "true":
        packet = {key:os.environ.pop("PROBE_"+key.upper()) for key in ("snapshot","checksum","journal","receipts")}
        result = consume(packet)
    else:
        sys.exit("Für die lokale Prüfung ohne Parameter starten.")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
