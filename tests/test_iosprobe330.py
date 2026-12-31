"""Auswahl und Ergebnisprüfung ohne Apple-Werkzeuge."""
import contextlib
import io
import unittest

from scripts.iosprobe330 import select_device, verify_summary


class SimulatorProbe(unittest.TestCase):
    def setUp(self):
        self.phone = {"name": "iPhone 16", "state": "Shutdown", "isAvailable": True,
                      "udid": "00000000-0000-0000-0000-000000000001"}
        self.prefix = "com.apple.CoreSimulator.SimRuntime.iOS-"

    def test_selects_latest_by_version_and_prefers_larger_screen(self):
        big = dict(self.phone, name="iPhone 16 Pro Max", udid=self.phone["udid"][:-1] + "2")
        listings = {self.prefix+"18-9": [dict(big, udid=self.phone["udid"])],
                    self.prefix+"18-10": [self.phone, big]}
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(select_device({"devices": listings}), big["udid"])

    def test_refuses_unavailable_or_incompatible_devices(self):
        listings = {self.prefix+"15-2": [self.phone],
                    self.prefix.replace("iOS", "watchOS")+"26-1": [self.phone],
                    self.prefix+"26-1": [dict(self.phone, **item) for item in
                                          ({"name": "iPad Pro"}, {"isAvailable": False},
                                           {"state": "Booted"}, {"udid": "invalid"})]}
        with self.assertRaises(ValueError):
            select_device({"devices": listings})

    def test_requires_four_completed_uitests(self):
        report = {"result": "Passed", "totalTestCount": 4, "passedTests": 4,
                  "failedTests": 0, "skippedTests": 0}
        verify_summary(report)
        for field, value in (("result", "Failed"), ("passedTests", 3), ("totalTestCount", 0),
                             ("failedTests", 1), ("skippedTests", 1)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify_summary({**report, field: value})
        with self.assertRaises(ValueError):
            verify_summary({})
