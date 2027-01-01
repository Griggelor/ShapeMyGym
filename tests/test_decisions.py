"""Verantwortete Bereichsprüfung, getrennt vom Gespräch. Nur synthetische Anträge."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import sqlite3
import unittest

from app import db, operations, privacy
from app.common import AppError, sim_time
from tests import test_privacy311


class Decisions(unittest.TestCase):
    def setUp(self):
        p = self.p = test_privacy311.Privacy()
        self.addCleanup(p.doCleanups)
        p.setUp()
        self.ops = p.m.ops
        self.f = p.f

    def review(self, **kw):
        return self.p.call("privacy", reviews=True, **kw)["reviews"]

    def assign(self, previous=0):
        mid = self.p.submit(f"entscheidung-{previous}", previous=previous)["id"]
        return self.p.m.triage(mid, category="other")

    def decide(self, job, **changes):
        args = dict(id=job["id"], task_id=job["task_id"], confirmed=True, area="photos", reason="empty", revision=0)
        return self.ops("deletionDecision", **dict(args, **changes))

    def test_two_accounts_per_site_closed_before_review_and_no_data_changes(self):
        for site in ("Nord", "Sued"):
            for number in (1, 2):
                login = f"entscheidung-{site.lower()}-{number}"
                registration = self.f.app.request("", "register", dict(site=site, login=login,
                    password="Test mit isolierten Daten 123", name=f"Testkonto {number}", email="gleich@example.invalid",
                    birth="1990-06-07", consent="yes"))
                self.f.users[login] = registration["session"]
                who = dict(user=login, location=site)
                mid = self.p.submit(**who)["id"]
                mail = next(x for x in self.ops(site=site)["mail"] if x["id"] == mid)
                job = self.ops("triage", site=site, id=mid, confirmed=True, member_id=mail["appMember"], category="other")
                self.ops("close", site=site, id=mid, note="Interner Vermerk")
                first, = self.review(**who)["items"]
                self.assertEqual(first["id"], mid)
                self.assertEqual({x["result"] for x in first["areas"]}, {"pending"})
                self.assertEqual(self.p.call("privacy", **who)["request"]["state"], "closed")
                self.decide(job, site=site)
                self.decide(job, site=site, revision=1, area="finance", reason="retention", due="2027-01-03")
                self.decide(job, site=site, revision=2, area="contracts", reason="contract")
                public, = self.review(**who)["items"]
                areas = {x["area"]:x for x in public["areas"]}
                self.assertEqual(set(areas), set(privacy.AREAS))
                self.assertEqual([areas[k]["result"] for k in ("photos","finance","contracts","training")],
                                 ["done","deferred","denied","pending"])
                self.assertEqual(areas["finance"]["due"], "2027-01-03")
                for hidden in ("admin","actor","Interner Vermerk","member_id","task_id","request_id"):
                    self.assertNotIn(hidden, json.dumps(public))
                manager = next(x for x in self.ops(site=site)["mail"] if x["id"] == mid)
                self.assertEqual(manager["deletionReview"]["revision"], 3)
                self.assertEqual({x["actor"] for x in manager["deletionReview"]["areas"] if "actor" in x}, {"admin"})
        self.assertEqual(self.f.scalar("SELECT count(*) FROM audit WHERE action='ops.deletionDecision'"), 12)

    def test_closed_conversation_and_deferred_review_survive_restart(self):
        job = self.assign()
        with closing(db.connect(self.f.path)) as conn:
            def active_records():
                return [list(map(tuple, conn.execute("SELECT * FROM "+table+" ORDER BY id")))
                        for table in ("members","contracts","fin_invoices","fin_ledger")]
            before = active_records()
            receipt = self.decide(job, area="finance", reason="retention", due="2027-01-01",
                                  request_id="entscheidung-sicherung")
            self.f.login()
            duplicate = self.decide(job, area="finance", reason="retention", due="2027-01-01",
                                    request_id="entscheidung-sicherung")
            self.assertEqual(duplicate, dict(receipt, duplicate=True))
            self.assertRaises(AppError, self.decide, job, request_id="entscheidung-sicherung")
            self.assertRaises(AppError, self.decide, job, area="finance", revision=1,
                              reason="retention", due="2027-01-01")
            with sim_time("2027-01-01T00:01"):
                self.decide(job, area="finance", revision=1, reason="records")
            self.assertRaises(AppError, self.decide, job, area="finance", reason="empty", revision=2)
            self.assertEqual(self.p.status()["state"], "assigned")
            last = next(x for x in self.review()["items"][0]["areas"] if x["area"] == "finance")
            self.assertEqual(last["result"], "denied")
            self.assertNotIn("due", last)
            history = list(operations._all(conn, "Nord", "deletionDecision."+str(job["id"])))
            self.assertEqual([x["reason"] for x in history], ["retention","records"])
            self.assertEqual(active_records(), before)

    def test_studio_rights_validation_and_ordinary_mail(self):
        fake = self.p.m.send(subject="Löschantrag", topic="other")
        self.assertRaises(AppError, self.decide, self.p.m.triage(fake["id"], category="other"))
        job = self.assign()
        for user in ("service","mitglied","technik","finanzen","team2"):
            with self.assertRaises(AppError) as err:
                self.decide(job, user=user, site="Sued" if user=="team2" else "Nord")
            self.assertEqual(err.exception.status, 403)
        self.assertFalse(any("deletionReview" in m for m in self.ops(user="service")["mail"]))
        for changes in (dict(task_id=True), dict(task_id=999), dict(site="Sued"), dict(actor="admin"),
                        dict(area="unknown"), dict(reason="other"), dict(confirmed=1), dict(revision=False),
                        dict(confirmed=False), dict(due=None), dict(reason="retention"), dict(reason=[])):
            self.assertRaises(AppError, self.decide, job, **changes)
        for day in ("2026-12-27", "2027-12-28", "2027-02-29", "20270102", None, True, 2):
            self.assertRaises(AppError, self.decide, job, reason="clarify", due=day)
        for args in (dict(reviews=1), dict(before=1), dict(reviews=True, before=fake["id"]),
                     dict(reviews=True, before=job["id"], user="gast")):
            self.assertRaises(AppError, self.p.call, "privacy", **args)
        self.assertEqual(self.review()["items"][0]["revision"], 0)

    def test_old_requests_stay_addressable(self):
        previous = 0
        ids = []
        for _ in range(7):
            job = self.assign(previous)
            previous = job["id"]
            self.ops("close", id=previous, note="Intern")
            self.decide(job)
            ids.append(previous)
        first = self.review()
        self.assertEqual(len(first["items"]), 5)
        second = self.review(before=first["next"])
        self.assertIsNone(second["next"])
        self.assertEqual([x["id"] for x in first["items"]+second["items"]], ids[::-1])
        self.assertEqual(self.review(user="gast")["items"], [])

    def test_parallel_retries_and_stale_changes(self):
        job = self.assign()
        def send(i):
            return self.decide(job, request_id="gleichzeitige-entscheidung")
        with ThreadPoolExecutor(max_workers=4) as pool:
            receipts = list(pool.map(send, range(4)))
        self.assertEqual(sum(r["duplicate"] for r in receipts), 3)
        with self.assertRaises(AppError) as stale:
            self.decide(job, area="training")
        self.assertEqual(stale.exception.status, 409)
        self.assertEqual(self.f.scalar("SELECT count(*) FROM audit WHERE action='ops.deletionDecision'"), 1)

    def test_audit_failure_rolls_back_receipt_and_event(self):
        job = self.assign()
        with closing(db.connect(self.f.path)) as conn:
            conn.execute("""CREATE TRIGGER stop_review BEFORE INSERT ON audit
               WHEN NEW.action='ops.deletionDecision' BEGIN SELECT RAISE(ABORT,'Test'); END""")
            self.assertRaises(sqlite3.IntegrityError, self.decide, job, request_id="test-rollback")
            self.assertEqual(self.review()["items"][0]["revision"], 0)
            conn.execute("DROP TRIGGER stop_review")
            self.assertFalse(self.decide(job, request_id="test-rollback")["duplicate"])
