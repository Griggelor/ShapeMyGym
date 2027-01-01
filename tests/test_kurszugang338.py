"""Kursfreigaben mit vorgegebener Zeit und echten SQLite-Transaktionen im Speicher."""
from contextlib import closing, contextmanager
from pathlib import Path
from dataclasses import replace
import sqlite3
import tempfile
import unittest

from app.common import AppError, SITES, sim_time
from scripts import kurszugang338 as access
from tests.ersatz import substitute


class CourseAccess(unittest.TestCase):
    def setUp(self):
        self.enterContext(sim_time("2026-03-29T01:59"))
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.lab = access.pg.Lab("1"*32,1)
        self.portal = access.Portal(root/"portal.sqlite3",self.lab)
        self.node = access.CourseAccess(self.portal)
        self.db = self.enterContext(closing(sqlite3.connect(":memory:",isolation_level=None)))
        self.db.executescript("""
            CREATE TABLE control(run_id,generation,writer_id);
            CREATE TABLE accounts(run_id,site,actor,member_id,enabled);
            CREATE TABLE admissions(run_id,site,actor,member_id,generation,handle,portal_ref,started,ends,used,revoked DEFAULT 0);
            CREATE TABLE courses(run_id,site,course_id,starts,capacity,revision);
            CREATE TABLE receipts(run_id,site,actor,member_id,request_id,course_id,revision,intent,generation,recorded_utc);
            CREATE TABLE places(run_id,site,course_id,member_id,joined_at);
        """)
        self.db.execute("INSERT INTO control VALUES(?,1,'')",(self.lab.key,))
        self.db.executemany("INSERT INTO accounts VALUES(?,?,?,?,1)",
                            [(self.lab.key,*row) for row in access.actors()])
        for site in SITES:
            self.db.execute("INSERT INTO courses VALUES(?,?,1,'2026-03-29T03:00',1,0)",(self.lab.key,site))
        self.now = 100
        self.enterContext(substitute(access.pg,"_transaction",self.transaction))
        self.enterContext(substitute(access,"_now",lambda conn:self.now))

    @contextmanager
    def transaction(self, after_commit=None):
        with self.db:
            self.db.execute("BEGIN")
            yield self
        if after_commit:
            after_commit()

    def execute(self,sql,params):
        # Nur die Abfragen des Laboradapters. PostgreSQL-Sperren prüft der eigene Datenbankjob.
        sql = sql.replace("smg330.receipts", "unit_receipts").replace(" FOR UPDATE NOWAIT", "")
        for part in ("smg330.","smg331.","smg338."," FOR SHARE"," FOR UPDATE"):
            sql = sql.replace(part,"")
        cursor = self.db.execute(sql.replace("%s","?"),params)
        if "SELECT site,actor,member_id,enabled" in sql:
            cursor.row_factory = lambda _, row: (*row[:3], bool(row[3]))
        return cursor

    def issue(self,site):
        return self.node.issue(self.portal.tokens[site,1],site)

    def rejected(self,code,status,call,*args):
        with self.assertRaises(AppError) as error:
            call(*args)
        self.assertEqual((error.exception.code,error.exception.status),(code,status))

    def test_logout_revokes_only_the_linked_admissions(self):
        for site in SITES:
            parent = self.portal.tokens[site,1]
            first,second = self.issue(site),self.issue(site)
            login = next(who for s,who,n in access.actors() if s==site and n%10==1)
            other = self.portal.request("","login",dict(login=login))["session"]
            sibling = self.node.issue(other,site)
            self.portal.request(parent,"logout",{})
            self.assertNotIn(parent,self.portal.sessions)
            for grant in (first,second):
                self.rejected("SESSION",401,self.node.status,grant,site)
            self.assertTrue(self.node.status(sibling,site))

    def test_parent_expiry_caps_the_new_grant(self):
        parent = self.portal.tokens["Nord",1]
        account = self.portal.sessions[parent]
        with substitute(access.time,"monotonic",lambda:20):
            self.portal.sessions[parent] = (*account[:2],25)
            grant = self.issue("Nord")
        self.now += 5
        self.rejected("SESSION",401,self.node.status,grant,"Nord")
        self.rejected("ACCESS_DENIED",403,self.portal.request,parent,"member.booking",access.body())

    def test_deadlines_and_clock_order(self):
        self.assertTrue(access._active(100,100,999))
        self.assertTrue(access._active(100,3600,3699))
        for times in ((100,100,1000),(100,3600,3700),(100,99,100),(100,110,109),
                      (-1,0,1),(False,0,1),(0,1.0,2),(0,0,True)):
            with self.subTest(times=times):
                self.assertFalse(access._active(*times))

    def test_revoked_grants_still_count_until_window_boundary(self):
        for site in SITES:
            for _ in range(5):
                self.node.revoke(self.issue(site),site)
        self.now = 159
        for site in SITES:
            self.rejected("LOGIN_LIMIT",429,self.issue,site)
        self.now = 160
        for site in SITES:
            self.assertTrue(self.node.status(self.issue(site),site))

    def test_status_and_rejected_booking_do_not_extend_idle_time(self):
        grant = self.issue("Nord")
        self.now = 999
        self.assertTrue(self.node.status(grant,"Nord"))
        with sim_time("2026-03-29T03:00"):
            self.rejected("RULE",400,self.node.book,grant,"Nord",access.body())
        self.now = 1000
        self.rejected("SESSION",401,self.node.status,grant,"Nord")
        self.assertEqual(self.db.execute("SELECT used FROM admissions").fetchone(),(100,))

    def test_success_renews_idle_time_and_new_generation_requires_new_grant(self):
        grant = self.issue("Nord")
        self.rejected("SESSION",401,self.node.status,grant,"Sued")
        self.now = 999
        self.assertEqual(self.node.book(grant,"Nord",access.body())["revision"],1)
        self.now = 1000
        self.assertTrue(self.node.status(grant,"Nord"))
        self.db.execute("UPDATE control SET generation=2")
        self.rejected("STALE_WRITER",503,self.node.status,grant,"Nord")
        self.portal.lab = access.pg.Lab(self.lab.key,2)
        self.node = access.CourseAccess(self.portal)
        self.rejected("SESSION",401,self.node.status,grant,"Nord")
        self.assertTrue(self.node.book(self.issue("Nord"),"Nord",access.body())["duplicate"])
        self.assertEqual(self.db.execute("SELECT count(*) FROM receipts").fetchone(),(1,))

    def test_reassignment_and_revocation_while_waiting_for_account(self):
        grant = self.issue("Nord")
        authorize = access.courses.Account._authorize
        for update in ("actor='konto-2'","member_id=2","revoked=1"):
            def changed(account,conn):
                authorize(account,conn)
                self.db.execute("UPDATE admissions SET "+update)
            with self.subTest(update=update),substitute(access.courses.Account,"_authorize",changed):
                self.rejected("SESSION",401,self.node.book,grant,"Nord",access.body())
        self.assertFalse(self.db.execute("SELECT 1 FROM receipts").fetchone())

    def test_expiry_during_booking_rolls_back_receipt_place_and_revision(self):
        for site,used,due in (("Nord",100,1000),("Sued",3600,3700)):
            grant = self.issue(site)
            self.db.execute("UPDATE admissions SET used=? WHERE site=?",(used,site))
            times = iter((due-1,due))
            before = self.db.total_changes
            with self.subTest(site=site),substitute(access,"_now",lambda conn:next(times)):
                self.rejected("SESSION",401,self.node.book,grant,site,access.body())
            # total_changes erfasst auch die später zurückgenommenen Schreibvorgänge.
            self.assertGreater(self.db.total_changes,before)
            self.assertFalse(self.db.execute("SELECT 1 FROM receipts").fetchone())
            self.assertFalse(self.db.execute("SELECT 1 FROM places").fetchone())
            self.assertEqual(self.db.execute("SELECT revision FROM courses WHERE site=?",(site,)).fetchone(),(0,))
            self.assertEqual(self.db.execute("SELECT used FROM admissions WHERE site=?",(site,)).fetchone(),(used,))

    def test_controlled_handover_and_return(self):
        # SQLite prüft die Transaktionsgrenzen. Die Sperrkonkurrenz läuft im PostgreSQL-Job.
        self.db.executescript("""
            CREATE TABLE unit_receipts(run_id,site,request_id,units,revision,total,generation);
            CREATE TABLE site_state(run_id,site,revision,total);
        """)
        source = replace(self.lab,writer_id="a"*32)
        self.db.execute("UPDATE control SET writer_id=?", (source.writer_id,))
        self.db.executemany("INSERT INTO site_state VALUES(?,?,0,0)", [(source.key,s) for s in SITES])
        self.portal.lab = source
        self.node = access.CourseAccess(self.portal)
        courses = access.courses
        target = "b"*32
        initial = courses.checkpoint(source,"admin")
        grants = {s:self.issue(s) for s in SITES}
        for site in SITES:
            self.node.book(grants[site],site,access.body())
        self.rejected("CHECKPOINT_MISMATCH",409,courses.handover,source,"admin",target,initial)
        current = courses.checkpoint(source,"admin")
        # Verlorene Entscheidung. Auch der alte Dienst darf keine Änderung bestätigen.
        self.db.execute("DELETE FROM control")
        for candidate in (target,"c"*32):
            self.rejected("STALE_WRITER",503,courses.handover,source,"admin",candidate,current)
        self.rejected("STALE_WRITER",503,courses.set_enabled,source,"admin","Nord","konto-1",False)
        self.db.execute("INSERT INTO control VALUES(?,?,?)",(source.key,1,source.writer_id))
        self.assertEqual(courses.checkpoint(source,"admin"),current)
        self.rejected("ACCESS_DENIED",403,courses.handover,source,"service",target,current)
        self.rejected("ACCESS_DENIED",403,source.switch,"admin")
        for invalid in ("",None,source.writer_id,"b"*31):
            self.rejected("RULE",400,courses.handover,source,"admin",invalid,current)
        # Fehler nach UPDATE, noch vor Commit. Keine der neuen Zuordnungen darf funktionieren.
        original = self.execute
        def abort(sql, params):
            result = original(sql,params)
            if "UPDATE smg330.control" in sql:
                raise RuntimeError("Probeabbruch")
            return result
        with substitute(self,"execute",abort), self.assertRaisesRegex(RuntimeError,"Probeabbruch"):
            courses.handover(source,"admin",target,current)
        self.assertEqual(courses.checkpoint(source,"admin"),current)
        active = courses.handover(source,"admin",target,current)
        self.assertEqual((active.generation,active.writer_id),(2,target))
        self.portal.lab = active
        new = access.CourseAccess(self.portal)
        for site in SITES:
            self.rejected("STALE_WRITER",503,self.node.book,grants[site],site,access.body())
            self.rejected("SESSION",401,new.book,grants[site],site,access.body())
            fresh = new.issue(self.portal.tokens[site,1],site)
            self.assertTrue(new.book(fresh,site,access.body())["duplicate"])
        self.assertEqual(courses.snapshot(active,"admin"),current.bookings)
        lagging = courses.checkpoint(active,"admin")
        courses.set_enabled(active,"admin","Nord","konto-1",False)
        self.rejected("CHECKPOINT_MISMATCH",409,courses.handover,active,"admin",source.writer_id,lagging)
        final = courses.checkpoint(active,"admin")
        returned = courses.handover(active,"admin",source.writer_id,final)
        self.assertEqual((returned.generation,returned.writer_id),(3,source.writer_id))
        for stale in (source,active,replace(returned,writer_id=target),replace(returned,writer_id="")):
            self.rejected("STALE_WRITER",503,courses.set_enabled,stale,"admin","Nord","konto-1",True)
        self.assertEqual(courses.snapshot(returned,"admin"),final.bookings)
