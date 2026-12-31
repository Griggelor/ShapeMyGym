"""Portable Quell- und Paketprüfungen, ohne SDK. Gerätelauf siehe docs/android311.md."""
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

from app.mobile import DEVICE_TTL, ROUTES

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "mobile/android"
MAIN = PROJECT / "app/src/main"
JAVA = MAIN / "java/de/shapemygym/club"
BUNDLE = MAIN / "assets/club"
A = "{http://schemas.android.com/apk/res/android}"


def source(name):
    return (JAVA / f"{name}.java").read_text(encoding="utf-8")


class AndroidPilot(unittest.TestCase):
    def test_pilot_brand_and_launcher(self):
        labels = {s.get("name"): s.text for s in ET.parse(MAIN / "res/values/strings.xml").iter("string")}
        self.assertEqual((labels["brand"], labels["app_name"]), ("ShapeMyGym", "ShapeMyGym Club"))
        app = ET.parse(MAIN / "AndroidManifest.xml").find("application")
        self.assertEqual(app.get(A+"label"), "@string/app_name")
        self.assertEqual(app.get(A+"icon"), "@mipmap/ic_launcher")
        icon = ET.parse(MAIN / "res/mipmap-anydpi-v26/ic_launcher.xml").find("foreground")
        self.assertEqual(icon.get(A+"drawable"), "@drawable/club_mark")
        self.assertIn("rootProject.name = 'ShapeMyGymClub'", (PROJECT / "settings.gradle").read_text(encoding="utf-8"))

    def test_minimal_manifest(self):
        manifest = ET.parse(MAIN / "AndroidManifest.xml").getroot()
        self.assertEqual([x.get(A+"name") for x in manifest.findall("uses-permission")],
                         ["android.permission.INTERNET"])
        application = manifest.find("application")
        self.assertEqual(application.get(A+"allowBackup"), "false")
        self.assertEqual(application.get(A+"usesCleartextTraffic"), "false")
        self.assertEqual(application.get(A+"networkSecurityConfig"), "@xml/network_security_config")
        self.assertEqual([entry.tag for entry in application], ["activity"])
        self.assertEqual(application.find("activity").get(A+"name"), "de.shapemygym.club.MainActivity")
        self.assertEqual([x.get(A+"name") for x in application.iter("action")], ["android.intent.action.MAIN"])
        self.assertEqual([x.get(A+"name") for x in application.iter("category")],
                         ["android.intent.category.LAUNCHER"])
        self.assertIsNone(application.find(".//data"))

    def test_system_trust_and_fixed_endpoint(self):
        config = ET.parse(MAIN / "res/xml/network_security_config.xml").getroot()
        self.assertEqual([entry.tag for entry in config], ["base-config"])
        self.assertEqual(config[0].get("cleartextTrafficPermitted"), "false")
        self.assertEqual([x.attrib for x in config.iter("certificates")], [{"src": "system"}])
        native = "\n".join(f.read_text(encoding="utf-8") for f in JAVA.glob("*.java"))
        for bad in ("TrustManager", "HostnameVerifier", "SSLSocketFactory", "SslErrorHandler", "Log.",
                    "SharedPreferences", "http://", "Intent.ACTION_VIEW", "getIntent("):
            self.assertNotIn(bad, native)
        self.assertEqual(set(re.findall(r'https://[^"]+', native)),
                         {"https://127.0.0.1:", "https://appassets.androidplatform.net"})
        server = source("AppServer")
        for value in ("PilotPolicy.endpoint(port, op)", "Proxy.NO_PROXY", "setInstanceFollowRedirects(false)",
                      'setRequestMethod("POST")', '"Origin", PilotPolicy.origin(port)',
                      'if (!login) connection.setRequestProperty("X-Device", key)',
                      "setFixedLengthStreamingMode", "PilotPolicy.MAX_REPLY"):
            self.assertIn(value, server)

    def test_routes_match_server_and_bundle(self):
        policy = source("PilotPolicy")
        routes = policy.split("Arrays.asList(", 1)[1].split(")));", 1)[0]
        names = re.findall(r'"(\w+)"', routes)
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual({"/v1/"+k for k in names}, set(ROUTES))
        native = (BUNDLE / "static/native311.js").read_text(encoding="utf-8")
        self.assertEqual(set(names), set(native.split("const allowed=new Set('")[1].split("'")[0].split()))
        self.assertEqual(set(re.findall(r'case "(\w+)":', source("ClubBridge"))), {"boot", "file", "exit"})

    def test_all_local_assets_and_csp(self):
        page = (BUNDLE / "index.html").read_text(encoding="utf-8")
        files = re.findall(r'(?:src|href)="([^"]+)"', page)
        self.assertTrue(files)
        self.assertTrue(all(re.fullmatch(r"\./static/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,80}\.(js|css|svg)", name)
                            for name in files))
        self.assertEqual({f.relative_to(BUNDLE).as_posix() for f in BUNDLE.rglob("*") if f.is_file()},
                         {"index.html", *(name[2:] for name in files)})
        for name in ["index.html", *files]:
            self.assertEqual((BUNDLE / name).read_bytes(), (ROOT / "mobile/Vorschau" / name).read_bytes())
        for rule in ("default-src 'none'", "script-src 'self'", "connect-src 'none'",
                     "frame-src 'none'", "base-uri 'none'", "form-action 'none'"):
            self.assertIn(rule, page)
            self.assertIn(rule, source("ClubPage"))
        for setting in ("setBlockNetworkLoads(true)", "setAllowFileAccess(false)", "setAllowContentAccess(false)",
                        "setAcceptCookie(false)", "setDomStorageEnabled(false)",
                        "MIXED_CONTENT_NEVER_ALLOW", "setWebContentsDebuggingEnabled(false)"):
            self.assertIn(setting, source("ClubPage"))

    def test_memory_only_and_bridge(self):
        bridge = source("ClubBridge")
        self.assertEqual(bridge.count("@JavascriptInterface"), 1)
        self.assertIn("public void send(String raw)", bridge)
        self.assertIn('web.addJavascriptInterface(bridge, "AndroidBridge")', source("ClubPage"))
        self.assertIn("port == 0 ? null : new AppServer(port)", bridge)
        self.assertIn("JSONObject.quote(result.body.toString())", bridge)
        self.assertIn("window.shapemygymNativeResult(", bridge)
        self.assertIn("JSON.parse(", bridge)
        self.assertIn(f"MAX_TTL = {DEVICE_TTL};", source("PilotPolicy"))
        for check in ('value.remove("device")', 'value.remove("session")', "SystemClock.elapsedRealtime()",
                      "if (status == 401)", "if (logout) session.clear()", "session.accept("):
            self.assertIn(check, source("AppServer"))

    def test_lifecycle_and_documents(self):
        activity = source("MainActivity")
        for check in ("FLAG_SECURE", "shapemygymNativeLifecycle", "shapemygymNativeBack", "onBackPressed()",
                      "registerOnBackInvokedCallback", "checkExpiry()", "page.destroy()",
                      "Intent.ACTION_CREATE_DOCUMENT", "Intent.EXTRA_LOCAL_ONLY", "ContentResolver.SCHEME_CONTENT",
                      "Intent.FLAG_GRANT_WRITE_URI_PERMISSION", "Arrays.fill(bytes", "text/calendar",
                      "application/json", "ShapeMyGym-Termine.ics", "ShapeMyGym-Daten.json"):
            self.assertIn(check, activity)
        self.assertIn("bytes.length > PilotPolicy.MAX_FILE", source("ClubBridge"))
        self.assertIn("MAX_FILE = 2 * 1024 * 1024", source("PilotPolicy"))

    def test_explicit_photo_picker_and_session_boundary(self):
        activity = source("MainActivity")
        self.assertEqual(activity.count("@JavascriptInterface"), 2)
        for check in ('new GymCamera(bridge), "GymCamera"', "public void takePhoto()",
                      "public void choosePhoto()", "PilotPolicy.INDEX.equals(web.getUrl())",
                      "source.canShowPhoto(generation)", "source == bridge", "request != photo",
                      "!foreground", "request.code != requestCode", "JSONObject.quote(preview)",
                      'removeJavascriptInterface("GymCamera")', "window.gymPhotoTaken("):
            self.assertIn(check, activity)
        bridge = source("ClubBridge")
        for check in ("photoGeneration.incrementAndGet()", "generation == photoGeneration()",
                      "server == null || remaining() > 0", "PilotPolicy.bodyLimit(op)"):
            self.assertIn(check, bridge)
        self.assertIn("PilotPolicy.bodyLimit(op)", source("AppServer"))
        picker = source("PhotoInput")
        for check in ("MediaStore.ACTION_IMAGE_CAPTURE", "Intent.ACTION_OPEN_DOCUMENT",
                      "Intent.EXTRA_LOCAL_ONLY, true", "Intent.EXTRA_ALLOW_MULTIPLE, false",
                      "ContentResolver.SCHEME_CONTENT", "uri.toString().length() > 4096",
                      "Intent.FLAG_GRANT_READ_URI_PERMISSION", "PilotPolicy.MAX_PHOTO",
                      "ImageDecoder.decodeBitmap", "PilotPolicy.photoType(info.getMimeType())",
                      "info.isAnimated()", "decoder.setTargetSize(", "Bitmap.CompressFormat.JPEG",
                      "Arrays.fill(bytes", "Base64.NO_WRAP", "source.recycle()"):
            self.assertIn(check, picker)
        for excluded in ("EXTRA_OUTPUT", "takePersistableUriPermission", "openFileOutput",
                         "FLAG_GRANT_WRITE_URI_PERMISSION", "getStringExtra(", "Uri.parse("):
            self.assertNotIn(excluded, picker)

    def test_resources_resolve(self):
        resources = set()
        references = set()
        for xml in MAIN.rglob("*.xml"):
            root = ET.parse(xml).getroot()
            if root.tag == "resources":
                resources.update(node.tag + "/" + node.get("name") for node in root)
            elif xml.parent.parent.name == "res":
                resources.add(xml.parent.name.split("-")[0]+"/"+xml.stem)
            for node in root.iter():
                for text in [*node.attrib.values(), node.text or ""]:
                    if text.startswith("@+id/"):
                        resources.add(text[2:])
                    elif text.startswith("@") and not text.startswith("@android:"):
                        references.add(text[1:])
        self.assertFalse(references - resources, references - resources)
        references = {kind + "/" + name for kind, name in
                      re.findall(r"R\.(\w+)\.(\w+)", source("MainActivity"))}
        self.assertFalse(references - resources, references - resources)

    def test_android_test_is_separate(self):
        build = (PROJECT / "app/build.gradle").read_text(encoding="utf-8")
        self.assertIn("testInstrumentationRunner 'de.shapemygym.club.PilotInstrumentation'", build)
        self.assertIn("namespace 'de.shapemygym.club'", build)
        self.assertIn("versionName '3.26.0'", build)
        self.assertIn("versionCode 32600", build)
        for file in (PROJECT / "app/src").rglob("*.java"):
            self.assertTrue(file.read_text(encoding="utf-8").startswith("package de.shapemygym.club;"), file)
            self.assertEqual(file.parent.parts[-3:], ("de","shapemygym","club"))
        self.assertIn("applicationId 'de.shapemygym.club.pilot'", build)
        runner = PROJECT / "app/src/androidTest/java/de/shapemygym/club/PilotInstrumentation.java"
        self.assertTrue(runner.is_file())
        self.assertFalse((JAVA / runner.name).exists())
        self.assertFalse((PROJECT / "gradle/wrapper/gradle-wrapper.jar").exists())
        self.assertFalse(any(f.suffix in {".pem", ".key", ".p12", ".jks", ".keystore", ".jar", ".so", ".apk"}
                             for f in (PROJECT / "app/src").rglob("*")))


if __name__ == "__main__":
    unittest.main()
