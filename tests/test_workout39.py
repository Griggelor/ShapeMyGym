"""Training nur mit erfundenen Daten über die normale lokale Mitglieder-API."""
from concurrent.futures import ThreadPoolExecutor
import json
import unittest

from app.common import sim_time, AppError
from app import server, workout
from tests import test_member38
import restore


LIFT = dict(kind="strength", name="Seilzug", reps=10, grams=22500)
RIDE = dict(kind="cardio", name="Rad", seconds=480, meters=2500)


class Workout(unittest.TestCase):
    def setUp(self):
        f = self.fixture = test_member38.Members()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.call = f.app
        self.serial = 0

    def read(self, **kw):
        return self.call("workout", **kw)

    def log(self, step, **kw):
        self.serial += 1
        data = self.read(**{k: kw[k] for k in ("user", "location") if k in kw})
        if step != "start" and data["active"]:
            kw.setdefault("id", data["active"]["id"])
        kw.setdefault("revision", data["revision"])
        kw.setdefault("request_id", f"training-39-{self.serial}")
        return self.call("logWorkout", step=step, **kw)

    def complete(self, *entries):
        key = self.log("start")["id"]
        for item in entries:
            self.log("add", **item)
        self.log("finish", confirmed=True)
        return key

    def test_denies_nonmembers_other_site_and_forged_ids(self):
        for action in ("workout", "logWorkout"):
            for account in ("admin", "service", "technik", "finanzen", "team2"):
                site = "Sued" if account == "team2" else "Nord"
                with self.assertRaises(AppError) as err:
                    self.call(action, user=account, location=site)
                self.assertEqual(err.exception.status, 403)
            self.assertRaises(AppError, self.call, action, location="Sued")
        self.assertRaises(AppError, self.read, member_id=5)
        self.assertRaises(AppError, self.log, "start", member_id=1)
        self.assertRaises(AppError, self.log, "start", site="Sued")
        self.assertIsNone(self.read()["active"])

    def test_version_fields_and_request_validation(self):
        for version in (0, 2, "1", True, 1.0, None):
            self.assertRaises(AppError, self.read, version=version)
            self.assertRaises(AppError, self.log, "start", version=version)
        for before in (False, 0, -1, "7", 1.0, 10**18):
            self.assertRaises(AppError, self.read, before=before)
        for x in (False, "", "kurz", "x"*101, "mit Lücke"):
            self.assertRaises(AppError, self.log, "start", request_id=x)
        for x in (False, -1, 0.0, "0", None):
            self.assertRaises(AppError, self.log, "start", revision=x)
        self.assertEqual(self.read()["revision"], 0)

    def test_location_isolation_and_account_without_contract(self):
        f = self.fixture.f
        f.users["team2-test"] = f.app.request("", "register", dict(
            site="Sued", login="team2-test", name="Oli Probe", email="oli39@example.invalid",
            password="Nur lokal fuer Tests 39", birth="1990-10-12", consent="yes"))["session"]
        other = dict(user="team2-test", location="Sued")
        self.log("start", **other)
        self.log("add", **RIDE, **other)
        self.log("finish", confirmed=True, **other)
        self.assertEqual(self.read(**other)["total"], 1)
        self.assertEqual(self.read()["total"], 0)
        self.assertRaises(AppError, self.read, user="team2-test")
        self.assertFalse(self.call(**other)["visits"])

    def test_receipt_replay_even_after_restore_and_cross_action_reuse(self):
        key = "training-wiederholung"
        a = self.log("start", request_id=key)
        b = self.log("start", request_id=key, user="gast")
        self.assertNotEqual(a["id"], b["id"])
        self.assertRaises(AppError, self.log, "pause", request_id=key)
        self.assertRaises(AppError, self.fixture.send, request_id=key)
        self.log("add", **RIDE)
        path = self.fixture.f.path
        backup = path.parent / "Sicherungen" / server.backup(path)
        self.log("finish", confirmed=True)
        self.assertEqual(self.read()["total"], 1)
        restore.restore_backup(path, backup)
        self.fixture.f.login()
        self.fixture.login_extra()
        self.assertEqual(self.read()["total"], 0)
        self.assertEqual(self.log("start", request_id=key, revision=0), dict(a, duplicate=True))
        self.assertEqual(len(self.read()["active"]["entries"]), 1)
        self.assertFalse(self.read(user="gast")["active"]["entries"])
        self.assertRaises(AppError, self.log, "pause", id=b["id"])

    def test_parallel_replay_records_only_one_set(self):
        work = self.log("start")
        def attempt(_):
            with sim_time("2026-12-27T09:05"):
                return self.call("logWorkout", step="add", revision=1, id=work["id"],
                                 request_id="parallel-gleich", **LIFT)
        with ThreadPoolExecutor(max_workers=4) as pool:
            result = list(pool.map(attempt, range(4)))
        self.assertEqual(sum(bool(x.get("duplicate")) for x in result), 3)
        self.assertEqual(len(self.read()["active"]["entries"]), 1)
        self.assertEqual(self.fixture.f.scalar("SELECT COUNT(*) FROM audit WHERE action='member.logWorkout'"), 2)

    def test_two_devices_same_revision_do_not_overwrite(self):
        work = self.log("start")
        def attempt(index):
            try:
                with sim_time("2026-12-27T09:01"):
                    return self.call("logWorkout", step="add", revision=1, id=work["id"],
                                     request_id=f"parallel-neu-{index}", **(LIFT, RIDE)[index])
            except AppError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(attempt, range(2)))
        self.assertEqual(len(list(filter(None, result))), 1)
        self.assertEqual(self.read()["revision"], 2)

    def test_invalid_transitions_and_numbers_leave_data_intact(self):
        self.assertRaises(AppError, self.log, "pause", id=1)
        self.log("start")
        for step in ("start", "resume", "unknown", []):
            self.assertRaises(AppError, self.log, step)
        self.assertRaises(AppError, self.log, "finish", confirmed=True)
        self.assertRaises(AppError, self.log, "add", id=True, **LIFT)
        self.assertRaises(AppError, self.log, "add", number=1, **LIFT)
        self.assertRaises(AppError, self.log, "edit", number=1, **LIFT)
        for changes in (dict(name=""), dict(name=["A"]), dict(name="A"*49), dict(name="x\nb"),
                        dict(name="\u202ex"), dict(name="⅀"), dict(kind="unknown"), dict(kind={}),
                        dict(reps=False), dict(reps=1.0), dict(reps=0), dict(reps=1000),
                        dict(grams=1000000), dict(grams=-1), dict(grams=True), dict(seconds=1)):
            self.assertRaises(AppError, self.log, "add", **dict(LIFT, **changes))
        for changes in (dict(seconds=0), dict(seconds=86401), dict(seconds="1"), dict(meters=-1),
                        dict(meters=1000000), dict(meters=True), dict(grams=0), dict(reps=2)):
            self.assertRaises(AppError, self.log, "add", **dict(RIDE, **changes))
        self.assertEqual(self.read()["revision"], 1)

    def test_pause_resume_and_finish_from_pause(self):
        self.log("start")
        with sim_time("2026-12-27T09:04:59"):
            self.log("add", **RIDE)
        with sim_time("2026-12-27T09:05"):
            self.log("pause")
            self.assertRaises(AppError, self.log, "pause")
            self.assertRaises(AppError, self.log, "add", **LIFT)
        with sim_time("2026-12-27T09:12"):
            self.assertEqual(self.read()["active"]["elapsed"], 300)
            self.log("resume")
        with sim_time("2026-12-27T09:20"):
            self.assertEqual(self.read()["active"]["elapsed"], 780)
            self.log("pause")
        with sim_time("2026-12-27T09:30"):
            self.log("finish", confirmed=True)
            record, = self.read()["history"]
            self.assertEqual(record["elapsed"], 780)
            self.assertNotIn("paused", record)

    def test_dst_spring_and_repeated_autumn_hour(self):
        for start, finish, fold, elapsed in (
            ("2027-03-28T01:55", "2027-03-28T03:05", 0, 600),
            ("2027-10-31T02:50", "2027-10-31T02:10", 1, 1200)):
            with sim_time(start):
                self.log("start")
                self.log("add", **LIFT)
            with sim_time(finish, fold=fold):
                self.log("finish", confirmed=True)
                self.assertEqual(self.read()["history"][0]["elapsed"], elapsed)

    def test_clock_rollback_rejects_negative_time_but_allows_discard(self):
        self.log("start")
        with sim_time("2026-12-27T08:30"):
            self.assertRaises(AppError, self.log, "pause")
            self.assertEqual(self.read()["active"]["elapsed"], 0)
            self.log("discard", confirmed=True)
            self.assertIsNone(self.read()["active"])

    def test_edit_remove_discard_and_confirmation(self):
        self.log("start")
        self.log("add", **LIFT)
        number = self.read()["active"]["entries"][0]["number"]
        self.log("edit", number=number, **RIDE)
        self.assertEqual(self.read()["active"]["entries"], [dict(RIDE, number=number)])
        for bad in (False, 1, "yes", None):
            self.assertRaises(AppError, self.log, "finish", confirmed=bad)
            self.assertRaises(AppError, self.log, "discard", confirmed=bad)
            self.assertRaises(AppError, self.log, "remove", number=number, confirmed=bad)
        self.log("remove", number=number, confirmed=True)
        self.log("add", **LIFT)
        self.assertRaises(AppError, self.log, "remove", number=number, confirmed=True)
        self.log("discard", confirmed=True)
        self.assertFalse(self.read()["history"])
        self.assertEqual(self.read()["total"], 0)
        self.complete(LIFT)
        self.assertIsNone(self.read()["history"][0]["summary"][0]["previous"])

    def test_saved_history_immutable_and_replay_survives_new_workout(self):
        work = self.log("start")
        self.log("add", **LIFT)
        event = dict(id=work["id"], revision=2, confirmed=True, request_id="abschluss-39")
        receipt = self.log("finish", **event)
        current = self.log("start")
        self.assertRaises(AppError, self.log, "edit", id=work["id"], number=2, **RIDE)
        self.assertEqual(self.log("finish", **event), dict(receipt, duplicate=True))
        self.assertEqual(self.read()["active"]["id"], current["id"])
        self.assertEqual(self.read()["total"], 1)

    def test_grouping_and_comparison_across_unrelated_sessions(self):
        first = self.complete(LIFT, dict(LIFT, name="SEILZUG", reps=8, grams=25000),
                              dict(RIDE, name="Seilzug"), dict(RIDE, name="Seilzug"))
        self.complete(RIDE)
        self.complete(dict(LIFT, grams=30000), dict(RIDE, name="seilzug"))
        last, _, initial = self.read()["history"]
        a, b = last["summary"]
        self.assertEqual((a["maxGrams"], a["previous"]["id"], b["previous"]["id"]), (30000, first, first))
        self.assertEqual((a["previous"]["reps"], a["previous"]["maxGrams"]), (18, 25000))
        self.assertEqual((b["previous"]["seconds"], b["previous"]["meters"]), (960, 5000))
        self.assertEqual(initial["summary"][0]["sets"], 2)
        self.assertIsNone(initial["summary"][0]["previous"])

    def test_unicode_name_spaces_and_optional_weights_and_distance(self):
        first = self.complete(dict(kind="strength", name="Ru\u0308cken    A", reps=1),
                              dict(kind="cardio", name="Lauf", seconds=1))
        self.complete(dict(kind="strength", name="Rücken A", reps=2))
        later, earlier = self.read()["history"]
        self.assertEqual(later["summary"][0]["previous"]["id"], first)
        self.assertEqual(earlier["entries"][0]["grams"], 0)
        self.assertEqual(earlier["entries"][1]["meters"], 0)

    def test_history_cursor_stable_across_new_entries_and_reset(self):
        ids = [self.complete(LIFT) for _ in range(workout.PAGE + 1)]
        page = self.read()
        self.complete(RIDE)
        self.fixture.f.login()
        tail = self.read(before=page["next"])
        self.assertEqual([x["id"] for x in page["history"] + tail["history"]], list(reversed(ids)))
        self.assertIsNone(tail["next"])
        self.assertEqual(tail["total"], len(ids) + 1)

    def test_entry_limit_and_replacement(self):
        self.log("start")
        for i in range(workout.MAX_ENTRIES):
            self.log("add", **LIFT)
        self.assertRaises(AppError, self.log, "add", **LIFT)
        self.log("edit", number=2, **RIDE)
        self.log("finish", confirmed=True)
        self.assertEqual(len(self.read()["history"][0]["entries"]), workout.MAX_ENTRIES)

    def test_private_data_stays_out_of_portal_audit_and_other_account(self):
        before = self.call()
        self.complete(dict(LIFT, name="Persönliche Testübung"))
        self.assertEqual(before, self.call())
        self.assertEqual(self.read(user="gast")["history"], [])
        self.assertNotIn("Persönliche Testübung",
                         json.dumps(self.fixture.call("state", user="admin"), ensure_ascii=False))
        self.assertEqual(self.fixture.f.scalar("SELECT COUNT(*) FROM audit WHERE detail LIKE '%Testübung%'"), 0)
        self.assertFalse(self.fixture.ops()["mail"])


if __name__ == "__main__":
    unittest.main()
