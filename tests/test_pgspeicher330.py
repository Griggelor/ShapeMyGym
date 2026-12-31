"""Portabler Vertragscheck und optionale Integration gegen den lokalen Wegwerfcluster."""
from dataclasses import replace
import os
from pathlib import Path
import tempfile
import unittest

from app.common import AppError, SITES
from app import pgspeicher330 as pg
from tests.ersatz import environment


class PortableContract(unittest.TestCase):
    def test_refuse_external_targets_before_loading_driver(self):
        for value in ("","postgresql://localhost/db","localhost","./daten","/tmp/x,/tmp/y"):
            with environment({"SMG_PG_LAB":value}),self.assertRaises(AppError):
                pg.Lab.create("admin")
        with tempfile.TemporaryDirectory() as t,environment({"SMG_PG_LAB":t}):
            with self.assertRaises(AppError):
                pg.Lab.create("admin")
            self.assertEqual(list(Path(t).iterdir()),[])

    def test_invalid_assignments(self):
        instance = pg.Lab("1"*32,1)
        for role in ("member","finance","tech",None):
            with self.assertRaises(AppError) as rejected:
                instance.writer(role,"Nord")
            self.assertEqual(rejected.exception.status,403)
        for action in (pg.Lab.create,instance.snapshot,instance.switch):
            with self.assertRaises(AppError) as rejected:
                action("service")
            self.assertEqual(rejected.exception.status,403)
        for site in ("West","*","",None):
            with self.assertRaises(AppError):
                instance.writer("service",site)
        with self.assertRaises(AppError) as rejected:
            instance.writer("service","Nord").submit(pg.Order("Sued","auftrag-00",0,1))
        self.assertEqual(rejected.exception.status,403)
        for generation in (True,0,-1,1.0,2**63):
            with self.assertRaises(AppError):
                pg.Writer(instance.key,generation,"Nord","service")

    def test_invalid_order(self):
        valid = pg.Order("Nord","auftrag-01",0,1)
        for patch in (dict(site="West"),dict(request_id="/unbekannt"),dict(request_id="x"*65),
                      dict(request_id="kurz"),dict(request_id=None),dict(units=True),dict(units=0),
                      dict(units=1001),dict(units=1.5),dict(revision=False),dict(revision=-1),
                      dict(revision=2**53),dict(revision=1.0)):
            with self.subTest(patch=patch),self.assertRaises(AppError):
                replace(valid,**patch)

    def test_snapshot_continuity_before_connection(self):
        one = pg.Receipt("Nord","auftrag-01",4,1,4,1)
        two = pg.Receipt("Sued","auftrag-01",6,1,6,1)
        three = pg.Receipt("Nord","auftrag-02",1,2,5,2)
        snapshot = pg.Snapshot(2,(one,two,three),(("Nord",2,5),("Sued",1,6)))
        pg._verify(snapshot)
        for rows in ((one,three),(one,one,two,three),(two,three,one),
                     (one,two,replace(three,generation=3)),(one,two,replace(three,revision=3)),
                     (one,two,replace(three,request_id=one.request_id)),(one,two,replace(three,total=99))):
            with self.assertRaises(AppError):
                pg._verify(replace(snapshot,receipts=rows))
        with self.assertRaises(AppError):
            pg._verify(replace(snapshot,totals=tuple(reversed(snapshot.totals))))


@unittest.skipUnless(os.environ.get("SMG_PG_LAB"),"Separater PostgreSQL-Prüfjob")
class LiveLab(unittest.TestCase):
    def setUp(self):
        self.lab = pg.Lab.create("admin")

    def test_site_scoping_and_old_receipt(self):
        for i,site in enumerate(SITES):
            writer = self.lab.writer("service",site)
            first = pg.Order(site,"auftrag-01",0,i+1)
            saved,duplicate = writer.submit(first)
            self.assertFalse(duplicate)
            self.assertEqual(saved,pg.Receipt(site,first.request_id,i+1,1,i+1,1))
            writer.submit(pg.Order(site,"auftrag-02",1,10))
            self.assertEqual(writer.submit(first),(saved,True))
            for wrong in (replace(first,units=42),replace(first,revision=2),
                          replace(first,request_id="auftrag-03")):
                with self.assertRaises(AppError) as conflict:
                    writer.submit(wrong)
                self.assertEqual((conflict.exception.status,conflict.exception.code),(409,"DB_CONFLICT"))
        self.assertEqual(self.lab.snapshot("admin").totals,(("Nord",2,11),("Sued",2,12)))

    def test_stale_writer_and_independent_restore(self):
        baseline = {}
        for site in SITES:
            original = pg.Order(site,"auftrag-01",0,5)
            baseline[site] = self.lab.writer("service",site).submit(original)[0]
        next_lab = self.lab.switch("admin")
        for site in SITES:
            old = self.lab.writer("service",site)
            new = next_lab.writer("service",site)
            repeat = pg.Order(site,"auftrag-01",0,5)
            another = pg.Order(site,"auftrag-02",1,7)
            for stale in (repeat,another):
                with self.assertRaises(AppError) as err:
                    old.submit(stale)
                self.assertEqual(err.exception.code,"STALE_WRITER")
            self.assertEqual(new.submit(repeat),(baseline[site],True))
            self.assertEqual(new.submit(another)[0].generation,2)
        with self.assertRaises(AppError):
            self.lab.switch("admin")
        snapshot = next_lab.snapshot("admin")
        restored = pg.Lab.restore("admin",snapshot)
        self.assertNotEqual(restored.key,next_lab.key)
        self.assertEqual(snapshot,restored.snapshot("admin"))
        restored.writer("service","Nord").submit(pg.Order("Nord","auftrag-03",2,17))
        self.assertEqual(next_lab.snapshot("admin"),snapshot)

    def test_callback_failure_rolls_back_order_and_state(self):
        class Interrupted(pg.Writer):
            def _before_commit(self):
                raise RuntimeError("Probeabbruch")
        for site in SITES:
            state = self.lab.snapshot("admin")
            writer = Interrupted(self.lab.key,1,site,"service")
            order = pg.Order(site,"auftrag-01",0,1)
            with self.assertRaises(RuntimeError):
                writer.submit(order)
            self.assertEqual(state,self.lab.snapshot("admin"))
            self.assertFalse(self.lab.writer("service",site).submit(order)[1])

    def test_other_laboratory_run_has_no_old_receipts(self):
        another = pg.Lab.create("admin")
        for site in SITES:
            self.lab.writer("service",site).submit(pg.Order(site,"auftrag-01",0,8))
            other = another.writer("service",site)
            self.assertFalse(other.submit(pg.Order(site,"auftrag-01",0,11))[1])
        self.assertNotEqual(self.lab.snapshot("admin"),another.snapshot("admin"))
