"""Abnahme der Studiohilfe im lokalen Manager mit Wegwerfbestand und Testkonten."""
import unittest

from app.common import AppError
from tests import test_member38


class StudioHilfe(unittest.TestCase):
    def setUp(self):
        self.member = test_member38.Members()
        self.addCleanup(self.member.doCleanups)
        self.member.setUp()
        self.manager = self.member.f

    def send(self, topic, subject, body, **kw):
        return self.member.app("message", topic=topic, subject=subject, body=body, **kw)

    def test_entrance_report_creates_neither_ticket_nor_door_event(self):
        def state():
            return (self.manager.scalar("SELECT COUNT(*) FROM access_tickets"),
                    self.manager.scalar("SELECT COUNT(*) FROM access_events"),
                    self.manager.scalar("SELECT COUNT(*) FROM access_proofs"),
                    self.member.app()["passes"])
        before = state()
        self.send("other", "Hilfe am Eingang", "Die Tür bleibt geschlossen.")
        item, = self.member.ops()["mail"]
        self.assertEqual((item["category"], item["state"]), ("other", "new"))
        self.assertEqual(state(), before)

    def test_machine_report_is_independent_from_technical_state(self):
        self.manager.device(status="ok")
        before = self.member.ops()["devices"]
        mid = self.send("device", "Gerätemeldung · Laufband 1", "Das Gerät ruckelt.")["id"]
        self.assertEqual(self.member.ops()["devices"], before)
        self.member.triage(mid)
        self.assertEqual(self.member.ops()["devices"], before)
        self.assertEqual(self.member.app("inbox",id=mid)["items"][0]["state"],"assigned")

    def test_room_request_at_second_site_stays_local(self):
        session = self.manager.app.request("", "register", dict(
            site="Sued", login="studiohilfe-team2", name="Ari Beispiel",
            email="hilfe313@example.invalid", password="Nur Testkonto 313",
            birth="1991-10-12", consent="yes"))["session"]
        self.manager.users["ari"] = session
        self.send("complaint", "Hinweis zum Studio · Umkleide", "Ein Schließfach klemmt.",
                  user="ari",location="Sued")
        mail, = self.member.ops(site="Sued")["mail"]
        self.assertEqual(mail["category"],"complaint")
        self.assertFalse(self.member.ops()["mail"])
        self.assertFalse(self.member.app()["mailbox"]["items"])
        self.assertRaises(AppError,self.member.app,"inbox",id=mail["id"])

    def test_message_cannot_be_extended_with_access_or_maintenance_commands(self):
        for extra in (dict(door="open"),dict(member_id=1),dict(ticket="nur-test"),
                      dict(status="broken"),dict(release=True)):
            with self.subTest(field=tuple(extra)), self.assertRaises(AppError):
                self.send("other","Hilfe am Eingang","Bitte prüfen.",**extra)
        self.assertEqual(self.member.ops()["mailTotal"], 0)

    def test_same_submission_after_restart_and_independent_second_report(self):
        message = ("other","Hilfe am Eingang","Der Leser reagiert nicht.\nProbe-Lesegerät-313")
        rid = "hilfe-wiederholung-313"
        first = self.send(*message,request_id=rid)
        self.manager.login()
        self.assertEqual(self.send(*message,request_id=rid),dict(first,duplicate=True))
        self.assertNotEqual(first["id"],self.send(*message)["id"])
        self.assertEqual(self.member.ops()["mailTotal"],2)
        self.assertEqual(self.manager.scalar(
            "SELECT COUNT(*) FROM audit WHERE detail LIKE '%Probe-Lesegerät-313%'"),0)
