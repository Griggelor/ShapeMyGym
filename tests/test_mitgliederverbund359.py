"""Reale TLS-Prozesse auf dem lokalen Rechner. Nur kurzlebige Übungskonten."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPSConnection
import json
import threading
import time
import unittest

from app.common import AppError, SITES
from app.errors import SessionExpired
from scripts import mitgliederverbund359 as group, teamprofil316


@unittest.skipUnless(teamprofil316.native_supported() or teamprofil316.executable(),
                     "Testidentität benötigt OpenSSL oder die portable Windows-Laufzeit")
class Verbund(unittest.TestCase):
    def call(self, port, device, route, key="", status=200, **body):
        headers = {"Origin": f"https://127.0.0.1:{port}", "Content-Type":"application/json"}
        if key:
            headers["X-Device"] = key
        with closing(HTTPSConnection("127.0.0.1", port, context=device, timeout=15)) as conn:
            conn.connect()
            self.assertEqual(conn.sock.version(), "TLSv1.3")
            conn.request("POST", "/v1/"+route, json.dumps(body).encode(), headers)
            reply = conn.getresponse()
            result = json.loads(reply.read())
            self.assertEqual(reply.status, status, (route,result.get("code")))
            return result

    def test_move_replace_revoke_and_restart(self):
        with group.laboratory() as (folder, coord, accounts, devices), group.process(folder) as b:
            old, keep, new = devices
            pending = {}
            with group.process(folder) as a:
                for site in SITES:
                    account = accounts[site]
                    first = self.call(a, old, "signin", **dict(account,label="Mobil"))
                    second = self.call(b, keep, "signin", **dict(account,label="Tablet"))
                    key = first["device"]
                    home = self.call(b, old, "home", key, version=1)
                    self.assertEqual(home["site"], site)
                    course = next(c for c in home["courses"] if not c["position"] and c["booked"] < c["capacity"])
                    order = dict(version=1,id=course["id"], intent="book", revision=course["revision"],
                                 request_id="verbund359-platz")
                    self.assertFalse(self.call(a, old, "booking", key, **order).get("duplicate"))
                    self.assertTrue(self.call(b, old, "booking", key, **order)["duplicate"])
                    # Ein bereits aktives Tablet darf beim Ersatz keinen zweiten Platz verlieren.
                    self.call(a, keep, "signin", status=409, replace=first["id"], **account)
                    self.assertEqual(len(self.call(b, keep, "devices",second["device"],version=1)["items"]),2)
                    replacement = self.call(b, new, "signin", replace=first["id"], **dict(account,label="Ersatz"))
                    self.call(a, old, "home", key, 401, version=1)
                    self.call(a, old, "signin", status=403, **account)
                    self.assertEqual(self.call(a, new, "receipt", replacement["device"], version=1,
                        request_id=order["request_id"])["status"], "confirmed")
                    pending[site] = (second, replacement)
            with group.process(folder) as again:
                for site in SITES:
                    second, replacement = pending[site]
                    self.assertEqual(self.call(again, keep,"home",second["device"],version=1)["site"], site)
                    rows = self.call(again, keep,"devices",second["device"],version=1,
                                     revoke=replacement["id"])["items"]
                    self.assertEqual(rows,[dict(id=second["id"],label="Tablet",current=True)])
                    self.call(b,new,"home",replacement["device"],401,version=1)
                    self.call(b,new,"signin",status=403,**accounts[site])
                    self.call(b,keep,"logout",second["device"])
                    self.call(again,keep,"home",second["device"],401,version=1)
                    self.call(again,keep,"signin",**accounts[site])
                coord.path.rename(folder/"Pause")
                try:
                    self.call(again,keep,"signin",status=503,**accounts["Nord"])
                    self.call(b,old,"signin",status=503,**accounts["Sued"])
                finally:
                    (folder/"Pause").rename(coord.path)

    def test_last_grant_in_two_processes_survives_restart(self):
        with group.laboratory() as (folder, coord, accounts, devices), group.process(folder) as a:
            with group.process(folder) as b:
                for site in SITES:
                    account = accounts[site]
                    for port in (a,b,a,b):
                        token = self.call(port,devices[0],"signin",**account)["device"]
                        self.call(a,devices[0],"logout",token)
                    gate = threading.Barrier(2,timeout=10)
                    def issue(pair):
                        port, dev = pair
                        gate.wait()
                        with closing(HTTPSConnection("127.0.0.1",port,context=dev,timeout=15)) as conn:
                            conn.request("POST","/v1/signin",json.dumps(account).encode(),
                                {"Origin":f"https://127.0.0.1:{port}", "Content-Type":"application/json"})
                            reply = conn.getresponse()
                            reply.read()
                            return reply.status
                    with ThreadPoolExecutor(2) as pool:
                        self.assertEqual(sorted(pool.map(issue, [(a,devices[0]),(b,devices[1])])), [200,429])
            with group.process(folder) as again:
                for site in SITES:
                    self.call(again,devices[2],"signin",status=429,**accounts[site])

    def test_time_boundaries_generation_and_transaction_rollback(self):
        with group.laboratory() as (_, coord, accounts, _):
            now = [time.monotonic()]
            def clock():
                return now[0]
            a, b = [group.MemberService(coord,clock) for _ in range(2)]
            peer = b"x"*32
            for site in SITES:
                def signin():
                    return a.call(peer,"","devices.signin",accounts[site])["device"]
                key = signin()
                base = now[0]
                for i in range(1,5):
                    now[0] = base + 850*i
                    self.assertEqual(b.call(peer,key,"member.home",dict(version=1))["site"],site)
                now[0] = base + 3600
                with self.assertRaises(SessionExpired):
                    a.call(peer,key,"member.home",dict(version=1))
                key = signin()
                row = next(c for c in b.call(peer,key,"member.home",dict(version=1))["courses"]
                           if not c["position"] and c["booked"] < c["capacity"])
                order = dict(version=1,id=row["id"], intent="book", revision=row["revision"],
                             request_id="verbund359-ablauf")
                # Die Uhr springt exakt beim Abschluss über die Inaktivitätsgrenze.
                times = iter((now[0],now[0]+900))
                b.clock = lambda:next(times)
                with self.assertRaises(SessionExpired):
                    b.call(peer,key,"member.booking",order)
                now[0] += 900
                b.clock = clock
                with self.assertRaises(SessionExpired):
                    a.call(peer,key,"member.home",dict(version=1))
                key = signin()
                receipt = b.call(peer,key,"member.receipt",dict(version=1,request_id=order["request_id"]))
                self.assertEqual(receipt["status"], "unconfirmed")
                self.assertFalse(a.call(peer,key,"member.booking",order).get("duplicate",False))
            plan = coord.prepare(coord.current())
            with self.assertRaises(AppError) as caught:
                signin()
            self.assertEqual(caught.exception.status,503)
            coord.finish(plan)
            c = group.MemberService(coord,clock)
            with self.assertRaises(SessionExpired):
                c.call(peer,key,"member.home",dict(version=1))
            self.assertEqual(c.call(peer,"","devices.signin",accounts[site])["ttl"],3600)

    def test_limit_replacement_is_atomic_and_expires_at_sixty(self):
        with group.laboratory() as (_, coord, accounts, _):
            now = [time.monotonic()]
            def clock():
                return now[0]
            a, b = [group.MemberService(coord,clock) for _ in range(2)]
            old, keep, new = (v*32 for v in (b"x",b"y",b"z"))
            for site in SITES:
                start = now[0]
                for _ in range(4):
                    first = a.call(old,"","devices.signin",accounts[site])
                other = b.call(keep,"","devices.signin",accounts[site])
                now[0] = start + 59.999
                request = dict(accounts[site],replace=first["id"])
                with self.assertRaises(AppError) as error:
                    b.call(new,"","devices.signin",request)
                self.assertEqual(error.exception.status,429)
                self.assertEqual(b.call(old,first["device"],"member.home",dict(version=1))["site"],site)
                now[0] = start + 60
                b.call(new,"","devices.signin",request)
                with self.assertRaises(SessionExpired):
                    a.call(old,first["device"],"member.home",dict(version=1))
                items = group.MemberService(coord,clock).call(keep,other["device"],"devices.account",dict(version=1))
                self.assertEqual(len(items["items"]),2)


class Frist(unittest.TestCase):
    def test_exact_deadlines_survive_clock_precision_changes(self):
        import sqlite3
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(group.SCHEMA)
            # Crossing a power of two can change the spacing between clock readings.
            for start in (1.001, 100.003, 500.002, 1997.003, 16355.005, 32747.003):
                with self.subTest(start=start):
                    db.execute("DELETE FROM windows359")
                    db.execute("INSERT INTO windows359 VALUES('probe', ?, ?)",(b"test",start))
                    group.expire(db,1,start+59.999)
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM windows359").fetchone()[0],1)
                    group.expire(db,1,start+60)
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM windows359").fetchone()[0],0)
