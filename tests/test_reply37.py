"""Antworttexte bleiben am Menschen und in der zuständigen Verwaltung."""
from concurrent.futures import ThreadPoolExecutor
import json
import unittest

from app import server, db
from app.common import sim_time, AppError
from tests import test_operations36
import restore
from contextlib import closing


class Drafts(unittest.TestCase):
    def setUp(self):
        f=self.f=test_operations36.Operations()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.incoming=f.item()
        self.mid=self.incoming["id"]
        self.call=f.call

    def assign(self):
        self.task=self.call("triage",id=self.mid,category="pause",member_id=1,
                            confirmed=True,user="service")["task_id"]
        return self.task

    def write(self,revision=0,body="Text nur im Entwurf",**other):
        return self.call("draft",**dict(dict(id=self.mid,task_id=self.task,revision=revision,
                                            body=body),**other))

    def review(self,revision,**other):
        return self.call("draft",**dict(dict(id=self.mid,task_id=self.task,revision=revision,
                                            reviewed=True),**other))

    def records(self,user="admin",site="Nord",**other):
        return self.f.app.request(self.f.users[user],"ops.drafts",
                                  dict(dict(_site=site,id=self.mid,task_id=self.task),**other))

    def test_assignment_required_and_closed_mail_read_only(self):
        self.assertNotIn("draft",self.call()["mail"][0])
        with self.assertRaises(AppError):
            self.call("draft",id=self.mid,task_id=1,revision=0,body="Vor Zuordnung")
        self.assign()
        self.assertEqual(self.records()["records"],[])
        with self.assertRaises(AppError):
            self.write(task_id=self.task+1)
        self.write()
        self.call("close",id=self.mid,note="Nachricht erledigt")
        self.assertEqual(self.call()["mail"][0]["state"],"closed")
        with self.assertRaises(AppError):
            self.review(1)
        with self.assertRaises(AppError):
            self.write(1,"Nachtrag")
        self.assertEqual(self.records()["records"][0]["body"],"Text nur im Entwurf")
        self.assertFalse(self.records()["records"][0]["reviewed"])

    def test_explicit_review_and_edit_invalidates_review(self):
        self.assign()
        with self.assertRaises(AppError):
            self.review(0)
        self.write(user="service")
        for args in (dict(reviewed=False),dict(reviewed=1),dict(body="Neu"),
                     dict(recipient="test@example.invalid"),dict(send=True)):
            with self.subTest(args=args), self.assertRaises(AppError):
                self.review(1,**args)
        reviewed=self.review(1)
        self.assertEqual((reviewed["revision"],reviewed["reviewed"]),(2,True))
        self.assertEqual(self.call()["mail"][0]["state"],"assigned")
        with self.assertRaises(AppError):
            self.review(2)
        with self.assertRaises(AppError):
            self.write(1,"Alter Entwurf")
        self.write(2,"Neu",user="service")
        versions=self.records()["records"]
        self.assertEqual([x["reviewed"] for x in versions],[False,True,False])
        self.assertEqual([x["actor"] for x in versions],["service","admin","service"])
        self.assertEqual(versions[1]["body"],versions[2]["body"])
        self.assertEqual(self.call()["mail"][0]["draft"],versions[0])

    def test_reject_invalid_ambiguous_and_empty_input(self):
        self.assign()
        for d in (dict(body=""),dict(body="x"*6001),dict(body="\x00"),dict(body=5),
                  dict(revision=False),dict(task_id=True),dict(send=True),dict(id=0),
                  dict(recipient="test@example.invalid")):
            with self.subTest(args=list(d)),self.assertRaises(AppError):
                self.write(**d)
        self.assertFalse(self.call()["mail"][0]["draft"])
        self.write(body="Zeile 1\r\nZeile 2")
        self.assertEqual(self.records()["records"][0]["body"],"Zeile 1\nZeile 2")
        with self.assertRaises(AppError):
            self.write(1,"Zeile 1\nZeile 2")

    def test_owner_change_rechecks_history_inbox_writes_and_receipt(self):
        self.assign()
        self.write(user="service",request_id="antwort-auftrag-37")
        self.f.app.request(self.f.users["admin"],"studio.task_claim",dict(_site="Nord",id=self.task))
        view=self.call(user="service")["mail"][0]
        self.assertFalse(view["canDraft"])
        self.assertNotIn("draft",view)
        with self.assertRaises(AppError):
            self.records(user="service")
        with self.assertRaises(AppError):
            self.review(1,user="service")
        with self.assertRaises(AppError):
            self.write(user="service",request_id="antwort-auftrag-37")
        self.assertEqual(self.review(1)["revision"],2)
        self.assertEqual(len(self.records()["records"]),2)

    def test_site_and_role_separation_no_journal_or_task_text(self):
        self.assign()
        before=self.f.app.request(self.f.users["admin"],"state",{"_site":"Nord"})
        self.write()
        self.review(1)
        state=self.f.app.request(self.f.users["admin"],"state",{"_site":"Nord"})
        self.assertEqual(before["tasks"],state["tasks"])
        self.assertEqual(before["finance"],state["finance"])
        self.assertEqual(before["contracts"],state["contracts"])
        self.assertNotIn("Text nur im Entwurf",json.dumps(state))
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM audit WHERE detail LIKE '%Text nur im Entwurf%'"),0)
        self.assertNotIn("Text nur im Entwurf",json.dumps(self.call(includeMail=False)))
        self.assertNotIn("Text nur im Entwurf",json.dumps(self.call(user="technik")))
        self.assertNotIn("Text nur im Entwurf",json.dumps(self.call(site="Sued")))
        for role in ("technik","mitglied","finanzen","team2"):
            with self.assertRaises(AppError):
                self.records(user=role)
            with self.assertRaises(AppError):
                self.write(user=role)
        with self.assertRaises(AppError):
            self.records(site="Sued")
        with self.assertRaises(AppError):
            self.write(site="Sued")

    def test_concurrent_retries_and_backup_restore(self):
        self.assign()
        rid="antwort-test-37"
        with ThreadPoolExecutor(max_workers=4) as threads:
            results=list(threads.map(lambda _:self.write(request_id=rid),range(5)))
        self.assertEqual(sum(not x["duplicate"] for x in results),1)
        self.assertNotIn("body",results[0])
        with self.assertRaises(AppError):
            self.write(1,"Abweichung",request_id=rid)
        original=self.records()
        backup=self.f.path.parent/"Sicherungen"/server.backup(self.f.path)
        self.review(1)
        restore.restore_backup(self.f.path,backup)
        self.f.login()
        self.assertEqual(original,self.records())
        self.assertTrue(self.write(request_id=rid)["duplicate"])

    def test_historical_versions_are_stable_while_new_entries_arrive(self):
        self.assign()
        for n in range(13):
            self.write(n,"Version "+str(n))
        first=self.records()
        self.write(13,"Weitere Version")
        page=self.records(before=first["before"])
        revisions=[x["revision"] for x in first["records"]+page["records"]]
        self.assertEqual(revisions,list(range(13,0,-1)))
        self.assertIsNone(page["before"])

    def test_autumn_fold_retained_for_mail_timestamps(self):
        with sim_time("2026-10-25T02:25",fold=0):
            mid=self.f.item(subject="Zeitumstellung")["id"]
        with sim_time("2026-10-25T02:10",fold=1):
            self.call("triage",id=mid,category="other")
            self.call("close",id=mid,note="Erledigt")
        with closing(db.connect(self.f.path)) as conn:
            data=json.loads(conn.execute("SELECT value FROM meta WHERE key=?",
                                         ("ops.v1.Nord.mail."+str(mid),)).fetchone()[0])
        self.assertEqual([data[k+"Fold"] for k in ("received","assigned","closed")],[0,1,1])
