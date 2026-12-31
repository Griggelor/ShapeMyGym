"""Portal und App konkurrieren über HTTP, parallel bucht die unabhängige Spielwelt.

Alle Server verwenden temporäre Bestände auf Loopback. Die Probe prüft die
Webdateien und Anfragen der Frontends. Die DOM-Bedienung prüft die Browsersuite.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sys
import tempfile
from threading import Barrier, Thread
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import db
from app.common import SITES
from app.server import build
from scripts.generationstest import API, Failure, check, one
from scripts.mobileprobe39 import Phone, request
from scripts.twinprobe313 import configure, control


@contextmanager
def serve(path, *, lab=False):
    with build(path, simulator=lab) as server:
        server.daemon_threads = False
        worker = Thread(target=server.serve_forever, args=(.05,), daemon=True)
        worker.start()
        try:
            admin = API(server.server_port, server.secret, "Labor" if lab else "Verwaltung")
            admin.login()
            yield admin
        finally:
            server.shutdown()
            worker.join()


def fixture(path):
    # Nur die Ausgangslage vorbereiten. Alle fachlichen Schritte und Kontrollen
    # laufen danach über die unveränderten HTTP-Dienste.
    db.setup(path)
    with closing(db.connect(path)) as conn, conn:
        for index, site in enumerate(SITES):
            conn.execute("UPDATE courses SET capacity=1 WHERE site=?", (site,))
            for member in member_ids(index):
                conn.execute("INSERT INTO users(login, role, site, member_id, demo) VALUES (?, 'member', ?, ?, 1)",
                             (f"probe{member}", site, member))


def member_ids(index):
    return (10 * index + 1, 10 * index + 2)


def screens(admin, lab, mobile):
    manager = admin.origin + "/"
    game = lab.origin + "/"
    check(len({manager, game, mobile}) == 3, "Getrennte HTTP-Ursprünge")
    for origin, path, marker in ((manager, "/", b"/static/main.js"), (manager, "/mitglied", b"/static/member.js"),
                                 (mobile, "/", b'data-mobile="1"'), (game, "/spiel", b"/static/sim/world.js")):
        status, data, _ = request(origin, path)
        check(status == 200 and marker in data, "Einstiegsseite " + path)
    portal_js = None
    for origin, asset in ((manager, "main.js"), (manager, "member.js"), (mobile, "member.js"), (game, "sim/world.js")):
        status, data, _ = request(origin, "/static/" + asset)
        check(status == 200 and data, "Auslieferung " + asset)
        if asset == "member.js":
            if origin == manager:
                portal_js = data
            else:
                check(data == portal_js, "Gemeinsame Kursansicht von Portal und App")
    for origin, path in ((manager, "/spiel"), (mobile, "/static/main.js"), (mobile, "/static/sim/world.js")):
        check(request(origin, path)[0] == 404, "Getrennte Auslieferung " + path)


class Member:
    def __init__(self, admin, site, mid):
        self.site = site
        self.mid = mid
        portal = self.portal = API(admin.port, admin.headers["X-Start"], "Portal")
        auth = portal.call("login", login=f"probe{mid}")
        check(auth["role"] == "member" and auth["site"] == site, "Mitgliedskonto")
        portal.headers["X-Session"] = auth["session"]
        self.app = Phone(portal.call("devices.pair", _site=site, label="Kursprobe"))

    def course(self, cid):
        home = self.portal.call("member.home", _site=self.site, version=1)
        item = one(home["courses"], id=cid)
        check(self.app.course(cid) == item and "bookings" not in item, "Kursansicht in Portal und App")
        return item

    def send(self, via, body):
        if via == "App":
            status, raw, _ = request(self.app.url, "/v1/booking", json.dumps(body), self.app.key)
        else:
            data = dict(body, op="member.booking", _site=self.site)
            status, raw, _ = request(self.portal.origin + "/", "/api", json.dumps(data), headers=self.portal.headers)
        return status, json.loads(raw)


def roster(admin, site):
    course, = admin.call("state", _site=site)["courses"]
    return course["id"], [entry["member_id"] for entry in course["bookings"]]


def confirm(reply, body, *, duplicate=False):
    status, data = reply
    check(status == 200 and data.get("duplicate", False) is duplicate and
          (data["id"], data["intent"], data["revision"]) == (body["id"], body["intent"], body["revision"] + 1),
          "Buchungsquittung " + body["intent"])


class Outcome(NamedTuple):
    winner: int
    promoted: int
    book: dict
    join: dict
    course: dict
    event: dict


def race(admin, lab, index):
    site, other = SITES[index], SITES[1-index]
    before = roster(admin, other), roster(lab, other), control(lab, site=other)["events"]
    members = [Member(admin, site, mid) for mid in member_ids(index)]
    screens(admin, lab, members[0].app.url)
    cid, bookings = roster(admin, site)
    check(not bookings and roster(lab, site) == (cid, []), "Gleiche Kursnummer in getrennten Beständen")
    initial = members[0].course(cid)
    check(initial == members[1].course(cid) and initial["capacity"] == 1 and not initial["booked"], "Letzter Kursplatz")
    configure(lab, True, site, ["courses"])

    # Bewusst dieselbe Vorgangskennung in unterschiedlichen Konten und Welten.
    rid = "kursprobe-erstversuch"
    book = dict(version=1, id=cid, revision=initial["revision"], intent="book", request_id=rid)
    contract = 10 * index + 4
    action = dict(_site=site, action="book", params=dict(contract_id=contract, course_id=cid), request_id=rid)
    gate = Barrier(3, timeout=15)

    def start(task):
        gate.wait()
        return task()

    routes = ("App", "Portal") if index == 0 else ("Portal", "App")
    with ThreadPoolExecutor(max_workers=3) as pool:
        a, b, sim = pool.map(start, (lambda: members[0].send(routes[0], book),
                                     lambda: members[1].send(routes[1], book),
                                     lambda: lab.call("sim.action", **action)))
    check(not sim["duplicate"] and lab.call("sim.action", **action)["duplicate"], "Laborwiederholung")
    check(sorted((a[0], b[0])) == [200, 400], "Genau ein bestätigter Platz")
    winner = 0 if a[0] == 200 else 1
    win, wait = members[winner], members[1-winner]
    confirm((a, b)[winner], book)
    check("aktualisieren" in (a, b)[1-winner][1]["error"], "Hinweis auf veraltete Platzvergabe")
    check(roster(admin, site) == (cid, [win.mid]), "Keine automatische Warteliste")
    confirm(win.send(routes[1-winner], book), book, duplicate=True)

    item = wait.course(cid)
    check((item["position"], item["booked"], item["revision"]) == (0, 1, book["revision"] + 1),
          "Neue Auswahl nach Konflikt")
    join = dict(book, revision=item["revision"], intent="wait", request_id="kursprobe-warten")
    confirm(wait.send("App", join), join)
    confirm(wait.send("Portal", join), join, duplicate=True)
    check(wait.course(cid)["waiting"] == 1 and roster(admin, site) == (cid, [win.mid, wait.mid]),
          "Genau ein ausdrücklicher Warteplatz")
    # Storno durch das Team statt über das Mitglied. Beide Clients müssen
    # dieselbe neue Position und Revision aus der Verwaltung übernehmen.
    current, = admin.call("state", _site=site)["courses"]
    admin.call("studio.unbook", _site=site, id=cid, member_id=win.mid, intent="cancel",
               revision=current["revision"], request_id="kursprobe-absage",
               booking_id=one(current["bookings"],member_id=win.mid)["booking_id"])
    check(win.course(cid)["position"] == 0, "Storno durch die Verwaltung")
    promoted = wait.course(cid)
    check((promoted["position"], promoted["waiting"], promoted["revision"]) == (1, 0, join["revision"] + 2),
          "Nachrücken in Portal und App")
    check(roster(admin, site) == (cid, [wait.mid]) and roster(lab, site) == (cid, [contract]), "Getrennte Kurslisten")
    mirror = control(lab, site=site)
    event = one(mirror["events"], channel="courses", source="lab", event="book")
    check(len(mirror["events"]) == 1 and not mirror["lost"] and
          set(event) == {"id", "at", "channel", "event", "source", "profile", "alias", "value"},
          "Genau ein minimiertes Laborsignal im Zwilling")
    check(before == (roster(admin, other), roster(lab, other), control(lab, site=other)["events"]),
          "Unveränderter Gegenstandort")
    return Outcome(win.mid, wait.mid, book, join, promoted, event)


def main():
    check(not any("SHAPEMYGYM_APP_" + name in os.environ for name in ("CERT", "KEY")),
          "Isolierte Probe in eigener Testumgebung ohne hinterlegtes App-Profil starten.")
    with tempfile.TemporaryDirectory(prefix="ShapeMyGym-Kursprobe-") as folder:
        path = Path(folder) / "studio.sqlite3"
        game = Path(folder) / "Labor" / "spiel-1.sqlite3"
        fixture(path)
        with serve(path) as admin, serve(game, lab=True) as lab:
            results = [race(admin, lab, index) for index in range(len(SITES))]
        with serve(path) as admin, serve(game, lab=True) as lab:
            for site, result in zip(SITES, results, strict=True):
                # Die alte Quittung darf eine später stornierte Buchung nicht wiederherstellen.
                win = Member(admin, site, result.winner)
                wait = Member(admin, site, result.promoted)
                confirm(win.send("App", result.book), result.book, duplicate=True)
                confirm(wait.send("Portal", result.join), result.join, duplicate=True)
                cid = result.book["id"]
                check(win.course(cid)["position"] == 0 and wait.course(cid) == result.course and
                      roster(admin, site) == (cid, [result.promoted]), "Wiederanlauf und späte Quittung")
                mirror = control(lab, site=site)
                check(not mirror["active"] and mirror["events"] == [result.event], "Archiv und Aufnahmestopp beim Neustart")
                print(f"{site} · ein Platz, ein Konflikt, ein Nachrücken, ein unabhängiges Laborsignal bestätigt.")
    print("Portal, App, Verwaltung und Zwilling nach Neustart konsistent.")


if __name__ == "__main__":
    try:
        main()
    except Failure as exc:
        raise SystemExit("Architekturprobe fehlgeschlagen · " + str(exc)) from None
