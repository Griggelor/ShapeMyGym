"""Hinweisfotos mit synthetischen Testmustern. Keine Dateien oder Geräte der Benutzer."""
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import struct
import unittest
import zlib

from app import diagnostics, message_photo
from app.common import AppError
from app.db import connect
from scripts.mobileprobe39 import Phone, pair, request
from tests import test_member38, test_mobile39


def frame(width=6,height=4):
    pixels=(b'\xff\xfe\xfb'*2+b'\x11\x97\xe0'*2)*(width*height//4+1)
    return dict(width=width,height=height,
                rgb=base64.urlsafe_b64encode(pixels[:width*height*3]).decode("ascii"))


class Photo(unittest.TestCase):
    def setUp(self):
        self.m=test_member38.Members()
        self.addCleanup(self.m.doCleanups)
        self.m.setUp()
        self.f=self.m.f

    def get(self,mid,user="admin",**d):
        return self.m.call("ops.photo",id=mid,user=user,**d)

    def test_on_demand_only_and_png_roundtrip(self):
        pic=frame()
        mid=self.m.send(photo=pic)["id"]
        views=[self.m.app()["mailbox"]["items"],self.m.app("inbox")["items"],
               self.m.app("inbox",id=mid)["items"],self.m.ops()["mail"]]
        for items in views:
            self.assertTrue(items[0]["photo"])
            self.assertNotIn(pic["rgb"],json.dumps(items))
            self.assertNotIn("base64,",json.dumps(items))
        content=self.m.app("inbox",id=mid,photo=True)["image"]
        self.assertEqual(self.get(mid)["image"],content)
        self.assertEqual(self.get(mid,user="service")["image"],content)
        scheme,data=content.split(",")
        self.assertEqual(scheme,"data:image/png;base64")
        binary=base64.b64decode(data,validate=True)
        self.assertEqual(binary[:8],b"\x89PNG\r\n\x1a\n")
        binary=binary[8:]
        parts=[]
        while binary:
            length,tag=struct.unpack(">I4s",binary[:8])
            payload=binary[8:8+length]
            check=binary[8+length:12+length]
            self.assertEqual(struct.pack(">I",zlib.crc32(tag+payload)),check)
            parts.append((tag,payload))
            binary=binary[12+length:]
        self.assertEqual([x for x,_ in parts],[b"IHDR",b"IDAT",b"IEND"])
        self.assertEqual(struct.unpack(">IIBBBBB",parts[0][1]),(6,4,8,2,0,0,0))
        rgb=base64.urlsafe_b64decode(pic["rgb"])
        self.assertEqual(zlib.decompress(parts[1][1]),
                         b"".join(b"\x00"+rgb[i:i+18] for i in range(0,len(rgb),18)))

    def test_reassignment_and_membership(self):
        mid=self.m.send(photo=frame())["id"]
        self.assertRaises(AppError,self.m.app,"inbox",id=mid,user="gast",photo=True)
        self.assertRaises(AppError,self.get,mid,user="admin",location="Sued")
        self.assertRaises(AppError,self.m.ops,"removePhoto",id=mid,site="Sued",confirmed=True)
        for user in ("technik","finanzen","mitglied","gast"):
            self.assertRaises(AppError,self.get,mid,user=user)
            self.assertRaises(AppError,self.m.ops,"removePhoto",id=mid,user=user,confirmed=True)
        target=self.m.triage(mid)
        self.m.call("studio.task_claim",user="admin",id=target["task_id"])
        self.assertNotIn("photo",self.m.ops(user="service")["mail"][0])
        self.assertRaises(AppError,self.get,mid,user="service")
        self.assertRaises(AppError,self.m.ops,"removePhoto",user="service",id=mid,confirmed=True)
        self.assertEqual(self.get(mid)["image"],self.m.app("inbox",id=mid,photo=True)["image"])

    def test_replay_deletion_and_restart(self):
        pic=frame()
        rid="foto-314-wiederholen"
        msg=self.m.send(request_id=rid,photo=pic)
        self.assertEqual(dict(msg,duplicate=True),self.m.send(request_id=rid,photo=pic))
        self.assertRaises(AppError,self.m.send,request_id=rid,photo=frame(4,6))
        self.assertRaises(AppError,self.m.send,request_id=rid)
        mid=msg["id"]
        before=self.get(mid)
        self.f.login()
        self.assertEqual(self.get(mid),before)
        args=dict(id=mid,request_id="foto-314-entfernen",user="service")
        for value in (False,1,"ja"):
            self.assertRaises(AppError,self.m.ops,"removePhoto",**args,confirmed=value)
        deleted=self.m.ops("removePhoto",**args,confirmed=True)
        self.assertEqual(deleted,dict(id=mid,removed=True,duplicate=False))
        self.assertTrue(self.m.ops("removePhoto",**args,confirmed=True)["duplicate"])
        self.assertRaises(AppError,self.m.ops,"removePhoto",**dict(args,user="admin"),confirmed=True)
        self.assertTrue(self.m.send(request_id=rid,photo=pic)["duplicate"])
        self.assertRaises(AppError,self.get,mid)
        self.assertRaises(AppError,self.m.app,"inbox",id=mid,photo=True)
        self.assertNotIn("photo",self.m.app("inbox",id=mid)["items"][0])
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM meta WHERE key LIKE '%.photo1.%'"),0)
        self.assertEqual(self.m.ops()["mailTotal"],1)

    def test_strict_shape_topics_and_no_commands(self):
        pic=frame()
        for bad in (None,False,[],dict(pic,width=True),dict(pic,height=0),dict(pic,width=321),
                    dict(pic,name="test"),dict(pic,exif="test"),dict(pic,rgb="x"),
                    dict(pic,rgb=4),dict(pic,rgb="!"*len(pic["rgb"])),frame(241,241),
                    dict(pic,rgb="ü"*len(pic["rgb"])),dict(pic,rgb="A"*len(pic["rgb"])+"=")):
            with self.assertRaises(AppError):self.m.send(photo=bad)
        for topic in ("payment","course"):
            self.assertRaises(AppError,self.m.send,photo=pic,topic=topic)
        self.assertEqual(self.m.ops()["mailTotal"],0)
        self.assertRaises(AppError,self.m.app,"inbox",photo=True)
        for topic in ("complaint","device","other"):
            mid=self.m.send(topic=topic,photo=pic)["id"]
            self.assertRaises(AppError,self.m.app,"inbox",id=mid,photo=1)
            self.assertRaises(AppError,self.get,mid,owner=1)
        self.assertNotIn("photo",self.m.app("inbox",id=self.m.send()["id"])["items"][0])

    def test_parallel_retries_and_quotas(self):
        args=dict(request_id="foto-314-parallel",photo=frame())
        with ThreadPoolExecutor(4) as pool:
            receipts=list(pool.map(lambda unused:self.m.send(**args),range(4)))
        mid=receipts[0]["id"]
        self.assertEqual({row["id"] for row in receipts},{mid})
        self.assertEqual(sum(bool(x.get("duplicate")) for x in receipts),3)
        for i in range(message_photo.MAX_PER_MEMBER-1):self.m.send(photo=frame())
        self.assertRaises(AppError,self.m.send,photo=frame())
        self.m.send()
        self.m.ops("removePhoto",id=mid,confirmed=True)
        self.m.send(photo=frame())
        self.assertEqual(self.m.ops()["mailTotal"],message_photo.MAX_PER_MEMBER+2)
        for account in ("gast","wellpass"):
            for i in range(message_photo.MAX_PER_MEMBER):self.m.send(photo=frame(),user=account)
        self.assertEqual(self.f.scalar("SELECT COUNT(*) FROM meta WHERE key LIKE '%.photo1.%'"),
                         message_photo.MAX_PER_SITE)
        session=self.f.app.request("", "register",dict(
            site="Nord",login="foto314-mal",name="Ari Beispiel",email="foto314@example.invalid",
            password="Nur Testkonto 314",birth="1990-01-01",consent="yes"))["session"]
        self.f.users["ari"]=session
        self.assertRaises(AppError,self.m.send,photo=frame(),user="ari")
        self.assertFalse(self.m.app(user="ari")["mailbox"]["items"])

    def test_contract_covers_optional_extensions(self):
        versions=json.loads((Path(__file__).resolve().parents[1]/"docs/Mitglieder-App.openapi.json").read_bytes())
        schemas=versions["components"]["schemas"]
        for key,field in [("Home","brand"),("Message","photo"),("MessageRequest","photo"),
                          ("ConversationRequest","photo"),("Mailbox","image")]:
            self.assertIn(field,schemas[key]["properties"])
            self.assertNotIn(field,schemas[key]["required"])
        self.assertEqual(schemas["HintRGB"]["properties"]["rgb"]["maxLength"],320*240*4)
        self.assertEqual(schemas["HintRGB"]["additionalProperties"],False)


class PhotoHTTP(unittest.TestCase):
    def setUp(self):
        test_mobile39.Mobile.setUp(self)

    def test_portrait_over_separate_port_and_private_diagnostics(self):
        key="bild-314-nicht-im-log"
        pic=frame(240,320)
        device=Phone(self.grant)
        other=Phone(pair(self.b,"Andere"))
        msg=dict(topic="device",subject="Laufband",body="Rolle",request_id=key,photo=pic)
        mid=device.call("message",**msg)["id"]
        self.assertTrue(device.call("message",**msg)["duplicate"])
        target=device.call("inbox",id=mid,photo=True)
        self.assertTrue(target["image"].startswith("data:image/png;base64,"))
        other.call("inbox",id=mid,photo=True,status=403)
        self.assertNotIn(pic["rgb"],json.dumps(device.call("home")))
        self.assertEqual(request(self.url,"/v1/home","x"*32769,device.key)[0],413)
        self.assertEqual(request(self.url,"/v1/message","x"*344065,device.key)[0],413)
        with closing(connect(self.server.service.path)) as db:
            audit=json.dumps([list(row) for row in db.execute("SELECT actor,detail FROM audit")])
            self.assertNotIn(pic["rgb"][:48],audit)
        logs=diagnostics.store_path(self.server.service.path).read_bytes()
        self.assertNotIn(pic["rgb"][:48].encode(),logs)
        self.assertNotIn(key.encode(),logs)
        self.assertNotIn(target["image"][:48].encode(),logs)
