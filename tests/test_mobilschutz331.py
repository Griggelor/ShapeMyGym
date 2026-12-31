"""Paketregeln und Quellverträge der Piloten. Keine Verbindung und kein Gerätezugriff."""
from pathlib import Path
import plistlib
import re
import unittest
import xml.etree.ElementTree as ET


MOBILE = Path(__file__).resolve().parents[1] / "mobile"
MAIN = MOBILE / "android/app/src/main"
JAVA = MAIN / "java/de/shapemygym/club"
IOS = MOBILE / "ios"
ANDROID = "{http://schemas.android.com/apk/res/android}"


def java(name):
    return (JAVA / f"{name}.java").read_text(encoding="utf-8")


def swift(name):
    return (IOS / "Sources" / f"{name}.swift").read_text(encoding="utf-8")


class Mobilschutz(unittest.TestCase):
    def test_android_permissions_follow_build_and_mode(self):
        for folder, expected in ((MOBILE / "android-offline", []), (MAIN, ["android.permission.INTERNET"])):
            with self.subTest(folder=folder.name):
                manifest = ET.parse(folder / "AndroidManifest.xml").getroot()
                self.assertEqual([item.get(ANDROID + "name") for item in manifest
                                  if item.tag.startswith("uses-permission")], expected)
                app = manifest.find("application")
                self.assertEqual(app.get(ANDROID + "allowBackup"), "false")
                self.assertEqual(app.get(ANDROID + "usesCleartextTraffic"), "false")
        self.assertIn("port == 0 ? null : new AppServer(port)", java("ClubBridge"))
        self.assertIn("setBlockNetworkLoads(true)", java("ClubPage"))
        self.assertNotIn("takePersistableUriPermission", java("MainActivity") + java("PhotoInput"))

    def test_android_data_extraction_covers_cloud_and_device(self):
        app = ET.parse(MAIN / "AndroidManifest.xml").find("application")
        self.assertEqual(app.get(ANDROID + "fullBackupContent"), "false")
        path = app.get(ANDROID + "dataExtractionRules")
        self.assertRegex(path, r"^@xml/[a-z_]+$")
        rules = ET.parse(MAIN / "res" / (path[1:] + ".xml")).getroot()
        self.assertEqual(rules.tag, "data-extraction-rules")
        self.assertCountEqual([group.tag for group in rules], ["cloud-backup", "device-transfer"])
        domains = {"root", "file", "database", "sharedpref"}
        domains.update({"device_" + name for name in domains}, {"external"})
        for group in rules:
            with self.subTest(mode=group.tag):
                self.assertCountEqual([(rule.tag, rule.attrib) for rule in group],
                                      [("exclude", {"domain": name, "path": "."}) for name in domains])

    def test_ios_camera_purpose_without_background_or_live_media(self):
        info = plistlib.loads((IOS / "Info.plist").read_bytes())
        self.assertEqual({key for key in info if key.endswith("UsageDescription")},
                         {"NSCameraUsageDescription"})
        self.assertFalse({"NSAppTransportSecurity", "UIBackgroundModes", "UIFileSharingEnabled",
                          "LSSupportsOpeningDocumentsInPlace"} & info.keys())
        self.assertIn("openDemo() { open(nil) }", swift("StartScreen"))
        screen = swift("ClubScreen")
        self.assertIn("web.uiDelegate = self", screen)
        capture = screen.split("requestMediaCapturePermissionFor", 1)[1].split("}", 1)[0]
        self.assertEqual(re.findall(r"decisionHandler\(\.(\w+)\)", capture), ["deny"])
        self.assertIn("websiteDataStore = .nonPersistent()", screen)

    def test_transports_use_only_the_same_five_application_headers(self):
        # Header aus dem App-Code. Systemseitige HTTP-Header entstehen erst auf dem Gerät.
        android = java("AppServer")
        ios = swift("ManagerConnection")
        expected = ["Origin", "X-Device", "Accept", "Content-Type", "Cache-Control"]
        self.assertCountEqual(re.findall(r'connection\.(?:set|add)RequestProperty\("([^"]+)"', android),
                              expected)
        self.assertCountEqual(re.findall(r'forHTTPHeaderField: "([^"]+)"', ios), expected)
        self.assertIn('"Cache-Control", "no-store"', android)
        self.assertIn('"no-store", forHTTPHeaderField: "Cache-Control"', ios)
        self.assertIn("connection.setUseCaches(false)", android)
        self.assertIn("connection.setAllowUserInteraction(false)", android)
        self.assertIn("Arrays.fill(body, (byte) 0)", android)
        config = dict(re.findall(r"config\.(\w+)\s*=\s*(\S+)", ios))
        for key, value in {"tlsMinimumSupportedProtocolVersion": ".TLSv13", "urlCache": "nil",
                           "httpCookieAcceptPolicy": ".never", "httpShouldSetCookies": "false",
                           "httpCookieStorage": "nil", "urlCredentialStorage": "nil",
                           "allowsCellularAccess": "false", "waitsForConnectivity": "false"}.items():
            self.assertEqual(config.get(key), value, key)
        self.assertIn("request.httpShouldHandleCookies = false", ios)

    def test_android_view_state_stays_in_memory(self):
        page = java("ClubPage")
        for setting in ("setSaveEnabled(false)", "setSaveFromParentEnabled(false)",
                        "IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS",
                        "IMPORTANT_FOR_CONTENT_CAPTURE_NO_EXCLUDE_DESCENDANTS",
                        "setCacheMode(WebSettings.LOAD_NO_CACHE)", "setDomStorageEnabled(false)"):
            self.assertIn(setting, page)
        port = ET.parse(MAIN / "res/layout/start.xml").find(".//EditText")
        self.assertEqual(port.get(ANDROID + "saveEnabled"), "false")
        self.assertIn("flagNoPersonalizedLearning", port.get(ANDROID + "imeOptions").split("|"))

    def test_exports_recheck_the_session_at_confirmation(self):
        # PilotCheck führt die Android-Übergabe, den Abbruch und den Sitzungswechsel auch aus.
        activity = java("MainActivity")
        callback = activity.split("void onActivityResult(", 1)[1].split("resolver.openOutputStream", 1)[0]
        for check in ("requestCode != pending.code", "pending.take(", "bridge.photoGeneration()",
                      "bridge.remaining() > 0", "bytes == null", "FLAG_GRANT_WRITE_URI_PERMISSION"):
            self.assertIn(check, callback)
        self.assertIn("pending.cancel()", activity.split("void dispose()", 1)[1].split("onDestroy()", 1)[0])
        self.assertIn("permitted: connection.exportPermission()", swift("ClubScreen"))
        self.assertIn("self.generation == issued && self.connected", swift("ManagerConnection"))
        share = swift("ShareSheet")
        self.assertEqual(share.count("guard permitted()"), 2)
        self.assertLess(share.rindex("guard permitted()"), share.index("NSItemProvider()"))


if __name__ == "__main__":
    unittest.main()
