"""Verhindert unbemerkte Änderungen des veröffentlichten lokalen Testprofils."""
import json
from pathlib import Path
import tempfile
import unittest

from app import lab_store, link_protocol as wire
from app.link_manager import build_manager
from app.link_server import build_server
from tests.ersatz import substitute


DOCS=Path(__file__).resolve().parents[1]/"docs"


class Contract(unittest.TestCase):
    def test_features_limits_and_partner_contract(self):
        doc=json.loads((DOCS/"Laborvertrag-v1.json").read_text(encoding="utf-8"))
        self.assertEqual({k:doc[k] for k in doc["profileFields"]},wire.profile())
        self.assertEqual(doc["transport"]["address"],wire.ADDRESS)
        self.assertEqual(doc["transport"]["limitsBytes"],dict(
            hello=4096,request=wire.MAX_REQUEST,reply=wire.MAX_REPLY,snapshot=wire.BACKUP_BYTES))
        api=json.loads((DOCS/doc["partnerApi"]).read_text(encoding="utf-8"))
        route=api["paths"]["/v1/ready"]["post"]
        self.assertEqual(api["components"]["securitySchemes"][next(iter(route["security"][0]))]["name"],"X-Test-Key")
        self.assertEqual(set(route["responses"]["200"]["content"]["application/json"]["schema"]["required"]),{"v","callback"})

    def test_optional_features_on_manager_connection(self):
        doc=json.loads((DOCS/"Laborvertrag-v1.json").read_text(encoding="utf-8"))
        optional=doc["optionalManagerFeatures"]
        self.assertCountEqual(optional,["kapri.eui64.v1","operations.v1","facility.v1","brand.v1"])
        self.assertTrue(set(optional).isdisjoint(doc["features"]))
        send=wire.send
        offered=[]

        def capture(sock,message,*args,**kwargs):
            # Nur die Funktionsnamen festhalten. Bei weiteren Verbindungen
            # Manager mit weniger Funktionen auf demselben Spielstand nachstellen.
            if message.get("type")=="attach":
                offered.append(list(message["features"]))
                if subset is not None:
                    message=dict(message,features=doc["features"]+subset)
            return send(sock,message,*args,**kwargs)

        with tempfile.TemporaryDirectory() as root:
            path=lab_store.slot_path(1,Path(root))
            with build_server(path) as server, substitute(wire,"send",capture):
                for subset in (None,["operations.v1","brand.v1"],["kapri.eui64.v1","brand.v1"],[]):
                    with self.subTest(subset=subset), build_manager(path.with_name(wire.NAME)):
                        self.assertEqual(len(offered),1)
                        self.assertCountEqual(offered.pop(),doc["features"]+optional)
                        expected=optional if subset is None else subset
                        request=server.service.request
                        key=request("","login",dict(login="admin"))["session"]
                        state=request(key,"sim.state",dict(_site="Nord"))
                        self.assertIs(server.service.backend.kapri_eui64,"kapri.eui64.v1" in expected)
                        self.assertIs(state["events36"]["supported"],"operations.v1" in expected)
                        self.assertIs(state["facilityLinked"],"facility.v1" in expected)
                        self.assertEqual("brand" in state,"brand.v1" in expected)
