"""Geschlossener Spielbetrieb mit echtem lokalem Anbieterprozess und Verwaltungs-API."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
import json
import os
from pathlib import Path
import tempfile
import time
import unittest

import restore
from app import sim_engine, simulator
from app.common import sim_time, today
from app.db import connect
from app.server import build


def only(kind):
    return {k:int(k==kind) for k in sim_engine.MIX}


class GameMode(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.slot=Path(temp.name)/"spiel-3.sqlite3"
        self.seq=0
        self.open()

    def open(self):
        self.http=build(self.slot,simulator=True,isolated_test=True)
        self.addCleanup(self.http.server_close)
        self.service=self.http.service
        self.admin=self.login("admin")

    def login(self,name):
        return self.service.request("","login",dict(login=name))["session"]

    def call(self,op="sim.state",site="Nord",user=None,**params):
        return self.service.request(user or self.admin,op,dict(_site=site,**params))

    def play(self,cmd="advance",**params):
        self.seq+=1
        params.setdefault("request_id",f"labor-auftrag-{self.seq:05}")
        return self.call("sim.play",cmd=cmd,**params)["game"]

    def config(self,site="Nord",**d):
        return self.play("settings",site=site,settings=d)

    def test_external_process_and_full_settlement_on_both_sites(self):
        self.assertNotEqual(os.getpid(),self.service.backend.pid)
        for site in ("Nord","Sued"):
            self.config(site,visits=0,returnRate=0)
            first=self.play(site=site,minutes=1)
            self.assertEqual((first["pilotStatus"],first["counts"]["returns"]),("paid",0))
            second=self.play(site=site,minutes=1440)
            self.assertEqual((second["pilotStatus"],second["counts"]["returns"]),("draft",1))
            iid=second["pilotInvoice"]
            st=self.call("state",site)
            self.assertEqual((st["today"],st["clock"]),(second["at"][:10],"09:01"))
            self.assertEqual(st["simClock"]["invoice"],iid)
            mail=[m for m in st["finance"]["messages"] if m["invoice_id"]==iid and m["status"]=="entwurf"]
            self.assertEqual([m["stage"] for m in mail],[1])
            self.call("finance.dispatch",site,message_id=mail[0]["id"])
            self.play(site=site,minutes=7*1440)
            st=self.call("state",site)
            self.assertTrue(any(m["invoice_id"]==iid and m["stage"]==2 and m["status"]=="entwurf"
                                for m in st["finance"]["messages"]))
            paid=self.call("finance.pay",site,invoice_id=iid,method="paypal",request_id="settlement-test-"+site)
            self.assertEqual(paid["status"],"paid")
            self.assertEqual(self.call(site=site)["game"]["pilotStatus"],"settled")
            self.play(site=site,minutes=1440)
            log=self.call("sim.trace",site)["trace"]
            self.assertTrue(any(t["kind"]=="billing.settled" and t["data"]["invoice_id"]==iid for t in log))
            network=[r["data"]["op"] for r in log if r["kind"]=="provider"]
            for op in ("start","finish","return_plan","return"):self.assertIn(op,network)

    def test_background_ticker_pause_and_restart(self):
        self.config(visits=1,speed=15,mix=only("epassi"),incidentRate=0)
        self.play("start")
        # Keine Browseranfrage treibt die Uhr voran.
        limit=time.monotonic()+5
        with closing(connect(self.slot)) as db:
            while time.monotonic()<limit:
                saved=simulator.read(db,"sim.game2.Nord")
                if saved["counts"]["granted"]:break
                time.sleep(.1)
        self.assertEqual(saved["counts"]["granted"],1)
        self.assertEqual(self.call(site="Sued")["game"]["others"],["Nord"])
        paused=self.play("pause")
        self.http.driver.tick("Nord")
        self.assertEqual(self.call()["game"]["at"],paused["at"])
        self.assertTrue(self.call()["inside"][0]["locker"])
        self.play("start")
        previous=self.service.backend
        self.http.server_close()
        self.assertFalse(previous.alive)
        self.open()
        self.assertFalse(self.call()["game"]["running"])
        self.assertEqual(self.play(minutes=1440)["pilotStatus"],"draft")
        self.assertFalse(self.call(site="Sued")["game"]["enabled"])

    def test_manager_uses_identical_provider_and_manual_overrides(self):
        self.call("sim.config",config=dict(payment="pending",epassi="denied"))
        day=next(p for p in self.call()["people"] if p["kind"]=="day")
        result=self.call("finance.pay",invoice_id=day["invoice_id"],method="card",request_id="tageskarte-12345")
        self.assertEqual(result["status"],"pending")
        self.assertEqual(self.call("finance.finish",attempt_id=result["attempt_id"],result="paid")["status"],"paid")
        self.assertTrue(next(p["paid"] for p in self.call()["people"] if p["kind"]=="day"))
        self.call("sim.action",action="link",params=dict(contract_id=5),request_id="link-nord-01")
        self.call("access.checkin",contract_id=5)
        qr=self.call("access.issue",contract_id=5)["token"]
        scan=self.call("access.scan",token=qr,clock="12:00")
        self.assertEqual(scan["decision"],"denied")
        self.assertTrue(self.call("sim.action",action="visit",params=dict(contract_id=5,scenario="normal"),
                                  request_id="normal-nord-02")["event"]["allowed"])
        report=json.dumps(self.call("sim.trace"))
        for secret in (qr,self.admin,"tageskarte-12345","Mara","example.invalid",self.service.backend._key):
            self.assertNotIn(secret,report)

    def test_idempotent_parallel_jump_and_bad_values(self):
        self.config(visits=0,pilot=False)
        def advance(_):
            return self.play(minutes=60,request_id="parallel-01-12345")["at"]
        with ThreadPoolExecutor(max_workers=3) as pool:
            result=list(pool.map(advance,range(3)))
        self.assertEqual(result,[today()+"T10:00"]*3)
        with self.assertRaises(ValueError):self.play(minutes=15,request_id="parallel-01-12345")
        for patch in ({"mix":only("none")},{"seed":True},{"visits":81},{"speed":30},{"pilot":1},
                      {"returnRate":101},{"endpoint":"outside"},{"incidentRate":-1},{"discrepancy":2}):
            with self.assertRaises(ValueError):self.config(**patch)
        for n in (False,0,10081,-1,1.9):
            with self.assertRaises(ValueError):self.play(minutes=n)
        self.assertEqual(self.call()["game"]["at"],result[0])
        for login in ("mitglied","gast","finanzen","service","technik"):
            key=self.login(login)
            for op in ("sim.play","sim.trace"):
                with self.assertRaises(ValueError):
                    self.call(op,user=key,cmd="start",request_id="role-reject-12345")

    def test_plan_and_ledger_matching_across_calendar_boundary(self):
        self.config(visits=8,mix=only("wellpass"),incidentRate=0,pilot=False,discrepancy=True)
        # Zukünftiges Monatsende für die Kontrolle des automatischen Imports.
        with sim_time("2028-02-29T11:00"):
            stamp=self.play(minutes=15*60)
        self.assertEqual(stamp["at"],"2028-03-01T00:00")
        self.assertEqual(stamp["counts"]["kinds"]["wellpass"],8)
        month=next(t for t in stamp["trace"] if t["kind"]=="month")
        self.assertEqual((month["data"]["period"],month["data"]["differences"]),("2028-02",1))
        self.assertEqual(self.call("state")["today"],"2028-03-01")
        self.assertEqual(self.call("state","Sued")["today"],today())
        self.assertFalse(self.call()["inside"])
        self.assertTrue(self.call("sim.case",id="new-visit")["passed"])

    def test_berlin_dst_nonexistent_hour_and_repeated_hour(self):
        self.config(visits=0,pilot=False)
        self.config("Sued",visits=0,pilot=False)
        with sim_time("2027-03-27T09:00"):
            self.assertEqual(self.play(minutes=17*60)["at"],"2027-03-28T03:00")
        with sim_time("2027-10-30T09:00"):
            a=self.play(site="Sued",minutes=17*60)
            b=self.play(site="Sued",minutes=60)
            self.assertEqual(a["at"],"2027-10-31T02:00")
            self.assertEqual(b["at"],a["at"])
            self.assertEqual(self.play(site="Sued",minutes=60)["at"],"2027-10-31T03:00")
            self.assertEqual(self.play(site="Sued",minutes=1440)["day"],3)

    def test_failure_is_visible_pending_and_no_silent_fallback(self):
        self.config(visits=2,mix=only("day"),incidentRate=0,pilot=False)
        self.call("sim.config",config=dict(payment="failed"))
        stats=self.play(minutes=899)["counts"]
        self.assertEqual((stats["visits"],stats["denied"],stats["granted"]),(2,2,0))
        self.assertEqual(self.call()["inside"],[])
        self.service.backend.close()
        with self.assertRaises(ValueError):self.play(minutes=1)
        self.assertFalse(self.call()["game"]["backend"])
        i=next(p for p in self.call()["people"] if p["kind"]=="day")
        self.assertEqual(self.call("finance.pay",invoice_id=i["invoice_id"],method="paypal")["status"],"unknown")

    def test_observer_log_is_bounded_and_site_scoped(self):
        with closing(connect(self.slot)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            log=sim_engine.Log(db,"Nord")
            for n in range(sim_engine.CAP+2):
                log.add("clock",dict(day=1,token="PRIVATE",name="FREITEXT",ref="not-valid"))
        out=self.call("sim.trace")
        self.assertEqual(len(out["trace"]),sim_engine.CAP)
        self.assertEqual(out["trace"][-1]["id"],3)
        self.assertEqual(len(self.call()["game"]["trace"]),80)
        self.assertNotIn("PRIVATE",json.dumps(out))
        self.assertNotIn("FREITEXT",json.dumps(out))
        self.assertEqual(self.call("sim.trace","Sued")["trace"],[])

    def test_restore_with_running_clock_never_restarts_jobs(self):
        self.config(visits=0)
        self.play("start")
        snapshot=self.slot.parent/"Sicherungen"/self.call("backup")["name"]
        self.play(minutes=1440)
        self.http.server_close()
        restore.restore_backup(self.slot,snapshot)
        self.open()
        self.assertFalse(self.call()["game"]["running"])
        self.assertEqual(self.call()["game"]["day"],1)
        self.assertEqual(self.play(minutes=1440)["counts"]["returns"],1)

    def test_multiple_customers_declined_if_door_latched(self):
        self.config(visits=4,incidentRate=0,mix=only("epassi"))
        self.call("sim.action",action="emergency",request_id="emergency-001")
        clock=self.play(minutes=899)
        self.assertEqual(clock["counts"]["denied"],4)
        self.assertFalse(self.call()["inside"])
        self.assertFalse(any(t["data"].get("op")=="admission" for t in clock["trace"]))

    def test_all_eight_kinds_and_recurring_customers(self):
        self.config(visits=30,incidentRate=0,pilot=False)
        state=self.play(minutes=7*1440)
        counts=state["counts"]
        self.assertTrue(all(v>0 for v in counts["kinds"].values()))
        self.assertEqual(counts["visits"],counts["granted"])
        self.assertLess(counts["new"],counts["visits"])
        self.assertEqual(state["day"],8)
        self.assertEqual(state["at"][:10],str(date.fromisoformat(today())+timedelta(days=7)))
        self.assertEqual(self.call("finance.export")["balance"],self.call("state")["finance"]["summary"]["open"])
