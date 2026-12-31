"""Offline-Aktivität der Android-Demo. Rein lokal mit beiden Python-Laufzeiten ausführbar."""
from hashlib import sha1
from pathlib import Path
import runpy
from struct import unpack_from
import unittest
import xml.etree.ElementTree as ET
from zlib import adler32

HOST = Path(__file__).resolve().parents[1] / "mobile/android-offline"
ANDROID = "{http://schemas.android.com/apk/res/android}"
START = "de.shapemygym.club.offline.OfflineActivity"


class IsolatedAndroidDemo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = runpy.run_path(str(HOST / "host.py"))["build"]()
        cls.dex = cls.files["classes.dex"]
        cls.verify = staticmethod(runpy.run_path(str(HOST / "check_host.py"))["check"])

    def test_exact_package_contents_and_determinism(self):
        self.assertEqual(set(self.files), {"AndroidManifest.xml", "classes.dex", "resources.arsc",
                                          "res/drawable-nodpi/club_mark.png"})
        self.assertEqual(self.files, runpy.run_path(str(HOST / "host.py"))["build"]())
        self.assertEqual(self.files["res/drawable-nodpi/club_mark.png"],
                         (HOST.parent / "ios/Assets.xcassets/AppIcon.appiconset/AppIcon.png").read_bytes())
        for name, kind, size in (("AndroidManifest.xml", 3, 8), ("resources.arsc", 2, 12)):
            self.assertEqual(unpack_from("<HHI", self.files[name]), (kind, size, len(self.files[name])))

    def test_manifest_without_permissions_or_deep_links(self):
        root = ET.parse(HOST / "AndroidManifest.xml").getroot()
        self.assertEqual(root.get("package"), "de.shapemygym.club.offline")
        self.assertEqual([x.tag for x in root], ["uses-sdk", "application"])
        self.assertEqual(root[0].attrib, {ANDROID + "minSdkVersion": "28", ANDROID + "targetSdkVersion": "34"})
        app = root[1]
        self.assertEqual(app.get(ANDROID + "label"), "ShapeMyGym Demo")
        self.assertEqual(app.get(ANDROID + "icon"), "@drawable/club_mark")
        self.assertEqual(root.get(ANDROID + "versionCode"), "32500")
        self.assertEqual(root.get(ANDROID + "versionName"), "3.25.0")
        for name in ("debuggable", "allowBackup", "usesCleartextTraffic"):
            self.assertEqual(app.get(ANDROID + name), "false")
        self.assertEqual([x.tag for x in app.iter()], ["application", "activity", "intent-filter",
                                                       "action", "category"])
        self.assertEqual(app[0].get(ANDROID + "name"), START)
        self.assertEqual(app[0].get(ANDROID + "exported"), "true")
        self.assertEqual(app[0][0][0].get(ANDROID + "name"), "android.intent.action.MAIN")
        self.assertEqual(app[0][0][1].get(ANDROID + "name"), "android.intent.category.LAUNCHER")

    def test_native_brand_and_back_callback(self):
        reference = (HOST / "OfflineActivity.java").read_text(encoding="utf-8")
        self.assertIn("package de.shapemygym.club.offline;", reference)
        callback = "typeof window.shapemygymNativeBack==='function'&&window.shapemygymNativeBack()"
        self.assertIn(callback, reference)
        self.assertEqual(self.dex.count(callback.encode("ascii")), 1)

    def test_dex_integrity_and_fixed_entry(self):
        self.assertEqual(self.dex[:8], b"dex\n035\0")
        self.assertEqual(unpack_from("<I", self.dex, 8)[0], adler32(self.dex[12:]))
        self.assertEqual(self.dex[12:32], sha1(self.dex[32:]).digest())
        self.assertEqual(unpack_from("<III", self.dex, 32), (len(self.dex), 112, 0x12345678))
        self.assertEqual(self.dex.count(b"file:///android_asset/club/index.html"), 1)
        self.assertIn(("L" + START.replace(".", "/") + ";").encode(), self.dex)
        for word in (b"http:", b"https:", b"getIntent", b"openConnection",
                     b"Runtime;", b"java/lang/reflect/", b"loadLibrary", b"Ljava/io/File", b"Ljava/net/"):
            self.assertNotIn(word, self.dex)

        self.assertEqual(self.dex.count(b"Ljava/io/"), 2)
        for word in (b"addJavascriptInterface", b"takePhoto", b"GymCamera",
                     b"Ljava/io/OutputStream;", b"Ljava/io/ByteArrayOutputStream;"):
            self.assertEqual(self.dex.count(word), 1)

    def test_host_detects_changed_capture_policy(self):
        for before, after in ((b"GymCamera", b"GymCamerb"), (b".IMAGE_CAPTURE", b".IMAGE_CAPTURX"),
                              (b"JavascriptInterface;", b"JavascriptInterfaca;")):
            with self.subTest(before=before), self.assertRaises(ValueError):
                self.verify(self.dex.replace(before, after))

    def test_startup_and_back_behaviour_with_standins(self):
        self.assertEqual(self.verify(self.dex), dict(passed=True, methods=7, cameraCases=12, startupCalls=18,
                        modeledCalls=90, backBranches=2, webSettings=9, androidRuntime=False))

    def test_model_rejects_mismatched_target_and_wrong_back_result(self):
        for before, after in ((b"/index.html", b"/other.html"), (b"\x04true\0", b"\x04null\0")):
            with self.subTest(before=before):
                self.assertEqual(self.dex.count(before), 1)
                with self.assertRaises(ValueError):
                    self.verify(self.dex.replace(before, after))


if __name__ == "__main__":
    unittest.main()
