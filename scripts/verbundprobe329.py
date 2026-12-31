"""Nachweis mit zwei lokalen Dienstprozessen und einem bewusst verlorenen HTTP-Ergebnis."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, closing
from http.client import RemoteDisconnected
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.common import SITES, sim_time
from app.server import mount
from app.verbund329 import Coordinator, Node, existing
from scripts.generationstest import API, check

CRASH = 73
BUSINESS_TIME = '2026-12-30T12:30'


class TimedNode(Node):
    def request(self, session, op, data):
        # Threadlokal, damit die Probe auch über Mitternacht denselben Betriebstag prüft.
        with sim_time(BUSINESS_TIME):
            return super().request(session, op, data)


class InterruptAfterBooking(TimedNode):
    def request(self, session, op, data):
        result = super().request(session, op, data)
        if op == "member.booking":
            # Beide Transaktionen sind beendet, an den Client ging noch kein Byte.
            os._exit(CRASH)
        return result


def worker():
    root, interrupt = json.loads(sys.stdin.readline())
    with sim_time(BUSINESS_TIME):
        service = (InterruptAfterBooking if interrupt else TimedNode)(Coordinator(root))
    with mount(service, 0) as srv:
        srv.pairing.close()
        srv.pairing = None
        thread = threading.Thread(target=srv.serve_forever, args=(.05,), daemon=True)
        thread.start()
        # Nur die private Startleitung zum Prüfprozess erhält den flüchtigen Zugang.
        print(json.dumps([srv.server_port, srv.secret]), flush=True)
        sys.stdin.readline()
        srv.shutdown()
        thread.join(5)


@contextmanager
def process(coord, interrupt=False):
    with subprocess.Popen([sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()), "--dienst"],
                          cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8") as child:
        try:
            print(json.dumps([str(coord.root), interrupt]), file=child.stdin, flush=True)
            inbox = queue.Queue()
            reader = threading.Thread(target=lambda: inbox.put(child.stdout.readline()), daemon=True)
            reader.start()
            ready = inbox.get(timeout=40)
            check(bool(ready), "Dienst nicht gestartet")
            port, key = json.loads(ready)
            yield API(port, key, "Verbund"), child
        finally:
            if child.poll() is None:
                try:
                    child.stdin.close()
                except BrokenPipeError:
                    pass
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=10)


def together(a, b, site, contract):
    gate = threading.Barrier(2, timeout=20)

    def trigger(api):
        api.login()
        gate.wait()
        daily = api.call("finance.daily", _site=site)
        gate.wait()
        entry = api.call("labor.eintritt", _site=site, contract=contract, event="eingang-01")
        return daily, entry

    with ThreadPoolExecutor(2) as pool:
        outcomes = list(pool.map(trigger, (a, b)))
    outcomes, entries = zip(*outcomes)
    check(sum(r.pop("duplicate") for r in entries) == 1 and entries[0] == entries[1]
          and entries[0]["decision"] == "granted", "Eintritt nicht eindeutig")
    check(sum(r["executed"] for r in outcomes) == 1 and outcomes[0]["day"] == outcomes[1]["day"],
          "Tageslauf nicht eindeutig")


def totals(coord, stand, orders):
    with closing(existing(coord.file(stand.name))) as conn:
        for site, _, body in orders:
            bookings = conn.execute("SELECT course_id FROM bookings WHERE site=?", (site,)).fetchall()
            check([r[0] for r in bookings] == [body["id"]], "Buchungsbestand")
            count = conn.execute("SELECT count(*) FROM audit WHERE site=? AND action='finance.daily'",
                                 (site,)).fetchone()[0]
            check(count == 1, "Tagesprotokoll")
            count = conn.execute("SELECT COUNT(*) FROM access_events WHERE site=?", (site,)).fetchone()[0]
            check(count == 3, "Zwei Vorgaben und genau ein weiterer Eintritt erwartet")
        return [tuple(r) for r in conn.execute(
            "SELECT site,id,amount,paid,credit,stage,version FROM fin_invoices ORDER BY site,id")]


def receipt(api, body):
    reply = api.call("member.booking", **body)
    check(reply == dict(id=body["id"], intent="book", version=1, revision=body["revision"]+1,
                        duplicate=True), "Ursprüngliche Buchungsquittung fehlt")


def run():
    orders, times = [], []
    with sim_time(BUSINESS_TIME), tempfile.TemporaryDirectory(prefix="smg329-") as tmp:
        coord = Coordinator(Path(tmp) / "Übung")
        first = coord.initialize()
        with process(coord) as (b, _):
            for i, site in enumerate(SITES):
                login = "labor" + str(i*10+1)
                with process(coord, True) as (a, child):
                    together(a, b, site, i*10+1)
                    a.headers["X-Session"] = a.call("login", login=login)["session"]
                    b.headers["X-Session"] = a.headers["X-Session"]
                    course = b.call("member.home", _site=site, version=1)["courses"][0]
                    body = dict(_site=site, version=1, id=course["id"], revision=course["revision"],
                                intent="book", request_id="wechsel-001")
                    start = time.monotonic()
                    try:
                        a.call("member.booking", **body)
                    except (RemoteDisconnected, ConnectionError):
                        pass
                    else:
                        raise AssertionError("Antwort trotz Abbruch")
                    check(child.wait(timeout=20) == CRASH, "Unerwartetes Prozessende")
                    receipt(b, body)
                    times.append(round(1000*(time.monotonic()-start), 1))
                    orders.append((site, login, body))
            invoices = totals(coord, first, orders)
            check(invoices, "Vergleichsbestand fehlt")
            start = time.monotonic()
            plan = coord.prepare(first)
            b.call("member.booking", expect=(503,), **body)
            # Die geprüfte Kopie muss ohne den alten Datenpfad verwendbar sein.
            old = coord.file(first.name)
            moved = old.rename(coord.root / "offline.sqlite3")
            coord = Coordinator(coord.root)
            check(coord.pending() == plan, "Entscheidung ging verloren")
            new = coord.finish(coord.pending())
            moved.rename(old)
            b.call("member.booking", expect=(503,), **body)
            with process(coord) as (c, _):
                c.headers["X-Session"] = b.headers["X-Session"]
                c.call("member.booking", expect=(401,), **body)
                for i, (site, login, payload) in enumerate(orders):
                    c.headers["X-Session"] = c.call("login", login=login)["session"]
                    receipt(c, payload)
                    c.login()
                    entry = c.call("labor.eintritt", _site=site, contract=i*10+1, event="eingang-01")
                    check(entry["duplicate"] and entry["decision"] == "granted", "Eintritt nach Wechsel")
                    check(not c.call("finance.daily", _site=site)["executed"], "Tageslauf wiederholt")
                recovered = round(1000*(time.monotonic()-start), 1)
            check(invoices == totals(coord, new, orders), "Belege nach Übernahme verändert")
            check(invoices == totals(coord, first, orders), "Alter Stand nach Rückkehr verändert")
    return dict(passed=True, standorte=len(orders), generation=new.generation, belege=len(invoices),
                abbruch_bis_quittung_ms=times, wechsel_bis_nachpruefung_ms=recovered)


if __name__ == "__main__":
    if sys.argv[1:] == ["--dienst"]:
        worker()
    elif len(sys.argv) == 1:
        print(json.dumps(run(), sort_keys=True))
    else:
        sys.exit("Ohne Argumente aufrufen.")
