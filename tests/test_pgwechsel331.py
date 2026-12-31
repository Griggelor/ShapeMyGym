"""Portable Freigabeprüfungen für den Kursbestand bei PostgreSQL-Wechseln."""
from contextlib import nullcontext
from dataclasses import replace
from types import SimpleNamespace
import unittest

from scripts import pgwechsel330 as switch
from tests.ersatz import substitute


class CourseSwitch(unittest.TestCase):
    def setUp(self):
        self.lab = switch.pg.Lab("1"*32,1)
        self.counter = switch.pg.Snapshot(1,(),(("Nord",0,0),("Sued",0,0)))
        self.state = switch.courses.Stand(
            (("Nord",1,"2027-01-02T18:00",1,1),),
            (("Nord","probe1",1,True),("Nord","probe2",2,True)),
            (("Nord",1,1,1),),
            (("Nord",1,1,"probe1","kurswechsel-0","book",1,1,"2026-12-31T12:00:00Z"),))
        self.expected = switch.Comparison(self.counter,self.state)

    def test_equal_counters_cannot_hide_reassigned_place_lost_receipt_or_changed_rights(self):
        for changed in (replace(self.state,places=(("Nord",1,2,1),)),replace(self.state,receipts=()),
                        replace(self.state,accounts=(("Nord","probe1",1,False),self.state.accounts[1]))):
            actual = switch.Comparison(self.counter,changed)
            with substitute(switch,"_stopped",lambda root:None), \
                 substitute(switch,"_identity",lambda *a:"known"), \
                 substitute(switch,"_distance",lambda *a:0), \
                 substitute(switch,"_read_only",lambda *a:actual), \
                 substitute(switch,"_tool",lambda *a:self.fail("Unerlaubte Übernahme")), \
                 self.assertRaises(RuntimeError):
                switch._promote("alt","neu",self.lab,"known","0/01",self.expected)

    def test_locked_snapshot_reads_all_tables_in_original_transaction(self):
        events = []
        class Connection:
            def execute(db,sql,params):
                events.append(sql)
                if "FOR UPDATE" in sql:
                    return SimpleNamespace(fetchone=lambda:(1,))
                rows = self.counter.totals if "site_state" in sql else ()
                return SimpleNamespace(fetchall=lambda:rows)
        db = Connection()
        def read(conn,lab):
            self.assertIs(conn,db)
            self.assertEqual(lab,self.lab)
            events.append("Kurse")
            return self.state
        with substitute(switch.courses,"read",read), \
             substitute(switch.pg,"_transaction",lambda:self.fail("Zweite Verbindung")):
            self.assertEqual(switch._locked(db,self.lab),self.expected)
        self.assertIn("FOR UPDATE",events[0])
        self.assertIn("smg330.receipts",events[1])
        self.assertIn("site_state",events[2])
        self.assertEqual(events[3:],["Kurse"])

    def test_standby_course_decline_must_be_database_read_only(self):
        class Rejection(Exception):
            def __init__(self,state):
                self.sqlstate = state
        conn = SimpleNamespace(transaction=nullcontext)
        for state in ("25006","SM001","23505",None):
            def submit(db,order):
                self.assertIs(db,conn)
                self.assertEqual(order,dict(id=1,intent="cancel",revision=3,version=1,
                                            request_id="kurswechsel-3"))
                if state:
                    raise Rejection(state)
            account = SimpleNamespace(_submit=submit)
            with self.subTest(state=state):
                if state=="25006":
                    switch._reject_cancel(conn,account)
                else:
                    with self.assertRaises(Rejection if state else RuntimeError):
                        switch._reject_cancel(conn,account)

    def history(self,revision):
        catalog,accounts,places,receipts = [],[],[],[]
        for site in ("Nord","Sued"):
            first,second = switch._accounts(self.lab,site)
            catalog.append((site,1,"2027-01-02T18:00",1,revision))
            accounts.extend((site,a.actor,a.mid,True) for a in (first,second))
            if revision==2:
                places.append((site,1,first.mid,1))
            if revision<4:
                places.append((site,1,second.mid,2))
            for i,actor in enumerate((first,second,first,second)[:revision]):
                order = switch._booking(i)
                receipts.append((site,order["id"],actor.mid,actor.actor,order["request_id"],
                                 order["intent"],order["revision"]+1,1 if i<2 else 2,
                                 "2026-12-31T12:00:00Z"))
        state = switch.courses.Stand(tuple(catalog),tuple(sorted(accounts)),tuple(places),tuple(receipts))
        return switch.Comparison(replace(self.counter,generation=1 if revision==2 else 2),state)

    def test_original_generation_persists_after_promotion(self):
        for revision in (2,3,4):
            with self.subTest(revision=revision):
                state = self.history(revision)
                switch.courses.verify(state.classes,state.counter.generation)
                switch._check_history(state,revision)

    def test_history_rejects_misassigned_orders_even_with_matching_revisions(self):
        state = self.history(4)
        receipts = state.classes.receipts
        # Vertauschte Teilnehmende in Sued bilden weiterhin eine intern gültige
        # Folge. Erst der Abgleich mit den tatsächlich erteilten Aufträgen greift.
        swapped = receipts[:4]+tuple(("Sued",*row[1:]) for row in receipts[:4])
        switch.courses.verify(replace(state.classes,receipts=swapped),2)
        for rows in (swapped,receipts[:-1],receipts+receipts[-1:],receipts[::-1]):
            with self.assertRaises(RuntimeError):
                switch._check_history(replace(state,classes=replace(state.classes,receipts=rows)),4)
        for field,value in enumerate(("Sued",2,2,"probe2","kurswechsel-9","wait",2,2)):
            row = receipts[0]
            rows = (row[:field]+(value,)+row[field+1:],*receipts[1:])
            with self.subTest(field=field),self.assertRaises(RuntimeError):
                switch._check_history(replace(state,classes=replace(state.classes,receipts=rows)),4)
