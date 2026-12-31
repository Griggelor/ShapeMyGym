"""Lokaler Versand für Testmeldungen. Ausschließlich Prozessverkehr über IPv4-Loopback."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hmac
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import stat
import threading
import time

from .common import SITES, ensure, one, strict_json

PREFIX = "alarm.1."
QUEUE = PREFIX + "out."
BATCH = 24
PERIOD = 2
LIVE = "laufend.json"
LAG = 15


def _utc(stamp):
    if stamp is not None:
        return datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def enqueue(db, case, ts, *, enroll=False):
    """Im Schreibvorgang des Falls. Nur der jüngste Stand wird nachgeliefert."""
    pair = case["site"] + "." + case["id"]
    marker = PREFIX + "active." + pair
    if enroll:
        db.execute("INSERT INTO meta(key,value) VALUES(?, '1')", (marker,))
    elif not one(db, "SELECT 1 FROM meta WHERE key=?", (marker,)):
        # Altfälle und wiederhergestellte Fälle bleiben innerhalb des Ferndienstes.
        return
    if case["state"] == "closed":
        db.execute("DELETE FROM meta WHERE key=?", (marker,))
    notice = {k: case[k] for k in ("id", "revision", "site", "kind", "state", "level")}
    notice["at"] = ts
    db.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)",
               (QUEUE + pair, json.dumps(notice, separators=(",", ":"))))


def private_folder(folder):
    folder = Path(folder)
    ensure(not folder.is_symlink() and folder.is_dir() and
           (os.name == "nt" or (folder.stat().st_uid == os.getuid() and
                               not folder.stat().st_mode & 0o077)),
           "Privaten Testordner und Zugriffsrechte prüfen.")


def private_file(path, limit=1024):
    private_folder(path.parent)
    ensure(not path.is_symlink() and path.is_file(), "Private Laufdatei fehlt.")
    with path.open("rb") as f:
        meta = os.fstat(f.fileno())
        ensure(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and
               (os.name == "nt" or (meta.st_uid == os.getuid() and not meta.st_mode & 0o077)),
               "Zugriffsrechte der Laufdatei prüfen.")
        data = f.read(limit+1)
        ensure(0 < len(data) <= limit, "Laufdatei prüfen.")
        return data


def address(folder, *, receiver=False):
    data = strict_json(private_file(folder / LIVE))
    ensure(type(data) is dict and type(data.get("port")) is int and 0 < data["port"] < 65536,
           "Lokalen Port prüfen.")
    if receiver:
        for field, pattern in (("start", r"[a-zA-Z0-9_-]{36}"), ("pipe", r"[a-f0-9]{64}")):
            ensure(type(data.get(field)) is str and re.fullmatch(pattern, data[field]),
                   "Empfängeradresse prüfen.")
    return data


@contextmanager
def channel(dest):
    """Vor Nutzdaten den Empfänger am selben Socket prüfen, auch nach Portwechsel."""
    secret = bytes.fromhex(dest["pipe"])
    challenge = secrets.token_hex(16).encode()
    with closing(http.client.HTTPConnection("127.0.0.1", dest["port"], timeout=2)) as conn:
        conn.request("POST","/probe",challenge,{"Content-Type":"application/json"})
        response = conn.getresponse()
        ensure(response.status == 200 and not response.will_close and hmac.compare_digest(
            response.read(65), hmac.digest(secret,b"probe:"+challenge,"sha256").hex().encode()),
            "Lokalen Empfänger prüfen.")
        conn.auto_open = False
        yield conn


def send(root, instance, notices):
    """Eine signierte Antwort gilt ausschließlich für diesen Übertragungsversuch."""
    private_folder(root)
    dest = address(root / "alarm", receiver=True)
    secret = bytes.fromhex(dest["pipe"])
    nonce = secrets.token_hex(16)
    payload = json.dumps(dict(id=instance, nonce=nonce, at=int(time.time()), notices=notices),
                         separators=(",", ":")).encode("ascii")
    proof = hmac.digest(secret, b"push:" + payload, "sha256").hex()
    with channel(dest) as conn:
        conn.request("POST", "/delivery", payload,
                     {"Content-Type":"application/json", "X-Delivery":proof})
        response = conn.getresponse()
        ensure(response.status == 200 and hmac.compare_digest(
            response.read(65), hmac.digest(secret, b"stored:" + payload, "sha256").hex().encode()),
            "Speicherbestätigung fehlt.")


class Sender:
    """Ein Worker pro exklusiv gesperrtem Serverprofil. Kein HTTP im Schreibvorgang."""
    def __init__(self, root, engine, *, enabled=False):
        self.root, self.engine, self.enabled = Path(root), engine, enabled
        self.since = time.monotonic()
        self.success = self.sent = None
        self.lock = threading.Lock()

    def healthy(self):
        with self.lock:
            return not self.enabled or time.monotonic() - (self.success or self.since) < LAG

    def status(self, db, site):
        ensure(site in SITES)
        with self.lock:
            connected = self.success is not None and time.monotonic() - self.success < LAG
            sent = self.sent
        count, oldest = 0, None
        if self.enabled:
            for row in db.execute("SELECT value FROM meta WHERE key GLOB ?", (QUEUE+site+".*",)):
                at = strict_json(row[0])["at"]
                count += 1
                oldest = at if oldest is None else min(oldest, at)
        return dict(enabled=self.enabled, connected=connected, pending=count, last=_utc(sent),
                    oldest=_utc(oldest))

    def step(self):
        if not self.enabled:
            return 0
        with self.engine.transaction() as db:
            batch = db.execute("SELECT key,value FROM meta WHERE key GLOB ? ORDER BY rowid LIMIT ?",
                               (QUEUE+"*", BATCH)).fetchall()
        send(self.root, self.engine.service.studio, [strict_json(item[1]) for item in batch])
        if batch:
            with self.engine.transaction() as db:
                # Eine zeitgleiche Übergabe oder Quittung hat einen neuen Stand erzeugt.
                db.executemany("DELETE FROM meta WHERE key=? AND value=?", batch)
        with self.lock:
            self.success, self.sent = time.monotonic(), time.time()
        return len(batch)

    def run(self):
        failures = 0
        while self.enabled and not self.engine.stop.is_set():
            try:
                sent = self.step()
                failures = 0
                delay = .1 if sent == BATCH else PERIOD
            except Exception:
                # Fehlende Bestätigung belässt die Meldung in der Datenbank.
                failures = min(failures+1, 3)
                delay = 2**(failures-1)
            self.engine.stop.wait(delay)
