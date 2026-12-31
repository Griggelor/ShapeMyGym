"""Dateivertrag der eigenen, separat signierten Android-Demo."""
import base64
import hashlib
import json
import re
import runpy
import unittest

from scripts import check_apk312 as apk


class OfflinePackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host = runpy.run_path(str(apk.HOST/"host.py"))["build"]()
        cls.files = apk.assets()
        cls.payload = apk.page(cls.files)

    def test_compiled_identity_and_logo(self):
        self.assertEqual(apk.manifest(self.host["AndroidManifest.xml"]), apk.PACKAGE)
        apk.resources(self.host["resources.arsc"])
        self.assertEqual(len(self.files),18)

    def test_offline_brand_contract(self):
        self.assertEqual(apk.NAME, "ShapeMyGym_3.26.0_Offline.apk")
        self.assertEqual(apk.JAR_HEADER, ("META-INF/MANIFEST.MF", "META-INF/SMG.SF", "META-INF/SMG.RSA"))
        self.assertIn("<title>ShapeMyGym · Mitglieder-App</title>".encode(), self.payload)
        for old, new in ((b"shapemygym", b"shapemygyn"), (b"ShapeMyGym Demo", b"ShapeMyGym Test")):
            with self.subTest(field=old), self.assertRaises(ValueError):
                apk.manifest(self.host["AndroidManifest.xml"].replace(old, new))
        invalid = self.host["resources.arsc"].replace("shapemygym".encode("utf-16le"), "shapemygyn".encode("utf-16le"))
        with self.assertRaises(ValueError):
            apk.resources(invalid)

    def test_compiled_policy_guard(self):
        original = self.host["AndroidManifest.xml"]
        for before, after in ((b'category', b'activity'),(b'3.26.0', b'1.00.0'),
                              (b'targetSdkVersion', b'other_SdkVersion')):
            with self.subTest(field=before), self.assertRaises(ValueError):
                apk.manifest(original.replace(before,after))
        with self.assertRaises(ValueError):
            apk.resources(self.host["resources.arsc"].replace(b'club_mark.png',b'club_mork.png'))

    def test_closed_page(self):
        self.assertNotRegex(self.payload, rb'<script\s+src=|<link rel="stylesheet"|<script defer')
        self.assertIn(b"connect-src 'none'", self.payload)
        self.assertIn(b"form-action 'none'", self.payload)
        codes = re.findall(rb"<script>(.*?)</script>", self.payload, re.S)
        self.assertEqual(len(codes),sum(k.endswith(".js") for k in self.files))
        self.assertEqual(re.findall(rb"'sha256-([a-zA-Z0-9/=+]+)'", self.payload),
                         [base64.b64encode(hashlib.sha256(c).digest()) for c in codes])
        self.assertIn(self.files["static/interval.js"].replace(b"\r\n",b"\n"),codes)

    def test_unexpected_content(self):
        for changed in ({"other": b""}, {"static/member.js": b"</ScRipt>"},
                        {"index.html": self.files["index.html"]*2},
                        {"index.html": self.files["index.html"].replace(b"connect-src",b"unknown-src")}):
            with self.assertRaises(ValueError):
                apk.page({**self.files, **changed})

    def test_offline_page_uses_current_callbacks(self):
        for callback in (b"shapemygymNativeResult", b"shapemygymNativeBack", b"shapemygymNativeLifecycle"):
            self.assertIn(b"window." + callback + b"=", self.payload)
        self.assertIn(b"shapemygymNativeBack", self.host["classes.dex"])
        for folder in ("Vorschau", "android/app/src/main/assets/club", "ios/Club"):
            root = apk.ROOT / "mobile" / folder
            with self.subTest(folder=folder):
                files = {f.relative_to(root).as_posix():f.read_bytes() for f in root.rglob("*") if f.is_file()}
                self.assertEqual(files, self.files)

    def test_build_report(self):
        expected = json.loads((apk.ROOT/"mobile/Android-Pilot324.json").read_bytes())
        self.assertEqual(expected["webSha256"], hashlib.sha256(self.payload).hexdigest())
        self.assertEqual(expected["permissions"],[])
        self.assertEqual(expected["name"],apk.NAME)
        self.assertEqual(expected["version"],"3.26.0")
        self.assertEqual(expected["versionCode"],32600)
        self.assertEqual(expected["package"],"de.shapemygym.club.offline")
        self.assertEqual(expected["package"],apk.PACKAGE)
        path = apk.ROOT/"mobile"/apk.NAME
        if path.exists():
            self.assertEqual(apk.check(path)["bytes"],expected["bytes"])
