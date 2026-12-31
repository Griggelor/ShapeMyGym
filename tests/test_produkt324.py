"""Den Produktnamen an den Übergängen zwischen den vier Anwendungen prüfen."""
import json
from pathlib import Path
import re
import tempfile
import unittest

from app import branding, diagnostics, link_protocol, settings322
from scripts import release


ROOT = Path(__file__).resolve().parents[1]
NAME = "ShapeMyGym"
ID = NAME.lower()
VERSION = link_protocol.SIM_VERSION


def text(path):
    return (ROOT / path).read_text(encoding="utf-8")


class ProductIdentity(unittest.TestCase):
    def test_brand_profiles_and_package(self):
        for site in ("Nord", "Sued"):
            self.assertEqual(branding._defaults(site)["name"], NAME)
            self.assertEqual(settings322.defaults(site)["format"], ID + ".standort/1")
        self.assertEqual(branding.FORMAT, ID + ".brand/1")
        self.assertEqual(diagnostics.VERSION, VERSION)
        self.assertEqual(release.NAME, f"{NAME}_{VERSION}_Portabel_x64.zip")
        self.assertIn(f"{NAME} {VERSION}", text("START_HIER.txt"))
        self.assertIn(f"{NAME} {VERSION} · Manager {link_protocol.MANAGER_VERSION}", text("STATUS.md"))

    def test_mobile_projects_and_build(self):
        pilot = json.loads(text("mobile/Android-Pilot324.json"))
        numbers = list(map(int, VERSION.split(".")))
        build = numbers[0]*10000 + numbers[1]*100 + numbers[2]
        self.assertEqual(pilot["version"], VERSION)
        self.assertEqual(pilot["versionCode"], build)
        self.assertEqual(pilot["name"], f"{NAME}_{VERSION}_Offline.apk")
        self.assertEqual(pilot["package"], f"de.{ID}.club.offline")
        project = text("mobile/android/app/build.gradle")
        self.assertIn(f"applicationId 'de.{ID}.club.pilot'", project)
        self.assertIn(f"versionName '{VERSION}'", project)
        self.assertIn(f"versionCode {build}", project)
        ios, = (ROOT / "mobile/ios").glob("*.xcodeproj/project.pbxproj")
        cfg = ios.read_text(encoding="utf-8")
        self.assertIn(f"PRODUCT_BUNDLE_IDENTIFIER = de.{ID}.labor.club;", cfg)
        self.assertIn(f"MARKETING_VERSION = {VERSION};", cfg)

    def test_support_id_is_searchable_without_truncation(self):
        shell = text("web/shell.js")
        limit = int(re.search(r'<input [^>]*name="ref"[^>]*maxlength="([0-9]+)"', shell)[1])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "probe.db"
            trace = diagnostics.Trace(path, "startup")
            self.assertRegex(trace.ref, r"^SMG-[A-F0-9]{12}$")
            self.assertEqual(len(trace.ref), limit)
            trace.record("server", "receive", "OK", level="INFO")
            result = diagnostics.report(path, trace.ref[:limit])
            self.assertEqual([e["ref"] for e in result["events"]], [trace.ref])
