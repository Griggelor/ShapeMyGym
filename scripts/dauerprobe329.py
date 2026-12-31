"""Ein einzelner lokaler Testdienst. Ausgabe als JSON Lines ohne Betriebsdaten."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.common import SITES, berlin
from app.diagnostics import VERSION
from app.server_backup import available
from app.verwaltung325 import CURRENT
from scripts.serverprobe315 import ready

LONG = 72 * 3600
RENEW = 4 * 3600


def fingerprint():
    """Binde die Messung an den Python-Dienst einschließlich der Prüfroutine."""
    files = [ROOT / "server315.py", Path(__file__).resolve(), ROOT / "scripts" / "serverprobe315.py",
             ROOT / "scripts" / "dauernachweis330.py", *sorted((ROOT / "app").rglob("*.py"),
                    key=lambda p:p.relative_to(ROOT).as_posix())]
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.relative_to(ROOT).as_posix().encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest())
    return digest.hexdigest()


def emit(event):
    print(json.dumps(event, allow_nan=False, separators=(",", ":")), flush=True)


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def require(condition):
    if not condition:
        raise RuntimeError("Prüfung fehlgeschlagen")


class Probe:
    def __init__(self, info, backups):
        self.info = info
        self.backups = backups
        self.token = ""
        self.password = secrets.token_urlsafe(27)
        self.cases = {}
        self.renewed = 0

    def request(self, op, site=SITES[0], **fields):
        addr = "127.0.0.1:" + str(self.info["port"])
        with closing(http.client.HTTPConnection(addr, timeout=5)) as client:
            if op.startswith("/"):
                client.request("GET", op)
            else:
                body = json.dumps(dict(op=op, _site=site, **fields)).encode()
                client.request("POST", CURRENT, body,
                               {"Origin": "http://" + addr, "Content-Type": "application/json",
                                "X-Start": self.info["start"], "X-Session": self.token})
            reply = client.getresponse()
            raw = reply.read(1048577)
            require(reply.status == 200 and len(raw) <= 1048576)
            return json.loads(raw)

    def report(self, site):
        # Derselbe Schlüssel für beide Standorte und für jede Wiederholung.
        return self.request("remote.report", site, kind="reader", request_id="dauerprobe-329-start")

    def setup(self):
        require(self.request("info")["fresh"])
        self.token = self.request("setup", password=self.password)["session"]
        for site in SITES:
            result = self.report(site)
            case = result["case"]
            require(not result["repeat"] and case["site"] == site and case["state"] == "waiting")
            self.cases[site] = self.request("remote.ack", site, id=case["id"], revision=case["revision"],
                                            request_id="dauerprobe-329-ack")["case"]
            require(self.cases[site]["state"] == "accepted")
        require(len({case["id"] for case in self.cases.values()}) == len(SITES))

    def health(self, elapsed):
        require(self.request("/health/live") == {"status": "live"})
        require(self.request("/health/ready") == {"status": "ready"})
        if elapsed - self.renewed >= RENEW:
            self.request("logout")
            self.token = self.request("login", login="admin", password=self.password)["session"]
            self.renewed = elapsed

    def site(self, site, elapsed):
        status = self.request("server.status", site)
        require(status["ready"] and not status["failures"] and site in status["siteChecks"])
        if self.backups:
            require(status["enabled"] and not status["backupStale"] and status["lastBackup"]["bytes"] > 0)
        if elapsed >= 15:
            now = berlin()
            require(status["daily"] and status["daily"]["day"] in
                    (now.date().isoformat(), (now - timedelta(minutes=1)).date().isoformat()))
        replay = self.report(site)
        require(replay["repeat"] and replay["case"] == self.cases[site])
        board = self.request("remote.board", site)
        require(board["site"] == site and board["summary"]["open"] == 1
                and board["cases"] == [self.cases[site]])

    def sample(self, elapsed):
        errors = []
        try:
            self.health(elapsed)
        except Exception:
            errors.append("service")
        for site in SITES:
            try:
                self.site(site, elapsed)
            except Exception:
                errors.append(site)
        return errors

    def finish(self):
        for site, case in self.cases.items():
            result = self.request("remote.close", site, id=case["id"], revision=case["revision"],
                                  outcome="checked", request_id="dauerprobe-329-close")
            require(result["case"]["state"] == "closed")
            require(self.request("remote.board", site)["summary"]["open"] == 0)
        self.request("logout")


def expired_slots(due, elapsed_ms, period, duration):
    """Zähle nur Solltermine bis einschließlich der Schlussmessung."""
    slot = elapsed_ms // (period * 1000)
    return max(0, min(slot, duration // period + 1) - due // period)


def timing_matches(span, measured, drift):
    # Ganze Sekunden im UTC-Stempel und vier abgerundete Millisekundenwerte.
    return abs(span-measured) <= drift+1004


def measure(probe, proc, result, *, clock=time.monotonic, wall=time.time, sleep=time.sleep, write=emit):
    """Feste Termine einschließlich Endmessung. Ausgelassene Termine nie nachholen."""
    duration, period = result["requestedSeconds"], result["intervalSeconds"]
    start = previous = clock()
    wall_start = wall()
    due = 0
    failing = False
    while True:
        delay = start + due - clock()
        if delay > 0:
            sleep(delay)
            continue
        now = clock()
        elapsed = now - start
        # Die Systemuhr entscheidet nie über das Ende. Große Abweichungen können
        # aber auf Ruhezustand oder eine verstellte Uhr hinweisen.
        drift = abs(wall() - wall_start - elapsed)
        gap = now - previous
        previous = now
        elapsed_ms = int(elapsed * 1000)
        missed = expired_slots(due, elapsed_ms, period, duration)
        if missed:
            due = min(duration, due + missed * period)
            result["missedSamples"] += missed
        running = proc.poll() is None
        errors = probe.sample(elapsed) if running else ["process"]
        if errors and not failing:
            result["outages"] += 1
        failing = bool(errors)
        result["samples"] += 1
        result["failedSamples"] += int(failing)
        result["errors"] += len(errors)
        result["elapsedMs"] = elapsed_ms
        result["maxGapMs"] = max(result["maxGapMs"], int(gap * 1000))
        result["maxClockDriftMs"] = max(result["maxClockDriftMs"], int(drift * 1000))
        for group in errors:
            result["failures"][group] += 1
        sampled = clock()
        write(dict(event="sample", number=result["samples"], elapsedMs=result["elapsedMs"],
                   gapMs=int(gap * 1000), driftMs=int(drift * 1000),
                   latencyMs=int((sampled - now) * 1000), failed=errors, missed=missed))
        if not running:
            return
        if due == duration and elapsed >= duration:
            result["completed"] = True
            return sampled
        due = min(duration, due + period)


def stop(proc, root):
    if proc.poll() is not None:
        return False
    try:
        if os.name == "nt":
            proc.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            proc.terminate()
        proc.wait(timeout=30)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    return proc.returncode == 0 and not (root / "laufend.json").exists()


def counters(duration):
    return dict(requestedSeconds=duration, intervalSeconds=30 if duration == LONG else 1,
                elapsedMs=0, samples=0, missedSamples=0, maxGapMs=0, maxClockDriftMs=0, failedSamples=0, errors=0,
                outages=0, failures={key: 0 for key in ("process", "service", *SITES)},
                completed=False, cleanStop=False, backups=False)


def run(duration, *, write=emit):
    result = counters(duration)
    output = write
    run_id = secrets.token_hex(16)

    latency = 0

    def write(row):
        nonlocal latency
        if row.get("event") == "sample":
            latency = row["latencyMs"]
        output(dict(row, run=run_id))

    phase = "start"
    code = None
    try:
        code = fingerprint()
        result["backups"] = available()
        started = time.monotonic()
        first = timestamp()
        write(dict(event="start", timing=2, version=VERSION, source=code, startedUtc=first, requestedSeconds=duration,
                   intervalSeconds=result["intervalSeconds"], backups=result["backups"]))
        with tempfile.TemporaryDirectory(prefix="ShapeMyGym-Dauerprobe-") as directory:
            root = Path(directory)
            cmd = [sys.executable, "-B", "-X", "utf8", str(ROOT / "server315.py"), "--root", str(root)]
            if result["backups"]:
                cmd.extend(["--auto-backup", "--interval", "3600"])
            env = {k: v for k, v in os.environ.items()
                   if not k.startswith("SHAPEMYGYM_") or k == "SHAPEMYGYM_BACKUP_PYTHON"}
            with subprocess.Popen(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0) as proc:
                try:
                    info = ready(proc, root)
                    require(info["pid"] == proc.pid)
                    phase = "setup"
                    probe = Probe(info, result["backups"])
                    probe.setup()
                    phase = "measurement"
                    result["setupMs"] = int((time.monotonic() - started) * 1000)
                    shutdown = measure(probe, proc, result, write=write)
                    require(result["completed"])
                    phase = "finish"
                    probe.finish()
                    phase = "stop"
                finally:
                    result["cleanStop"] = stop(proc, root)
                require(result["cleanStop"])
            phase = "cleanup"
        phase = "source"
        require(fingerprint() == code)
        result["shutdownMs"] = int((time.monotonic() - shutdown) * 1000)
        phase = "done"
    except KeyboardInterrupt:
        phase = "cancelled"
    except Exception:
        # Nur die feste Phasenkennung ausgeben. Prozess- und HTTP-Fehler können lokale Daten enthalten.
        pass
    end = timestamp()
    if phase == "done":
        span = int((datetime.fromisoformat(end)-datetime.fromisoformat(first)).total_seconds())*1000
        total = result["setupMs"] + result["elapsedMs"] + latency + result["shutdownMs"]
        if not timing_matches(span,total,result["maxClockDriftMs"]):
            phase = "timing"
    ok = (phase == "done" and result["completed"] and result["cleanStop"] and
          not result["errors"] and not result["missedSamples"] and
          result["maxGapMs"] <= 2000 * result["intervalSeconds"] and result["maxClockDriftMs"] <= 30000)
    write(dict(event="summary", version=VERSION, source=code, endedUtc=end, phase=phase, ok=ok,
               continuous72h=ok and duration == LONG, **result))
    return 0 if ok else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seconds", type=int, choices=range(1, 3601), metavar="1..3600",
                      help="Kurze Funktionsprobe in Sekunden")
    mode.add_argument("--hours", type=int, choices=(72,), help="Expliziter Echtzeitlauf über 72 Stunden")
    args = parser.parse_args(argv)
    return run(LONG if args.hours else args.seconds)


if __name__ == "__main__":
    def interrupt(*unused):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    sys.exit(main())
