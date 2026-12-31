"""Standortrechte, konkurrierende Instanzen und unterbrochene Übernahmen."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import shutil
import tempfile
import threading
import unittest
from tests.ersatz import substitute

from app.common import AppError, SITES
from app.errors import SessionExpired
from app.verbund329 import Coordinator, Node, existing


class TestVerbund(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.c = Coordinator(Path(tmp.name) / "Neuer Bestand")
        self.first = self.c.initialize()
        self.a, self.b = Node(self.c), Node(self.c)
        self.path = self.c.file(self.first.name)

    def rejected(self, function, *args, status=503, **kwargs):
        with self.assertRaises(AppError) as err:
            function(*args, **kwargs)
        self.assertEqual(err.exception.status, status)

    def concurrent(self, function):
        gate = threading.Barrier(2, timeout=30)

        def compete(node):
            gate.wait()
            try:
                return function(node)
            except AppError as exc:
                return exc.status

        with ThreadPoolExecutor(2) as pool:
            return list(pool.map(compete, (self.a, self.b)))

    def test_entzug_ueber_beide_dienste(self):
        for i, site in enumerate(SITES):
            login = f"labor{i*10+1}"
            auth = self.a.request("", "login", {"login":login})["session"]
            body = dict(_site=site, version=1)
            self.b.request(auth, "member.home", body)
            self.rejected(self.b.request, auth, "member.home", dict(body, _site=SITES[1-i]), status=403)
            self.rejected(self.b.request, auth, "finance.daily", {"_site":site}, status=403)
            self.b.request(auth, "logout", {})
            self.assertRaises(SessionExpired, self.a.request, auth, "member.home", body)
            auth = self.a.request("", "login", {"login":login})["session"]
            with closing(existing(self.path)) as conn:
                conn.execute("UPDATE users SET version=version+1 WHERE login=?", (login,))
            for node in (self.a, self.b):
                self.assertRaises(SessionExpired, node.request, auth, "member.home", body)

    def test_ein_platz_zwei_verschiedene_mitglieder(self):
        for i, site in enumerate(SITES):
            logins = {n:n.request("", "login", {"login":f"labor{i*10+j}"})["session"]
                      for j, n in enumerate((self.a, self.b), 1)}
            course = self.a.request(logins[self.a], "member.home", dict(_site=site, version=1))["courses"][0]
            args = dict(_site=site, version=1, id=course["id"], intent="book",
                        revision=course["revision"], request_id="parallel-1")
            results = self.concurrent(lambda n: n.request(logins[n], "member.booking", args))
            self.assertEqual(results.count(400), 1)
            self.assertEqual(sum(type(r) is dict and r.get("intent") == "book" for r in results), 1)
            with closing(existing(self.path)) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM bookings WHERE site=?", (site,)).fetchone()[0], 1)

    def test_gleiche_quittung_bei_paralleler_wiederholung(self):
        for i, site in enumerate(SITES):
            login = self.b.request("", "login", dict(login=f"labor{i*10+1}"))["session"]
            course = self.a.request(login, "member.home", dict(_site=site, version=1))["courses"][0]
            args = dict(_site=site, version=1, id=course["id"], intent="book",
                        revision=course["revision"], request_id="parallel-1")
            results = self.concurrent(lambda n: n.request(login, "member.booking", args))
            self.assertEqual(sum(r.pop("duplicate", False) for r in results), 1)
            self.assertEqual(*results)
            self.rejected(self.a.request, login, "member.booking", dict(args, intent="cancel"), status=400)

    def test_eintritt_ist_pro_standort_eindeutig(self):
        admin = self.a.request("", "login", {"login":"admin"})["session"]
        for i, site in enumerate(SITES):
            member = self.b.request("", "login", {"login":f"labor{i*10+1}"})["session"]
            body = dict(_site=site, contract=i*10+1, event="eingang-01")
            self.rejected(self.b.request, member, "labor.eintritt", body, status=403)
            self.rejected(self.b.request, admin, "labor.eintritt", dict(body, _site=SITES[1-i]), status=400)
            results = self.concurrent(lambda n: n.request(admin, "labor.eintritt", body))
            self.assertEqual(sum(r.pop("duplicate") for r in results), 1)
            self.assertEqual(*results)
            self.assertEqual(results[0]["decision"], "granted")
            self.rejected(self.b.request, admin, "labor.eintritt", dict(body, event=""), status=400)
            self.rejected(self.b.request, admin, "labor.eintritt", dict(body, scenario="normal"), status=400)
            self.rejected(self.b.request, admin, "access.issue", body, status=403)

    def test_genau_eine_uebernahme_und_keine_alten_schreiber(self):
        plan = self.c.prepare(self.first)
        self.rejected(Node, self.c)
        self.rejected(self.a.request, "", "info", {})
        results = self.concurrent(lambda n: Coordinator(n.coordinator.root).finish(plan))
        self.assertCountEqual(results, [self.c.current(), 503])
        self.assertEqual(self.c.current().generation, 2)
        self.rejected(self.c.prepare, self.first)
        for node in self.a, self.b:
            self.rejected(node.request, "", "login", {"login":"admin"})
        self.assertEqual(Node(self.c).request("", "info", {})["mode"], "demo")

    def test_fremdes_anwendungskennzeichen_laesst_entscheidung_offen(self):
        plan = self.c.prepare(self.first)
        with closing(existing(self.c.file(plan.target))) as conn:
            conn.execute("PRAGMA application_id=42")
        self.rejected(self.c.finish, plan)
        self.assertEqual(self.c.pending(), plan)
        self.c.finish(plan, restore_source=True)
        self.assertEqual(Node(self.c).request("", "info", {})["mode"], "demo")

    def test_alte_datei_am_neuen_pfad_keine_erneute_verarbeitung(self):
        new = self.c.finish(self.c.prepare(self.first))
        current = Node(self.c)
        admin = current.request("", "login", {"login":"admin"})["session"]
        for site in SITES:
            self.assertTrue(current.request(admin, "finance.daily", {"_site":site})["executed"])
        shutil.copyfile(self.path, self.c.file(new.name))
        self.rejected(Node, self.c)
        self.rejected(current.request, admin, "finance.daily", {"_site":SITES[0]})
        self.rejected(self.c.prepare, new)

    def test_geaenderte_kopie_sperrt_bis_zum_geprueften_rueckweg(self):
        plan = self.c.prepare(self.first)
        with closing(existing(self.c.file(plan.target))) as conn:
            conn.execute("UPDATE fin_invoices SET amount=amount+1")
        self.rejected(self.c.finish, plan)
        self.assertEqual(plan, self.c.pending())
        restored = self.c.finish(plan, restore_source=True)
        self.assertEqual(restored.name, self.first.name)
        self.assertEqual(restored.generation, 2)
        self.rejected(self.b.request, "", "info", {})
        self.rejected(self.c.finish, plan)
        Node(self.c)

    def test_abbruch_waehrend_kopierpruefung(self):
        from app import verbund329
        original = verbund329._digest

        def fail_on_copy(conn, installation, name):
            if Path(conn.execute("PRAGMA database_list").fetchone()[2]) != self.path:
                raise OSError("Datenträger voll")
            return original(conn, installation, name)

        with substitute(verbund329, "_digest", fail_on_copy):
            self.assertRaises(OSError, self.c.prepare, self.first)
        self.assertEqual(self.c.current(), self.first)
        self.assertEqual(set(self.c.root.glob("*.sqlite3")), {self.path, self.c.path})
        self.assertEqual(self.a.request("", "info", {})["mode"], "demo")
        self.c.finish(self.c.prepare(self.first))

    def test_fehlende_kopie_und_veraenderte_quelle(self):
        plan = self.c.prepare(self.first)
        target = self.c.file(plan.target)
        target.unlink()
        with closing(existing(self.path)) as conn:
            conn.execute("UPDATE fin_invoices SET amount=amount+1")
        self.rejected(self.c.finish, plan)
        self.rejected(self.c.finish, plan, restore_source=True)
        self.rejected(self.c.current)
        self.assertFalse(target.exists())

    def test_andere_installation_und_fehlende_steuerung(self):
        self.assertRaises(FileExistsError, self.c.initialize)
        with closing(existing(self.path)) as conn:
            conn.execute("UPDATE meta SET value='andere' WHERE key='verbund329'")
        self.rejected(self.a.request, "", "info", {})
        self.rejected(self.c.prepare, self.first)
        self.c.path.unlink()
        self.rejected(self.b.request, "", "info", {})
        self.assertFalse(self.c.path.exists())
