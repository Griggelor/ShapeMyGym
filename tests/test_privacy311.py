"""Persönliche Datenauswahl und manueller Antrag im isolierten Manager."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import sqlite3
import unittest

from app import db, operations as store, privacy, server
from app.common import sim_time, AppError
from scripts.mobileprobe39 import Phone
from tests import test_workout39 as workouts


class Privacy(unittest.TestCase):
    def setUp(self):
        w = self.w = workouts.Workout()
        self.addCleanup(w.doCleanups)
        w.setUp()
        self.m = w.fixture
        self.f = self.m.f
        self.call = self.m.app

    def export(self, sections=None, **kw):
        opts = dict(confirmed=True, sections=["profile"] if sections is None else sections)
        return self.call("exportData", **dict(opts, **kw))

    def submit(self, request_id="antrag-311-a", **kw):
        opts = dict(confirmed=True, previous=0, request_id=request_id)
        return self.call("deletion", **dict(opts, **kw))

    def status(self):
        return self.call("privacy")["request"]

    def test_role_site_version_identity_and_unknown_fields(self):
        for op in ("privacy", "exportData", "deletion"):
            for role in ("admin", "technik", "finanzen", "service", "team2"):
                with self.assertRaises(AppError) as err:
                    self.call(op, user=role, location="Sued" if role == "team2" else "Nord")
                self.assertEqual(err.exception.status, 403)
            for args in (dict(location="Sued"), dict(member_id=5), dict(version=0),
                         dict(version=True), dict(version=1.0), dict(site="Nord")):
                self.assertRaises(AppError, self.call, op, **args)
        self.assertRaises(AppError, self.export, member_id=5)
        self.assertRaises(AppError, self.submit, member_id=5)
        self.assertRaises(AppError, self.submit, body="Mailtext")
        self.assertFalse(self.m.ops()["mail"])

    def test_second_site_same_identifier_never_mixes_accounts(self):
        reg = self.f.app.request("", "register", dict(site="Sued", login="team2-privacy",
            password="Nur lokal fuer Tests 311", name="Ari Beispiel", birth="1990-10-12",
            email="test1@example.invalid", consent="yes"))
        self.f.users["team2-privacy"] = reg["session"]
        other = dict(user="team2-privacy", location="Sued")
        self.assertEqual(self.export(**other)["data"]["profile"]["name"], "Ari Beispiel")
        # Auch eine in beiden Studios identisch leere Auswahl ist nicht übertragbar.
        empty = self.export(["training"], part=1)
        with self.assertRaises(AppError) as changed:
            self.export(["training"], part=2, snapshot=empty["snapshot"], **other)
        self.assertEqual(changed.exception.status, 409)
        self.assertRaises(AppError, self.export, user="team2-privacy")
        team2 = self.submit(**other)
        self.assertIsNone(self.status())
        self.assertFalse(self.m.ops()["mail"])
        self.assertEqual(self.m.ops(user="team2", site="Sued")["mail"][0]["id"], team2["id"])
        nord = self.submit()
        self.assertNotEqual(team2["id"], nord["id"])
        self.assertEqual(self.call("privacy", **other)["request"]["id"], team2["id"])
        self.assertIsNone(self.call("privacy", user="gast")["request"])

    def test_explicit_choices_no_unknown_identifiers_or_empty_export(self):
        for sections in ([], "profile", ["profile", "profile"], [None], [{}], ["guardians"],
                         ["profile", "member_id"], ["inbox"], ["payment"], ["plan"], ["guardian"]):
            self.assertRaises(AppError, self.export, sections)
        for confirmed in (False, None, "true", 1):
            self.assertRaises(AppError, self.export, confirmed=confirmed)
            self.assertRaises(AppError, self.submit, confirmed=confirmed)
        for previous in (None, True, 0.0, -1, "0", 10):
            self.assertRaises(AppError, self.submit, previous=previous)
        for rid in (None, "", "kurz", "zu lange " * 20, "kenn ung"):
            self.assertRaises(AppError, self.submit, request_id=rid)
        self.assertRaises(AppError, self.call, "deletion", request_id="antrag-311-a", confirmed=True)
        self.assertRaises(AppError, self.call, "exportData", sections=["profile"])
        self.assertRaises(AppError, self.export, month="2026-01")
        for month in ("0000-01", "2026-00", "2026-13", "2026-5", 202605, None):
            self.assertRaises(AppError, self.export, ["training"], month=month)
        self.assertIsNone(self.status())

    def test_projections_counts_and_audit_exclude_foreign_and_internal_fields(self):
        self.m.call("studio.note", user="admin", member_id=1, body="Vertraulicher Vermerk")
        self.m.send(body="Geheime Nachricht")
        initial = self.call("privacy")
        self.assertEqual(initial["counts"], dict(profile=1, contracts=2, bookings=0, training=0))
        self.assertNotIn("Mara", json.dumps(initial))
        course = self.m.course()
        self.m.book(course)
        self.assertEqual(self.call("privacy")["counts"]["bookings"], 1)
        self.assertEqual(self.export(["bookings"], user="gast")["data"], {"bookings":[]})
        selected = self.export(["contracts", "bookings"])["data"]
        self.assertEqual(selected["bookings"], [dict(title=course["title"], starts=course["starts"])])
        self.assertEqual(len(selected["contracts"]), 2)
        for contract in selected["contracts"]:
            self.assertEqual(set(contract), {"title", "start", "end", "visits"})
        self.assertNotIn("profile", selected)
        profile = self.export()["data"]
        self.assertEqual(set(profile), {"profile"})
        self.assertEqual(set(profile["profile"]), {"name", "birth", "email"})
        self.assertEqual(profile["profile"]["name"], "Mara Neumann")
        text = json.dumps(self.export(list(privacy.SECTIONS)))
        for hidden in ("test5@", "Vertraulicher", "Geheime", "member_id", "sender", "actor", "guardian",
                       "invoice", "ticket", "request_id", "coach", '"id"', "token"):
            self.assertNotIn(hidden, text)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM audit WHERE action='member.exportData' "
                                       "AND detail!='Datenauswahl erstellt'"), 0)

    def test_all_training_pages_and_berlin_month(self):
        with sim_time("2026-12-31T23:59"):
            for _ in range(7):
                self.w.complete(workouts.LIFT, workouts.RIDE)
            self.w.log("start")
            self.w.log("add", **workouts.RIDE)
            self.assertEqual(self.call("privacy")["counts"]["training"], 7)
        with sim_time("2027-01-01T00:01"):
            self.w.log("finish", confirmed=True)
            data = self.export(["training"])
            self.assertEqual(len(data["data"]["training"]), 8)
            self.assertEqual(len(self.export(["training"], month="2026-12")["data"]["training"]), 7)
            january = self.export(["training"], month="2027-01")
            self.assertEqual(january["month"], "2027-01")
            unit, = january["data"]["training"]
            self.assertEqual(unit["elapsed"], 120)
            self.assertEqual(unit["entries"], [workouts.RIDE])
            self.assertEqual(set(unit), {"started", "finished", "elapsed", "entries"})
            self.assertEqual(self.export(["training"], user="gast")["data"]["training"], [])

    def test_paged_export_exact_utf8_boundaries_and_new_booking(self):
        opts = dict(sections=list(privacy.SECTIONS), month="2026-12", part=1)
        expected = self.export(**opts)
        records = expected["data"]["training"]
        for i in range(260):
            records.append(dict(started="2026-12-01T10:00:00+01:00", finished="2026-12-01T10:10:00+01:00",
                                elapsed=300+i, entries=[dict(workouts.LIFT, name="Ü") for _ in range(60)]))
        expected["counts"]["training"] = len(records)
        remaining = 1572863 - len(store._dump(expected).encode())
        width, extra = divmod(remaining, 60 * len(records))
        for i, record in enumerate(records):
            for j, entry in enumerate(record["entries"]):
                entry["name"] += "x" * (width + int(60*i+j < extra))
        with closing(db.connect(self.f.path)) as conn, conn:
            for i, record in enumerate(records):
                store._save(conn, "Nord", "workoutHistory.1", 1000+i, record)
        for size in (1572863, 1572864, 1572865):
            self.assertEqual(len(store._dump(expected).encode()), size)
            first = self.export(**opts)
            self.assertEqual(first["more"], size > privacy.MAX_BYTES)
            self.assertLessEqual(len(store._dump(first).encode()), privacy.MAX_BYTES)
            if first["more"]:
                break
            self.assertEqual(first["data"], expected["data"])
            records[0]["entries"][0]["name"] += "x"
            with closing(db.connect(self.f.path)) as conn, conn:
                store._save(conn, "Nord", "workoutHistory.1", 1000, records[0])
        follow = dict(opts, part=2, snapshot=first["snapshot"])
        second = self.export(**follow)
        self.assertFalse(second["more"])
        self.assertEqual(second["counts"], expected["counts"])
        self.assertIsNone(second["data"]["profile"])
        for key in ("contracts", "bookings", "training"):
            self.assertEqual(first["data"][key]+second["data"][key], expected["data"][key])
        self.assertEqual(self.export(**follow), second)
        course = self.m.course()
        def reserve():
            with sim_time("2026-12-27T18:20"):
                self.m.book(course)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(reserve).result(timeout=10)
        with self.assertRaises(AppError) as changed:
            self.export(**follow)
        self.assertEqual(changed.exception.status, 409)
        restarted = self.export(**opts)
        self.assertNotEqual(first["snapshot"], restarted["snapshot"])
        self.assertEqual(restarted["counts"]["bookings"], 1)

    def test_parts_require_matching_selection_member_and_site(self):
        first = self.export(part=1)
        digest = first["snapshot"]
        for invalid in (dict(part=True), dict(part=1, snapshot=digest), dict(snapshot=digest),
                        dict(part=2), dict(part=2, snapshot="x"), dict(part=2, snapshot=digest)):
            self.assertRaises(AppError, self.export, **invalid)
        for other in (dict(user="gast"), dict(sections=["training"])):
            with self.assertRaises(AppError) as changed:
                self.export(part=2, snapshot=digest, **other)
            self.assertEqual(changed.exception.status, 409)

    def test_byte_budget_is_exact_and_never_partially_successful(self):
        self.w.complete(dict(workouts.LIFT, name='Rücken „A“ 💪'))
        payload = self.export(list(privacy.SECTIONS))
        original = privacy.MAX_BYTES
        self.addCleanup(setattr, privacy, "MAX_BYTES", original)
        self.assertEqual(original, 1572864)
        privacy.MAX_BYTES = len(store._dump(payload).encode("utf-8"))
        self.assertEqual(self.export(list(privacy.SECTIONS)), payload)
        privacy.MAX_BYTES -= 1
        self.assertRaises(AppError, self.export, list(privacy.SECTIONS))
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM audit WHERE action='member.exportData'"), 2)
        self.assertEqual(self.export(["training"], month="2026-11")["data"]["training"], [])

    def test_review_status_unread_and_manual_closure(self):
        saved = self.export()["data"]
        rid = self.submit()["id"]
        self.assertEqual(set(self.status()), {"id", "state", "unread", "received"})
        self.assertEqual(self.status()["state"], "new")
        mail, = self.m.ops()["mail"]
        self.assertEqual(mail["requestType"], "deletion")
        self.assertEqual(mail["appMember"], 1)
        self.assertRaises(AppError, self.m.triage, rid, member_id=5, category="other")
        job = self.m.triage(rid, category="other")
        self.m.reviewed(job)
        self.assertEqual(self.status()["state"], "assigned")
        self.assertFalse(self.status()["unread"])
        self.assertNotIn("reply", self.call("inbox", id=rid)["items"][0])
        self.m.post(job)
        self.assertTrue(self.status()["unread"])
        self.assertNotIn("Technik", json.dumps(self.status()))
        self.assertTrue(self.call("inbox", id=rid)["items"][0]["unread"])
        self.call("read", id=rid, revision=1, request_id="antrag-311-lesen")
        self.assertFalse(self.status()["unread"])
        self.m.ops("close", id=rid, note="Interner Abschluss")
        self.assertEqual(self.status()["state"], "closed")
        self.assertNotIn("Interner", json.dumps(self.call("inbox")))
        self.assertEqual(self.export()["data"], saved)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM contracts WHERE member_id=1 AND status='active'"), 2)

    def test_receipt_restarts_stale_resubmission_and_distinct_action(self):
        first = self.submit()
        self.f.login()
        self.assertEqual(self.submit(), dict(first, duplicate=True))
        self.assertRaises(AppError, self.m.send, request_id="antrag-311-a")
        self.assertRaises(AppError, self.submit, "antrag-311-b")
        self.assertEqual(self.call("receipt", request_id="antrag-311-a")["status"], "confirmed")
        self.assertEqual(self.call("receipt", request_id="antrag-311-b")["status"], "unconfirmed")
        self.m.triage(first["id"], category="other")
        self.m.ops("close", id=first["id"], note="Prüfung abgeschlossen")
        self.assertRaises(AppError, self.submit, "antrag-311-b")
        self.assertRaises(AppError, self.submit, previous=first["id"])
        second = self.submit("antrag-311-b", previous=first["id"])
        self.assertEqual(self.submit(), dict(first, duplicate=True))
        self.assertEqual(self.status()["id"], second["id"])
        self.assertEqual(self.m.ops()["mailTotal"], 2)

    def test_parallel_devices_and_independent_members(self):
        def attempt(n):
            try:
                return self.submit("parallel-311-" + str(n))
            except AppError:
                return None
        with ThreadPoolExecutor(max_workers=4) as pool:
            result = list(pool.map(attempt, range(4)))
        self.assertEqual(sum(r is not None for r in result), 1)
        self.assertEqual(self.m.ops()["mailTotal"], 1)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM audit WHERE action='member.deletion'"), 1)
        self.assertNotEqual(self.submit(user="gast")["id"], self.status()["id"])

    def test_no_spoofing_by_subject_or_broken_reference(self):
        fake = self.m.send(topic="other", subject="Löschantrag")
        self.assertIsNone(self.status())
        for mid in (fake["id"], self.submit(user="gast")["id"]):
            with closing(db.connect(self.f.path)) as conn:
                store._save(conn, "Nord", "appDeletion", 1, mid)
                conn.commit()
            self.assertRaises(AppError, self.status)
            self.assertRaises(AppError, self.submit)

    def test_storage_interruption_rolls_back_mail_index_and_receipt(self):
        with closing(db.connect(self.f.path)) as conn:
            conn.execute("""CREATE TRIGGER broken BEFORE INSERT ON audit
                WHEN NEW.action='member.deletion' BEGIN SELECT RAISE(ABORT,'Test'); END""")
            self.assertRaises(sqlite3.IntegrityError, self.submit)
            self.assertIsNone(self.status())
            self.assertFalse(self.call("inbox")["items"])
            self.assertEqual(self.call("receipt", request_id="antrag-311-a")["status"], "unconfirmed")
            conn.execute("DROP TRIGGER broken")
        self.assertEqual(self.submit()["id"], self.status()["id"])
        self.assertEqual(self.m.ops()["mailTotal"], 1)

    def test_mobile_routes_and_revocation(self):
        with server.build(self.f.path) as local:
            service = local.service
            session = service.request("", "login", dict(login="mitglied"))["session"]
            phone = Phone(local.pairing.control(session, "devices.pair",
                                                dict(_site="Nord", label="Prüfgerät")))
            phone.call("privacy", status=400, _site="Sued")
            phone.call("exportData", status=400, confirmed=True, sections=["profile"], member_id=5)
            data = phone.call("exportData", confirmed=True, sections=["contracts"])
            self.assertEqual(data["data"], self.export(["contracts"])["data"])
            args = dict(confirmed=True, previous=0, request_id="antrag-311-mobil")
            answer = phone.call("deletion", **args)
            self.assertTrue(phone.call("deletion", **args)["duplicate"])
            self.assertEqual(phone.call("receipt", request_id=args["request_id"])["status"], "confirmed")
            self.assertEqual(answer["id"], self.status()["id"])
            self.assertEqual(phone.call("privacy")["request"], self.status())
            service.request(session, "logout", {})
            phone.call("privacy", status=401)
