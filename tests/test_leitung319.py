"""Mehrstandort- und Aufgabentests in eigenen Kurzzeitdatenbanken."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import json
import secrets
import tempfile
import unittest

from app.common import sim_time, AppError, today
from app.server import Service, backup
from app.db import connect


class Leitung(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(sim_time("2026-03-29T00:01"))
        self.path=Path(tmp.name)/"Prüfung.sqlite3"
        self.restart()

    def restart(self):
        self.app=Service(self.path)
        self.keys={}

    def call(self,op="leitung.board",user="admin",site="Nord",**d):
        if user not in self.keys:
            self.keys[user]=self.app.request("","login",dict(login=user))["session"]
        return self.app.request(self.keys[user],op,dict(d,_site=site))

    def sql(self,statement,params=()):
        with closing(connect(self.path)) as db:
            result=[dict(r) for r in db.execute(statement,params)]
            db.commit()
            return result

    @staticmethod
    def draft(**d):
        return dict(dict(location="Sued",owner="team2",urgent=True,due="2026-03-28",
                         title="Vertraulicher Testtitel",request_id=secrets.token_hex(12)),**d)

    @staticmethod
    def change(t,**d):
        return dict(dict(location=t["site"],owner=t["owner"],urgent=t["urgent319"],due=t["due"],
                         id=t["id"],revision=t["version319"],request_id=secrets.token_hex(12),status="Erledigt"),**d)

    def test_scoped_board_and_role(self):
        for role in ("service","mitglied","finanzen","technik","team2"):
            for action,d in (("leitung.board",{}),("leitung.create",self.draft())):
                with self.assertRaises(AppError) as err:
                    self.call(action,user=role,site="Sued" if role=="team2" else "Nord",**d)
                self.assertEqual(err.exception.status,403)
        self.sql("UPDATE users SET site='Nord' WHERE login='admin'")
        self.assertRaises(AppError,self.call)

    def test_no_member_details(self):
        board=self.call()
        self.assertNotIn("member_id",json.dumps(board))
        self.assertNotIn("@example",json.dumps(board))
        self.assertEqual(board,self.call(site="Sued"))
        self.assertEqual([x["site"] for x in board["sites"]],["Nord","Sued"])

    def test_balance_matches_legacy_and_no_offset(self):
        self.sql("UPDATE fin_invoices SET paid=amount+200000 WHERE id=(SELECT MIN(id) FROM fin_invoices WHERE site='Nord')")
        f=[self.call("state",site=s)["finance"]["summary"] for s in ("Nord","Sued")]
        v=self.call()["totals"]
        self.assertGreater(v["outstanding"],0)
        self.assertEqual(v["outstanding"],sum(s["open"] for s in f))
        self.assertEqual(v["overdue"],sum(s["overdue"] for s in f))

    def test_no_write_when_reading(self):
        before=self.sql("SELECT * FROM audit")
        self.call()
        self.assertEqual(self.sql("SELECT * FROM audit"),before)

    def test_visits_boundary_resolved_and_alarm(self):
        self.sql("DELETE FROM access_events")
        for day,door,result,answer,pending in [
          ("2026-03-29","opened","","granted",0),("2026-03-29","open_alarm","","granted",1),
          ("2026-03-29","stuck","used","granted",0),("2026-03-29","stuck","failed","granted",0),
          ("2026-03-29","none","","denied",0),("2026-03-23","opened","","granted",0),
          ("2026-03-22","opened","","granted",0),("2026-03-15","opened","","granted",0)]:
            self.sql("""INSERT INTO access_events(site,day,door,resolution,decision,pending)
                         VALUES('Nord',?,?,?,?,?)""",(day,door,result,answer,pending))
        v=self.call()
        self.assertEqual(v["sites"][0]["trend"],[1,0,0,0,0,0,3])
        self.assertEqual([v["totals"][k] for k in ("week","previous","today","unresolved")],[4,1,3,1])
        with sim_time("2026-03-30T00:00"):
            self.assertEqual(self.call()["totals"]["today"],0)

    def test_distinct_eligibility_pause_and_expiry(self):
        self.assertEqual(self.call()["totals"]["active"],12)
        self.sql("UPDATE contracts SET pause_from=?,pause_to=? WHERE member_id=1",(today(),today()))
        self.sql("UPDATE contracts SET visits=0 WHERE member_id=2")
        self.sql("UPDATE contracts SET end='2026-03-28' WHERE member_id=3")
        self.sql("UPDATE contracts SET end='2026-04-27' WHERE member_id=4")
        self.sql("UPDATE contracts SET end='2026-04-28' WHERE member_id=5")
        v=self.call()["sites"][0]["values"]
        self.assertEqual((v["active"],v["ending"]),(3,1))

    def test_create_target_and_duplicate_after_restart(self):
        d=self.draft()
        r=self.call("leitung.create",**d)
        self.assertFalse(r["repeat"])
        self.restart()
        self.assertEqual(self.call("leitung.create",**d),dict(id=r["id"],repeat=True))
        self.assertEqual(len(self.call("state")["tasks"]),1)
        self.assertEqual(len(self.call("state",site="Sued",user="team2")["tasks"]),2)
        self.assertEqual(self.call(filter="urgent")["tasks"][0]["owner"],"team2")
        self.assertEqual(self.call(filter="late")["count"],1)

    def test_receipt_collision_with_other_site_or_changes(self):
        d=self.draft()
        self.call("leitung.create",**d)
        for kw in [dict(owner="admin"),dict(title="Anderer Titel"),dict(location="Nord",owner="")]:
            with self.assertRaises(AppError) as error:self.call("leitung.create",**dict(d,**kw))
            self.assertEqual(error.exception.status,409)
        self.assertEqual(self.call()["count"],3)

    def test_no_freetext_in_audit_or_receipt(self):
        self.call("leitung.create",**self.draft())
        entry=self.sql("SELECT * FROM audit WHERE action='Aufgabe angelegt'")
        self.assertEqual(entry[0]["site"],"Sued")
        self.assertNotIn("Vertraulicher",str(entry)+str(self.sql("SELECT * FROM meta")))

    def test_bad_input_and_wrong_accounts(self):
        for attr,values in dict(location=["*",""],owner=["service","finanzen","technik","mitglied",None],
                                title=["","\tx\na",1,"a"*201],urgent=[1,None,"true"],
                                due=["x","2026-02-29"],request_id=["x","$"*20],extra=["x"]).items():
            for v in values:
                with self.subTest(field=attr,value=v):
                    self.assertRaises(AppError,self.call,"leitung.create",**self.draft(**{attr:v}))
        self.assertEqual(self.call()["count"],2)

    def test_closed_reopen_and_legacy_view(self):
        t=self.call()["tasks"][0]
        d=self.change(t,owner="service")
        self.call("leitung.update",**d)
        self.assertTrue(self.call("leitung.update",**d)["repeat"])
        t=self.call(filter="closed")["tasks"][0]
        self.assertEqual(t["owner"],"service")
        self.call("leitung.update",**self.change(t,status="Offen",owner="admin",urgent=True))
        self.assertEqual(self.call(filter="mine")["tasks"][0]["id"],t["id"])
        self.assertTrue(self.call("state")["tasks"][0]["urgent319"])

    def test_stale_after_claim_release_and_wrong_site(self):
        t=self.call()["tasks"][0]
        self.assertRaises(AppError,self.call,"leitung.update",**self.change(t,location="Sued"))
        for _ in range(2):self.call("studio.task_claim",user="service",id=t["id"])
        self.assertRaises(AppError,self.call,"leitung.update",**self.change(t))
        self.assertRaises(AppError,self.call,"studio.task_toggle",id=t["id"],revision=t["version319"])

    def test_old_flow_ownership_and_disabled_account(self):
        tid=self.call()["tasks"][0]["id"]
        self.call("studio.task_claim",user="service",id=tid)
        self.assertRaises(AppError,self.call,"studio.task_toggle",user="finanzen",id=tid)
        self.sql("UPDATE users SET enabled=0 WHERE login='service'")
        free=self.call(filter="free",location="Nord")
        self.assertEqual(free["count"],1)
        self.assertRaises(AppError,self.call,"leitung.update",**self.change(free["tasks"][0]))

    def test_technical_task_requires_release(self):
        self.call("ops.signal",code="run1",name="Laufband",status="broken",request_id="signal-fall-319")
        t=next(t for t in self.call()["tasks"] if t["locked319"])
        self.assertRaises(AppError,self.call,"studio.task_toggle",id=t["id"])
        self.assertRaises(AppError,self.call,"leitung.update",**self.change(t))
        self.call("leitung.update",**self.change(t,owner="service",status="Offen"))
        self.call("ops.release",code="run1",note="Vor Ort geprüft",inspected=True,revision=1,request_id="release-319-01")
        self.assertEqual(self.call(filter="closed")["tasks"][0]["id"],t["id"])

    def test_parallel_retries(self):
        d=self.draft()
        self.call()
        with ThreadPoolExecutor(max_workers=4) as pool:
            result=list(pool.map(lambda _:self.call("leitung.create",**d),range(8)))
        self.assertEqual(sum(r["repeat"] for r in result),7)
        self.assertEqual(len({r["id"] for r in result}),1)

    def test_parallel_edits(self):
        t=self.call()["tasks"][0]
        def work(owner):
            try:return self.call("leitung.update",**self.change(t,owner=owner))["id"]
            except AppError as e:return e.status
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(work,["admin","service"])),[t["id"],409])

    def test_paging_and_filter_validation(self):
        for i in range(15):
            self.call("leitung.create",**self.draft(title=str(i),owner=""))
        first,second=[self.call(location="Sued",page=n) for n in (0,1)]
        self.assertEqual((len(first["tasks"]),len(second["tasks"])),(12,4))
        self.assertEqual(len({t["id"] for t in first["tasks"]+second["tasks"]}),16)
        for kw in (dict(filter="all"),dict(page=True),dict(page=-1),dict(location="*"),dict(owner="x")):
            self.assertRaises(AppError,self.call,**kw)

    def test_backup_carries_version_and_receipts(self):
        d=self.draft()
        self.call("leitung.create",**d)
        before=self.call()
        self.path=self.path.parent/"Sicherungen"/backup(self.path)
        self.restart()
        self.assertEqual(before,self.call())
        self.assertTrue(self.call("leitung.create",**d)["repeat"])
