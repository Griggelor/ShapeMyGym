"""Nachführung fehlender Aufträge, Abbruch, Konflikte und Übergabe einer Schreibgeneration."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import tempfile
import threading
import unittest

from app import kontrolljournal330 as journal
from app.common import AppError, SITES, sim_time
from app.errors import SessionExpired
from scripts import journalprobe330 as probe
from tests.ersatz import substitute


def simultaneous(actions):
    barrier = threading.Barrier(len(actions), timeout=20)

    def perform(action):
        barrier.wait()
        with sim_time(probe.START):
            try:
                return action()
            except AppError as error:
                return error.status

    with ThreadPoolExecutor(len(actions)) as pool:
        return list(pool.map(perform, actions))


class Auftraege(unittest.TestCase):
    def setUp(self):
        self.enterContext(sim_time(probe.START))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path, self.log = probe.paths(self.root)
        self.a = journal.create(self.path, self.log)
        self.b = journal.Manager(self.path, self.log)

    def test_schreiben_nur_mit_passender_rolle_und_zuordnung(self):
        for i, site in enumerate(SITES):
            member = self.a.request("", "login", {"login":"journal"+str(i)})["session"]
            _, pay, args = probe.order(site, "beitrag")
            with self.assertRaises(AppError):
                self.a.request(member, pay, args)
            _, book, body = probe.order(site, "kurs")
            with self.assertRaises(AppError):
                self.a.request(member, book, dict(body, _site=SITES[1-i]))
            with self.assertRaises(SessionExpired):
                self.b.request(member, book, body)
            for op, data in [("access.scan", {}), ("finance.pay", dict(args, method="sepa")),
                             (book, dict(body, unknown=1))]:
                with self.assertRaises(AppError):
                    self.a.request(member, op, data)
        self.assertEqual(self.a.seal()["position"], 0)

    def test_parallele_identische_auftraege_und_abweichender_inhalt(self):
        for site in SITES:
            actions = [lambda m=m:probe.submit(m, site, "beitrag") for m in (self.a,self.b)]
            results = simultaneous(actions)
            self.assertCountEqual([r.pop("duplicate") for r in results], [False, True])
            self.assertEqual(*results)
            _, op, body = probe.order(site, "beitrag")
            session = self.b.request("", "login", {"login":"admin"})["session"]
            with self.assertRaises(AppError) as error:
                self.b.request(session, op, dict(body, amount=100))
            self.assertEqual(error.exception.status, 409)
        self.assertEqual(self.a.seal()["position"], 2)

    def test_identische_ortsgebundene_referenz_und_json_feldfolge(self):
        auth = self.a.request("", "login", {"login":"admin"})["session"]
        for site in SITES:
            _, op, body = probe.order(site, "beitrag")
            body["request_id"] = "standort-intern-01"
            first = self.a.request(auth, op, body)
            repeat = self.a.request(auth, op, dict(reversed(list(body.items()))))
            self.assertFalse(first["duplicate"])
            self.assertTrue(repeat["duplicate"])
            self.assertEqual(first["receipt"], repeat["receipt"])
        self.assertEqual(self.a.seal()["position"], 2)

    def test_fehlender_kontrollspeicher_sperrt_vor_der_aenderung(self):
        auth = self.a.request("", "login", {"login":"journal0"})["session"]
        _, op, body = probe.order("Nord", "kurs")
        old = self.log.rename(self.log.with_suffix(".offline"))
        with self.assertRaises(AppError) as error:
            self.a.request(auth, op, body)
        self.assertEqual(error.exception.status, 503)
        self.assertFalse(self.log.exists())
        with closing(journal.existing(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0], 0)
        old.rename(self.log)
        self.assertFalse(self.a.request(auth, op, body)["duplicate"])

    def test_sperre_der_altinstanz_und_wiederanlauf_ohne_neuen_auftrag(self):
        probe.submit(self.a, "Nord", "kurs")
        receipt = self.b.seal()
        self.assertEqual(journal.Manager.pending(self.path,self.log), receipt)
        with self.assertRaises(AppError):
            self.a.request("", "info", {})
        with self.assertRaises(AppError):
            journal.Manager(self.path, self.log)
        with self.assertRaises(AppError):
            journal.Manager.takeover(self.path,self.log,receipt)

    def test_externe_aenderung_ohne_journal_wird_nicht_ueberschrieben(self):
        with closing(journal.existing(self.path)) as conn:
            conn.execute("UPDATE fin_invoices SET amount=amount+1 WHERE id=2")
        with self.assertRaises(AppError):
            self.a.request("", "login", {"login":"admin"})
        with closing(journal.existing(self.log)) as log:
            self.assertEqual(journal._header(log)["position"], 0)

    def test_neuanlage_ueberschreibt_nichts(self):
        old = self.path.read_bytes(), self.log.read_bytes()
        with self.assertRaises(AppError):
            journal.create(self.path,self.log)
        self.assertEqual((self.path.read_bytes(),self.log.read_bytes()),old)


class Wechsel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = probe.produce()

    def setUp(self):
        self.enterContext(sim_time(probe.RESTORE))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path, self.log, self.ticket = probe.stage(self.root, self.packet)

    def test_uebergabestand_lesen_holt_keine_aenderungen_nach(self):
        with self.assertRaises(AppError) as rejected:
            journal.Manager.pending(self.path, self.log)
        self.assertEqual(rejected.exception.status, 503)
        self.assertEqual(journal.Manager.takeover(self.path, self.log, self.ticket)["recovered"], 6)

    def test_zeitumstellung_und_uebernahme_nach_kursende(self):
        result = probe.consume(self.packet)
        self.assertEqual((result["previous"], result["recovered"], result["current"]), (2,6,8))
        self.assertEqual((result["testzahlungen_cent"], result["wiederholungen"]), (8980,8))

    def test_kein_rueckspiel_bei_luecke_oder_geaenderter_quittung(self):
        for query in ("DELETE FROM events WHERE seq=4", "DELETE FROM events WHERE seq=8",
                      "UPDATE events SET chain='a' WHERE seq=7",
                      "UPDATE events SET rid='anderer-auftrag' WHERE seq=1"):
            with self.subTest(query=query), tempfile.TemporaryDirectory() as root:
                path, log, ticket = probe.stage(root, self.packet)
                with closing(journal.existing(log)) as stream:
                    stream.execute(query)
                with self.assertRaises(AppError):
                    journal.Manager.takeover(path,log,ticket)
                with closing(journal.existing(path)) as data:
                    self.assertEqual(journal._identity(data)[2],2)
                    self.assertFalse(data.execute("SELECT 1 FROM bookings").fetchone())

    def test_two_targets_one_authoritative_log(self):
        with tempfile.TemporaryDirectory() as root:
            other, _, _ = probe.stage(root, self.packet)
            results = simultaneous([lambda p=p:journal.Manager.takeover(p,self.log,self.ticket)
                                    for p in (self.path,other)])
            self.assertEqual(results.count(503),1)
            self.assertEqual(sum(type(r) is dict and r["recovered"] == 6 for r in results),1)
            winner, loser = (self.path,other) if results[1]==503 else (other,self.path)
            with self.assertRaises(AppError):
                journal.Manager(loser,self.log)
            self.assertEqual(journal.Manager(winner,self.log).seal()["position"],8)

    def test_abweichender_uebergabestand_und_veralteter_zielstand(self):
        for key in ("position","lab","generation","chain"):
            with self.assertRaises(AppError):
                journal.Manager.takeover(self.path,self.log,dict(self.ticket, **{key:None}))
        with closing(journal.existing(self.path)) as data:
            data.execute("UPDATE meta SET value='7' WHERE key=?", (journal.POSITION,))
        with self.assertRaises(AppError):
            journal.Manager.takeover(self.path,self.log,self.ticket)

    def test_abbruch_waehrend_der_nachfuehrung_ist_atomisch(self):
        original = journal.Manager.execute

        def fail(self, data, auth, op, body):
            if op=="finance.pay" and body["_site"]=="Sued":
                raise OSError("Abbruch")
            return original(self,data,auth,op,body)

        with substitute(journal.Manager,"execute",fail),self.assertRaises(OSError):
            journal.Manager.takeover(self.path,self.log,self.ticket)
        with closing(journal.existing(self.path)) as data:
            self.assertEqual(journal._identity(data)[2],2)
            self.assertFalse(data.execute("SELECT 1 FROM bookings").fetchone())
        result = journal.Manager.takeover(self.path,self.log,self.ticket)
        self.assertEqual(result["recovered"],6)

    def test_abweichender_pfadname_fuer_denselben_bestand(self):
        with tempfile.TemporaryDirectory() as root, sim_time(probe.START):
            path, log = probe.paths(root)
            journal.create(path, log)
            alias = Path(root) / "Quelle" / ".."
            probe.crash(alias, "nach")
            with closing(journal.existing(log)) as control, closing(journal.existing(path)) as data:
                self.assertEqual(control.execute("SELECT COUNT(*) FROM events").fetchone()[0], 1)
                self.assertEqual(data.execute("SELECT COUNT(*) FROM bookings").fetchone()[0], 0)

    def test_komplette_wiederholung_nach_hartem_prozessende(self):
        probe.interrupted()
        probe.interrupted_takeover(self.packet)
