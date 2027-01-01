"""Kundentexte und Fehlerpositionen über die Studio-API mit Wegwerfdaten."""
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest

from app import studio
from app.common import AppError, TZ, berlin, today
from app.diagnostics import CODES, FIELDS
from app.server import Service


HEADER = "Name;E-Mail;Geburtstag;Vertreter\r\n"
ROW = '"Test; Mitglied";Gruppe+1@example.invalid;2000-02-29;\r\n'
SECRET = "PRIVATBEISPIEL"


class InputGuidance(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.service = Service(Path(tmp.name) / "probe.db")
        self.admin = self.service.request("", "login", {"login": "admin"})["session"]

    def call(self, operation, site="Nord", **data):
        return self.service.request(self.admin, operation, dict(data, _site=site))

    def check_error(self, operation, code, field, line=None, **data):
        with self.assertRaises(AppError) as caught:
            self.call("studio." + operation, **data)
        error = caught.exception
        self.assertEqual((error.code, error.field, error.line), (code, field, line))
        self.assertIn(error.code, CODES)
        self.assertIn(error.field, FIELDS)
        if line is not None:
            self.assertIn(f"Zeile {line} · ", str(error))
        self.assertNotIn(SECRET.casefold(), str(error).casefold())
        self.assertNotIn(SECRET.casefold(), str(vars(error)).casefold())
        return str(error)

    def test_member_fields_allow_shared_addresses_and_reject_bad_domains(self):
        original = dict(name="Muster", email="test+familie@beispiel.invalid")
        for field, value, code in [
                ("email", SECRET+"@.example.invalid", "MEMBER_EMAIL"),
                ("email", SECRET+"@b..invalid", "MEMBER_EMAIL"),
                ("email", SECRET+"@a_b.invalid", "MEMBER_EMAIL"),
                ("email", SECRET+"..mail@example.invalid", "MEMBER_EMAIL"),
                ("email", None, "MEMBER_EMAIL"),
                ("name", SECRET+"\x00", "MEMBER_NAME"),
                ("name", " ", "MEMBER_NAME"),
                ("guardian", SECRET*8, "MEMBER_GUARDIAN"),
                ("birth", False, "MEMBER_BIRTH"),
                ("birth", "2001-02-29", "MEMBER_BIRTH"),
                ("birth", str(berlin().date()+timedelta(days=1)), "MEMBER_BIRTH_FUTURE")]:
            with self.subTest(field=field, code=code):
                self.check_error("member", code, field, **dict(original, **{field:value}))
        first = self.call("studio.member", **original)
        second = self.call("studio.member", **dict(original, name="Andere Person"))
        self.assertNotEqual(first["id"], second["id"])

    def test_csv_points_to_physical_line_and_rolls_back(self):
        before = self.call("state")["members"]
        rows = "\ufeff"+HEADER+ROW+"\r\n"+SECRET+";ungültig;;\r\n"
        message = self.check_error("import", "MEMBER_EMAIL", "email", 4, csv=rows, commit="xx")
        self.assertIn("E-Mail", message)
        message = self.check_error("import", "MEMBER_BIRTH", "birth", 3,
                                   csv=HEADER+ROW+SECRET+";test@example.invalid;13.03.2005;")
        self.assertIn("JJJJ-MM-TT", message)
        self.assertEqual(self.call("state")["members"], before)

    def test_csv_structure_format_and_encoding(self):
        for raw, code, field, line in [
                (None, "CSV_EMPTY", "csv", None),
                (HEADER, "CSV_EMPTY", "csv", None),
                ("N\x00a\x00m\x00e\x00", "CSV_ENCODING", "csv", 1),
                (SECRET+",E-Mail\n", "CSV_HEADER", "csv", 1),
                (HEADER+SECRET+";a@b.c;", "CSV_COLUMNS", "csv", 2),
                (HEADER+SECRET+";a@b.c;;;", "CSV_COLUMNS", "csv", 2),
                (HEADER+ROW+SECRET+';a@b.c;;"offen\r\nweiter', "CSV_FORMAT", "csv", 3),
                (HEADER+SECRET+"\ufffd;a@b.c;;", "CSV_ENCODING", "name", 2),
                (HEADER+SECRET+";a@b.c;;\x00", "CSV_ENCODING", "guardian", 2),
                (HEADER+SECRET+";a@b.c;;"+"ü"*350000, "CSV_SIZE", "csv", None)]:
            with self.subTest(code=code, field=field):
                self.check_error("import", code, field, line, csv=raw)

    def test_csv_limit_includes_duplicates(self):
        raw = HEADER+ROW*2000
        preview = self.call("studio.import", csv=raw)
        self.assertEqual((preview["count"], preview["duplicates"]), (1, 1999))
        self.check_error("import", "CSV_ROW_LIMIT", "csv", 2002, csv=raw+ROW)

    def test_csv_confirm_and_retry_per_site(self):
        raw = "\ufeff"+HEADER+ROW
        checksum = self.call("studio.import", csv=raw)["checksum"]
        self.check_error("import", "CSV_CHANGED", "csv", csv=raw+ROW, commit=checksum)
        self.assertEqual(self.call("studio.import", csv=raw, commit=checksum)["count"], 1)
        self.check_error("import", "CSV_DUPLICATE", "csv", csv=raw, commit=checksum)
        imported = [m for m in self.call("state")["members"] if m["name"]=="Test; Mitglied"]
        self.assertEqual(len(imported), 1)
        self.assertEqual(imported[0]["email"], "gruppe+1@example.invalid")
        self.assertEqual(self.call("studio.import", "Sued", csv=raw)["count"], 1)

    def test_tariff_time_and_amount_errors_leave_catalog_unchanged(self):
        tariff = dict(name="Karte", price=1000, fee=0, kind="day", open_from="00:00", open_to="24:00")
        before = len(self.call("state")["tariffs"])
        for changes, code, field in [
                (dict(open_from="24:00"), "TARIFF_TIME", "open_from"),
                (dict(open_to="7:30"), "TARIFF_TIME", "open_to"),
                (dict(open_from=SECRET), "TARIFF_TIME", "open_from"),
                (dict(open_from="12:00", open_to="11:00"), "TARIFF_WINDOW", "open_to"),
                (dict(kind="u18", open_from="06:00"), "TARIFF_U18", "open_to"),
                (dict(kind="epassi", price=0, fee=200), "TARIFF_PARTNER", "fee"),
                (dict(price="0,10"), "INPUT_AMOUNT", "price"),
                (dict(fee=True), "INPUT_AMOUNT", "fee")]:
            with self.subTest(code=code, field=field):
                self.check_error("tariff", code, field, **dict(tariff, **changes))
        self.assertEqual(len(self.call("state")["tariffs"]), before)
        self.call("studio.tariff", **tariff)
        self.assertEqual(len(self.call("state")["tariffs"]), before+1)

    def test_course_time_errors_and_capacity(self):
        start = str(berlin().date()+timedelta(days=1))+"T11:00"
        course = dict(title="Training", coach="Kursleitung", kind="Kurs", capacity="12", starts=start)
        for raw in [SECRET, None, start+"+02:00", start+":59", start[:10]]:
            self.check_error("course", "COURSE_START", "starts", **dict(course, starts=raw))
        self.check_error("course", "COURSE_PAST", "starts", **dict(course, starts=today()+"T00:00"))
        for raw in [SECRET, 0, 501, True, 1.5, None]:
            self.check_error("course", "COURSE_CAPACITY", "capacity", **dict(course, capacity=raw))
        self.call("studio.course", **course)
        self.assertTrue(any(c["starts"]==start and c["capacity"]==12 for c in self.call("state")["courses"]))

    def test_course_rejects_nonexistent_and_ambiguous_wall_times(self):
        course = dict(title="Training", coach="Kursleitung", kind="Kurs", capacity=1)
        self.addCleanup(setattr, studio, "berlin", studio.berlin)
        studio.berlin = lambda: datetime(2026,1,1,tzinfo=TZ)
        for value in ["2026-03-29T02:30", "2026-10-25T02:30"]:
            self.check_error("course", "COURSE_DST", "starts", starts=value, **course)
        self.call("studio.course", starts="2026-03-29T03:00", **course)

    def test_invalid_identifiers_cannot_select_another_record(self):
        for value in [True, 1.2, SECRET, [], None]:
            self.check_error("book", "RECORD_ID", "id", id=value, member_id=1)
            for action, extra in (("book", dict(intent="book")), ("unbook", dict(intent="cancel", booking_id=1))):
                command = dict(id=1, member_id=1, revision=0, request_id="kurs-auswahl", **extra)
                for field in ("id", "member_id"):
                    self.check_error(action, "RECORD_ID", field, **{**command, field:value})
            self.check_error("contract", "RECORD_ID", "tariff_id", member_id=1, tariff_id=value)
            self.check_error("contract", "RECORD_ID", "member_id", member_id=value, tariff_id=1)
        self.check_error("user", "USER_LOGIN", "login", login=SECRET+"@", role="member")
        self.check_error("user", "USER_ROLE", "role", login="test", role=SECRET)
        self.check_error("user", "RECORD_ID", "member_id", login="test", role="member", member_id="-1")

    def test_contract_appointment_and_coupon_guidance(self):
        self.check_error("change", "PAUSE_END", "to", id=1, action="pause",
                         **{"from":str(berlin().date()+timedelta(days=2)), "to":today()})
        self.check_error("task", "INPUT_DATE", "due", title="Bitte prüfen", due=SECRET)
        self.check_error("lead", "INPUT_DATE", "day", name="Test", email="test@example.invalid", day=SECRET)
        self.check_error("coupon", "COUPON_VALUE", "amount", cents=0)
        self.check_error("coupon", "INPUT_DATE", "expires", cents=30, expires=SECRET)
