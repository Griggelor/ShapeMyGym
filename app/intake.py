"""Lokaler Dateieingang für freigegebene synthetische Quellen. Keine Datenbankzugriffe.

Der Manager entscheidet über fachliche Gültigkeit und Duplikate. Die Zwischenablage
bewahrt ein Original auch bei ungeklärtem Ergebnis des HTTP-Auftrags.
"""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from email import policy
from email.errors import MessageError
from email.parser import HeaderParser
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import stat

from . import verwaltung325 as api
from .common import AppError, SITES, strict_json
from restore import lock_database


class Stop(Exception):
    """Eingang stehen lassen, nichts weiter übertragen."""


class Retry(Stop):
    """Nur bei unklarem Empfang oder temporärem Ausfall erneut versuchen."""


class Invalid(Exception):
    """Eindeutiger Inhaltsfehler, Original und festen Grundcode aufbewahren."""


def parse(data, ext, site):
    """Strikte Positivliste. Ein Eingang darf keine Freigabe oder Geldbewegung auslösen."""
    if ext == ".eml":
        raw = data.decode("utf-8-sig").replace("\r\n", "\n")
        msg = HeaderParser(policy=policy.default).parsestr(raw)
        addr = msg["from"]
        if (len(msg.get_all("from", [])) != 1 or not addr or addr.defects
                or len(addr.addresses) != 1
                or not addr.addresses[0].domain.lower().endswith(".invalid")):
            raise Invalid("TESTADRESSE")
        if msg.get_all("X-ShapeMyGym-Standort", [site]) != [site]:
            raise Invalid("STANDORT")
        op, fields, identity = "ops.mail", {"eml": raw}, raw
    else:
        doc = strict_json(data)
        if (type(doc) is not dict or set(doc) != {"format", "site", "eventId", "type", "data"}
                or doc["format"] != "shapemygym.input/1" or type(doc["data"]) is not dict
                or type(doc["eventId"]) is not str
                or not re.fullmatch(r"[A-Za-z0-9._:-]{1,80}", doc["eventId"])):
            raise Invalid("FORMAT")
        if doc["site"] != site:
            raise Invalid("STANDORT")
        fields, identity = doc["data"], doc["eventId"]
        if doc["type"] == "signal" and {"code","status"} <= set(fields) <= {"code","name","status","note"}:
            op = "ops.signal"
        elif doc["type"] == "occupancy" and set(fields) == {"samples"}:
            op = "ops.occupancy"
        else:
            raise Invalid("NUTZDATEN")
    rid = "input-" + sha256((op + "\n" + site + "\n" + identity).encode()).hexdigest()
    return op, dict(fields, _site=site, request_id=rid)


class Manager:
    """Nur die Startadresse eines laufenden, getrennten lokalen Testmanagers."""
    def __init__(self, address, slot, site):
        match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/#([A-Za-z0-9_-]{36})", address)
        if not match or int(match[1]) > 65535:
            raise Stop("Startadresse aus dem Managerfenster vollständig kopieren.")
        self.port = int(match[1])
        self.slot, self.site = slot, site
        self._path = api.LEGACY
        self.headers = {"Origin": f"http://127.0.0.1:{self.port}", "X-Start": match[2],
                        "Content-Type": "application/json"}

    def _post(self, op, **args):
        body = json.dumps(dict(args, op=op), ensure_ascii=False, allow_nan=False).encode()
        try:
            with closing(http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)) as conn:
                conn.request("POST", self._path, body, self.headers)
                response = conn.getresponse()
                status = response.status
                data = strict_json(response.read(1048577))
        except (ValueError, RecursionError, OSError, http.client.HTTPException):
            raise Retry("Keine Bestätigung. Manager und Verbindung prüfen.") from None
        if type(data) is not dict:
            raise Retry("Unvollständige Managerantwort.")
        if status == 200:
            if op == "link.status":
                supported = response.getheader(api.SUPPORTED, "")
                if api.VERSIONS[api.CURRENT] in (v.strip() for v in supported.split(",")):
                    self._path = api.CURRENT
            return data
        if data.get("code") == "API_VERSION":
            raise Stop("Version der Verwaltungsschnittstelle prüfen und Eingang neu verbinden.")
        if status == 401:
            raise Stop("Sitzung abgelaufen. Eingang neu starten.")
        if status == 403:
            raise Stop("Startadresse oder Berechtigung ungültig. Eingang erneut verbinden.")
        if status in (400, 422) and op in ("ops.mail","ops.signal","ops.occupancy"):
            if data.get("code") == "OP_UNKNOWN":
                raise Stop("Der verbundene Manager unterstützt diesen Eingang nicht.")
            ref = data.get("ref")
            raise Invalid("MANAGER", ref if isinstance(ref,str) and re.fullmatch(r"SMG-[A-F0-9]{12}",ref) else None)
        raise Retry(f"Antwort HTTP {status}. Empfang unklar.")

    def connect(self):
        # Nur die lesende Statusabfrage wählt den Pfad. Schreibaufträge nie umleiten.
        self._path = api.LEGACY
        link = self._post("link.status")
        if (link.get("mode") != "manager" or link.get("online") is not True
                or link.get("slot") != self.slot or link.get("protocol") != 1):
            raise Stop("Getrennten Manager, Spielstand und Verbindung prüfen.")
        info = self._post("info")
        if info.get("mode") != "demo" or info.get("slot") != self.slot:
            raise Stop("Nur der gewählte lokale Testbestand ist zugelassen.")
        result = self._post("login", login="admin")
        session = result.get("session")
        if (result.get("role") != "admin" or type(session) is not str
                or not re.fullmatch(r"[A-Za-z0-9_-]{43}", session)):
            raise Stop("Keine Testsitzung der Leitung.")
        self.headers["X-Session"] = session
        if not isinstance(self._post("ops.devices", _site=self.site).get("devices"), list):
            raise Stop("Betriebsmodul im Manager erforderlich.")

    def close(self):
        if "X-Session" in self.headers:
            try:
                self._post("logout")
            except Stop:
                pass
            finally:
                self.headers.pop("X-Session", None)

    def send(self, op, fields):
        if op not in ("ops.mail","ops.signal","ops.occupancy") or fields.get("_site") != self.site:
            raise Stop("Schnittstelle oder Standort prüfen.")
        result = self._post(op, **fields)
        if (type(result.get("id")) is not int or result["id"] < 1
                or type(result.get("duplicate")) is not bool):
            raise Retry("Empfang ohne belastbare Quittung.")
        return result["id"], result["duplicate"]


def _check(path, folder=False):
    item = path.lstat()
    valid = stat.S_ISDIR(item.st_mode) if folder else stat.S_ISREG(item.st_mode) and item.st_nlink == 1
    if not valid or getattr(item, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise Stop("Eingang enthält eine Verknüpfung oder einen unzulässigen Dateityp.")


def _write(path, content):
    temp = path.with_name(secrets.token_hex(16) + ".part")
    with temp.open("xb") as file:
        file.write(content)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temp, path)


class Inbox:
    """Ein eigener lokaler Ordner je Spielstand und Standort. Ein Prozess pro Ordner."""
    def __init__(self, root, slot, site):
        if slot not in tuple("123456789") or site not in SITES:
            raise Stop("Standort oder Spielstand ungültig.")
        self.site, self.slot = site, slot
        root = Path(root).absolute()
        if root.drive.startswith("\\\\") or ".." in root.parts:
            raise Stop("Einen lokalen Ordner ohne Umleitung auswählen.")
        self.base = root / ("spiel-" + slot) / site
        self.new = self.base / "Neu"
        self.pending = self.base / "InArbeit"
        self.archive = self.base / "Archiv"
        self.failed = self.base / "Fehler"
        self.receipts = self.base / "Quittungen"

    @contextmanager
    def opened(self):
        for folder in (*reversed(self.base.parents), self.base, self.new, self.pending,
                       self.archive, self.failed, self.receipts):
            if not folder.exists():
                folder.mkdir(mode=0o700, exist_ok=True)
            _check(folder, True)
        lock = self.base / "Eingang.run"
        if lock.exists():
            _check(lock)
        try:
            with lock_database(self.base / "Eingang"):
                yield self
        except AppError:
            raise Stop("Eingang bereits geöffnet oder nicht beschreibbar.") from None

    def examples(self, folder):
        for src in sorted((folder / self.site).iterdir()):
            if src.suffix.lower() not in (".eml", ".json"):
                continue
            _check(src)
            dest = self.new / src.name
            if os.path.lexists(dest):
                raise Stop("Beispieldatei bereits vorhanden. Zuerst aktuellen Eingang verarbeiten.")
            _write(dest, src.read_bytes())

    def _jobs(self, observed):
        for folder in (self.pending, self.new):
            _check(folder, True)
            paths = sorted((p for p in folder.iterdir() if p.suffix.lower() in (".eml",".json")),
                           key=lambda p:p.name)
            if folder == self.new and observed is not None:
                # Im Dauerbetrieb muss eine Datei in zwei Durchläufen unverändert sein.
                # Alte, noch nicht vollständig kopierte Dateien nie überholen.
                previous = observed.copy()
                observed.clear()
                for path in paths:
                    info = path.lstat()
                    observed[path] = (info.st_ino, info.st_size, info.st_mtime_ns)
            for path in paths:
                ext = path.suffix.lower()
                _check(path)
                if folder == self.new:
                    if observed is not None:
                        if previous.get(path) != observed[path]:
                            break
                        del observed[path]
                    target = self.pending / (secrets.token_hex(16) + ext)
                    path.rename(target)
                    path = target
                elif not re.fullmatch(r"[a-f0-9]{32}", path.stem):
                    raise Stop("Unbekannte Datei in InArbeit. Ablage prüfen.")
                yield path

    def run(self, manager, announce=None, observed=None):
        stats = {"neu":0, "doppelt":0, "fehler":0}
        for path in self._jobs(observed):
            receipt = {"site":self.site, "slot":self.slot, "operation":"unbekannt"}
            ext = path.suffix
            try:
                with path.open("rb") as source:
                    limit = 40000 if ext == ".eml" else 128000
                    data = source.read(limit+1)
                if len(data) > limit:
                    raise Invalid("GROESSE")
                try:
                    op, body = parse(data, ext, self.site)
                except (ValueError, AttributeError, LookupError, TypeError, RecursionError, MessageError):
                    raise Invalid("FORMAT") from None
                receipt["operation"] = op
                number, duplicate = manager.send(op, body)
                receipt.update(id=number, status="doppelt" if duplicate else "neu")
            except Invalid as exc:
                receipt.update(status="fehler", reason=exc.args[0])
                if len(exc.args)>1 and exc.args[1]:
                    receipt["support"] = exc.args[1]
            # Ein unklarer Erfolg bleibt in InArbeit und blockiert die Folgeaufträge.
            receipt["utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            _check(self.receipts, True)
            _write(self.receipts / (path.stem + ".json"),
                   (json.dumps(receipt, sort_keys=True) + "\n").encode())
            folder = self.failed if receipt["status"]=="fehler" else self.archive
            _check(folder, True)
            path.rename(folder / path.name)
            stats[receipt["status"]] += 1
            if announce:
                announce(path.stem,receipt)
        return stats
