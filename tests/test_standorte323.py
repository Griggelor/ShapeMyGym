"""Neutrale Ersteinrichtung, Standortwechsel und Schutz inkompatibler Bestände."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest

from app import db, settings322
from app.common import AppError, SITES
from app.server import Service


class Studios(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "Studio Test ü.sqlite3"
        self.labels = {"Nord": "Halle 1", "Sued": "Training & Kurse"}
        self.standard = {"Nord": "Studio Nord", "Sued": "Studio Süd"}
        self.password = secrets.token_urlsafe(24)

    def start(self, demo=False):
        self.service = Service(self.path, demo=demo)
        return self.service.request

    def setup(self, **data):
        auth = self.service.request("", "setup", dict(password=self.password, **data))
        return auth["session"]

    def profile(self, token, site, label, request_id="standort-auftrag-323"):
        return self.service.request(token, "studio.profileSet", dict(
            _site=site, confirmed=True, request_id=request_id, revision=0,
            profile=dict(settings322.defaults(site), label=label)))

    def test_demo_and_empty_manager_have_the_same_default_names(self):
        for demo in (False, True):
            with self.subTest(demo=demo):
                self.path = self.root / ("demo.sqlite3" if demo else "leer.sqlite3")
                req = self.start(demo)
                info = req("", "info", {})
                self.assertEqual(info["siteLabels"], self.standard)
                self.assertEqual(info["siteLabelMax"], settings322.RULES["label"]["maximum"])
                token = req("", "login", {"login":"admin"})["session"] if demo else self.setup()
                for site in SITES:
                    state = req(token, "state", dict(_site=site))
                    self.assertEqual(state["sites"], list(SITES))
                    self.assertEqual(state["siteLabels"], self.standard)
                    self.assertEqual(state["brand"]["name"], "ShapeMyGym")
                    self.assertEqual(state["brand"]["label"], self.standard[site])
                    self.assertEqual(state["facility"]["revision"], 0)

    def test_custom_labels_persist_without_changing_site_keys(self):
        req = self.start()
        self.setup(siteLabels=self.labels)
        req = self.start()
        self.assertEqual(req("", "info", {})["siteLabels"], self.labels)
        token = req("", "login", dict(login="admin", password=self.password))["session"]
        board = req(token, "leitung.board", dict(_site="Nord"))
        self.assertEqual({row["site"]:row["label"] for row in board["sites"]}, self.labels)
        for site in SITES:
            state = req(token, "state", dict(_site=site))
            self.assertEqual(state["brand"]["label"], self.labels[site])
            self.assertEqual(state["siteLabels"], self.labels)
            self.assertEqual({t["site"] for t in state["tariffs"]}, {site})
            catalog = req(token, "studio.profileCatalog", dict(_site=site))
            self.assertEqual(catalog["revision"], 1)
            self.assertEqual(catalog["history"][0]["profile"]["label"], self.standard[site])
            self.assertEqual(catalog["fields"][0]["value"], self.labels[site])
        with closing(db.connect(self.path)) as conn:
            settings322.verify_history(conn)
            self.assertFalse(conn.execute("SELECT COUNT(*) FROM members").fetchone()[0])

    def test_reject_foreign_profile_before_opening_for_writes(self):
        from app import storage3223 as store
        self.start()
        self.setup(siteLabels=self.labels)
        original=self.path.read_bytes()
        for key in (store.profile("Nord"),store.prefix(store.PROFILE_LOG,"Nord")+"0000000000000000"):
            with self.subTest(key=key):
                self.path.write_bytes(original)
                with closing(db.connect(self.path)) as conn:
                    changed=conn.execute("UPDATE meta SET value=replace(value,?,?) WHERE key=?",
                                         (settings322.FORMAT,"fremd.standort/1",key)).rowcount
                    self.assertEqual(changed,1)
                before=self.path.read_bytes()
                with self.assertRaises(AppError) as error:
                    self.start()
                self.assertEqual(error.exception.code, "START_VERSION")
                self.assertEqual(self.path.read_bytes(),before)
                self.assertFalse(Path(str(self.path)+"-wal").exists())

    def test_invalid_history_releases_read_lock_while_handling_error(self):
        from app import storage3223 as store
        self.start()
        self.setup(siteLabels=self.labels)
        key = store.prefix(store.PROFILE_LOG, "Nord") + "0000000000000000"
        with closing(db.connect(self.path)) as conn:
            # Im DELETE-Modus verhindert ein offener Lesecursor auch unter Linux
            # die exklusive Sperre einer zweiten Verbindung.
            self.assertEqual(conn.execute("PRAGMA journal_mode=DELETE").fetchone()[0], "delete")
            changed = conn.execute("UPDATE meta SET value='{}' WHERE key=?", (key,)).rowcount
            self.assertEqual(changed, 1)
            try:
                settings322.verify_history(conn)
            except AppError:
                with closing(sqlite3.connect(self.path, timeout=0)) as writer:
                    writer.execute("BEGIN EXCLUSIVE")
                    writer.rollback()
            else:
                self.fail("Ungültiger Profilverlauf wurde akzeptiert.")

    def test_unchanged_name_does_not_create_new_history(self):
        req = self.start()
        token = self.setup(siteLabels=dict(self.standard, Sued="Trainingsraum"))
        for site, count in (("Nord",0),("Sued",1)):
            self.assertEqual(req(token, "studio.profileRead", dict(_site=site))["revision"], count)

    def test_failed_setup_does_not_create_profiles_or_admin(self):
        req = self.start()
        for bad in (None, [], {}, {"Nord":"Erster"}, dict(self.labels, Dritter="Neu"),
                    dict(self.labels, Sued=0), dict(self.labels, Sued=""), dict(self.labels, Sued="X"*41),
                    dict(self.labels, Nord="Sued"), dict(self.labels, Sued="HALLE   1"),
                    dict(self.labels, Sued="<Test>")):
            with self.subTest(bad=bad), self.assertRaises(AppError):
                self.setup(siteLabels=bad)
        with self.assertRaises(AppError):
            req("", "setup", dict(password="kurz", siteLabels=self.labels))
        info = req("", "info", {})
        self.assertTrue(info["fresh"])
        self.assertEqual(info["siteLabels"], self.standard)
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM audit").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM meta WHERE key LIKE 'settings322.%'").fetchone()[0], 0)

    def test_repeated_setup_is_not_a_rename(self):
        req = self.start()
        self.setup(siteLabels=self.labels)
        with self.assertRaises(AppError):
            self.setup(siteLabels=self.standard)
        self.assertEqual(req("", "info", {})["siteLabels"], self.labels)

    def test_registration_receives_public_names_only(self):
        req = self.start()
        token = self.setup(siteLabels=self.labels)
        brand = req(token, "studio.brandRead", dict(_site="Nord"))
        private = {k:v for k,v in brand.items() if k not in ("label","revision")}
        private["operator"] = "Musterbetrieb"
        req(token, "studio.brandSet", dict(_site="Nord", confirmed=True, profile=private,
                                           revision=0, request_id="test-auftritt-323"))
        info = req("", "info", {})
        self.assertEqual(info["siteLabels"], self.labels)
        self.assertNotIn("Musterbetrieb", str(info))
        self.assertNotIn("profile", str(info))
        member = req("", "register", dict(login="konto", site="Sued", name="Test Person",
                     birth="1991-04-04", email="test@example.invalid", password=self.password, consent="yes"))
        state = req(member["session"], "state", dict(_site="Sued"))
        self.assertEqual(state["siteLabels"], {"Sued":self.labels["Sued"]})
        home = req(member["session"], "member.home", dict(_site="Sued", version=1))
        self.assertEqual(home["brand"]["label"], self.labels["Sued"])

    def test_site_limited_admin_and_service_receive_one_label(self):
        req = self.start(demo=True)
        with closing(db.connect(self.path)) as conn:
            conn.execute("UPDATE users SET site='Sued' WHERE login='admin'")
        for login,site in (("admin","Sued"), ("service","Nord"), ("team2","Sued")):
            token = req("", "login", dict(login=login))["session"]
            state = req(token, "state", dict(_site=site))
            self.assertEqual(state["sites"], [site])
            self.assertEqual(state["siteLabels"], {site:self.standard[site]})

    def test_same_name_rejected_on_parallel_rename(self):
        req = self.start()
        token = self.setup()
        def change(site):
            try:
                self.profile(token,site,"Kursstudio")
                return True
            except AppError:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(change,SITES))
        self.assertEqual(sum(result),1)
        winner = SITES[result.index(True)]
        self.assertTrue(self.profile(token,winner,"Kursstudio")["repeat"])
        names = req("", "info", {})["siteLabels"]
        self.assertEqual(names[winner], "Kursstudio")
        self.assertEqual(len(set(names.values())), 2)

    def test_existing_database_with_unknown_site_remains_unchanged(self):
        for i,statement in enumerate((
            "UPDATE tariffs SET site='Fremd' WHERE site='Nord'",
            "UPDATE users SET site='Archiv' WHERE login='team2'",
            "UPDATE members SET site='Unbekannt' WHERE id=1",
            "UPDATE ai_config SET site='Unbekannt' WHERE site='Sued'",
            "INSERT INTO access_proofs(used) VALUES(0)",
            "INSERT INTO access_proofs(used) VALUES(NULL)",
            "INSERT INTO access_proofs(site,used) VALUES('Archiv',1)",
            "INSERT INTO ai_keys(active) VALUES(1)",
            "INSERT INTO ai_cases(status) VALUES('pending')",
            "INSERT INTO ai_keys(site,active) VALUES('Unbekannt',0)",
            "INSERT INTO ai_cases(site,status) VALUES('Unbekannt','expired')",
            "INSERT INTO meta VALUES('settings322.facility.Fremd.00001','{}')",
            "INSERT INTO meta VALUES('ops.v1.Fremd.task319.4','{}')",
            "INSERT INTO meta VALUES('facility.1.Fremd','{}')",
            "INSERT INTO meta VALUES('brand.1.Fremd','{}')",
        )):
            with self.subTest(statement=statement):
                self.path = self.root / f"Bestand {i}.sqlite3"
                self.start(demo=True)
                with closing(db.connect(self.path)) as conn:
                    conn.execute("PRAGMA journal_mode=DELETE")
                    conn.execute(statement)
                original = self.path.read_bytes()
                entries = sorted(self.root.iterdir())
                with self.assertRaises(AppError) as err:
                    self.start(demo=True)
                self.assertEqual(err.exception.code,"START_VERSION")
                self.assertIn("Standortkennungen", str(err.exception))
                self.assertEqual(self.path.read_bytes(),original)
                self.assertEqual(sorted(self.root.iterdir()),entries)

    def test_disabled_historical_proof_after_restore(self):
        self.start()
        with closing(db.connect(self.path)) as conn:
            conn.execute("INSERT INTO access_proofs(used) VALUES(1)")
        self.start()
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM access_proofs WHERE site IS NULL AND used=1").fetchone()[0],1)

    def test_site_change_in_open_wal_is_also_detected(self):
        self.start()
        with closing(db.connect(self.path)) as conn:
            conn.execute("UPDATE tariffs SET site='Archiv' WHERE site='Sued'")
            with self.assertRaises(AppError) as err:
                self.start()
            self.assertEqual(err.exception.code,"START_VERSION")
            self.assertTrue(conn.execute("SELECT 1 FROM tariffs WHERE site='Archiv'").fetchone())
