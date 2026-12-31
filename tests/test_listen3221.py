"""Verträge der Finanz- und Postansichten, vollständige Daten als Vergleich."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import tempfile
import threading
import unittest

from app import db,finance,operations,lab_store
from app.common import AppError,SITES,sim_time,today
from app.server import Service,build
from tests import listen3221, test_mollie34
import restore


def query(kind,**kwargs):
    return dict(version=1,kind=kind,**kwargs)


class Data(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.path=self.root/"studio.sqlite3"
        self.service=Service(self.path)
        self.tokens={name:self.service.request("","login",dict(login=name))["session"]
                     for name in ("admin","finanzen","mitglied","service","technik","team2")}

    def call(self,op="state",site="Nord",user="admin",**d):
        return self.service.request(self.tokens[user],op,dict(d,_site=site))

    def page(self,kind,**d):
        return self.call("finanz.page",**query(kind,**d))["finance"]


class Finance(Data):
    def setUp(self):
        super().setUp()
        for site in SITES:listen3221.seed(self.service,site)

    def test_summary(self):
        for site in SITES:
            original=self.call(site=site)
            small=self.call(site=site,financeView=query("summary"))
            f=small["finance"]
            self.assertEqual(f["summary"],original["finance"]["summary"])
            self.assertEqual(f["summary"]["drafts"],60)
            for k in ("invoices","messages","attempts","mandates","plan"):
                self.assertEqual(f[k],[])
            self.assertLess(len(json.dumps(f)),1000)
            for k in original.keys()-{"finance","clock"}:self.assertEqual(original[k],small[k])

    def test_full_equivalence(self):
        for site in SITES:
            original=self.call(site=site)["finance"]
            for kind,key in (("bills","invoices"),("payments","attempts"),("dunning","messages")):
                all_rows=[]
                for pos in range(0,len(original[key]),25):
                    response=self.page(kind,site=site,offset=pos)
                    self.assertLessEqual(len(response[key]),25)
                    self.assertEqual(response["summary"],original["summary"])
                    self.assertEqual(response["page"]["total"],len(original[key]))
                    for i in response["invoices"]:self.assertIn(i,original["invoices"])
                    all_rows.extend(response[key])
                self.assertEqual(all_rows,original[key])
            plan=self.page("mandates",site=site)
            self.assertEqual(plan["plan"],original["plan"])
            self.assertEqual(plan["mandates"],original["mandates"])

    def test_staff_roles(self):
        self.assertEqual(self.page("payments",user="finanzen"),self.page("payments"))
        for user in ("technik","service","mitglied"):
            for action in ("summary","payments","bills","dunning"):
                with self.assertRaises(AppError) as error:self.page(action,user=user)
                self.assertEqual(error.exception.status,403)
            self.assertEqual(self.call(user=user)["finance"],self.call(user=user,financeView=query("bills"))["finance"])
        with self.assertRaises(AppError):self.page("member",user="finanzen",member=1)

    def test_other_site(self):
        for kind,kwargs in (("invoice",dict(invoice=1)),("member",dict(member=1))):
            with self.assertRaises(AppError):self.page(kind,site="Sued",**kwargs)
        with self.assertRaises(AppError):self.page("summary",user="finanzen",site="Sued")
        self.assertEqual(self.page("dunning",site="Sued",invoice=1)["messages"],[])

    def test_strict_params(self):
        for bad in (dict(version=True),dict(version=2),dict(kind=None),dict(kind="other"),
                    dict(offset=True),dict(offset=-25),dict(offset=1),dict(offset=1.5),
                    dict(offset=2**53),dict(filter="unknown"),dict(holdOffset=0),dict(key="arbitrary")):
            with self.assertRaises(AppError):self.call("finanz.page",**dict(query("bills"),**bad))
        for kind in ("member","invoice"):
            for value in (True,None,"1",0,-1,2**53):
                with self.assertRaises(AppError):self.page(kind,**{kind:value})
            with self.assertRaises(AppError):self.page(kind)
        with self.assertRaises(AppError):self.page("dunning",pilot="0")

    def test_late_page_and_selection(self):
        invoices=self.call()["finance"]["invoices"]
        for mode,selected in (
            ("offen",[i for i in invoices if i["open"]]),
            ("prüfen",[i for i in invoices if i["review"] or i["dispute"] or i["pending"] or i.get("hold")])):
            first=self.page("bills",filter=mode)
            self.assertEqual(first["page"]["total"],len(selected))
            last=self.page("bills",filter=mode,offset=10000)
            self.assertEqual(last["invoices"],selected[last["page"]["offset"]:])
        self.assertEqual(self.page("bills",offset=200)["page"]["offset"],50)

    def test_dunning(self):
        all_mail=self.call()["finance"]["messages"]
        iid=all_mail[-1]["invoice_id"]
        self.assertEqual(self.page("dunning",pilot=iid)["messages"][0]["invoice_id"],iid)
        self.assertEqual(self.page("dunning",invoice=iid)["messages"],[m for m in all_mail if m["invoice_id"]==iid])
        self.assertEqual(self.page("dunning",invoice=iid)["invoices"],[])

    def test_holds(self):
        ids=[i["id"] for i in self.call()["finance"]["invoices"] if i["open"]]
        with closing(db.connect(self.path)) as conn:
            conn.executemany("INSERT INTO meta VALUES(?,?)",[(finance.HOLD+str(i),
                json.dumps(dict(reason="Kulanz",until=today()))) for i in ids])
        first=self.page("dunning")
        second=self.page("dunning",holdOffset=25)
        self.assertEqual(first["page"]["holds"]["due"],len(ids))
        self.assertEqual(second["page"]["holds"]["offset"],25)
        self.assertEqual(sorted(i["id"] for i in first["invoices"]+second["invoices"]),sorted(ids))
        self.assertEqual(first["messages"],second["messages"])

    def test_member(self):
        original=self.call()["finance"]
        f=self.page("member",member=1)
        self.assertEqual(f["invoices"],[i for i in original["invoices"] if i["member_id"]==1][:25])
        self.assertEqual(f["plan"],[p for p in original["plan"] if p["member_id"]==1][:5])

    def test_details(self):
        with closing(db.connect(self.path)) as conn:
            conn.executemany("""INSERT INTO fin_attempts(invoice_id,method,amount,status,created,updated)
              VALUES(1,'card',50,'failed',?,?)""",[(today(),today())]*40)
        original=self.call()["finance"]
        first=self.page("invoice",invoice=1)
        older=self.page("invoice",invoice=1,offset=25)
        self.assertEqual(first["attempts"]+older["attempts"],[a for a in original["attempts"] if a["invoice_id"]==1])
        self.assertEqual(first["invoices"],[i for i in original["invoices"] if i["id"]==1])
        self.assertTrue(all('request_id' not in a for a in first["attempts"]))

    def test_pending_independent_of_attempt_page(self):
        with closing(db.connect(self.path)) as conn:
            row=conn.execute("SELECT id FROM fin_invoices WHERE site='Nord' AND initial=0 ORDER BY id LIMIT 1").fetchone()
            iid=row[0]
            conn.execute("UPDATE fin_attempts SET status='unknown' WHERE invoice_id=?",(iid,))
        self.assertFalse(any(a["invoice_id"]==iid for a in self.page("payments")["attempts"]))
        self.assertTrue(self.page("invoice",invoice=iid)["invoices"][0]["pending"])
        self.assertIn(iid,[i["id"] for i in self.page("bills",filter="prüfen")["invoices"]])

    def test_parallel_backup(self):
        barrier=threading.Barrier(4)
        def read(site):
            barrier.wait(15)
            return [self.page("bills",site=site,offset=n)["summary"] for n in (0,25,50)]
        def backup():
            barrier.wait(15)
            return restore.create_backup(self.path)
        with ThreadPoolExecutor(4) as pool:
            jobs=[pool.submit(read,s) for s in (*SITES,SITES[0])]
            path=pool.submit(backup).result(timeout=30)
            for job in jobs:
                a,b,c=job.result()
                self.assertEqual((a,b),(b,c))
        with closing(db.connect(path)) as conn:self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0],"ok")

    def test_export_unmodified(self):
        original=self.call("finance.export")
        self.page("payments",offset=25)
        self.page("bills",filter="offen")
        self.assertEqual(self.call("finance.export"),original)
        self.assertGreater(len(original["csv"].splitlines()),60)

    def test_labor(self):
        with build(lab_store.slot_path(2,self.root),simulator=True) as srv:
            session=srv.service.request("","login",dict(login="admin"))["session"]
            def req(op,**d):return srv.service.request(session,op,dict(d,_site="Nord"))["finance"]
            full=req("state")
            self.assertEqual(req("state",financeView=query("summary"))["summary"],full["summary"])
            self.assertEqual(req("finanz.page",**query("bills"))["invoices"],full["invoices"])
            self.assertLess(len(full["invoices"]),self.page("bills")["page"]["total"])


class Partner(unittest.TestCase):
    def check_payment(self,method):
        test=test_mollie34.Profile()
        self.addCleanup(test.doCleanups)
        test.setUp()
        test.start(method)
        test.call("finance.probe",attempt_id=test.aid,result="refunded",amount=125)
        listen3221.seed(test.manager)
        original=test.call()["finance"]
        for kind in ("summary","payments","dunning","bills"):
            f=test.call(financeView=query(kind))["finance"]
            self.assertEqual(f["summary"],original["summary"])
            self.assertFalse(any(r["id"]==test.aid for r in f["attempts"]))
        detail=test.call("finanz.page",**query("invoice",invoice=test.bill()))["finance"]
        self.assertEqual(detail["attempts"][0]["correctionCent"],125)
        self.assertEqual(detail["summary"],original["summary"])
        self.assertEqual(detail["invoices"][0]["open"],125)

    def test_paypal(self):self.check_payment("paypal")
    def test_card(self):self.check_payment("card")


class Post(Data):
    def setUp(self):
        super().setUp()
        self.mid=listen3221.mail(self.service)

    def member(self,op="inbox",**d):
        return self.call("member."+op,version=1,user="mitglied",**d)

    def test_filter(self):
        self.assertFalse(any(i["id"]==self.mid for i in self.call("ops.view")["mail"]))
        selected=self.call("ops.view",mailFilter="assigned",offset=50)
        self.assertEqual([i["id"] for i in selected["mail"]],[self.mid])
        self.assertEqual((selected["mailMatches"],selected["mailTotal"],selected["offset"]),(1,57,0))
        self.assertEqual(selected["kpi"]["openMail"],57)
        self.assertEqual(self.call("ops.view",mailFilter="closed")["mailMatches"],0)
        self.assertEqual(self.call("ops.view",mailFilter="new",offset=50)["mailMatches"],56)

    def test_focus(self):
        page=self.call("ops.view",mailFilter="all",mailFocus=self.mid)
        self.assertEqual(page["offset"],50)
        self.assertIn(self.mid,[i["id"] for i in page["mail"]])
        self.assertEqual(self.call("ops.view",site="Sued",mailFilter="all",mailFocus=self.mid)["mail"],[])

    def test_validation(self):
        for d in (dict(mailFilter="internal"),dict(mailFocus=True),dict(mailFocus=-1),
                  dict(mailFilter="all",user="technik"),dict(mailFilter="new",includeMail=False)):
            with self.assertRaises(AppError):self.call("ops.view",**d)
        for value in (1,"yes",None):
            with self.assertRaises(AppError):self.member(unreadOnly=value)
        with self.assertRaises(AppError):self.member(id=self.mid,unreadOnly=True)

    def test_unread(self):
        original=self.member("home")["mailbox"]
        self.assertEqual(original,self.member())
        self.assertEqual(original["unreadTotal"],1)
        self.assertEqual(len(original["items"]),30)
        self.assertNotIn(self.mid,[i["id"] for i in original["items"]])
        self.assertIn(self.mid,[i["id"] for i in self.member(before=original["next"])["items"]])
        filtered=self.member(unreadOnly=True)
        self.assertEqual([r["id"] for r in filtered["items"]],[self.mid])
        self.assertNotIn("draft",str(filtered))
        self.assertTrue(self.member(id=self.mid)["items"][0]["unread"])
        self.member("read",id=self.mid,revision=1,request_id="read-old-msg-3221")
        self.assertEqual(self.member(unreadOnly=True)["items"],[])
        self.assertNotIn("unreadTotal",self.member())

    def test_other_member(self):
        token=self.service.request("","login",dict(login="gast"))["session"]
        with closing(db.connect(self.path)) as conn:
            operations._save(conn,"Nord","appInbox.5",f"{self.mid:020d}",self.mid)
        for op in ("member.home","member.inbox"):
            data=self.service.request(token,op,dict(_site="Nord",version=1))
            self.assertEqual(data.get("mailbox",data),dict(items=[],next=None))

    def test_unread_pagination(self):
        with closing(db.connect(self.path)) as conn:
            for i in range(2,58):
                item=operations._get(conn,"Nord","mail",i)
                item["published"]=dict(body="Antwort",at=today()+"T12:15",revision=1)
                operations._save(conn,"Nord","mail",i,item)
        first=self.member(unreadOnly=True)
        second=self.member(unreadOnly=True,before=first["next"])
        self.assertEqual(self.member()["unreadTotal"],57)
        self.assertEqual([i['id'] for i in first["items"]+second["items"]],list(range(57,0,-1)))
        self.assertIsNone(second["next"])
