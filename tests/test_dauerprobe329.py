"""Realer Kurzlauf und kontrollierte Fehlerfälle ohne langen Echtzeitlauf."""
from contextlib import redirect_stderr
import io
import json
import subprocess
import sys
from types import SimpleNamespace
import unittest

from scripts import dauerprobe329 as trial, kurzlauf351
from app.common import sim_time
from tests.ersatz import substitute


class Clock:
    def __init__(self):
        self.value = 0

    def now(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class Dauerprobe(unittest.TestCase):
    def test_timing_output_keeps_only_measured_steps(self):
        phases=[{"Nord.remote.report":19,"private":12,"/health/live":False,
                 "Sued.server.status":-1,"Nord.remote.board":"private"}]
        self.assertEqual(kurzlauf351.timings(json.dumps(phases)),[{"Nord.remote.report":19}])
        for raw in (b"private",b"{}",b"[1]",b"[{},{},{}]",b"[]"):
            self.assertEqual(kurzlauf351.timings(raw),[])

    def test_setup_failure_with_zero_samples_is_localized_and_filtered(self):
        class Connection:
            def __init__(self,*args,**kwargs):
                pass
            def close(self):
                pass
            def request(self,*args,**kwargs):
                pass
            def getresponse(self):
                value=next(replies)
                if isinstance(value,Exception):
                    raise value
                return SimpleNamespace(status=value,read=lambda _: b'{"fresh":true}')

        for fault,kind in ((TimeoutError("PrivateDaten"),"timeout"),(503,"http"),(200,"check")):
            replies=iter([200,fault])
            test=kurzlauf351.SetupProbe({"port":0,"start":"PrivateDaten"},False)
            with self.subTest(kind=kind), substitute(trial.http.client,"HTTPConnection",Connection):
                with self.assertRaises((TimeoutError,RuntimeError,KeyError)):
                    test.setup()
                self.assertIs(trial.http.client.HTTPConnection,Connection)
                test.steps["PrivateDaten"]={"ms":1}
                test.steps["info"]["error"]="PrivateDaten"
                raw=json.dumps(dict(setup=test.steps,phases=[])).encode()
                safe=kurzlauf351.setup_details(raw)
                self.assertEqual(list(safe),["info","setup"])
                self.assertEqual(safe["setup"]["error"],kind)
                self.assertEqual(safe["setup"].get("http"),None if kind=="timeout" else fault)
                data=b'{"phase":"setup","samples":0,"cleanStop":true}'
                proc=SimpleNamespace(returncode=1,stdout=data,stderr=raw)
                with substitute(subprocess,"run",lambda *a,**kw:proc),self.assertRaises(ValueError) as err:
                    kurzlauf351.sample(0)
                self.assertIn(kind,str(err.exception))
                self.assertNotIn("PrivateDaten",str(err.exception))

    def test_server_timings_reject_incomplete_or_mixed_groups(self):
        events=[]
        for i,op in enumerate(("server.status","remote.report","remote.board")*4):
            for code,ms in (("BEGIN",0),("COMMIT",i+10),("OK",i+20)):
                events.append(dict(ref=str(i),op=op,code=code,ms=ms))
        phases=kurzlauf351.server_timings(events[::-1])
        self.assertEqual(phases[0]["Nord.server.status.commit"],10)
        self.assertEqual(phases[1]["Sued.remote.board.ok"],31)
        self.assertEqual(kurzlauf351.server_timings(events[:-1][::-1]),[])
        events[7]["ref"]="0"
        self.assertEqual(kurzlauf351.server_timings(events[::-1]),[])

    def test_explicit_duration_required(self):
        calls = []

        def start(duration):
            calls.append(duration)
            return 0

        with substitute(trial, "run", start), redirect_stderr(io.StringIO()):
            for args in ([], ["--hours", "1"], ["--seconds", "259200"], ["--seconds", "0"],
                         ["--seconds", "1", "--hours", "72"]):
                with self.assertRaises(SystemExit):
                    trial.main(args)
            self.assertEqual(calls, [])
            trial.main(["--hours", "72"])
            self.assertEqual(calls, [259200])
            self.assertEqual(trial.counters(259200)["intervalSeconds"], 30)

    def test_final_write_counts_towards_shutdown(self):
        import time
        output = io.BytesIO()
        def blocked(row):
            if row["event"] == "sample" and row["number"] == 2:
                time.sleep(1.05)
            output.write((json.dumps(row)+"\n").encode())
        code=trial.run(1,write=blocked)
        if code:
            self.fail(str(kurzlauf351.diagnostics(output.getvalue())))
        self.assertGreaterEqual(json.loads(output.getvalue().splitlines()[-1])["shutdownMs"],1000)
        from scripts import dauernachweis330 as record
        output.seek(0)
        self.assertEqual(record.verify(output,short=True)["samples"],2)

    def test_short_service_and_clean_shutdown(self):
        cmd = [sys.executable, "-B", "scripts/dauerprobe329.py", "--seconds", "1"]
        response = subprocess.run(cmd, cwd=trial.ROOT, capture_output=True, timeout=120)
        if response.returncode:
            self.fail(str(kurzlauf351.diagnostics(response.stdout)))
        self.assertFalse(response.stderr)
        rows = [json.loads(row) for row in response.stdout.splitlines()]
        from scripts import dauernachweis330 as record
        result = record.verify(io.BytesIO(response.stdout), short=True)
        self.assertEqual(result["samples"], 2)
        self.assertFalse(result["continuous72h"])
        with self.assertRaises(ValueError):
            record.verify(io.BytesIO(response.stdout))

        def reject(data):
            with self.assertRaises(ValueError):
                record.verify(io.BytesIO(data), short=True)

        reject(response.stdout * 2)
        reject(response.stdout.replace(b'"event":"start"', b'"event":"start","event":"start"'))
        lines = response.stdout.splitlines(keepends=True)
        for index in range(len(lines)):
            reject(b"".join(lines[:index] + lines[index + 1:]))
        for index, key, value in ((0, "source", "f" * 64), (0, "version", "0.0.0"),
                                  (1, "failed", ["Nord"]), (1, "number", True), (2, "run", "g" * 32),
                                  (2, "driftMs", 30001), (2, "gapMs", 0), (2, "missed", 1),
                                  (2, "elapsedMs", 900), (3, "maxGapMs", 0), (3, "samples", 3),
                                  (3, "continuous72h", True), (3, "cleanStop", False),
                                  (3, "endedUtc", "2000-01-01T00:00:00+00:00")):
            with self.subTest(index=index, key=key):
                altered = rows.copy()
                altered[index] = dict(rows[index], **{key:value})
                reject(b"".join(json.dumps(r).encode() + b"\n" for r in altered))
        self.assertEqual([r["event"] for r in rows], ["start", "sample", "sample", "summary"])
        summary = rows[-1]
        self.assertTrue(summary["ok"] and summary["completed"] and summary["cleanStop"])
        self.assertFalse(summary["continuous72h"])
        self.assertGreaterEqual(summary["elapsedMs"], 1000)
        self.assertEqual(summary["failures"], dict(service=0, process=0, Nord=0, Sued=0))
        self.assertEqual(summary["samples"], 2)
        self.assertEqual(summary["errors"] + summary["missedSamples"], 0)
        self.assertNotRegex(response.stdout, rb"127\.0\.0\.1|X-Start|[Pp]assword|[Ss]ession|FD-|laufend\.json")

    def test_no_exception_data_or_skipped_site(self):
        probe = trial.Probe({}, False)
        sites = []

        def health(elapsed):
            raise RuntimeError("NICHT_AUSGEBEN")

        def site(name, elapsed):
            sites.append((name, elapsed))
            if name == "Nord":
                raise OSError("NICHT_AUSGEBEN")

        def unavailable():
            raise ValueError("NICHT_AUSGEBEN")

        probe.health = health
        probe.site = site
        self.assertEqual(probe.sample(0), ["service", "Nord"])
        self.assertEqual(sites, [("Nord", 0), ("Sued", 0)])
        rows = []
        with substitute(trial, "available", unavailable):
            self.assertEqual(trial.run(1, write=rows.append), 1)
        self.assertNotIn("NICHT_AUSGEBEN", json.dumps(rows))
        self.assertFalse(rows[-1]["ok"] or rows[-1]["continuous72h"])
        self.assertEqual(rows[-1]["phase"], "start")

    def test_renew_before_six_hour_session_expiry(self):
        probe = trial.Probe({}, False)
        calls = []
        replies = iter([{"status": "live"}, {"status": "ready"}, {}, {"session": "erneuert"},
                        {"status": "live"}, {"status": "ready"}])

        def request(op, **fields):
            calls.append(op)
            return next(replies)

        probe.request = request
        probe.health(14400)
        probe.health(14430)
        self.assertEqual(probe.token, "erneuert")
        self.assertEqual(calls,
                         ["/health/live", "/health/ready", "logout", "login", "/health/live", "/health/ready"])

    def test_daily_run_uses_berlin_day_and_midnight_grace_period(self):
        probe = trial.Probe({}, False)
        case = probe.cases["Nord"] = {"state": "accepted"}
        status = dict(ready=True, failures={}, siteChecks={"Nord": True}, daily={"day": "2026-12-31"})
        replies = [status, dict(repeat=True, case=case), dict(site="Nord", summary={"open": 1}, cases=[case])]
        responses = iter(replies * 3)
        probe.request = lambda *args, **fields: next(responses)
        with sim_time("2026-12-31T23:59"):
            probe.site("Nord", 15)
        with sim_time("2027-01-01T00:00:30"):
            probe.site("Nord", 105)
        with sim_time("2027-01-01T00:01"), self.assertRaises(RuntimeError):
            probe.site("Nord", 135)

    def measure(self, duration, sample, *, alive=None, wall=None):
        clock = Clock()
        events = []
        proc = SimpleNamespace(poll=iter(alive).__next__ if alive is not None else lambda: None)
        probe = SimpleNamespace(sample=lambda elapsed: sample(clock, elapsed))
        result = trial.counters(duration)
        trial.measure(probe, proc, result, clock=clock.now, wall=wall or clock.now,
                      sleep=clock.advance, write=events.append)
        return result, events

    def test_failure_groups_and_recovery(self):
        faults = iter([[], ["Nord"], ["Nord", "Sued"], [], ["service"]])
        result, _ = self.measure(4, lambda *_: next(faults))
        self.assertEqual(result["failures"], dict(service=1, process=0, Nord=2, Sued=1))
        self.assertEqual((result["samples"], result["failedSamples"], result["outages"], result["errors"]),
                         (5, 3, 2, 4))
        self.assertTrue(result["completed"])

    def test_missing_slots_and_clock_correction(self):
        def delayed(clock, elapsed):
            if elapsed == 0:
                clock.advance(3.2)
            return []

        result, events = self.measure(4, delayed, wall=iter([0, 0, 123, 123]).__next__)
        self.assertEqual(result["missedSamples"], 2)
        self.assertEqual(result["elapsedMs"], 4000)
        self.assertGreater(result["maxClockDriftMs"], 30000)
        self.assertEqual([row["missed"] for row in events], [0, 2, 0])

    def test_short_run_distinguishes_slow_first_sample_from_late_wakeup(self):
        for latency in (2092,120):
            with self.subTest(latency=latency):
                clock=Clock()
                events=[]
                def sample(elapsed):
                    if elapsed==0:
                        clock.advance(latency/1000)
                    return []
                result=trial.counters(1)
                trial.measure(SimpleNamespace(sample=sample),SimpleNamespace(poll=lambda:None),result,
                              clock=clock.now,wall=clock.now,sleep=lambda _:clock.advance(2.092-clock.now()),
                              write=events.append)
                self.assertEqual((result["errors"],result["missedSamples"],result["maxGapMs"]),(0,1,2092))
                result["failures"]["private"]=1
                events.append(dict(result,event="summary",phase="done",detail="private"))
                data=b"\n".join(json.dumps(row).encode() for row in events)
                stats=kurzlauf351.diagnostics(data)
                self.assertEqual(stats["phase"],"done")
                self.assertEqual((stats["firstLatencyMs"],stats["betweenMs"]),(latency,2092-latency))
                self.assertNotIn("private",str(stats))
                with substitute(subprocess,"run",lambda *a,**kw:SimpleNamespace(returncode=1,stdout=data)):
                    with self.assertRaisesRegex(ValueError,"missedSamples"):
                        kurzlauf351.sample(0)

    def test_end_interval_agrees_with_verifier(self):
        from datetime import datetime, timedelta, timezone
        from scripts import dauernachweis330 as proof
        # Eine leicht verspätete vorletzte Messung hält den Abstand innerhalb
        # der zulässigen zwei Takte. Entscheidend bleibt der letzte Termin.
        for duration in (2,trial.LONG):
            period=trial.counters(duration)["intervalSeconds"]
            for offset in (-1,0,1):
                with self.subTest(period=period,offset=offset):
                    def wait(clock,elapsed):
                        if elapsed==duration-2*period:
                            clock.advance(1.5*period)
                        elif elapsed>duration-period and elapsed<duration:
                            clock.value=(duration+period)+offset/1000
                        return []
                    result,events=self.measure(duration,wait)
                    self.assertEqual(result["missedSamples"],int(offset>=0))
                    self.assertEqual(result["elapsedMs"],(duration+period)*1000+offset)
                    end=datetime.now(timezone.utc).replace(microsecond=0)
                    begin=end-timedelta(seconds=duration+period)
                    base=dict(version=trial.VERSION,source=trial.fingerprint(),run="ac"*16)
                    lines=[dict(base,event="start",intervalSeconds=period,requestedSeconds=duration,
                                startedUtc=begin.isoformat(),backups=False)]
                    lines.extend(dict(row,run=base["run"]) for row in events)
                    result["cleanStop"]=True
                    lines.append(dict(base,event="summary",endedUtc=end.isoformat(),phase="done",
                                      ok=True,continuous72h=duration==trial.LONG,**result))
                    stream=io.BytesIO(b"".join(json.dumps(row).encode()+b"\n" for row in lines))
                    if offset>=0:
                        with self.assertRaises(ValueError):
                            proof.verify(stream,short=duration!=trial.LONG)
                    else:
                        verified=proof.verify(stream,short=duration!=trial.LONG)
                        self.assertEqual(verified["samples"],duration//period+1)

    def test_stopped_process_never_reaches_target(self):
        result, events = self.measure(5, lambda *_: [], alive=[None, 3])
        self.assertFalse(result["completed"])
        self.assertEqual(result["outages"], 1)
        self.assertEqual(events[-1]["failed"], ["process"])
