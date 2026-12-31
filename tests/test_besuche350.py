"""Fachvergleich im lokalen Testbestand. Weder Türimpuls noch echte Partnerabfrage."""
from contextlib import closing
from pathlib import Path
import tempfile
import unittest

from app import access, analysis, db, leitung319, member, operations, providers
from app.common import AppError, SITES, one, sim_time


class Besuche(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root/"spiel-1.sqlite3"
        with sim_time("2031-01-20T12:00"):
            db.setup(self.path,simulator=True)
        self.conn = self.enterContext(closing(db.connect(self.path)))

    def scan(self, site, network, scenario):
        self.ctx = dict(role="admin",site=site,user="admin",member_id=None,demo=True)
        cid = SITES.index(site)*10 + (6 if network=="wellpass" else 5)
        self.profile = one(self.conn,"SELECT id,name FROM members WHERE site=? AND id=?",(site,cid))
        def call(op,**data):
            return access.handle(self.conn,self.ctx,op,data)
        call("link",contract_id=cid,code="123456789" if network=="wellpass" else "TEST-EP")
        call("checkin",contract_id=cid)
        ticket = call("issue",contract_id=cid)
        return call("scan",token=ticket["token"],scenario=scenario,clock="12:00")

    def current(self):
        return analysis.handle(self.conn,self.ctx,"ops.analysis",dict(month="2031-02"))["current"]

    def verify_case(self,site,network,scenario,resolution):
        conn = self.conn
        event = self.scan(site,network,scenario)
        self.assertEqual(event["pending"],1)
        if scenario=="open_alarm":
            with self.assertRaises(AppError):
                access.handle(conn,self.ctx,"resolve",dict(id=event["id"],resolution="failed"))
        before = self.current()
        ledger = tuple(map(tuple,conn.execute("SELECT * FROM fin_ledger ORDER BY id")))
        confirmation = dict(id=event["id"],resolution=resolution)
        access.handle(conn,self.ctx,"resolve",confirmation)
        with self.assertRaises(AppError):
            access.handle(conn,self.ctx,"resolve",confirmation)
        observed = one(conn,"SELECT * FROM access_events WHERE id=?",(event["id"],))
        self.assertEqual((observed["door"],observed["decision"]),(event["door"],event["decision"]))
        self.assertEqual(observed["resolution"],resolution)
        accepted = int(resolution=="used")
        after = self.current()
        self.assertEqual(after["meter"],before["meter"])
        self.assertEqual((after["entries"],after["visitors"]),(accepted,accepted))
        kpi = operations._kpi_access(conn,site,"2031-02-01","2031-03-01")
        self.assertEqual((kpi["entries"],kpi["visitors"],sum(kpi["hours"])),(accepted,)*3)
        board,_ = leitung319._metrics(conn,self.ctx,site,["2031-02-20"])
        self.assertEqual(board["today"],accepted)
        ctx = dict(self.ctx,member_id=self.profile["id"],role="member")
        home = member._home(conn,ctx,self.profile)
        self.assertEqual(sum(r["visits"] for r in home["visits"]),accepted)
        self.assertFalse(access.view(conn,ctx)["reports"])
        view = access.view(conn,self.ctx)["visits"]
        self.assertEqual(sum(r["visits"] for r in view),accepted)
        self.assertEqual(sum(r["approved"] for r in view),int(scenario!="late"))
        self.assertEqual(sum(r["moved"] for r in view),int(scenario=="open_alarm"))
        month = providers.settle_month(conn,self.ctx,"2031-02")
        self.assertEqual(month["visits"],accepted)
        report, = [r for r in access.view(conn,self.ctx)["reports"]
                   if r["partner"]==network and r["period"]=="2031-02"]
        self.assertEqual((report["visits"],report["pendingVisits"],report["amendments"]),(accepted,0,[]))
        self.assertEqual(ledger,tuple(map(tuple,conn.execute("SELECT * FROM fin_ledger ORDER BY id"))))

    def test_confirmed_visits_are_counted_once(self):
        with sim_time("2031-02-20T12:00",elapsed=300):
            for site in SITES:
                for network in access.PARTNERS:
                    for case in ("late","no_contact","stuck","open_alarm"):
                        for resolution in ("used","failed"):
                            if case=="open_alarm" and resolution=="failed":
                                continue
                            with self.subTest(site=site,network=network,case=case,resolution=resolution):
                                self.conn.execute("BEGIN IMMEDIATE")
                                try:
                                    self.verify_case(site,network,case,resolution)
                                finally:
                                    self.conn.rollback()

    def test_after_month_change_only_new_visits_generate_amendments(self):
        with self.conn:
            self.conn.execute("BEGIN IMMEDIATE")
            for site in SITES:
                for network in access.PARTNERS:
                    with sim_time("2031-02-28T21:59",elapsed=300):
                        scan = self.scan(site,network,"late" if network=="wellpass" else "open_alarm")
                    with sim_time("2031-03-01T00:01",elapsed=600):
                        providers.settle_month(self.conn,self.ctx,"2031-02")
                        access.handle(self.conn,self.ctx,"resolve",dict(id=scan["id"],resolution="used"))
                        reports = access.view(self.conn,self.ctx)["reports"]
                        report, = [r for r in reports if r["period"]=="2031-02" and r["partner"]==network]
                        self.assertEqual(report["pendingVisits"],0)
                        if network=="wellpass":
                            note, = report["amendments"]
                            self.assertEqual((note["event"],report["visits"]),(scan["id"],0))
                        else:
                            self.assertEqual(report["amendments"],[])
                        self.assertEqual(self.current()["entries"],1+(network=="wellpass"))
