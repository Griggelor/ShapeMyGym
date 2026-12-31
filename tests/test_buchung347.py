"""Kursentscheidungen und Leserbeobachtung mit frischen lokalen Übungsbeständen."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app import twin
from app.common import SITES
from app.server import Service
from scripts.architekturprobe import fixture, member_ids, serve
from scripts.mobileprobe39 import request


def account(server, name, site):
    session = server.request("", "login", {"login": name})["session"]

    def call(op, **fields):
        return server.request(session, op, dict(_site=site, **fields))
    return call


class Courses(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "probe.sqlite3"
        fixture(self.path)

    def test_last_place_http_portal_and_service(self):
        with serve(self.path) as admin:
            for index, site in enumerate(SITES):
                first, second = member_ids(index)

                def portal(login):
                    headers = dict(admin.headers)
                    headers["X-Session"] = admin.call("login", login=login)["session"]

                    def send(op, status=200, **body):
                        data = json.dumps(dict(op=op, _site=site, **body))
                        code, raw, _ = request(admin.origin+"/", "/api/v1", data, headers=headers)
                        self.assertEqual(code, status)
                        return json.loads(raw)
                    return send

                a, b = portal(f"probe{first}"), portal(f"probe{second}")
                team = portal("team2" if index else "service")
                course, = a("state")["courses"]
                self.assertEqual(course, b("state")["courses"][0])
                self.assertNotIn("bookings", course)
                cid = course["id"]
                book = dict(id=cid, revision=course["revision"], intent="book", request_id="platz-347")
                a("member.booking", version=1, **book)
                b("member.booking", 400, version=1, **book)
                team("studio.book", 400, member_id=second, **book)
                team("studio.book", 400, member_id=second, **dict(book, revision=1))
                self.assertEqual(b("state")["courses"][0]["position"], 0)
                self.assertEqual(team("state")["courses"][0]["booked"], 1)
                wait = dict(book, revision=1, intent="wait", request_id="warten-347")
                answer = team("studio.book", member_id=second, **wait)
                self.assertEqual(team("studio.book", member_id=second, **wait), dict(answer, duplicate=True))
                team("studio.book", 400, member_id=first, **wait)
                self.assertEqual(b("state")["courses"][0]["position"], 2)
                for op in ("studio.book", "studio.unbook"):
                    for actor in (a, team):
                        self.assertIn("aktualisieren", actor(op, 400, id=cid, member_id=first)["error"])
                self.assertEqual(team("state")["courses"][0]["revision"], 2)

    def test_old_cancellation_never_applies_to_new_booking(self):
        for index, site in enumerate(SITES):
            first, second = member_ids(index)
            for staff in (False, True):
                with self.subTest(site=site, staff=staff), TemporaryDirectory() as tmp:
                    path = Path(tmp) / "kurs.sqlite3"
                    fixture(path)
                    server = Service(path)
                    owner = f"probe{first}"
                    actor = ("team2" if index else "service") if staff else owner
                    a, b = account(server, owner, site), account(server, f"probe{second}", site)
                    team = account(server, "admin", site)
                    cid = a("state")["courses"][0]["id"]

                    def book(user, revision, intent):
                        return user("member.booking", id=cid, intent=intent, version=1, revision=revision,
                                    request_id=f"auswahl-347-{revision}")

                    book(a, 0, "book")
                    book(b, 1, "wait")
                    op = "studio.unbook" if staff else "member.booking"
                    cancel = dict(id=cid, revision=2, intent="cancel", request_id="absage-347")
                    if staff:
                        seats = team("state")["courses"][0]["bookings"]
                        cancel.update(member_id=first, booking_id=seats[0]["booking_id"])
                        with self.assertRaises(ValueError):
                            team(op, **dict(cancel, booking_id=seats[1]["booking_id"]))
                    else:
                        cancel["version"] = 1
                    receipt = account(server, actor, site)(op, **cancel)
                    self.assertEqual(b("state")["courses"][0]["position"], 1)
                    book(a, 3, "wait")
                    expected = team("state")["courses"][0]
                    self.assertEqual([x["member_id"] for x in expected["bookings"]], [second, first])
                    self.assertEqual(expected["revision"], 4)
                    for service in (server, Service(path)):
                        retry = account(service, actor, site)
                        self.assertEqual(retry(op, **cancel), dict(receipt, duplicate=True))
                        with self.assertRaises(ValueError):
                            retry(op, **dict(cancel, request_id="andere-347"))
                        with self.assertRaises(ValueError):
                            retry(op, **dict(cancel, revision=4))
                        self.assertEqual(account(service, "admin", site)("state")["courses"][0], expected)

    def test_reused_row_number_cannot_replace_the_revision(self):
        server = Service(self.path)
        for index, site in enumerate(SITES):
            mid = member_ids(index)[0]
            team = account(server, "team2" if index else "service", site)
            cid = team("state")["courses"][0]["id"]
            command = dict(id=cid, member_id=mid)
            team("studio.book", **command, revision=0, intent="book", request_id="buchung-347")
            bid = team("state")["courses"][0]["bookings"][0]["booking_id"]
            cancel = dict(command, revision=1, intent="cancel", booking_id=bid)
            team("studio.unbook", **cancel, request_id="erste-absage-347")
            team("studio.book", **command, revision=2, intent="book", request_id="neubuchung-347")
            self.assertEqual(team("state")["courses"][0]["bookings"][0]["booking_id"], bid)
            with self.assertRaises(ValueError):
                team("studio.unbook", **cancel, request_id="alte-auswahl-347")
            self.assertEqual(team("state")["courses"][0]["revision"], 3)


class Reader(unittest.TestCase):
    def test_local_window_ignores_batch_boundaries(self):
        for site in SITES:
            for chunks in ((2001,), (2000,1), (1,2000)):
                with self.subTest(site=site,chunks=chunks), TemporaryDirectory() as tmp:
                    path = Path(tmp)/"signal.sqlite3"
                    mirror = twin.Mirror(path,site)
                    mirror.control(dict(cmd="configure",active=True,channels=["counter"],revision=mirror.revision))
                    def group(first, size):
                        with twin.collect(mirror,None) as batch:
                            for value in range(first,first+size):
                                twin.observe("meter",dict(start="2026-12-27T09:00+01:00",people=value))
                        return batch
                    group(1,2001)  # Abgebrochener Spielzug ohne Bestätigung.
                    self.assertEqual((mirror.lost,mirror.rows),(0,[]))
                    twin.commit(group(0,1))
                    start=1
                    for n in chunks:
                        twin.commit(group(start,n))
                        start+=n
                    self.assertEqual(mirror.lost,2)
                    self.assertEqual([e["value"] for e in mirror.rows],list(range(2,2002)))
                    self.assertEqual(twin.Mirror(path,site).rows,mirror.rows)
                    with self.assertRaises(ValueError):
                        mirror.append([dict(mirror.rows[0],id="0"*32)])

    def test_issue_without_scan_and_course_results(self):
        with TemporaryDirectory() as tmp, serve(Path(tmp)/"spiel-1.sqlite3",lab=True) as server:
            for index,site in enumerate(SITES):
                def view():
                    return server.call("sim.twin", _site=site, cmd="view")

                def action(act, number, attempt=1, **fields):
                    return server.call("sim.action", _site=site, action=act,
                                       request_id=f"fachprobe-347-{site}-{number}-{act}-{attempt}",
                                       params=dict(contract_id=10*index+number, **fields))

                server.call("sim.twin", _site=site, cmd="configure", active=True,
                            channels=["access","world","courses"], revision=view()["revision"])
                self.assertEqual(action("visit",2)["event"]["stage"],"issue")
                self.assertEqual(view()["events"],[])
                self.assertEqual(action("pay",2)["event"]["balance"],0)
                self.assertTrue(action("visit",2,attempt=2,clock="12:00")["event"]["allowed"])
                self.assertEqual(action("expired",4)["event"]["stage"],"scan")
                self.assertEqual([(e["channel"],e["event"]) for e in view()["events"]],
                                 [("access","granted"),("world","arrival"),("access","denied")])
                starts=server.call("state",_site=site)["courses"][0]["starts"]
                server.call("studio.course",_site=site,title="Einzelplatz",coach="Team",
                            kind="Kurs",starts=starts,capacity=1)

                def course():
                    return next(c for c in server.call("state",_site=site)["courses"] if c["title"]=="Einzelplatz")

                cid=course()["id"]
                for act,number,outcome in (("book",1,"book"),("book",4,"wait"),("unbook",1,"cancel")):
                    self.assertEqual(action(act,number,course_id=cid)["event"]["intent"],outcome)
                    self.assertTrue(action(act,number,course_id=cid)["duplicate"])
                current=course()
                self.assertEqual([x["member_id"] for x in current["bookings"]],[10*index+4])
                command=dict(_site=site,id=cid,member_id=10*index+1,intent="wait",
                             revision=current["revision"],request_id="warteliste-347")
                server.call("studio.book",**command)
                self.assertTrue(server.call("studio.book",**command)["duplicate"])
                self.assertEqual([e["event"] for e in view()["events"] if e["channel"]=="courses"],
                                 ["book","wait","cancel","wait"])

    def test_foreign_only_at_reader_without_home_alias(self):
        for index, source in enumerate(SITES):
            target = SITES[1-index]
            with self.subTest(source=source), TemporaryDirectory() as tmp, serve(
                    Path(tmp)/"spiel-1.sqlite3", lab=True) as server:
                def view(site):
                    return server.call("sim.twin", _site=site, cmd="view")

                def configure(site, active, channel="access"):
                    server.call("sim.twin", _site=site, cmd="configure", channels=[channel],
                                revision=view(site)["revision"], active=active)

                cid = 10*index + 4
                configure(target, True)
                for n, (active, channel, count) in enumerate(((True,"access",1), (False,"access",1),
                                                             (True,"courses",1), (True,"access",2))):
                    if n:
                        configure(source, True)
                        configure(target, active, channel)
                    command = dict(_site=source, action="foreign", params={"contract_id":cid},
                                   request_id=f"leser-probe-347-{n}")
                    event = server.call("sim.action", **command)["event"]
                    self.assertEqual((event["event_site"],event["stage"],event["decision"]),
                                     (target,"scan","denied"))
                    self.assertTrue(server.call("sim.action", **command)["duplicate"])
                    self.assertEqual(view(source)["events"], [])
                    rows = view(target)["events"]
                    self.assertEqual(len(rows), count)
                    self.assertTrue(all((e["channel"],e["event"],e["alias"],e["profile"]) ==
                                        ("access","denied","","unknown") for e in rows))
                    person = next(p for p in server.call("sim.state", _site=source)["people"] if p["id"]==cid)
                    self.assertEqual(person["visits"], 10)
