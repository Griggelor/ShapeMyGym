"""Statische Prüfungen für den iOS-Piloten. Keine Aussage über einen nativen Build."""
import json
from pathlib import Path
import plistlib
import re
import unittest
import xml.etree.ElementTree as ET
import zlib

from app.mobile import ROUTES, DEVICE_TTL

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / "mobile" / "ios"
PROJECT = IOS / "ShapeMyGym.xcodeproj"
SWIFT = {p.stem: p.read_text(encoding="utf-8") for p in (IOS/"Sources").glob("*.swift")}
BUNDLE = IOS / "Club"


def read_project():
    """Liest die verwendete OpenStep-Teilmenge ohne Apple-Werkzeuge."""
    raw = (PROJECT/"project.pbxproj").read_text(encoding="utf-8")
    stripped = re.sub(r"/\*.*?\*/|//[^\n]*", "", raw, flags=re.S)
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|[a-zA-Z0-9._/-]+|\S', stripped)[::-1]

    def expect(value):
        if tokens.pop() != value:
            raise ValueError(f"{value} im Projekt erwartet")

    def parse():
        word = tokens.pop()
        if word == "{":
            records = {}
            while tokens[-1] != "}":
                key = tokens.pop()
                if key in records:
                    raise ValueError(f"Projektfeld doppelt: {key}")
                expect("=")
                records[key] = parse()
                expect(";")
            expect("}")
            return records
        if word == "(":
            entries = []
            while tokens[-1] != ")":
                entries.append(parse())
                if tokens[-1] != ")":
                    expect(",")
            expect(")")
            return entries
        if word.startswith('"'):
            return json.loads(word)
        if not re.fullmatch(r"[a-zA-Z0-9._/-]+", word):
            raise ValueError("Projektwert prüfen")
        return word

    parsed = parse()
    if tokens:
        raise ValueError("Unerwarteter Projektinhalt")
    return parsed


class IOSPilot(unittest.TestCase):
    def test_pilot_brand_and_launcher(self):
        self.assertIn('label("ShapeMyGym", .largeTitle)', SWIFT["StartScreen"])
        self.assertIn('UIImage(named: "ClubMark")', SWIFT["StartScreen"])
        mark = ET.parse(IOS / "Assets.xcassets/ClubMark.imageset/ClubMark.svg")
        self.assertEqual(mark.findtext("{http://www.w3.org/2000/svg}title"), "ShapeMyGym")
        page = (BUNDLE / "index.html").read_text(encoding="utf-8")
        self.assertIn("<title>ShapeMyGym · Mitglieder-App</title>", page)
        self.assertIn('data-mobile="1" data-native="1"', page)

    def test_project_resolves_native_and_test_targets(self):
        project = read_project()
        objects = project["objects"]
        root = objects[project["rootObject"]]
        self.assertEqual(root["isa"], "PBXProject")
        self.assertEqual(len(root["targets"]), 2)
        targets = {objects[key]["name"]: objects[key] for key in root["targets"]}
        self.assertEqual(set(targets), {"ShapeMyGym", "ShapeMyGymUITests"})
        paths = {}

        def add(group, directory):
            for key in objects[group]["children"]:
                node = objects[key]
                if node["isa"] == "PBXGroup":
                    add(key, directory / node.get("path", ""))
                elif node.get("sourceTree") != "BUILT_PRODUCTS_DIR":
                    path = directory/node["path"]
                    self.assertTrue(path.exists(), path.name)
                    self.assertTrue(path.resolve().is_relative_to(IOS.resolve()))
                    paths[key] = path

        add(root["mainGroup"], IOS)
        for name, folder in (("ShapeMyGym", "Sources"), ("ShapeMyGymUITests", "UITests")):
            target = targets[name]
            builds = {}
            for phase in target["buildPhases"]:
                key = objects[phase]["isa"]
                builds[key] = {paths[objects[p]["fileRef"]] for p in objects[phase]["files"]}
            self.assertEqual(builds["PBXSourcesBuildPhase"], set((IOS/folder).glob("*.swift")))
            self.assertEqual(builds["PBXResourcesBuildPhase"],
                             {BUNDLE, IOS/"Assets.xcassets"} if folder == "Sources" else set())
            self.assertEqual(builds["PBXFrameworksBuildPhase"], set())
            self.assertEqual(len(builds), 3)
            configs = objects[target["buildConfigurationList"]]["buildConfigurations"]
            self.assertEqual({objects[key]["name"] for key in configs}, {"Debug", "Release"})
            for key in configs:
                settings = objects[key]["buildSettings"]
                if folder == "Sources":
                    self.assertEqual(settings["PRODUCT_BUNDLE_IDENTIFIER"], "de.shapemygym.labor.club")
                    self.assertEqual(settings["MARKETING_VERSION"], "3.27.0")
                    self.assertEqual(settings["CURRENT_PROJECT_VERSION"], "32700")
                    self.assertEqual(settings["INFOPLIST_FILE"], "Info.plist")
                    self.assertEqual(settings["ASSETCATALOG_COMPILER_APPICON_NAME"], "AppIcon")
                else:
                    self.assertEqual(settings["PRODUCT_BUNDLE_IDENTIFIER"], "de.shapemygym.labor.club.uitests")
                    self.assertEqual(settings["TEST_TARGET_NAME"], "ShapeMyGym")
        self.assertEqual(objects[next(k for k, v in paths.items() if v == BUNDLE)]["lastKnownFileType"], "folder")
        scheme = ET.parse(PROJECT/"xcshareddata/xcschemes/ShapeMyGym.xcscheme")
        for entry in scheme.findall(".//BuildableReference"):
            target = objects[entry.get("BlueprintIdentifier")]
            self.assertEqual(target["name"], entry.get("BlueprintName"))
            self.assertEqual(objects[target["productReference"]]["path"], entry.get("BuildableName"))
        self.assertEqual(scheme.find(".//TestableReference/BuildableReference").get("BlueprintName"), "ShapeMyGymUITests")

    def test_manifest_and_icon(self):
        info = plistlib.loads((IOS/"Info.plist").read_bytes())
        for forbidden in ("NSAppTransportSecurity", "NSLocalNetworkUsageDescription",
                          "UIBackgroundModes", "NSMicrophoneUsageDescription", "CFBundleURLTypes",
                          "NSPhotoLibraryAddUsageDescription"):
            self.assertNotIn(forbidden, info)
        self.assertEqual(info["CFBundleDisplayName"], "ShapeMyGym")
        scenes = info["UIApplicationSceneManifest"]["UISceneConfigurations"]["UIWindowSceneSessionRoleApplication"]
        self.assertEqual([x["UISceneConfigurationName"] for x in scenes], ["ShapeMyGym"])
        self.assertIn('UISceneConfiguration(name: "ShapeMyGym"', SWIFT["App"])
        self.assertIn("Hinweis", info["NSCameraUsageDescription"])
        self.assertIn("Foto", info["NSCameraUsageDescription"])
        self.assertIn('op == "message" && data.count <= 344064', SWIFT["ManagerConnection"])
        assets = IOS/"Assets.xcassets"
        for catalog in assets.rglob("Contents.json"):
            for item in json.loads(catalog.read_bytes()).get("images", []):
                self.assertTrue((catalog.parent / item["filename"]).is_file())
        image = (assets/"AppIcon.appiconset"/"AppIcon.png").read_bytes()
        self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(image[16:26], b"\x00\x00\x04\x00"*2 + bytes([8, 2]))
        pos = 8
        types = []
        while pos < len(image):
            size = int.from_bytes(image[pos:pos+4], "big")
            end = pos+8+size
            types.append(image[pos+4:pos+8])
            self.assertEqual(zlib.crc32(image[pos+4:end]), int.from_bytes(image[end:end+4], "big"))
            pos = end+4
        self.assertEqual((pos, types[0], types[-1]), (len(image), b"IHDR", b"IEND"))
        self.assertNotIn(b"tRNS", types)

    def test_single_local_origin_and_content_policy(self):
        markup = (BUNDLE/"index.html").read_text(encoding="utf-8")
        for option in ("default-src 'none'", "script-src 'self'", "connect-src 'none'",
                       "frame-src 'none'", "object-src 'none'", "form-action 'none'", "base-uri 'none'"):
            self.assertIn(option, markup)
        assets = set(re.findall(r'(?:href|src)="([^"]+)"', markup))
        self.assertEqual(assets, {"./static/"+p.name for p in (BUNDLE/"static").iterdir()})
        for path in assets:
            self.assertRegex(path, r"^\./static/[a-zA-Z0-9._-]+\.(js|css|svg)$")
        self.assertIn('shapemygymapp://local/index.html', SWIFT["ClubFiles"])
        self.assertIn('url.absoluteString == "shapemygymapp://local/static/" + name', SWIFT["ClubFiles"])
        screen = SWIFT["ClubScreen"]
        for guard in ("!entered", "action.targetFrame?.isMainFrame == true", "action.request.url == ClubFiles.index",
                      "decisionHandler(.cancel)", "websiteDataStore = .nonPersistent()", "message.frameInfo.isMainFrame",
                      "message.frameInfo.request.url == ClubFiles.index", "message.webView === page"):
            self.assertIn(guard, screen)
        filters = json.loads(screen.split('let rules = """')[1].split('"""')[0])
        patterns = [f["trigger"]["url-filter"] for f in filters if f["action"]["type"] == "block"]
        for scheme in ("http", "https", "file", "ftp", "ws", "wss", "shapemygymapp"):
            self.assertEqual(any(re.search(p, scheme+"://local/") for p in patterns), scheme != "shapemygymapp")

    def test_contract_matches_server_and_client(self):
        api = SWIFT["ManagerConnection"]
        operations = re.findall(r'"(\w+)"', api.split("static let operations: Set<String> = [")[1].split("]")[0])
        self.assertEqual(len(operations), 18)
        self.assertEqual({"/v1/"+op for op in operations}, set(ROUTES))
        js = (BUNDLE/"static/native311.js").read_text(encoding="utf-8")
        self.assertEqual(set(operations), set(re.search(r"allowed=new Set\('([^']+)'", js)[1].split()))
        self.assertIn("messageHandlers?.shapemygym", js)
        self.assertIn('add(self, name: "shapemygym")', SWIFT["ClubScreen"])
        self.assertIn("window.shapemygymNativeResult(requestID, statusCode, payload)", SWIFT["ClubScreen"])
        for word in ('"boot"', '"exit"', '"file"', 'active.insert(id).inserted',
                     'CFBooleanGetTypeID()', '(1...2147483647).contains(id)'):
            self.assertIn(word, SWIFT["ClubScreen"])
        self.assertIn("ttl == "+str(DEVICE_TTL), api)

    def test_only_loopback_post_and_expiring_device(self):
        api = SWIFT["ManagerConnection"]
        for word in ('(1024...65535).contains(port)', 'origin = "https://127.0.0.1:\\(port)"',
                     'Self.operations.contains(op)', 'origin + "/v1/" + op', 'httpMethod = "POST"',
                     'forHTTPHeaderField: "Origin"', 'forHTTPHeaderField: "X-Device"', 'data.count <= 32768',
                     'willPerformHTTPRedirection', 'completionHandler(nil)', 'URLSessionConfiguration.ephemeral',
                     'urlCredentialStorage = nil', 'httpCookieStorage = nil', 'urlCache = nil',
                     'if status == 401', 'if op == "logout" { forget() }', 'device = nil', 'clock.now < deadline',
                     'key.utf8.count == 43', 'generation == sentGeneration', '["connected": true, "ttl": ttl]'):
            self.assertIn(word, api)
        source = "\n".join(SWIFT.values())
        self.assertEqual(source.count('https://'), 1)
        for forbidden in ("http://", "evaluateJavaScript", "didReceive challenge", "URLCredential(",
                          "serverTrust", "UserDefaults", "UIPasteboard", "print(", "NSLog(", "write(to:"):
            self.assertNotIn(forbidden, source)

    def test_export_and_background_limits(self):
        for word in ('kind == "ics" || kind == "json"', 'text.utf8.count <= 2 * 1024 * 1024',
                     'UIAlertController(', 'NSItemProvider()', 'UIActivityViewController(',
                     'popover.sourceView', 'ShapeMyGym-Termin.ics', 'ShapeMyGym-Daten.json'):
            self.assertIn(word, SWIFT["ShareSheet"])
        self.assertIn("guard connection?.connected == true", SWIFT["ClubScreen"])
        self.assertIn("sceneDidEnterBackground(_ scene: UIScene) { leaveClub() }", SWIFT["App"])
        self.assertIn("window.addSubview(cover)", SWIFT["App"])
        self.assertIn('removeScriptMessageHandler(forName: "shapemygym")', SWIFT["ClubScreen"])
        self.assertIn("connection?.close()", SWIFT["ClubScreen"])
        self.assertIn("session.invalidateAndCancel()", SWIFT["ManagerConnection"])


if __name__ == "__main__":
    unittest.main()
