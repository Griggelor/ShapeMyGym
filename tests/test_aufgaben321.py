"""Aufgabenseiten mit getrennter Standort-, Rollen- und Versionsprüfung."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import secrets
import tempfile
import threading
import unittest

from app.aufgaben321 import PAGE_SIZE
from app.common import sim_time, AppError, today, SITES
from app.db import connect
from app.daemon315 import serve
from app.errors import SessionExpired
from app.operations import _save
from app.server import Service, backup


class Aufgaben(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(sim_time("2026-03-29T00:01"))
        self.path=Path(tmp.name)/"Prüfung.sqlite3"
        self.restart()

    def restart(self):
        self.app=Service(self.path)
        self.sessions={u:self.app.request("","login",dict(login=u))["session"]
                       for u in ("admin","service","finanzen","technik","mitglied","team2")}

    def call(self,op="studio.task_page",user="admin",site="Nord",**d):
        return self.app.request(self.sessions[user],op,dict(d,_site=site))

    def insert(self,n=84):
        with closing(connect(self.path)) as db:
            db.execute("BEGIN")
            for site in SITES:
                service="team2" if site=="Sued" else "service"
                for i in range(n):
                    title=site+" · Straße 100%_"+str(i)
                    tid=db.execute("""INSERT INTO tasks(site,title,due,status,owner,created)
                                 VALUES (?,?,?,?,?,?)""",
                            (site,title,["2026-03-28",today(),"2026-03-30"][i%3],
                             "Erledigt" if i%7==0 else "Offen",
                             ["admin",service,"","ehemalig"][i%4],"2026-01-01")).lastrowid
                    if i%3==1:
                        _save(db,site,"task319",tid,dict(id=tid,n=3,urgent=True))
            db.commit()

    def change(self,sql):
        with closing(connect(self.path)) as db:
            db.execute(sql)
            db.commit()

    def test_summary_is_opt_in_and_counts_all_rows(self):
        self.insert()
        for site,user in [("Nord","admin"),("Nord","service"),("Nord","finanzen"),
                          ("Sued","admin"),("Sued","team2")]:
            full=self.call("state",user,site)
            short=self.call("state",user,site,taskView="summary")
            self.assertNotIn("taskSummary321",full)
            self.assertEqual(len(full['tasks']),85)
            opened=[t for t in full["tasks"] if t["status"]=="Offen"]
            self.assertEqual(short['tasks'],opened[:5])
            self.assertEqual(short["taskSummary321"],dict(open=len(opened),total=85,shown=5,partial=True,
                                                         due=sum(t["due"]<=today() for t in opened)))
            for key in ("members","contracts","docs","courses","tariffs","users","notes","leads"):
                self.assertEqual(full[key],short[key])
        self.assertRaises(AppError,self.call,"state",taskView="other")

    def test_all_pages_match_legacy_order_without_gaps(self):
        self.insert(127)
        for site in SITES:
            legacy=self.call("state",site=site)["tasks"]
            legacy.sort(key=lambda t:t["status"]!="Offen")
            result=[]
            for n in range((len(legacy)+PAGE_SIZE-1)//PAGE_SIZE):
                data=self.call(site=site,page=n)
                self.assertEqual((data["count"],data["page"],data["pageSize"]),(128,n,20))
                self.assertLessEqual(len(data["tasks"]),20)
                result.extend(data["tasks"])
            self.assertEqual(result,legacy)
            self.assertEqual(self.call(site=site,page=999),data)

    def test_filters_agree_with_leitung_and_inactive_accounts(self):
        self.insert()
        self.change("UPDATE users SET enabled=0 WHERE login IN ('service','team2')")
        for site in SITES:
            for mode in ("open","late","mine","free","urgent","closed"):
                local=self.call(site=site,filter=mode)
                board=self.call("leitung.board",location=site,filter=mode)
                self.assertEqual(local["count"],board["count"],mode)
                self.assertGreater(local['count'],0)
                self.assertTrue(all(t["site"]==site for t in local["tasks"]))
                if mode=="urgent":
                    self.assertTrue(all(t['urgent319'] for t in local['tasks']))
                if mode=="free":
                    self.assertTrue(all(t['owner']!='admin' for t in local['tasks']))

    def test_calendar_jumps_select_exact_page_and_preserve_scope(self):
        self.insert(127)
        for site in SITES:
            for number in (0,1,3,6):
                requested=self.call(site=site,page=number)
                for task in (requested["tasks"][0],requested["tasks"][-1]):
                    self.assertEqual(self.call(site=site,focusId=task["id"]),requested)
            other="Sued" if site=="Nord" else "Nord"
            tid=self.call(site=other,page=4)["tasks"][2]["id"]
            self.assertEqual(self.call(site=site,focusId=tid),self.call(site=site))
        for data in [dict(focusId=-1),dict(focusId=True),dict(focusId='7'),
                     dict(focusId=1,query='X'),dict(focusId=1,page=1),dict(focusId=1,filter='mine')]:
            self.assertRaises(AppError,self.call,**data)

    def test_filter_by_owner_and_literal_german_title(self):
        self.insert()
        for site,user in (("Nord","service"),("Sued","team2")):
            owned=self.call(user=user,site=site,filter='mine')
            self.assertTrue(owned["tasks"])
            self.assertTrue(all(t["owner"]==user for t in owned["tasks"]))
            admin=self.call(site=site,filter='mine')
            self.assertEqual(self.call(user=user,site=site,filter='open',query='ADMIN'),dict(
                admin,query='ADMIN',filter="open"))
            self.assertEqual(self.call(user=user,site=site,query="  STRASSE 100%_19  ")["count"],1)
            other="Sued" if site=="Nord" else "Nord"
            for q in ["100X_19","100%X19","%_99",other]:
                empty=self.call(user=user,site=site,page=100,query=q)
                self.assertEqual((empty["count"],empty["page"],empty["tasks"]),(0,0,[]))

    def test_bad_filter_and_no_site_override(self):
        for d in [dict(filter="unknown"),dict(filter=[]),dict(page=True),dict(page=-1),
                  dict(page=1000001),dict(query="x"*101),dict(query="\x00"),dict(query=45),
                  dict(location="Sued"),dict(pageSize=3000),dict(role="admin")]:
            self.assertRaises(AppError,self.call,**d)
        for user,site in [("mitglied","Nord"),("technik","Nord"),("team2","Nord"),
                          ("service","Sued"),("finanzen","Sued")]:
            with self.assertRaises(AppError) as err:
                self.call(user=user,site=site)
            self.assertEqual(err.exception.status,403)
        for user in ("mitglied","technik"):
            state=self.call("state",user,taskView='summary')
            self.assertEqual(state["tasks"],[])
            self.assertNotIn("taskSummary321",state)
        other=self.call(site="Sued")["tasks"][0]
        self.assertRaises(AppError,self.call,"studio.task_claim",id=other["id"],revision=other["version319"])

    def test_midnight_and_empty_list(self):
        self.assertEqual(self.call(filter="late")["count"],0)
        with sim_time("2026-03-30T00:00"):
            self.assertEqual(self.call(filter="late")["count"],1)
            self.assertEqual(self.call()["today"],"2026-03-30")
        self.change("DELETE FROM tasks WHERE site='Nord'")
        self.assertEqual(self.call("state",taskView="summary")["taskSummary321"],
                         dict(total=0,open=0,due=0,partial=False,shown=0))
        self.assertEqual(self.call(page=100)["tasks"],[])
        self.assertEqual(self.call(site='Sued')["count"],1)

    def test_revoke_after_read_logout_and_restart(self):
        self.insert()
        previous=self.call(user="service",page=2)
        t=previous["tasks"][0]
        self.change("UPDATE users SET enabled=0,version=version+1 WHERE login='service'")
        self.assertRaises(SessionExpired,self.call,user="service",page=2)
        self.assertRaises(SessionExpired,self.call,"studio.task_toggle","service",id=t["id"],revision=t["version319"])
        self.call("logout",user="team2",site="Sued")
        self.assertRaises(SessionExpired,self.call,user="team2",site="Sued")
        self.change("UPDATE users SET enabled=1 WHERE login='service'")
        self.assertRaises(SessionExpired,self.call,user="service")
        old=self.sessions["admin"]
        self.restart()
        self.assertRaises(SessionExpired,self.app.request,old,"studio.task_page",dict(_site="Nord"))
        self.assertEqual(self.call(user="service",page=2),previous)

    def test_duplicates_and_stale_claim_after_release(self):
        self.insert()
        for site,login in [("Nord","service"),("Sued","team2")]:
            free=self.call(site=site,filter="free",query="100%_2")["tasks"]
            t=next(t for t in free if t["title"].endswith("_2"))
            args=dict(user=login,site=site,id=t["id"],revision=t["version319"])
            self.call("studio.task_claim",**args)
            with self.assertRaises(AppError) as err:
                self.call("studio.task_claim",**args)
            self.assertEqual(err.exception.status,409)
            mine=self.call(site=site,user=login,filter="mine",query=t["title"])["tasks"]
            current=next(row for row in mine if row['id']==t['id'])
            self.call("studio.task_claim",**dict(args,revision=current["version319"]))
            self.restart()
            with self.assertRaises(AppError) as err:
                self.call("studio.task_toggle",**args)
            self.assertEqual(err.exception.status,409)
            tasks=self.call(site=site,query=t["title"])["tasks"]
            self.assertEqual(next(row for row in tasks if row['id']==t['id'])["status"],"Offen")

    def test_parallel_claims_readers_and_backup(self):
        self.insert(401)
        for site,login in [("Nord","service"),("Sued","team2")]:
            task=self.call(site=site)["tasks"]
            task=next(t for t in task if not t["owner"])
            gate=threading.Barrier(6,timeout=15)
            def run(actor):
                gate.wait()
                if actor=="backup":
                    return backup(self.path)
                if actor=="reader":
                    for _ in range(3):
                        answer=self.call(site=site,page=1)
                        self.assertEqual(answer["count"],answer["summary"]["total"])
                        self.assertTrue(all(t["site"]==site for t in answer["tasks"]))
                    return "ok"
                try:
                    self.call("studio.task_claim",site=site,user=actor,id=task["id"],revision=task["version319"])
                    return 200
                except AppError as err:
                    return err.status
            with ThreadPoolExecutor(max_workers=6) as pool:
                result=list(pool.map(run,[login,"admin","backup","reader","reader","reader"]))
            self.assertCountEqual(result[:2],[200,409])
            self.assertEqual(result[-3:],["ok"]*3)
            with closing(connect(self.path.parent/"Sicherungen"/result[2])) as db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
                self.assertEqual(db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0],804)
            owner=self.call(site=site,query=task["title"])["tasks"][0]["owner"]
            self.assertIn(owner,("admin",login))

    def test_server_role_and_immediate_account_revocation(self):
        root=self.path.parent/"Zentrale"
        with serve(root) as http:
            service=http.service
            password=secrets.token_urlsafe(27)
            admin=service.request("","setup",dict(password=password))["session"]
            for site in SITES:
                options=dict(_site=site)
                service.request(admin,"studio.user",dict(options,login=site,role='service',password=password))
                service.request(admin,"studio.task",dict(options,title=site+" Kurs"))
                user=service.request("","login",dict(login=site,password=password))["session"]
                result=service.request(user,"state",dict(options,taskView="summary"))
                self.assertTrue(result["server315"])
                self.assertEqual(result["taskSummary321"]["open"],1)
                tasks=service.request(user,"studio.task_page",dict(options))
                self.assertEqual(result["tasks"],tasks["tasks"])
                self.assertEqual(tasks["tasks"][0]["title"],site+" Kurs")
                service.request(admin,"studio.toggle_user",dict(options,login=site.lower()))
                self.assertRaises(SessionExpired,service.request,user,"studio.task_page",dict(options))
        with serve(root) as http:
            self.assertRaises(SessionExpired,http.service.request,admin,"studio.task_page",dict(_site="Nord"))

    def test_simulator_task_pages_do_not_truncate_full_state(self):
        simulator=Service(self.path.parent/"Labor.sqlite3",simulator=True)
        admin=simulator.request("","login",dict(login="admin"))["session"]
        for site in SITES:
            options=dict(_site=site)
            for n in range(22):
                simulator.request(admin,"studio.task",dict(options,title="Test "+str(n)))
            full=simulator.request(admin,"state",dict(options))
            summary=simulator.request(admin,"state",dict(options,taskView="summary"))
            page=simulator.request(admin,"studio.task_page",dict(options,page=1))
            self.assertEqual(len(full["tasks"]),23)
            self.assertEqual(summary["tasks"],full["tasks"][:5])
            self.assertEqual(page["tasks"],full["tasks"][PAGE_SIZE:])
