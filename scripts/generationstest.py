"""Vergleicht zwei Managerstarts per HTTP an identischen temporären Spielständen."""
import argparse
from contextlib import closing, contextmanager
import http.client
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
SLOT = Path("daten/Labor3/spiel-1")
FILES = ("spiel-1.sqlite3", "spiel-1.verwaltung.sqlite3", "spiel-1.partner.sqlite3")
VERSION = r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}(?:-[a-zA-Z0-9.-]{1,20})?"


class Failure(Exception):
    """Nur feste Prüfnamen oder kontrollierte Zahlen an die Konsole geben."""


def check(ok, label):
    if not ok:
        raise Failure(label)


class API:
    def __init__(self, port, key, mode):
        self.port = port
        self.mode = mode
        self.origin = f"http://127.0.0.1:{port}"
        self.url = self.origin + ("/spiel#" if mode == "server" else "/#") + key
        self.headers = {"Origin": self.origin, "Content-Type": "application/json", "X-Start": key}

    def call(self, op, *, expect=(200,), **data):
        with closing(http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)) as conn:
            body = json.dumps(dict(op=op, **data), allow_nan=False).encode("ascii")
            conn.request("POST", "/api", body, self.headers)
            response = conn.getresponse()
            check(response.status in expect, f"{self.mode} · {op} · HTTP {response.status}")
            if response.status != 200:
                return None
            raw = response.read(16 * 1024 * 1024 + 1)
            check(len(raw) <= 16 * 1024 * 1024, "HTTP-Antwort zu groß")
            result = json.loads(raw)
            check(type(result) is dict, "Unerwartetes Antwortformat")
            return result

    def login(self):
        session = self.call("login", login="admin")["session"]
        check(session and isinstance(session, str), "Leitungsanmeldung")
        self.headers["X-Session"] = session

    def status(self, online):
        end = time.monotonic() + 15
        while True:
            status = self.call("link.status")
            check(status["mode"] == self.mode and status["slot"] == "1"
                  and type(status["protocol"]) is int and status["protocol"] == 1, "Protokoll oder Betriebsart")
            if status["online"] is online:
                return status
            check(time.monotonic() < end, "Verbindungswechsel nicht rechtzeitig erkannt")
            time.sleep(.1)


def command(root):
    check((root / "studio.py").is_file(), "Paketordner mit studio.py erforderlich")
    if os.name == "nt" and (root / "runtime/python.exe").is_file():
        return [str(root / "runtime/python.exe"), "-X", "utf8", "-B"]
    if sys.platform.startswith("linux") and (root / "linux-python.sh").is_file():
        return ["/bin/sh", "linux-python.sh", "-X", "utf8", "-B"]
    # Ein reines Referenzpaket enthält keine zweite Laufzeit. Den Interpreter
    # absolut aufrufen, damit cwd der Zielordner bleibt. Die eingebettete
    # Laufzeit enthält über ._pth sonst die Module des aktuellen Managers.
    runtime = None
    if os.name == "nt" and (ROOT / "runtime/python.exe").is_file():
        runtime = ROOT / "runtime/python.exe"
    if sys.platform.startswith("linux"):
        binary = ROOT / "runtime-linux/python3.13"
        if binary.is_file() and os.access(binary, os.X_OK) and (ROOT / "runtime/python313.zip").is_file():
            runtime = binary
    if runtime is None:
        check(not Path(sys.executable).with_suffix("._pth").exists()
              and not sys.flags.isolated, "Passende Laufzeit im gewählten Paket fehlt")
        runtime = Path(sys.executable)
    return [str(runtime), "-X", "utf8", "-B", "-c",
            "import sys,runpy,os;sys.path.insert(0,os.getcwd());sys.argv=sys.argv[1:];"
            "runpy.run_path(sys.argv[0],run_name='__main__')"]


def listen(stream, mode, ready):
    # Ausgabe leeren, aber Startschlüssel und fremde Texte nicht protokollieren.
    route = b"spiel" if mode == "server" else b""
    pattern = re.compile(rb"http://127\.0\.0\.1:([0-9]{1,5})/" + route + rb"#([a-zA-Z0-9_-]{20,128})")
    try:
        for line in stream:
            m = pattern.fullmatch(line.strip())
            if m and 0 < int(m[1]) <= 65535:
                ready.put(API(int(m[1]), m[2].decode("ascii"), mode))
                break
        for _ in stream:
            pass
    finally:
        ready.put(None)


@contextmanager
def process(root, temp, mode, *, seed_date=None):
    args = command(root) + ["studio.py", "--no-browser", "--stop-on-eof"]
    if mode == "server":
        args += ["--lab-server", "--slot", "1", "--lab-root", str(temp)]
        if seed_date:
            check(not (temp / SLOT).exists(), "Startdatum nur für neue Spielstände")
            args += ["--lab-date", seed_date]
    else:
        link = temp / SLOT / "Manager.fitlink"
        check(link.is_file() and not link.is_symlink(), "Verbindungsdatei fehlt")
        args += ["--lab-manager", "--link", str(link)]
    env = {k: v for k, v in os.environ.items() if k not in
           ("PYTHONPATH", "PYTHONHOME", "SHAPEMYGYM_SYSTEM_PYTHON", "SHAPEMYGYM_DB")}
    env.update(PYTHONTZPATH="", TMP=str(temp), TEMP=str(temp), TMPDIR=str(temp), SHAPEMYGYM_DB=str(temp / "isoliert.sqlite3"))
    with subprocess.Popen(args, cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        ready = queue.Queue()
        reader = threading.Thread(target=listen, args=(proc.stdout, mode, ready), daemon=True)
        try:
            reader.start()
            api = ready.get(timeout=40)
            check(api is not None, f"{mode} · Start fehlgeschlagen, Paket und Schnittstellenversion prüfen")
            yield api
            check(proc.poll() is None, f"{mode} · Prozess unerwartet beendet")
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
                raise Failure(f"{mode} · Beenden per EOF fehlgeschlagen") from None
            reader.join(timeout=3)
        check(proc.returncode == 0, f"{mode} · Kein reguläres Prozessende")


@contextmanager
def attach(server, root, temp):
    check(not server.status(False)["peer"], "Veralteter Verweis im Wartestatus")
    with process(root, temp, "manager") as manager:
        a, b = server.status(True), manager.status(True)
        check(server.port != manager.port and a["peer"] == manager.url and b["peer"] == server.url,
              "Getrennte HTTP-Adressen oder gegenseitige Zuordnung")
        check(type(a["generation"]) is int and a["generation"] == b["generation"], "Verbindungsnummer")
        for key in ("simulatorVersion", "managerVersion"):
            check(re.fullmatch(VERSION, a[key]) and a[key] == b[key], "Versionsmeldung der Programme")
        if "X-Session" in server.headers:
            # Beim Managerwechsel muss die alte Benutzersitzung ungültig sein.
            server.call("sim.state", _site="Nord", expect=(401,))
        server.login()
        manager.login()
        yield manager, a


def play(server, rid, cmd, **p):
    return server.call("sim.play", _site="Nord", request_id="generation-" + rid, cmd=cmd, **p)["game"]


def action(server, rid, act, **params):
    return server.call("sim.action", _site="Nord", request_id="generation-" + rid, action=act, params=params)


def one(rows, **match):
    hits = [row for row in rows if all(row[k] == v for k, v in match.items())]
    check(len(hits) == 1, "Eindeutiger Vorgang fehlt")
    return hits[0]


def seed(temp):
    temp.mkdir()
    with process(ROOT, temp, "server", seed_date="2026-12-27") as server, attach(server, ROOT, temp) as (manager, _):
        check(manager.call("state", _site="Nord")["ctx"]["demo"] is True, "Temporärer Testbestand")
        play(server, "settings", "settings", settings=dict(seed=42, pilot=False, speed=1, visits=0))
        server.call("sim.life", _site="Nord", cmd="settings", request_id="generation-life",
                    settings=dict(automatic=False, unstaffed=True, detection="video", signal="normal", window=10))
        play(server, "begin", "advance", minutes=1)


def clone(source, target):
    # Geschlossene Testdateien nur als Ganzes übernehmen. Keine Zugangsdaten,
    # laufenden Datenbanken, Sicherungen oder Verbindungsdateien kopieren.
    (target / SLOT).mkdir(parents=True)
    for name in FILES:
        path = source / SLOT / name
        check(path.is_file() and not path.is_symlink() and not Path(str(path) + "-wal").exists(),
              "Ausgangsstand unvollständig oder noch geöffnet")
        shutil.copyfile(path, target / SLOT / name)


def scenario(server, manager):
    site = "Nord"
    state = lambda: manager.call("state", _site=site)
    twin = lambda: server.call("sim.state", _site=site)
    check(state()["ctx"]["demo"] is True and not twin()["inside"], "Frischer Spielstand")
    server.call("state", _site=site, expect=(403,))
    manager.call("sim.state", _site=site, expect=(403,))
    code = manager.call("access.issue", _site=site, contract_id=4)["token"]
    scan = action(server, "scan", "scan", qr=code)
    check(scan["event"]["allowed"] and scan["event"]["door"] == "opened", "QR aus dem Manager am Testleser")
    check(action(server, "scan", "scan", qr=code)["duplicate"], "Doppelter Scanauftrag")
    check(not action(server, "copy", "scan", qr=code)["event"]["allowed"], "Bereits eingelöster QR")
    remaining = one(twin()["people"], id=4)["visits"]
    check(remaining == 9, "Kartenguthaben nach Wiederholung")
    check(not action(server, "deny", "visit", contract_id=2)["event"]["allowed"], "Offene Erstzahlung")
    for cid in (5, 6):
        result = action(server, f"network-{cid}", "visit", contract_id=cid)["event"]
        check(result["called"] and result["allowed"], "Partnerbesuch")
    play(server, "next", "advance", minutes=1)
    passage = server.call("sim.life", _site=site, cmd="passage", contract_id=1,
                          request_id="generation-passage")["life"]
    check((passage["physical"], passage["booked"]) == (5, 4), "Mitgehen ohne zweiten Check-in")
    c = one(state()["incidents"]["cases"], source="video")
    candidate = one(c["candidates"])
    check(candidate["member_id"] == 1 and candidate["seconds"] == 0, "Passender Leserzeitpunkt")

    def change(case, op, **d):
        return manager.call("incidents." + op, _site=site, id=case["id"], revision=case["revision"],
                            request_id="generation-case-" + op, **d)

    asked = change(c, "ask", event_id=candidate["event_id"], days=2)
    refused = change(asked, "reply", answer="refused")
    bill = dict(target="host", amount=990, confirm="yes")
    invoice = change(refused, "bill", **bill)["invoice_id"]
    check(change(refused, "bill", **bill)["duplicate"], "Wiederholte Rechnungsfreigabe")
    play(server, "next-day", "advance", minutes=1440)
    data = state()
    case = one(data["incidents"]["cases"], invoice_id=invoice)
    draft = one(data["finance"]["messages"], invoice_id=invoice, status="entwurf")
    check(draft["amount"] == case["open_amount"] == 990 and case["target"] == "host", "Mahnentwurf")
    check(not manager.call("state", _site="Sued")["incidents"]["cases"], "Standorttrennung")
    play(server, "drop", "settings", settings=dict(webhook="lost"))
    lost = action(server, "lost", "pay", contract_id=2)["event"]
    check(lost["status"] == "unknown" and lost["balance"] == 4490, "Verlorene Zahlungsbestätigung")
    granted = [e for e in data["access"]["events"] if e["door"] == "opened" and e["id"] >= scan["event"]["event_id"]]
    partners = sum(bool(e["called"]) for e in granted)
    check(len(granted) == 4 and partners == 2, "Bestätigte Einlässe und Partnerprüfungen")
    values = dict(entries=len(granted), partners=partners, remainingVisits=remaining,
                  onSite=passage["physical"], hints=len(data["incidents"]["cases"]),
                  dayPassCent=case["open_amount"], reminderCent=draft["amount"],
                  pendingCent=lost["balance"], openCent=data["finance"]["summary"]["open"])
    check(all(type(n) is int and 0 <= n < 10000000 for n in values.values()), "Ungültige Vergleichswerte")
    return values, invoice, lost["invoice_id"]


def handover(server, manager, paused, invoice, pending):
    current = server.call("sim.state", _site="Nord")["game"]
    check(not current["running"] and current["at"] == paused, "Spielzeit bei Wiederverbindung")
    state = lambda: manager.call("state", _site="Nord")
    check(one(state()["incidents"]["cases"], invoice_id=invoice)["open_amount"] == 990,
          "Fall und Saldo nach Übergabe")
    first = play(server, "retry", "replay")["replay"]["booked"]
    second = play(server, "again", "replay")["replay"]["booked"]
    check((first, second) == (1, 0), "Einmaliger Abgleich nach Übergabe")
    one(state()["finance"]["attempts"], invoice_id=pending, status="paid")
    play(server, "restore", "settings", settings=dict(webhook="normal"))
    paid = manager.call("finance.pay", _site="Nord", invoice_id=invoice, method="card",
                        request_id="generation-manager-payment")
    check(paid["status"] == "paid" and one(state()["incidents"]["cases"], invoice_id=invoice)["paid"],
          "Testzahlung im neu verbundenen Manager")
    people = server.call("sim.state", _site="Nord")["people"]
    check(one(people, invoice_id=invoice)["paid"], "Belegstatus zurück in der Spielwelt")


def catalog_test(candidate, temp, report):
    """Ein zusätzlicher Verbund mit frischen Daten und dem gewählten Manager."""
    temp.mkdir()
    summary = report["catalog"] = dict(total=0, passed=0, checks=0, failures=[])
    with process(ROOT, temp, "server") as server, attach(server, candidate, temp) as (_, status):
        check(status["managerVersion"] == report["candidateVersion"], "Manager-Version im Prüfkatalog")
        known = None
        site_checks = []
        for site in ("Nord", "Sued"):
            ids = [row["id"] for row in server.call("sim.catalog", _site=site)["cases"]]
            check(len(ids) == len(set(ids)) == 40 and all(re.fullmatch(r"[a-z0-9-]{1,48}", i) for i in ids),
                  "40 eindeutige Fallkennungen erwartet")
            check(known is None or known == set(ids), "Unterschiedliche Prüfkataloge")
            known = set(ids)
            count = 0
            for case_id in ids:
                row = server.call("sim.case", _site=site, id=case_id)
                n = row["checks"]
                check(type(n) is int and n >= 0, "Ungültige Schrittzahl im Prüfkatalog")
                count += n
                summary["total"] += 1
                summary["checks"] += n
                linked = (row.get("managerVersion") == status["managerVersion"]
                          and type(row.get("generation")) is int and row["generation"] == status["generation"])
                if (linked and row.get("passed") is True and row.get("site") == site and row.get("id") == case_id
                        and n == len(row["steps"]) > 0 and all(s["passed"] is True for s in row["steps"])):
                    summary["passed"] += 1
                else:
                    summary["failures"].append(dict(id=case_id, site=site, checks=n, linkMismatch=int(not linked)))
            site_checks.append(count)
        end = server.status(True)
        check(all(end[k] == status[k] for k in ("generation", "managerVersion")), "Managerwechsel im Prüfkatalog")
        check(summary["passed"] == 80 and site_checks == [180, 180], "Prüfkatalog unvollständig oder fehlerhaft")


def run(candidate, report, catalog=False):
    report["phase"] = "Pakete prüfen"
    command(candidate)
    report["externalPackage"] = candidate != ROOT
    with tempfile.TemporaryDirectory(prefix="ShapeMyGym Vergleich ") as tmp:
        base, left, right = (Path(tmp).resolve() / x for x in ("Start", "Referenz", "Kandidat"))
        report["phase"] = "Gemeinsamer Ausgangsstand"
        seed(base)
        clone(base, left)
        clone(base, right)
        report["phase"] = "Referenzlauf"
        with process(ROOT, left, "server") as server:
            with attach(server, ROOT, left) as (manager, before):
                report["simulatorVersion"] = before["simulatorVersion"]
                report["referenceVersion"] = before["managerVersion"]
                values, invoice, pending = scenario(server, manager)
                report["reference"] = values
                report["phase"] = "Laufende Schicht unterbrechen"
                game = play(server, "start", "start")
                check(game["running"], "Spieluhr starten")
                deadline = time.monotonic() + 8
                while server.call("sim.state", _site="Nord")["game"]["at"] == game["at"]:
                    check(time.monotonic() < deadline, "Spieluhr ohne Fortschritt")
                    time.sleep(.15)
            report["phase"] = "Wartezustand"
            cut = server.status(False)
            paused = cut["pausedAt"]["Nord"]
            check(paused and not cut["peer"], "Zeitpunkt der Unterbrechung")
            server.call("sim.state", _site="Nord", expect=(503,))
            time.sleep(1.25)
            check(server.status(False)["pausedAt"]["Nord"] == paused, "Uhr während Trennung weitergelaufen")
            report["phase"] = "Managerwechsel am laufenden Simulator"
            with attach(server, candidate, left) as (replacement, after):
                report["candidateVersion"] = after["managerVersion"]
                check(after["generation"] > before["generation"], "Neue Verbindung fehlt")
                handover(server, replacement, paused, invoice, pending)
                report["handover"] = dict(clockPaused=True, pendingBookedOnce=True, paidAfterSwitch=True)
        report["phase"] = "Vergleichslauf ab gleichem Ausgangsstand"
        with process(ROOT, right, "server") as server, attach(server, candidate, right) as (manager, status):
            check(status["managerVersion"] == report["candidateVersion"], "Gewechselte Manager-Version")
            result, _, _ = scenario(server, manager)
            report["candidate"] = result
            report["differences"] = [k for k in values if result.get(k) != values[k]]
            report["compared"] = len(values)
            check(not report["differences"], "Fachliche Abweichung im Vergleichslauf")
        if catalog:
            report["phase"] = "Prüfkatalog am verbundenen Manager"
            catalog_test(candidate, base.parent / "Katalog", report)
    report.update(passed=True, phase="Abgeschlossen")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manager", type=Path, default=ROOT,
                        help="Ordner einer vertrauenswürdigen kompatiblen Manager-Installation")
    parser.add_argument("--json", action="store_true", help="Maschinenlesbarer Kurzbericht")
    parser.add_argument("--katalog", action="store_true", help="Zusätzlich je 40 Fälle an beiden Standorten prüfen")
    args = parser.parse_args()
    report = dict(passed=False, protocol=1, phase="Start")
    try:
        run(args.manager.resolve(), report, args.katalog)
    except Failure as exc:
        report["error"] = str(exc)
    except (TimeoutError, subprocess.TimeoutExpired, queue.Empty):
        report["error"] = "Zeitlimit für Programmstart oder Antwort erreicht"
    except (KeyError, ValueError, TypeError, IndexError):
        report["error"] = "Unerwartete Antwortstruktur. Schnittstellenversionen prüfen."
    except (OSError, http.client.HTTPException):
        report["error"] = "Laufzeit, Dateizugriff und lokale Dienste prüfen"
    except Exception:
        report["error"] = "Prüflauf unterbrochen"
    if args.json:
        print(json.dumps(report, ensure_ascii=True, indent=2))
    elif report["passed"]:
        print(f"Simulator {report['simulatorVersion']} · Manager {report['referenceVersion']} und "
              f"{report['candidateVersion']} · Protokoll 1")
        print(f"{report['compared']} Vergleichswerte stimmen überein. "
              "Spieluhr angehalten, Zahlung genau einmal übernommen, Fall ausgeglichen.")
        if not report["externalPackage"]:
            print("Beide Starts verwenden dieselbe Paketversion.")
    else:
        print("FEHLER ·", report["phase"], "·", report["error"])
        if report.get("differences"):
            print("Abweichende Felder", ", ".join(report["differences"]))
    if not args.json and "catalog" in report:
        summary = report["catalog"]
        print(f"Prüfkatalog · {summary['passed']} von {summary['total']} Fällen bestanden · "
              f"{summary['checks']} Prüfschritte")
        for row in summary["failures"]:
            print(f"{row['site']} · {row['id']} · Schritte {row['checks']} · Verbindungsfehler {row['linkMismatch']}")
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
