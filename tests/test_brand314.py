"""Betriebsspezifische Auftritte, Rollen und Übertragung auf getrennten Datenbeständen."""
import base64
import json
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from app import branding, lab_store
from app.server import build
from app.common import AppError


def image(colour=(0,140,110,255)):
    return base64.b64encode(bytes(colour)*(96**2)).decode("ascii")


def session(server, who="admin"):
    req=server.service.request
    token=req("","login",dict(login=who))["session"]
    return lambda op,site="Nord",**d:req(token,op,dict(d,_site=site))


def data(site="Nord",request_id="markenprofil-0001",revision=0,**changes):
    draft=branding._defaults(site)
    draft.update(name="Fitness Nord",operator="Musterbetrieb",accent="#216CA3",logo=image())
    draft.update(changes)
    return dict(request_id=request_id,revision=revision,confirmed=True,profile=draft)


class Brand(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=lab_store.slot_path(1,self.root)

    def start(self):
        app=build(self.root/"manager.sqlite3")
        self.addCleanup(app.server_close)
        return app,session(app)

    def test_isolated_default_public_view_and_legacy_member(self):
        app,req=self.start()
        self.assertEqual(req("state")["brand"],dict(branding._defaults("Nord"),revision=0,label="Studio Nord"))
        member=session(app,"mitglied")
        self.assertNotIn("brand",member("member.home",version=1))
        value=req("studio.brandSet",**data())["brand"]
        self.assertEqual(member("member.home",version=1)["brand"],value)
        self.assertEqual(session(app,"service")("state")["brand"],value)
        self.assertEqual(req("state",site="Sued")["brand"]["name"],"ShapeMyGym")
        self.assertNotIn("Musterbetrieb",json.dumps(req("state")["log"]))
        self.assertNotIn(image(),json.dumps(req("state")["log"]))
        self.assertRaises(AppError,member,"member.home",site="Sued",version=1)

    def test_routing_roles_and_preview(self):
        app,req=self.start()
        sample=data()
        source=json.dumps(sample["profile"])
        self.assertEqual(req("studio.brandPreview",source=source)["profile"],sample["profile"])
        self.assertEqual(req("studio.brandRead")["revision"],0)
        self.assertRaises(AppError,req,"studio.brandPreview",site="Sued",source=source)
        self.assertRaises(AppError,req,"studio.brandSet",site="Sued",**sample)
        for who in ("service","mitglied","technik","finanzen"):
            call=session(app,who)
            for op,d in (("brandRead",{}),("brandPreview",{"source":source}),("brandSet",sample)):
                with self.subTest(role=who,verb=op),self.assertRaises(AppError) as err:
                    call("studio."+op,**d)
                self.assertEqual(err.exception.status,403)
        self.assertEqual(req("studio.brandRead")["revision"],0)

    def test_reject_unsafe_logo_colour_fields_and_ambiguous_documents(self):
        _,req=self.start()
        for change in (dict(logo="data:image/svg+xml;foo"),dict(logo="A"*49151+"="),
                       dict(logo="A"*49152),dict(logo="A"*49155),dict(logo=None),
                       dict(name=""),dict(name="  Demo"),dict(name="a"*41),dict(name="=1+1"),
                       dict(operator="Firma\n<link>"),dict(operator="a"*61),dict(accent="#abc"),
                       dict(accent="#FFFFFF;background:red"),dict(format="shapemygym.brand/0"),
                       dict(hidden="fremd")):
            with self.subTest(key=next(iter(change))),self.assertRaises(AppError):
                req("studio.brandSet",**data(**change))
        for source in ('{"format":0,"format":1}','{}'.ljust(56*1024+1),'[]'):
            self.assertRaises(AppError,req,"studio.brandPreview",source=source)
        for change in (dict(confirmed=1),dict(revision=False),dict(request_id="")):
            self.assertRaises(AppError,req,"studio.brandSet",**dict(data(),**change))
        self.assertEqual(req("studio.brandRead")["revision"],0)

    def test_receipt_parallel_and_stale(self):
        _,req=self.start()
        sample=data(accent="#abcdEf")
        with ThreadPoolExecutor(max_workers=2) as pool:
            result=list(pool.map(lambda _:req("studio.brandSet",**sample),range(2)))
        self.assertEqual(sorted(r["repeat"] for r in result),[False,True])
        self.assertEqual(req("studio.brandRead")["accent"],"#ABCDEF")
        self.assertRaises(AppError,req,"studio.brandSet",**data(name="Andere"))
        with self.assertRaises(AppError) as err:
            req("studio.brandSet",**data(request_id="markenprofil-alt"))
        self.assertEqual(err.exception.status,409)
        other=data(site="Sued",name="Nord Ost")
        self.assertFalse(req("studio.brandSet",site="Sued",**other)["repeat"])
        req("studio.brandSet",**data(request_id="markenprofil-0002",revision=1,logo="",name="ShapeMyGym"))
        result=req("studio.brandSet",**sample)
        self.assertTrue(result["repeat"])
        self.assertEqual((result["brand"]["logo"],result["brand"]["revision"]),("",2))
        self.assertEqual(req("studio.brandRead",site="Sued")["name"],"Nord Ost")

    def test_split_display_and_restore(self):
        from app.link_server import build_server
        from app.link_manager import build_manager
        from app.link_protocol import NAME
        from labor_restore import install
        with build_server(self.path) as server,build_manager(self.path.with_name(NAME)) as mgr:
            game=session(server)
            req=session(mgr)
            initial=req("studio.profileRead")["profile"]
            req("studio.profileSet",revision=0,request_id="standort-0314",
                profile=dict(initial,label="Nord Test"),confirmed=True)
            self.assertEqual(session(mgr,"mitglied")("member.home",version=1)["brand"]["label"],"Nord Test")
            identity=req("studio.brandSet",**data())["brand"]
            self.assertEqual(identity,game("sim.state")["brand"])
            self.assertEqual(identity["label"],"Nord Test")
            self.assertEqual(game("sim.state",site="Sued")["brand"]["name"],"ShapeMyGym")
            self.assertEqual(game("sim.action",action="visit",request_id="besuch-am-ort",
                                  params=dict(contract_id=1))["state"]["brand"],identity)
            backup=self.path.parent.parent/"Sicherungen"/req("backup")["name"]
        duplicate=self.root/"Ziel"
        self.assertIsNone(install(1,backup,duplicate))
        with build(lab_store.slot_path(1,duplicate),simulator=True) as restored:
            self.assertEqual(session(restored)("sim.state")["brand"],identity)
            self.assertEqual(session(restored,"mitglied")("member.home",version=1)["brand"],identity)
