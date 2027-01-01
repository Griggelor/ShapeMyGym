"""Kontrollierte Messzeilen und ein echter Kurzlauf in Wegwerfverzeichnissen."""
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import dauerprobe329 as trial, dauerstand344 as view, kurzlauf351
from tests.ersatz import substitute


NOW = datetime(2030, 4, 12, 12, tzinfo=timezone.utc)


def line(row):
    return json.dumps(row).encode("ascii") + b"\n"


def fixture(samples, *, closed=False, age=0):
    # Nur eine synthetische Prüffolge. Kein echter Dauerbetrieb.
    run = "ab" * 16
    values = trial.counters(trial.LONG)
    gap = values["intervalSeconds"]
    elapsed = max(0, samples - 1) * gap
    end = NOW - timedelta(seconds=age)
    start = end - timedelta(seconds=elapsed)
    base = dict(run=run, source=trial.fingerprint(), version=trial.VERSION)
    data = [line(dict(base, event="start", startedUtc=start.isoformat(), backups=False,
                      intervalSeconds=gap, requestedSeconds=trial.LONG))]
    for i in range(samples):
        data.append(line(dict(event="sample", run=run, number=i + 1, elapsedMs=i * gap * 1000,
                              gapMs=gap * 1000 if i else 0, driftMs=0, latencyMs=0, missed=0, failed=[])))
    if closed:
        values.update(cleanStop=True, completed=True, samples=samples, maxGapMs=gap * 1000,
                      elapsedMs=elapsed * 1000)
        data.append(line(dict(base, event="summary", endedUtc=end.isoformat(), phase="done",
                              ok=True, continuous72h=True, **values)))
    return b"".join(data)


class Dauerstand(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = self.base / "NurTestinhalt.jsonl"

    def check(self, data, code, state):
        self.path.write_bytes(data)
        before = self.path.stat().st_mtime_ns
        with substitute(view.time, "time", NOW.timestamp):
            actual, result = view.inspect(self.path)
        self.assertEqual(self.path.stat().st_mtime_ns, before)
        self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(actual, code)
        self.assertEqual(result["status"], state)
        self.assertIs(result["continuous72h"], code == 0)
        self.assertLessEqual(result.keys(), {"status", "continuous72h", "samples", "expectedSamples",
                                             "elapsedMs", "maxGapMs", "backups"})
        return result

    def test_confirmed_prefix_and_open_last_line(self):
        self.assertEqual(self.check(fixture(0), 2, "INCOMPLETE")["samples"], 0)
        data = fixture(3)
        for tail in (b"", b'{"event":"sample","number":4,"Testtext":'):
            result = self.check(data + tail, 2, "INCOMPLETE")
            self.assertEqual((result["samples"], result["elapsedMs"], result["maxGapMs"]), (3, 60000, 30000))
            self.assertNotIn("Testtext", json.dumps(result))
        self.check(fixture(2, age=view.FRESH_SECONDS + 1), 1, "STALE")
        self.check(fixture(2, age=-view.INTERVAL - 1), 1, "STALE")

    def test_only_verified_summary_is_final(self):
        data = fixture(8641, closed=True)
        self.assertEqual(self.check(data, 0, "VERIFIED")["samples"], 8641)
        prefix = data.rsplit(b"\n", 2)[0] + b"\n"
        self.assertEqual(self.check(prefix, 2, "INCOMPLETE")["samples"], 8641)
        for invalid in (data + b"{", data.replace(b'"cleanStop": true', b'"cleanStop": false')):
            self.check(invalid, 1, "INVALID")

    def test_complete_record_utc_and_last_line(self):
        data=fixture(8641,closed=True)
        rows=data.splitlines(keepends=True)
        past=fixture(8641,closed=True,age=5*86400)
        with substitute(view.time,"time",NOW.timestamp):
            self.assertTrue(view.proof.verify(io.BytesIO(past))["continuous72h"])
            self.check(past,0,"VERIFIED")
            self.check(data[:-1],2,"INCOMPLETE")
            with self.assertRaises(ValueError):
                view.proof.verify(io.BytesIO(data[:-1]))
            for original,delta in ((data,365*86400),(past,3600)):
                with self.subTest(delta=delta):
                    lines=original.splitlines(keepends=True)
                    last=json.loads(lines[-1])
                    stamp=datetime.fromisoformat(last["endedUtc"])+timedelta(seconds=delta)
                    altered=b"".join(lines[:-1])+line(dict(last,endedUtc=stamp.isoformat()))
                    with self.assertRaises(ValueError):
                        view.proof.verify(io.BytesIO(altered))
                    self.check(altered,1,"INVALID")
            first=json.loads(rows[0])
            first["timing"]=2
            first["startedUtc"]=(NOW-timedelta(seconds=trial.LONG+7)).isoformat()
            summary=dict(json.loads(rows[-1]),setupMs=4000,shutdownMs=3000)
            prefix=line(first)+b"".join(rows[1:-1])
            self.check(prefix+line(summary),0,"VERIFIED")
            self.check(prefix+line(dict(summary,shutdownMs=5000)),1,"INVALID")
            self.check(prefix+line(dict(summary,setupMs=False)),1,"INVALID")

    def test_invalid_prefix_and_changed_input(self):
        data = fixture(2)
        for invalid in (b"", b"{}\n", data + b"{}\n", data + b"{" * 4097,
                        data.replace(b'"missed": 0', b'"missed": 1'),
                        data.replace(b'"failed": []', b'"failed": ["Sued"]'),
                        data.replace(b'"number": 2', b'"number": 1'),
                        data.replace(trial.fingerprint().encode(), b"andereQuelle")):
            self.check(invalid, 1, "INVALID")
        original = view.proof.verify
        calls = []

        def changing(stream):
            try:
                return original(stream)
            finally:
                calls.append(True)
                with self.path.open("ab") as out:
                    out.write(b" ")

        self.path.write_bytes(fixture(8641, closed=True))
        with substitute(view.proof, "verify", changing), substitute(view.time, "time", NOW.timestamp):
            self.assertEqual(view.inspect(self.path)[0], 1)
        self.assertTrue(calls)

    def test_short_service_is_never_a_long_run(self):
        with self.path.open("xb") as target:
            proc = subprocess.run([sys.executable, "-B", "scripts/kurzlauf351.py", "--messung"],
                                  cwd=trial.ROOT, stdout=target, stderr=subprocess.PIPE, timeout=120)
        if proc.returncode:
            self.fail(f"{kurzlauf351.diagnostics(self.path.read_bytes())} "
                      f"Einrichtung {kurzlauf351.setup_details(proc.stderr)} "
                      f"Phasen in ms {kurzlauf351.timings(proc.stderr)}")
        setup=kurzlauf351.setup_details(proc.stderr)
        self.assertEqual(tuple(setup),kurzlauf351.SETUP)
        self.assertTrue(all(step.get("http")==200 for step in setup.values()))
        self.assertEqual([len(row) for row in kurzlauf351.timings(proc.stderr)],[20,20])
        with self.path.open("rb") as stream:
            self.assertEqual(view.proof.verify(stream, short=True)["samples"], 2)
        for arg in (self.path, self.base / "UnbekannterTestpfad", "--NurTest"):
            proc = subprocess.run([sys.executable, "-B", "scripts/dauerstand344.py", str(arg)],
                                  cwd=trial.ROOT, capture_output=True, timeout=30)
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stderr, b"")
            self.assertEqual(json.loads(proc.stdout), dict(status="INVALID", continuous72h=False))


if __name__ == "__main__":
    unittest.main()
