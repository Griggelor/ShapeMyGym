"""Entscheidung über getrennte, zunächst gleichwertige Kopien einer gesperrten Übergabe."""
from contextlib import closing,contextmanager
from pathlib import Path
import secrets
import shutil
import tempfile
import unittest

from app import kontrolljournal330 as journal
from app.common import AppError,SITES,sim_time
from scripts import journalprobe330 as probe,journalwahl337 as election
from tests.ersatz import environment,substitute


class Selection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet=probe.produce()

    def setUp(self):
        self.enterContext(sim_time(probe.RESTORE))
        self.base=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.store=self.base/"wahl.sqlite3"
        self.control=election.Decision(self.store)
        self.first=self.copy("A")
        self.ticket=self.first.ticket
        self.control.initialize("admin",self.ticket)

    def copy(self, name):
        folder=self.base/name
        folder.mkdir()
        return election.Target(self.control,secrets.token_hex(16),*probe.stage(folder,self.packet))

    def test_equal_but_independent_journals(self):
        result=election.run()
        self.assertEqual((result["aktiviert"],result["gesperrt"],result["quittungen"]),(1,1,10))

    def test_preparation_does_not_change_state(self):
        self.assertEqual(self.first.prepare(),6)
        with closing(journal.existing(self.first.path)) as conn:
            self.assertEqual(journal._identity(conn)[2],2)
        with self.control.lock(self.ticket) as (_,row):
            self.assertEqual(row,(None,None,8,self.ticket["chain"]))
        self.assertEqual(self.first._head()["sealed"],1)

    def test_authority_lost_or_closed(self):
        self.first.activate("admin")
        moved=self.store.with_suffix(".offline")
        self.store.rename(moved)
        with self.assertRaises(AppError):
            self.first.request("","info",{})
        self.assertFalse(self.store.exists())
        moved.rename(self.store)
        self.control.close("admin",self.ticket)
        for action in (lambda:self.first.request("","info",{}),lambda:self.first.activate("admin"),
                       lambda:self.control.reserve(self.ticket,self.first.identity)):
            with self.assertRaises(AppError):
                action()
        with self.assertRaises(FileExistsError):
            self.control.initialize("admin",self.ticket)

    def test_admin_and_strict_ticket(self):
        with self.assertRaises(AppError):
            self.first.activate("service")
        with self.assertRaises(AppError):
            self.control.close("service",self.ticket)
        for values in (dict(generation=True),dict(generation=2),dict(position=7),dict(position=8.0),
                       dict(chain="1"*64),dict(lab="2"*32),dict(extra=0)):
            with self.subTest(field=next(iter(values))), self.assertRaises(AppError):
                self.control.reserve(dict(self.ticket,**values),self.first.identity)
        self.first.activate("admin")
        self.assertTrue(probe.submit(self.first,"Nord","beitrag")["duplicate"])

    def test_invalid_copy_cannot_reserve(self):
        with closing(journal.existing(self.first.log)) as conn:
            conn.execute("DELETE FROM events WHERE seq=7")
        with self.assertRaises(AppError):
            self.first.activate("admin")
        self.copy("B").activate("admin")

    def test_uncoordinated_local_copy_cannot_register(self):
        journal.Manager.takeover(self.first.path,self.first.log,self.ticket)
        with self.assertRaises(AppError):
            self.first.activate("admin")
        self.copy("B").activate("admin")

    def test_recover_after_stop_before_local_commit(self):
        second=self.copy("B")
        self.control.reserve(self.ticket,self.first.identity)
        probe.crash(self.base/"A","wechsel",self.ticket)
        self.assertEqual(self.first._head()["sealed"],1)
        with self.assertRaises(AppError):
            second.activate("admin")
        self.first.activate("admin")
        self.assertEqual(self.first._head()["generation"],2)

    def test_recover_after_local_commit(self):
        second=self.copy("B")
        self.control.reserve(self.ticket,self.first.identity)
        journal.Manager.takeover(self.first.path,self.first.log,self.ticket)
        with self.assertRaises(AppError):
            second.activate("admin")
        self.first.activate("admin")
        self.first.activate("admin")
        with self.control.lock(self.ticket) as (_,row):
            self.assertEqual(row[1],self.first._head()["owner"])
        # Die Kopie behält ihre eigene gesperrte Journaldatei.
        self.assertEqual(second._head()["sealed"],1)
        for site in SITES:
            election._exercise_site(self.first,site)

    def test_older_active_copy_cannot_deliver_a_receipt(self):
        self.first.activate("admin")
        clone=self.base/"alt"
        shutil.copytree(self.base/"A",clone)
        old=election.Target(self.control,self.first.identity,clone/"Quelle"/"studio.sqlite3",
                            clone/"Kontrollstelle"/"kontrolle.sqlite3",self.ticket)
        old.activate("admin")
        election._exercise_site(self.first,"Nord")
        with self.assertRaises(AppError):
            old.activate("admin")
        with self.assertRaises(AppError):
            probe.submit(old,"Nord","beitrag")
        self.assertEqual(old._head()["position"],8)

    def test_loss_before_central_confirmation_cannot_return_success(self):
        self.first.activate("admin")
        session=self.first.request("","login",dict(login="admin"))["session"]
        _,op,body=probe.order("Nord","grenze")
        body.update(revision=2,request_id="abbruch-nord-010")
        body["profile"]["photoLimits"]["member"]=4
        original=self.control.lock

        @contextmanager
        def disconnected(ticket):
            with original(ticket) as active:
                yield active
                raise OSError("Abbruch bei der Bestätigung")

        with substitute(self.control,"lock",disconnected),self.assertRaises(OSError):
            self.first.request(session,op,body)
        self.assertEqual(self.first._head()["position"],9)
        with self.control.lock(self.ticket) as (_,row):
            self.assertEqual(row[2],8)
        with self.assertRaises(AppError):
            self.first.request(session,op,body)
        with self.assertRaises(AppError):
            self.copy("B").activate("admin")

    def test_no_postgres_fallback(self):
        with environment({"SMG_PG_LAB":""}), self.assertRaises(AppError):
            election.Decision(postgres=True).initialize("admin",self.ticket)
        with self.assertRaises(AppError):
            election.Decision(self.store,postgres=True)
