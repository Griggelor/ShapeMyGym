"""Portable Zulassungstests für QR, Leserereignisse, Partner und Abgleich."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest


from app import access as a, db
from app.common import today


@contextmanager
def constant(obj, name, value):
    original=getattr(obj,name)
    setattr(obj,name,lambda *args,**kwargs:value)
    try:
        yield
    finally:
        setattr(obj,name,original)


class AccessTest(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"test.db"
        db.setup(self.path)
        self.con=db.connect(self.path)
        self.addCleanup(self.con.close)
        self.ctx={"site":"Nord","role":"admin","member_id":None,"user":"test"}
        self.member={**self.ctx,"role":"member","member_id":1}
        self.tech={**self.ctx,"role":"tech"}
        self.finance={**self.ctx,"role":"finance"}
        self.team2={**self.ctx,"site":"Sued"}
        self.call("link",contract_id=5,code="TEST-EP")
        self.call("link",contract_id=6,code="123456789")
        self.call("checkin",contract_id=5)
        self.call("checkin",contract_id=6)

    def call(self,op,ctx=None,**data):
        self.con.execute("BEGIN IMMEDIATE")
        try:
            r=a.handle(self.con,ctx or self.ctx,op,data)
            self.con.commit()
            return r
        except BaseException:
            self.con.rollback()
            raise

    def issue(self,cid=6):
        return self.call("issue",contract_id=cid)["token"]

    def scan(self,token=None,scenario="normal",clock="12:00",cid=6):
        return self.call("scan",token=token or self.issue(cid),scenario=scenario,clock=clock)

    def sql(self,q,args=()):
        return self.con.execute(q,args).fetchone()[0]

    def expire_guard(self):
        self.con.execute("UPDATE access_events SET instant=instant-12")

    def test_scanner_input_accepts_complete_new_ticket(self):
        import re
        from app.edge316_client import INDEX
        token = self.issue()
        self.assertRegex(token, r"^SMG-[A-Z2-7]{26}$")
        limit = int(re.search(r'<input id="token"[^>]*maxlength="([0-9]+)"', INDEX.decode("utf-8"))[1])
        self.assertEqual(len(token), limit)
        from app.common import AppError
        with self.assertRaises(AppError):
            self.scan(token=token[:-1])
        self.scan(token=token[:limit])
        self.assertEqual(self.sql("SELECT SUM(called) FROM access_events"), 1)

    def test_01_keine_voranfrage(self):
        for _ in range(3):
            self.issue()
            a.view(self.con,self.ctx)
        self.assertEqual(self.sql("SELECT SUM(called) FROM access_events"),0)

    def test_02_erstbesuch(self):
        r=self.scan()
        self.assertEqual((r["decision"],r["called"],r["first_visit"]),("granted",1,True))

    def test_03_folge(self):
        self.scan()
        self.expire_guard()
        self.call("checkin",contract_id=6)
        self.assertIs(self.scan()["first_visit"],False)

    def test_04_checkin_fehlt_dann_neuer_scan(self):
        self.con.execute("DELETE FROM access_proofs")
        r=self.scan()
        self.assertEqual(r["reason"],"App-Check-in fehlt")
        self.call("checkin",contract_id=6)
        self.assertEqual(self.scan()["decision"],"granted")

    def test_05_vertrag_abgelaufen(self):
        t=self.issue()
        self.con.execute("UPDATE contracts SET end='2000-01-01' WHERE id=6")
        self.assertEqual(self.scan(t)["called"],0)
        self.assertRaises(ValueError,self.issue)
        self.assertEqual(self.scan(cid=5,scenario="denied")["decision"],"denied")

    def test_06_falscher_standort(self):
        t=self.issue()
        r=self.call("scan",ctx=self.team2,token=t)
        self.assertEqual((r["decision"],r["called"]),("denied",0))
        self.assertEqual(self.scan(t)["decision"],"granted")

    def test_07_zeitgrenze(self):
        for field in ("issued","expires"):
            t=self.issue()
            self.con.execute(f"UPDATE access_tickets SET {field}=? WHERE digest=?",
                             (9900000000 if field=="issued" else 0,a._fingerprint(t)))
            self.assertEqual(self.scan(t)["called"],0)

    def test_08_geraet_fehler(self):
        t=self.issue()
        raw=a.kapri_payload("Nord",t)
        for text in ("!","{}",raw.replace("main","aux"),raw.replace("nur-test","falsch"),
                     raw.replace("Nord","Sued"),raw.replace("on_uart_receive","ans_cloud_batch"),
                     raw.replace('{"msgType"', '{"msgType":"x","msgType"')):
            self.assertRaises(ValueError,self.call,"kapri",raw=text)
        self.assertEqual(self.call("kapri",raw=raw,clock="12:00")["decision"],"granted")

    def test_09_lokal_gesperrt(self):
        t=self.issue()
        self.con.execute("UPDATE contracts SET pause_from=?,pause_to=? WHERE id=6",(today(),today()))
        self.assertEqual(self.scan(t)["decision"],"denied")
        self.assertEqual(self.sql("SELECT SUM(called) FROM access_events"),0)

    def test_10_wiederholung_neustart(self):
        t=self.issue()
        self.scan(t)
        self.con.close()
        db.setup(self.path)
        self.con=db.connect(self.path)
        self.addCleanup(self.con.close)
        self.assertEqual(self.scan(t)["called"],0)
        self.assertEqual(self.sql("SELECT SUM(called) FROM access_events"),1)

    def parallel(self,tickets):
        barrier=Barrier(8,timeout=10)
        def run(i):
            with closing(db.connect(self.path)) as conn:
                barrier.wait()
                conn.execute("BEGIN IMMEDIATE")
                result=a.handle(conn,self.ctx,"scan",{"token":tickets[i%len(tickets)],"clock":"12:00",
                                                    "reader":a.READERS[i%2]})
                conn.commit()
                return result
        with ThreadPoolExecutor(max_workers=8) as threads:
            return list(threads.map(run,range(8)))

    def test_11_acht_gleichzeitige_scans(self):
        result=self.parallel([self.issue(),self.issue()])
        self.assertEqual(sum(r["decision"]=="granted" for r in result),1)
        self.assertEqual(sum(r["called"] for r in result),1)

    def test_12_timeout(self):
        first=self.scan(scenario="lost")
        self.assertEqual((first["decision"],first["door"]),("unclear","none"))
        self.expire_guard()
        self.assertEqual(self.scan()["called"],0)
        self.call("resolve",id=first["id"],resolution="failed")
        self.assertEqual(self.scan()["reason"],"App-Check-in fehlt")

    def test_13_verspaetete_zusage(self):
        self.assertEqual(self.scan(scenario="late")["decision"],"unclear")

    def test_14_scan_waehrend_pruefung_verfallen(self):
        t=self.issue()
        ts=self.sql("SELECT issued FROM access_tickets WHERE digest=?",(a._fingerprint(t),))
        with constant(a.time,"time",ts+59.95):
            self.assertEqual(self.scan(t)["decision"],"unclear")

    def test_15_falscher_inhalt(self):
        self.assertEqual(self.scan(scenario="malformed")["decision"],"unclear")
        with constant(a,"_partner_response",{"firstAdmission":"false","status":"ok","network":"epassi"}):
            self.assertEqual(self.scan(cid=5)["decision"],"unclear")

    def test_16_abbruch_und_neustart(self):
        self.assertTrue(self.scan(scenario="interrupted")["pending"])
        self.con.close()
        self.con=db.connect(self.path)
        self.addCleanup(self.con.close)
        self.assertEqual(self.scan()["called"],0)

    def test_17_epassi_gueltig(self):
        result=self.scan(cid=5)
        self.assertEqual((result["decision"],result["first_visit"]),("granted",True))

    def test_18_epassi_falsches_konto_oder_studio(self):
        for case in ("wrong_site","wrong_account","denied"):
            self.assertEqual(self.scan(cid=5,scenario=case)["decision"],"denied")
        self.assertEqual(self.sql("SELECT SUM(used) FROM access_proofs"),0)

    def test_19_epassi_zeitfenster(self):
        t=self.issue(5)
        issued=self.sql("SELECT issued FROM access_tickets WHERE digest=?",(a._fingerprint(t),))
        self.con.execute("UPDATE access_proofs SET expires=?",(issued+0.05,))
        with constant(a.time,"time",issued):
            self.assertEqual(self.scan(t)["decision"],"denied")
        self.assertEqual(self.scan(cid=5)["decision"],"denied")

    def test_20_epassi_einmalbeleg(self):
        self.scan(cid=5)
        self.expire_guard()
        self.assertEqual(self.scan(cid=5)["decision"],"denied")

    def test_21_netzwerke_getrennt(self):
        self.assertEqual(self.scan(scenario="wrong_net")["decision"],"unclear")

    def test_22_u18_oeffnung_schliessung(self):
        for clock in ("05:59","22:00"):
            self.assertEqual(self.scan(cid=3,clock=clock)["reason"],"Außerhalb des Tarifzeitfensters")
        self.assertEqual(self.scan(cid=3,clock="06:00")["decision"],"granted")
        self.assertTrue(a.in_hours("20:00","03:00","01:59"))
        self.assertFalse(a.in_hours("20:00","03:00","03:00"))

    def test_23_kartenverbrauch_zwei_leser(self):
        self.con.execute("UPDATE contracts SET visits=1 WHERE id=4")
        result=self.parallel([self.issue(4),self.issue(4)])
        self.assertEqual(sum(r["decision"]=="granted" for r in result),1)
        self.assertEqual(self.sql("SELECT visits FROM contracts WHERE id=4"),0)
        self.assertRaises(ValueError,self.issue,4)

    def test_24_tuerkontakt_nachweis(self):
        r=self.scan(cid=4,scenario="no_contact")
        self.assertEqual(self.sql("SELECT visits FROM contracts WHERE id=4"),9)
        self.expire_guard()
        self.assertEqual(self.scan(cid=4)["decision"],"denied")
        self.assertRaises(ValueError,self.call,"resolve",ctx=self.team2,id=r["id"],resolution="failed")
        self.call("resolve",id=r["id"],resolution="failed")
        self.assertRaises(ValueError,self.call,"resolve",id=r["id"],resolution="failed")
        self.assertEqual(self.sql("SELECT visits FROM contracts WHERE id=4"),10)

    def test_25_keine_ersatzkarte(self):
        self.con.execute("UPDATE contracts SET member_id=5 WHERE id=4")
        self.scan(cid=5,scenario="denied")
        self.assertEqual(self.sql("SELECT visits FROM contracts WHERE id=4"),10)

    def test_26_offline_keine_verspaetete_oeffnung(self):
        t=self.issue(1)
        self.assertEqual(self.scan(t,scenario="offline")["decision"],"denied")
        self.assertEqual(self.scan(t)["decision"],"denied")

    def test_27_unbezahlte_vertraege(self):
        self.assertRaises(ValueError,self.issue,2)
        self.assertRaises(ValueError,self.issue,7)
        self.assertEqual(self.scan(cid=1)["decision"],"granted")

    def test_28_rollen(self):
        self.assertRaises(ValueError,self.call,"issue",ctx=self.member,contract_id=6)
        self.assertRaises(ValueError,self.call,"scan",ctx=self.member,token=self.issue(1),clock="09:00")
        self.assertRaises(ValueError,self.call,"scan",ctx=self.member,token=self.issue(6))
        self.assertRaises(ValueError,self.call,"issue",ctx=self.finance,contract_id=1)
        self.assertFalse(a.view(self.con,self.finance)["events"])
        self.assertFalse(a.view(self.con,self.member)["reports"])
        self.assertNotIn("member_id",a.view(self.con,self.tech)["events"][0])
        self.assertNotIn("credit",a.view(self.con,{**self.ctx,"role":"service"})["reports"][0])
        self.assertEqual(self.call("scan",ctx=self.member,token=self.issue(1))["decision"],"granted")

    def test_29_csv_vorschau_import_export(self):
        csv=";".join(a.COLUMNS)+"\nNord;wellpass;2026-09;112;2;110;500;55000;55000\n"
        self.assertEqual(self.call("preview",csv=csv)["new"],1)
        self.assertEqual(self.sql("SELECT count(*) FROM access_reports"),2)
        self.assertEqual(self.call("import",csv=csv)["new"],1)
        self.assertEqual(self.call("import",csv=csv)["duplicates"],1)
        self.assertRaises(ValueError,self.call,"import",csv=csv.replace("55000","55100"))
        self.assertRaises(ValueError,self.call,"import",csv=csv,ctx=self.team2)
        self.assertRaises(ValueError,self.call,"import",csv=csv,ctx=self.member)
        self.assertRaises(ValueError,self.call,"import",csv=csv.replace("112","1"))
        self.assertEqual(self.sql("SELECT count(*) FROM access_reports"),3)

    def test_30_bericht_zuordnung(self):
        v=a.view(self.con,self.finance)
        self.assertEqual(v["summary"]["difference"],1)
        r=v["reports"][0]
        self.assertEqual((r["expected"],r["credited"]),(97,96))
        count=self.sql("SELECT COUNT(*) FROM fin_invoices")
        self.call("settle",ctx=self.finance,id=r["id"],reason="Differenz bestätigt")
        self.assertEqual(a.view(self.con,self.finance)["summary"]["difference"],0)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fin_invoices"),count)

    def test_31_qr_geprueftes_muster(self):
        # Referenz bei der Entwicklung zusätzlich mit einem unabhängigen ZBar-Decoder gelesen.
        bits="".join(a.qr_matrix("SMG-"+"A"*26))
        self.assertEqual(hashlib.sha256(bits.encode()).hexdigest(),
                         "1e2105d880b15bbb81e61de6033dcb5cea1a85f8e7e397ca144aa87ca57dfcb0")
        t=self.issue()
        self.assertNotIn(t,"".join(self.con.iterdump()))
        self.assertNotIn(t,json.dumps(a.view(self.con,self.ctx)))

    def test_32_link_erforderlich(self):
        self.con.execute("DELETE FROM access_links")
        self.assertEqual(self.scan()["called"],0)
        self.assertRaises(ValueError,self.call,"link",contract_id=6,code="000000000")

    def test_33_offenalarm(self):
        r=self.scan(cid=4,scenario="open_alarm")
        self.assertEqual(r["pending"],1)
        self.assertRaises(ValueError,self.call,"resolve",id=r["id"],resolution="failed")
        self.call("resolve",id=r["id"],resolution="used")
        self.assertEqual(self.sql("SELECT visits FROM contracts WHERE id=4"),9)
