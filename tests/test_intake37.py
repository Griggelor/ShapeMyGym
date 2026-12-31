"""Dateieingang ohne echte Dateien oder fremde Dienste."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from app.intake import Inbox, Invalid, Manager, Retry, Stop, parse


class Sink:
    def __init__(self):
        self.items = {}

    def send(self,op,fields):
        rid = fields["request_id"]
        existed = rid in self.items
        self.items.setdefault(rid,(op,fields))
        return 17,existed


class Connector(Manager):
    def __init__(self,mode="manager",slot="1",db="demo"):
        super().__init__("http://127.0.0.1:39122/#"+"x"*36, "1","Nord")
        self.responses={"link.status":dict(mode=mode,online=True,protocol=1,slot=slot),
                        "info":dict(mode=db,slot=slot),"login":dict(role="admin",session="s"*43),
                        "ops.devices":{"devices":[]},"logout":{},"ops.signal":{"id":3,"duplicate":False}}
        self.calls=[]

    def _post(self,op,**args):
        self.calls.append(op)
        return self.responses[op]


class TestIntake(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)/"Ablage mit Umlaut Ä"
        self.folder=Path(__file__).resolve().parents[1]/"Beispiele"/"Eingang"
        self.box=Inbox(self.root,"1","Nord")
        self.sink=Sink()

    def sample(self):
        return json.loads((self.folder/"Nord"/"02-stoerung.json").read_bytes())

    def test_examples_are_reproducible_even_if_renamed(self):
        with self.box.opened() as b:
            b.examples(self.folder)
            self.assertEqual(b.run(self.sink),dict(neu=3,doppelt=0,fehler=0))
            b.examples(self.folder)
            (b.new/"01-anfrage.eml").rename(b.new/"neu.EML")
            self.assertEqual(b.run(self.sink),dict(neu=0,doppelt=3,fehler=0))
            self.assertEqual({op for op,_ in self.sink.items.values()},{"ops.mail","ops.signal","ops.occupancy"})
            for receipt in b.receipts.glob("*.json"):
                raw=receipt.read_text(encoding="utf-8")
                for private in ("example.invalid","Trainingspause","Testkontakt","probe37","anfrage.eml","Testgerät"):
                    self.assertNotIn(private,raw)
                self.assertEqual(json.loads(raw)["id"],17)

    def test_reject_cross_site_identity_and_untrusted_fields(self):
        doc=self.sample()
        variants=[dict(site="Sued"), dict(eventId=[]),dict(type="ops.release"),
                  dict(data=dict(doc["data"],_site="Sued")),dict(data=dict(doc["data"],request_id="bad")),
                  dict(op="ops.release"),dict(type="signal",data={"code":"A","status":"ok","inspected":True})]
        for kw in variants:
            with self.subTest(kw=kw),self.assertRaises(Invalid):
                parse(json.dumps(dict(doc,**kw)).encode(),".json","Nord")

    def test_only_plain_synthetic_sender_and_right_mailbox(self):
        sample=(self.folder/"Nord"/"01-anfrage.eml").read_bytes()
        for data in (sample.replace(b".invalid",b".de"),sample.replace(b"Nord",b"Sued"),
                     b"From: another@example.invalid\n"+sample,b"X-ShapeMyGym-Standort: Nord\n"+sample):
            with self.assertRaises(Invalid):
                parse(data,".eml","Nord")

    def test_unparseable_and_overlong_files_do_not_block_following_input(self):
        with self.box.opened() as b:
            for n,data in enumerate((b"{}",b'{"v":1,"v":2}',b"\xff",b"["*2400,b"0"*128001)):
                (b.new/f"{n}.json").write_bytes(data)
            (b.new/"mail.eml").write_bytes(b"a"*40001)
            (b.new/"nicht-fertig.part").write_bytes(b"{")
            b.examples(self.folder)
            self.assertEqual(b.run(self.sink),dict(neu=3,doppelt=0,fehler=6))
            self.assertEqual(len(list(b.failed.iterdir())),6)
            self.assertTrue((b.new/"nicht-fertig.part").exists())

    def test_pending_delivery_blocks_later_jobs_then_resumes(self):
        sink=self.sink
        class Fails:
            @staticmethod
            def send(*args):
                sink.send(*args)
                raise Retry("Unklar")
        with self.box.opened() as b:
            b.examples(self.folder)
            with self.assertRaises(Retry):
                b.run(Fails())
            self.assertEqual(len(sink.items),1)
            self.assertEqual(len(list(b.pending.iterdir())),1)
            self.assertEqual(len(list(b.new.iterdir())),2)
            self.assertFalse(list(b.receipts.iterdir()))
        with Inbox(self.root,"1","Nord").opened() as resumed:
            self.assertEqual(resumed.run(sink),dict(neu=2,doppelt=1,fehler=0))

    def test_other_slot_and_studio_are_independent(self):
        with self.box.opened() as b, Inbox(self.root,"1","Sued").opened() as other:
            other.examples(self.folder)
            self.assertEqual(b.run(self.sink)["neu"],0)
            self.assertEqual(other.run(self.sink)["neu"],3)
            self.assertTrue(all(x["_site"]=="Sued" for _,x in self.sink.items.values()))
        with Inbox(self.root,"2","Sued").opened() as b:
            self.assertEqual(b.run(self.sink)["neu"],0)

    def test_reject_linked_files_and_concurrent_consumer(self):
        with self.box.opened() as b:
            with self.assertRaises(Stop):
                with self.box.opened():
                    self.fail("Zweites Übernahmefenster")
            source=self.root/"quelle"
            source.write_bytes(b"{}")
            os.link(source,b.new/"fremde.json")
            with self.assertRaises(Stop):
                b.run(self.sink)
            self.assertTrue(source.exists())
            self.assertFalse(self.sink.items)

    def test_watch_does_not_retry_permanent_rejections(self):
        sink=self.sink
        class Watch:
            def connect(self):
                pass
            def send(self,op,fields):
                if op=="ops.mail":
                    raise Invalid("MANAGER","SMG-123456ABCDEF")
                return sink.send(op,fields)
        with self.box.opened() as b:
            b.examples(self.folder)
            self.assertEqual(b.run(Watch())["fehler"],1)
            self.assertEqual(sum(b.run(Watch()).values()),0)
            receipt=next(b.failed.iterdir()).stem+".json"
            self.assertEqual(json.loads((b.receipts/receipt).read_bytes())["support"],"SMG-123456ABCDEF")

    def test_local_target_only_and_wrong_manager_rejected(self):
        key="z"*36
        for address in ("http://test.invalid:80/#"+key,"http://127.0.0.1:99999/#"+key,
                        "http://127.0.0.1:80/spiel#"+key,"http://127.0.0.1:80/#"+key+"?x=1"):
            with self.assertRaises(Stop):
                Manager(address,"1","Nord")
        for mgr in (Connector(mode="classic"),Connector(slot="3"),Connector(db="leer")):
            with self.assertRaises(Stop):
                mgr.connect()
            self.assertNotIn("login",mgr.calls)

    def test_no_unknown_operation_or_false_receipt(self):
        mgr=Connector()
        mgr.connect()
        with self.assertRaises(Stop):
            mgr.send("ops.release",{"_site":"Nord"})
        with self.assertRaises(Stop):
            mgr.send("ops.signal",{"_site":"Sued"})
        mgr.responses["ops.signal"]={"id":True}
        with self.assertRaises(Retry):
            mgr.send("ops.signal",{"_site":"Nord"})
        mgr.close()
        self.assertNotIn("X-Session",mgr.headers)

    def test_json_event_id_survives_reformat_and_is_scoped(self):
        doc=self.sample()
        def rid(obj,indent):
            return parse(json.dumps(obj,indent=indent).encode(),".json",obj["site"])[1]["request_id"]
        self.assertEqual(rid(doc,1),rid(doc,5))
        self.assertEqual(rid(doc,1),rid(dict(doc,data=dict(doc["data"],status="ok")),1))
        self.assertNotEqual(rid(doc,1),rid(dict(doc,site="Sued"),1))
        self.assertNotEqual(rid(doc,1),rid(dict(doc,eventId="new"),1))

    def test_watch_waits_for_stable_contents_and_preserves_delivery_order(self):
        with self.box.opened() as b:
            seen={}
            b.examples(self.folder)
            path=b.new/"01-anfrage.eml"
            sample=path.read_bytes()
            path.write_bytes(sample[:30])
            self.assertEqual(sum(b.run(self.sink,observed=seen).values()),0)
            path.write_bytes(sample)
            self.assertEqual(sum(b.run(self.sink,observed=seen).values()),0)
            self.assertEqual(b.run(self.sink,observed=seen)["neu"],3)
            self.assertEqual([x[0] for x in self.sink.items.values()],["ops.mail","ops.signal","ops.occupancy"])
            self.assertEqual(seen,{})
