"""Verhindert unbemerkte Änderungen des veröffentlichten lokalen Testprofils."""
import json
from pathlib import Path
import unittest

from app import link_protocol as wire


class Contract(unittest.TestCase):
    def test_features_limits_and_partner_contract(self):
        docs=Path(__file__).resolve().parents[1]/"docs"
        doc=json.loads((docs/"Laborvertrag-v1.json").read_text(encoding="utf-8"))
        self.assertEqual({k:doc[k] for k in doc["profileFields"]},wire.profile())
        self.assertEqual(doc["transport"]["address"],wire.ADDRESS)
        self.assertEqual(doc["transport"]["limitsBytes"],dict(
            hello=4096,request=wire.MAX_REQUEST,reply=wire.MAX_REPLY,snapshot=wire.BACKUP_BYTES))
        api=json.loads((docs/doc["partnerApi"]).read_text(encoding="utf-8"))
        route=api["paths"]["/v1/ready"]["post"]
        self.assertEqual(api["components"]["securitySchemes"][next(iter(route["security"][0]))]["name"],"X-Test-Key")
        self.assertEqual(set(route["responses"]["200"]["content"]["application/json"]["schema"]["required"]),{"v","callback"})
