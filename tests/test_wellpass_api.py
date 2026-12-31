"""Vertragsproben mit künstlichen Nutzdaten und dem lokalen HTTP-Partner."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app import providers, providers_wire as wire
from app.wellpass_api import Client, Error


TEST_KEY = "test-key-not-a-credential"
ACCOUNT_ID = "1445faf4-0983-4fdb-8aad-9229d413ffb6"
PROFILE = dict(email="mitglied@example.invalid", firstName="Übung", lastName="Probe",
               dateOfBirth="2000-02-29", gender="NON_BINARY",
               membership=dict(membershipType="CORPORATE_FITNESS", membershipId="FIT-123",
                               startOfContract="2025-01-03", verificationTAN="001234567"))


def reply(profile=PROFILE):
    item = deepcopy(profile)
    item["accountId"] = ACCOUNT_ID
    item["membership"].pop("verificationTAN", None)
    item["membership"]["corporateFitness"] = {"startTimestamp": "2025-01-03T08:00:00Z"}
    return item


class WellpassAPI(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.responses = []
        self.client = Client(self.send, TEST_KEY)

    def send(self, method, path, headers, body):
        self.sent.append((method, path, headers, body))
        value = self.responses.pop(0)
        if isinstance(value, Exception):
            raise value
        return (*value, False)

    def test_registration_then_two_admissions_use_issued_id_and_no_control_routes(self):
        profile = deepcopy(PROFILE)
        self.responses.extend([(201, reply()), (200, {"firstAdmission": True}), (200, {"firstAdmission": False})])
        account = self.client.register(profile)
        self.assertEqual(profile, PROFILE)
        self.assertEqual(account, ACCOUNT_ID)
        self.assertIs(self.client.admission(account), True)
        self.assertIs(self.client.admission(account), False)
        headers = {"x-api-key": TEST_KEY}
        self.assertEqual(self.sent, [
            ("POST", "/api/v2/accounts", headers, PROFILE),
            ("POST", "/api/v2/accounts/" + ACCOUNT_ID + "/admissions", headers, None),
            ("POST", "/api/v2/accounts/" + ACCOUNT_ID + "/admissions", headers, None),
        ])
        self.assertNotIn(TEST_KEY, repr(self.client))

    def test_lookup_encodes_id_and_never_sends_profile_or_tan(self):
        profile = deepcopy(PROFILE)
        profile["membership"]["membershipId"] = "Prüfung 09"
        self.responses.append((200, reply(profile)))
        del profile["membership"]["verificationTAN"]
        self.assertEqual(self.client.lookup(profile), ACCOUNT_ID)
        self.assertEqual(self.sent, [
            ("GET", "/api/v2/accounts/membership/Pr%C3%BCfung%2009", {"x-api-key": TEST_KEY}, None)
        ])

    def test_identity_mismatch_or_missing_id_fails_closed(self):
        for field, value in (("accountId", ""), ("accountId", 1), ("accountId", "a/b"),
                             ("firstName", "Fremd"), ("lastName", None), ("email", "x@example.invalid"),
                             ("gender", "FEMALE"), ("dateOfBirth", "1999-02-28"), ("membership", None),
                             ("membership.membershipType", "BASIC"), ("membership.membershipId", "FIT-124"),
                             ("membership.startOfContract", "2026-01-03")):
            with self.subTest(field=field):
                item = reply()
                if "." in field:
                    item["membership"][field.split(".")[1]] = value
                else:
                    item[field] = value
                self.responses.extend([(201, item), (200, item)])
                for action in (self.client.register, self.client.lookup):
                    with self.assertRaises(Error) as exc:
                        action(PROFILE)
                    self.assertEqual(exc.exception.code, "invalidResponse")

    def test_bad_profile_including_non_ascii_tan_cannot_leave_client(self):
        for key, value in (("gender", "unknown"), ("lastName", "   "), ("email", "xx"), ("scope", "test"),
                           ("dateOfBirth", "2001-02-29"), ("membership", []),
                           ("membership.verificationTAN", "１２３４５６７８９"),
                           ("membership.verificationTAN", "12345678"), ("membership.verificationTAN", 123456789),
                           ("membership.startOfContract", "20250103"), ("membership.membershipType", "BASIC"),
                           ("membership.membershipId", "../x"), ("membership.scenario", "allowed")):
            profile = deepcopy(PROFILE)
            if "." in key:
                profile["membership"][key.split(".")[1]] = value
            else:
                profile[key] = value
            with self.subTest(key=key), self.assertRaises(Error):
                self.client.register(profile)
        self.assertEqual(self.sent, [])

    def test_invalid_key_or_account_id_refused_before_transport(self):
        for key in ("test\r\nheader: x", "ä", "", 0, " test", " ", "K"*1025):
            with self.subTest(key=key), self.assertRaises(Error):
                Client(self.send, key)
        for ref in (None, {}, "", ".", "..", "p%2Fq", "q#f", "p?q", "a/b", "a\\b", "p\nq", " a"):
            with self.subTest(ref=ref), self.assertRaises(Error):
                self.client.admission(ref)
        self.assertEqual(self.sent, [])

    def test_no_implicit_association_after_conflict_and_no_error_data_leak(self):
        for reason in ("membershipExists", "tanAssociatedWithAnotherAccount", "userEmailConflict",
                       "userEmailUsedByAnotherAccountConflict", "forbiddenAccountMerge"):
            self.responses.append((409, {"errorCode": reason, "message": PROFILE["email"],
                                         "metadata": {"accountId": ACCOUNT_ID}}))
            with self.subTest(reason=reason), self.assertRaises(Error) as exc:
                self.client.register(PROFILE)
            self.assertEqual((exc.exception.status, exc.exception.code), (409, reason))
            self.assertNotIn(PROFILE["email"], str(exc.exception))
            self.assertNotIn(ACCOUNT_ID, str(exc.exception))
        self.assertEqual(len(self.sent), 5)

    def test_only_documented_denials_are_classified(self):
        cases = {"corporateFitnessMembershipExpired": "denied", "corporateFitnessMembershipNotStarted": "denied",
                 "corporateFitnessGymNotInNetwork": "denied", "corporateFitnessGymNotInNetworkPlus1": "denied",
                 "admissionDeniedInAppCheckinRequired": "missing", "forbiddenAction": None,
                 "missingPermission": None}
        for code, denial in cases.items():
            self.responses.append((403, {"errorCode": code}))
            with self.subTest(code=code), self.assertRaises(Error) as exc:
                self.client.admission(ACCOUNT_ID)
            self.assertEqual((exc.exception.status, exc.exception.code, exc.exception.denial), (403, code, denial))

    def test_no_retry_after_transport_failure_or_unclear_result(self):
        self.responses.append(TimeoutError(TEST_KEY))
        with self.assertRaises(OSError) as exc:
            self.client.admission(ACCOUNT_ID)
        self.assertNotIn(TEST_KEY, str(exc.exception))
        self.assertEqual(len(self.sent), 1)
        for status, code in ((301, "unexpectedStatus"), (400, "badRequest"), (401, "unauthorized"),
                             (403, "forbidden"), (404, "notFound"), (429, "rateLimited"),
                             (500, "serverError"), (503, "serverError")):
            self.responses.append((status, {"errorCode": TEST_KEY, "firstAdmission": True}))
            with self.subTest(status=status), self.assertRaises(Error) as exc:
                self.client.admission(ACCOUNT_ID)
            self.assertEqual((exc.exception.status, exc.exception.code), (status, code))
            self.assertNotIn(TEST_KEY, str(exc.exception))
        self.assertEqual(len(self.sent), 9)

    def test_never_treat_non_boolean_or_conflicting_payload_as_permission(self):
        for payload in (None, [], {}, {"firstAdmission": 1}, {"firstAdmission": "false"},
                        {"firstAdmission": True, "errorCode": "denied"},
                        {"firstAdmission": False, "admitted": False}):
            self.responses.append((200, payload))
            with self.subTest(payload=payload), self.assertRaises(Error) as exc:
                self.client.admission(ACCOUNT_ID)
            self.assertEqual((exc.exception.status, exc.exception.code), (200, "invalidResponse"))

    def test_independent_http_partner_both_sites_only_consume_their_own_proof(self):
        with TemporaryDirectory() as tmp, closing(providers.Backend(Path(tmp)/"partner.sqlite3")) as backend:
            clients = {s: Client(backend._http, wire.credential(backend._key, s, "wellpass"))
                       for s in ("Nord", "Sued")}
            ids = {}
            for site, client in clients.items():
                profile = wire.registration(site, 6)
                ids[site] = client.register(profile)
                with self.assertRaises(Error) as exc:
                    client.register(profile)
                self.assertEqual(exc.exception.code, "membershipExists")
                with providers.use(backend, site):
                    providers.verify(dict(site=site, id=6, member_id=6, kind="wellpass"), "checkin", 77)
            for site, other in (("Nord", "Sued"), ("Sued", "Nord")):
                with self.assertRaises(Error) as exc:
                    clients[site].admission(ids[other])
                self.assertEqual(exc.exception.status, 404)
                self.assertIs(clients[site].admission(ids[site]), True)
                with self.assertRaises(Error) as exc:
                    clients[site].admission(ids[site])
                self.assertEqual(exc.exception.denial, "missing")
