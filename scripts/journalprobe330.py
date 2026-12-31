"""Stellt eine ältere Sicherung mit einem getrennten, weitergeführten Kontrolljournal wieder her."""
from contextlib import closing
from pathlib import Path
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import restore
from app import kontrolljournal330 as journal, settings322
from app.common import AppError, SITES, sim_time
from scripts.rechnerwechsel329 import digest, require, unpack, MAX_FILE, MAX_TEXT

START = "2026-10-24T16:30"
AFTER = "2026-10-25T02:25"
RESTORE = "2026-10-28T13:00"
KEYS = ("snapshot", "checksum", "stream", "streamsum", "ticket", "receipts")
STOP = 74


def paths(root):
    source, control = Path(root) / "Quelle", Path(root) / "Kontrollstelle"
    source.mkdir()
    control.mkdir()
    return source / "studio.sqlite3", control / "kontrolle.sqlite3"


def order(site, operation):
    i = SITES.index(site)
    common = dict(_site=site, request_id="kontrolle-"+operation+"-"+site)
    if operation in ("profil", "grenze"):
        profile = dict(settings322.defaults(site), days=4+i, photoLimits=dict(site=10+i, member=2))
        if operation == "grenze":
            profile["photoLimits"]["member"] = 3
        return "admin", "studio.profileSet", dict(common, profile=profile, confirmed=True,
                                                   revision=int(operation == "grenze"))
    if operation == "kurs":
        return "journal"+str(i), "member.booking", dict(common, version=1, id=i+1, revision=0, intent="book")
    require(operation == "beitrag", "Unbekannte Übung.")
    return "admin", "finance.pay", dict(common, invoice_id=2+5*i, amount=4490, method="card")


def submit(manager, site, operation):
    login, op, body = order(site, operation)
    session = manager.request("", "login", {"login":login})["session"]
    try:
        return manager.request(session, op, body)
    finally:
        manager.request(session, "logout", {})


def pack(path):
    raw = path.read_bytes()
    text = base64.b64encode(zlib.compress(raw, 9)).decode("ascii")
    require(len(raw) <= MAX_FILE and len(text) <= MAX_TEXT, "Übung zu groß.")
    return text, digest(raw)


def produce():
    with tempfile.TemporaryDirectory(prefix="smg-a-") as root, sim_time(START):
        path, log = paths(root)
        manager = journal.create(path, log)
        answers = [submit(manager, site, "profil") for site in SITES]
        snapshot = restore.create_backup(path)
        # Die beiden gleichlautenden Ortszeiten beim Ende der Sommerzeit gehören
        # zu verschiedenen Stunden. Beim Nachführen muss der ursprüngliche Zeitpunkt gelten.
        for i, site in enumerate(SITES):
            with sim_time(AFTER, fold=i):
                answers.extend(submit(manager, site, op) for op in ("kurs", "beitrag", "grenze"))
        require([a["seq"] for a in answers] == list(range(1,9)) and not any(a["duplicate"] for a in answers),
                "Originalaufträge nicht eindeutig.")
        ticket = manager.seal()
        require(ticket == journal.Manager.pending(path, log), "Unterbrochene Übergabe nicht auffindbar.")
        try:
            manager.request("", "info", {})
        except AppError as error:
            require(error.status == 503, "Abweichende Sperrmeldung.")
        else:
            raise ValueError("Ausgangsdienst ist weiterhin aktiv.")
        snapshot, checksum = pack(snapshot)
        stream, streamsum = pack(log)
        return dict(snapshot=snapshot, checksum=checksum, stream=stream, streamsum=streamsum,
                    ticket=base64.b64encode(journal._encode(ticket).encode()).decode("ascii"),
                    receipts=journal._digest(answers))


def stage(root, packet):
    path, log = paths(root)
    backup = restore._folder(path) / "studio-vorher.sqlite3"
    backup.write_bytes(unpack(packet))
    log.write_bytes(unpack(dict(snapshot=packet["stream"], checksum=packet["streamsum"])))
    ticket = json.loads(base64.b64decode(packet["ticket"], validate=True))
    require(restore.restore_backup(path, backup) is None, "Ziel war nicht leer.")
    return path, log, ticket


def consume(packet):
    with tempfile.TemporaryDirectory(prefix="smg-b-") as root, sim_time(RESTORE):
        start = time.monotonic()
        path, log, ticket = stage(root, packet)
        result = journal.Manager.takeover(path, log, ticket)
        require(result == dict(generation=2, previous=2, current=8, recovered=6), "Falsche Lücke.")
        manager = journal.Manager(path, log)
        answers = [submit(manager, site, "profil") for site in SITES]
        for site in SITES:
            answers.extend(submit(manager, site, op) for op in ("kurs", "beitrag", "grenze"))
        for answer in answers:
            require(answer["duplicate"] is True, "Doppelte Ausführung.")
            answer["duplicate"] = False
        require(journal._digest(answers) == packet["receipts"], "Andere Quittung nach Übernahme.")
        with closing(journal.existing(path)) as data:
            for i, site in enumerate(SITES):
                row = data.execute("SELECT member_id,course_id,created FROM bookings WHERE site=?", (site,)).fetchall()
                expected = "2026-10-25T0"+str(i)+":25:00Z"
                require([tuple(r) for r in row] == [(10*i+1, i+1, expected)], "Kurs oder Geschäftszeit falsch.")
                attempts = data.execute("SELECT invoice_id,amount,status FROM fin_attempts WHERE request_id=?",
                                        ("journal-"+site+"-kontrolle-beitrag-"+site,)).fetchall()
                require([tuple(r) for r in attempts] == [(2+5*i,4490,"paid")], "Zahlungsabgleich.")
                profile = settings322.validate(site, answers[4+3*i]["receipt"]["profile"])
                require(profile["photoLimits"]["member"] == 3, "Profilabgleich.")
        result.update(testzahlungen_cent=8980, wiederholungen=8, buchungen=2,
                      rueckspiel_ms=round((time.monotonic()-start)*1000), bestanden=True)
        return result


def _worker():
    # Fehlerpunkt nur im Kind der Wegwerfprobe. Kein Schalter in der Anwendung.
    root, phase, ticket = json.loads(sys.stdin.readline())
    path = Path(root)/"Quelle"/"studio.sqlite3"
    log = Path(root)/"Kontrollstelle"/"kontrolle.sqlite3"
    with sim_time(START):
        if phase != "wechsel":
            service = journal.Manager(path, log)
            user = service.request("", "login", {"login":"journal0"})["session"]
        original = journal.existing

        def interrupted(file):
            conn = original(file)
            # Temporärpfade können kurze Windows-Namen oder den macOS-Alias
            # /var enthalten. Der Dienst arbeitet intern mit aufgelösten Namen.
            target = log if phase in ("vor", "wechsel") else path
            if Path(file).samefile(target):
                def trace(sql):
                    if sql == "COMMIT":
                        os._exit(STOP)
                conn.set_trace_callback(trace)
            return conn

        journal.existing = interrupted
        if phase == "wechsel":
            return journal.Manager.takeover(path, log, ticket)
        _, op, body = order("Nord", "kurs")
        service.request(user, op, body)


def crash(root, phase, ticket=None):
    child = subprocess.run([sys.executable, "-X", "utf8", "-B", str(Path(__file__).resolve()), "--kind"],
                           input=json.dumps([str(root), phase, ticket]), cwd=ROOT, timeout=60, text=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    require(child.returncode == STOP, f"Abbruchpunkt {phase} nicht erreicht (Prozesscode {child.returncode}).")


def interrupted():
    for phase in ("vor", "nach"):
        with tempfile.TemporaryDirectory(prefix="smg-crash-") as root, sim_time(START):
            path, log = paths(root)
            journal.create(path, log)
            crash(root, phase)
            with closing(journal.existing(path)) as data, closing(journal.existing(log)) as control:
                require(data.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 0,
                        "Anwendungsbestand war schon bestätigt.")
                require(control.execute("SELECT COUNT(*) FROM events").fetchone()[0] == int(phase == "nach"),
                        "Abbruch am falschen Punkt.")
            manager = journal.Manager(path, log)
            answer = submit(manager, "Nord", "kurs")
            require(answer["duplicate"] == (phase == "nach") and answer["seq"] == 1, "Wiederanlauf.")
            with closing(journal.existing(path)) as data:
                require(data.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 1, "Platz doppelt.")


def interrupted_takeover(packet):
    with tempfile.TemporaryDirectory(prefix="smg-wechsel-") as root, sim_time(RESTORE):
        path, log, ticket = stage(root, packet)
        crash(root, "wechsel", ticket)
        with closing(journal.existing(path)) as data, closing(journal.existing(log)) as control:
            _, owner, seq = journal._identity(data)
            head = journal._header(control)
            require(owner != head["owner"] and head["sealed"] and seq == 8,
                    "Wechsel nicht zwischen den beiden Bestätigungen unterbrochen.")
        require(journal.Manager.pending(path, log) == ticket, "Offene Übergabe verloren.")
        outcome = journal.Manager.takeover(path, log, ticket)
        require(outcome["current"] == 8 and outcome["recovered"] == 0, "Übernahme nach Abbruch.")
        manager = journal.Manager(path, log)
        for site in SITES:
            for op in ("kurs", "beitrag", "grenze"):
                require(submit(manager, site, op)["duplicate"], "Doppelte Ausführung nach Abbruch.")


def main(args):
    if not args:
        interrupted()
        packet = produce()
        interrupted_takeover(packet)
        result = consume(packet)
        result["prozessabbrueche"] = 3
    elif args == ["--quelle"] and os.environ.get("GITHUB_ACTIONS") == "true":
        interrupted()
        packet = produce()
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            for key, value in packet.items():
                print(key+"="+value, file=out)
        result = dict(standorte=list(SITES), prozessabbrueche=2, sicherung=2, bestaetigt=8)
    elif args == ["--ziel"] and os.environ.get("GITHUB_ACTIONS") == "true":
        packet = {key:os.environ.pop("UEBUNG_"+key.upper()) for key in KEYS}
        interrupted_takeover(packet)
        result = consume(packet)
        result["wechselabbruch"] = True
    elif args == ["--kind"]:
        return _worker()
    else:
        sys.exit("Für den lokalen Test ohne Argumente starten.")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
