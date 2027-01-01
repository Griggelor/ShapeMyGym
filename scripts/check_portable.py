"""Paket und echten lokalen Studiostart mit einer Wegwerf-Datenbank prüfen."""
import sys

sys.dont_write_bytecode = True

import argparse
from contextlib import closing, contextmanager, ExitStack
import hashlib
import http.client
import json
import ntpath
import os
from pathlib import Path, PureWindowsPath
import queue
import re
import signal
import sqlite3
import stat
import subprocess
import tempfile
import threading
import time
import unicodedata

ROOT = Path(__file__).resolve().parents[1]


class CheckError(Exception):
    """Nur feste Diagnosetexte ausgeben, nie Serverausgaben oder Sitzungsschlüssel."""


def require(ok, message):
    if not ok:
        raise CheckError(message)


def portable_part(name):
    if re.search(r'[<>:"/\\|?*\x00-\x1f]|[ .]\Z', name):
        return False
    if hasattr(ntpath, "isreserved"):
        return not ntpath.isreserved(name)
    return not PureWindowsPath(name).is_reserved()


def inventory():
    """Frische Kopie vollständig erfassen, ohne Verknüpfungen zu betreten."""
    files = {}

    def visit(path):
        info = path.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                "Verknüpfung oder Windows-Verweis im Paket.")
        if stat.S_ISDIR(info.st_mode):
            names = set()
            for child in path.iterdir():
                key = unicodedata.normalize("NFC", child.name).casefold()
                require(portable_part(child.name) and key not in names,
                        "Unzulässiger oder mehrdeutiger Paketpfad.")
                names.add(key)
                visit(child)
            require(names or path == ROOT, "Unerwarteter leerer Ordner im Paket.")
        else:
            require(stat.S_ISREG(info.st_mode), "Unerwarteter Dateityp im Paket.")
            # macOS kann Dateinamen mit zerlegten Umlauten zurückgeben.
            files[unicodedata.normalize("NFC", path.relative_to(ROOT).as_posix())] = path

    try:
        visit(ROOT)
    except OSError:
        raise CheckError("Paketverzeichnis nicht vollständig lesbar.") from None
    require(files.pop("SHA256SUMS.txt", None) is not None, "SHA256SUMS.txt fehlt im Paket.")
    return files


def verify_files(*, vollstaendig=False):
    manifest = ROOT / "SHA256SUMS.txt"
    remaining = inventory() if vollstaendig else None
    if remaining is None and not manifest.exists():
        print("Keine SHA256SUMS.txt vorhanden. Dateiprüfung übersprungen.")
        return
    seen = set()
    with manifest.open(encoding="utf-8-sig") as lines:
        for number, line in enumerate(lines, 1):
            entry = re.fullmatch(r"([0-9a-fA-F]{64})  (.+)", line.rstrip("\r\n"))
            error = f"SHA256SUMS.txt in Zeile {number} prüfen."
            require(entry, error)
            digest, name = entry.groups()
            require("\\" not in name and ":" not in name and
                    not {"", ".", ".."}.intersection(name.split("/")), error)
            if remaining is None:
                path = (ROOT / name).resolve()
            else:
                path = remaining.pop(unicodedata.normalize("NFC", name), None)
                require(path is not None, f"Datei fehlt oder Eintrag ist doppelt. {error}")
            require(path.is_relative_to(ROOT) and path not in seen and path.is_file(), error)
            seen.add(path)
            actual = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    actual.update(block)
            require(actual.hexdigest() == digest.lower(), f"Datei verändert oder beschädigt. {error}")
    require(seen, "SHA256SUMS.txt ist leer.")
    require(not remaining, "Zusätzliche Dateien im Paket. Frisch entpackte Kopie prüfen.")
    print(f"OK  SHA-256 für {len(seen)} Dateien")


def listen(stream, ready):
    # Nur die lokale Adresse in den Arbeitsspeicher übernehmen, die Pipe leeren.
    for line in stream:
        match = re.fullmatch(rb"http://127\.0\.0\.1:(\d+)/#([A-Za-z0-9_-]+)", line.strip())
        if match:
            ready.put((int(match[1]), match[2].decode("ascii")))
    ready.put(None)


@contextmanager
def phase(name):
    start = time.monotonic()
    try:
        yield
    except Exception as exc:
        reason = str(exc) if isinstance(exc, CheckError) else type(exc).__name__
        raise CheckError(f"{name} nach {time.monotonic()-start:.3f} s – {reason}") from None
    else:
        print(f"OK  {name} in {time.monotonic()-start:.3f} s", flush=True)


def check_http(port, secret, *, load=None):
    headers = {"Origin": f"http://127.0.0.1:{port}", "X-Start": secret,
               "Content-Type": "application/json"}

    def request(path, data=None, expected=200):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            if data is None:
                conn.request("GET", path)
            else:
                conn.request("POST", path, json.dumps(data).encode(), headers)
            response = conn.getresponse()
            require(response.status == expected, f"Unerwarteter HTTP-Status {response.status}.")
            body = response.read()
            require(body, "Leere HTTP-Antwort.")
            return body if data is None else json.loads(body)
        finally:
            conn.close()

    if (ROOT / "MODUL.json").is_file():
        request("/",expected=404)
        request("/mitglied",expected=404)
        print("OK  Lokales Backend ohne Browserseiten")
    else:
        page = request("/").decode("utf-8")
        assets = re.findall(r'(?:src|href)="(/static/[^"]+)"', page)
        require("/static/main.js" in assets, "Startseite unvollständig.")
        for asset in assets:
            request(asset)
        print("OK  Lokaler HTTP-Server, Startseite und eingebundene Dateien")
    require(request("/api", {"op": "info"})["mode"] == "demo", "Demomodus fehlt.")
    login = request("/api", {"op": "login", "login": "admin"})
    require(login["role"] == "admin" and login["session"], "Demo-Anmeldung fehlgeschlagen.")
    headers["X-Session"] = login["session"]
    query = {"op": "state", "_site": login["site"]}
    state = request("/api", query)
    require(state["ctx"]["site"] == login["site"] and state["ctx"]["demo"], "Falscher Standort oder Modus.")
    for group in ("members", "contracts", "tariffs", "courses", "tasks", "users"):
        require(state.get(group), f"Demodaten fehlen für {group}.")
    for module, key in (("finance", "invoices"), ("access", "events"), ("ai", "tools")):
        require(state.get(module, {}).get(key), f"Modul {module} liefert keine Demodaten.")
    request("/api", {"op": "logout"})
    request("/api", query, expected=401)
    print("OK  Demo-Anmeldung, Studio, Finanzen, Zutritt, KI und Abmeldung")
    if load is None:
        return []
    del headers["X-Session"]
    headers["X-Session"] = request("/api", {"op": "login", "login": "admin"})["session"]
    connections = []
    for site in ("Nord", "Sued"):
        conn = load.enter_context(closing(http.client.HTTPConnection("127.0.0.1", port, timeout=10)))
        conn.request("POST", "/api", json.dumps({"op": "state", "_site": site}).encode(), headers)
        connections.append((site, conn))
    # Beide Antworten müssen begonnen haben. Erst nach dem Signal zu Ende lesen.
    pending = []
    for site, conn in connections:
        response = load.enter_context(conn.getresponse())
        require(response.status == 200, "Parallele Standortabfrage fehlgeschlagen.")
        pending.append((site, response))
    return pending


def check_closed(db, pending):
    for site, response in pending:
        state = json.loads(response.read())
        require(state["ctx"]["site"] == site and state["ctx"]["demo"] and state["members"],
                "Unvollständige Standortantwort beim Beenden.")
    with closing(sqlite3.connect(db.as_uri() + "?mode=rw", uri=True, timeout=0)) as conn:
        conn.execute("BEGIN EXCLUSIVE")
        require(conn.execute("PRAGMA quick_check").fetchall() == [("ok",)], "Datenbankprüfung fehlgeschlagen.")
        conn.rollback()


def stop(server):
    if server.poll() is not None:
        raise CheckError("Der Server wurde unerwartet beendet.")
    try:
        if os.name == "nt":
            server.stdin.close()
        else:
            server.send_signal(signal.SIGINT)
        try:
            code = server.wait(timeout=8)
        except subprocess.TimeoutExpired:
            raise CheckError("Server nach 8 Sekunden noch aktiv. Abschaltung prüfen.") from None
        require(code == 0, "Kein reguläres Serverende.")
    finally:
        if server.poll() is None:
            server.kill()
            server.wait()


def check_start(folder, *, parallel=False):
    db = folder / "Daten mit Leerzeichen" / "test.sqlite3"
    env = dict(os.environ, SHAPEMYGYM_DB=str(db), TEMP=str(folder), TMP=str(folder), TMPDIR=str(folder))
    command = [sys.executable, "-B", "-X", "utf8"]
    stdin = subprocess.DEVNULL
    if os.name == "nt":
        # Auch ohne Windows-Konsole über die eigene Pipe beenden. EOF löst
        # in studio.py denselben KeyboardInterrupt aus wie manuelles Strg+C.
        stdin = subprocess.PIPE
        command.extend(["-c", "import _thread,runpy,sys,threading,signal; "
                        "signal.signal(signal.SIGINT, signal.default_int_handler); "
                        "threading.Thread(target=lambda: (sys.stdin.buffer.read(1), "
                        "_thread.interrupt_main()), daemon=True).start(); "
                        "sys.argv.pop(0); sys.path.insert(0,sys.argv.pop(0)); "
                        "runpy.run_path(sys.argv[0],run_name='__main__')", str(ROOT)])
    elif sys.flags.isolated:
        # Eine eingebettete Laufzeit kann per ._pth auf einen anderen Quellordner zeigen.
        # Bei einer separaten Paketprüfung ausschließlich aus der Prüfausgabe importieren.
        command.extend(["-c", "import runpy,sys; from pathlib import Path; "
                        "sys.argv.pop(0); root=sys.argv.pop(0); "
                        "sys.path[:]=[root]+[p for p in sys.path if not (Path(p)/'app').is_dir()]; "
                        "runpy.run_path(sys.argv[0],run_name='__main__')", str(ROOT)])
    command.extend([str(ROOT / "studio.py"), "--no-browser", "--db", str(db)])
    with ExitStack() as stack:
        ready = queue.Queue()
        server = reader = None
        try:
            with phase("Start"):
                server = stack.enter_context(subprocess.Popen(command, cwd=folder, env=env, stdin=stdin,
                                                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL))
                reader = threading.Thread(target=listen, args=(server.stdout, ready), daemon=True)
                reader.start()
                try:
                    address = ready.get(timeout=40)
                except queue.Empty:
                    raise CheckError("Startadresse nach 40 Sekunden nicht verfügbar.") from None
                require(address and db.is_file(), "Server oder temporäre Datenbank nicht gestartet.")
            with phase("Fachabfrage parallel" if parallel else "Fachabfrage"):
                pending = check_http(*address, load=stack if parallel else None)
        finally:
            try:
                # Einen bereits beendeten Dienst bei einem Startfehler nicht erneut
                # stoppen. Die ursprüngliche Fehlerphase muss sichtbar bleiben.
                if server is not None and (server.poll() is None or sys.exc_info()[0] is None):
                    with phase("Abschaltung"):
                        stop(server)
            finally:
                if reader is not None and reader.ident is not None:
                    reader.join(timeout=3)
        with phase("Nachprüfung"):
            require(not reader.is_alive(), "Ausgabe des beendeten Servers noch offen.")
            require(server.returncode == 0, "Server unerwartet beendet.")
            check_closed(db, pending)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--vollstaendig", action="store_true",
                        help="Frisch entpacktes Paket vollständig mit SHA256SUMS.txt abgleichen.")
    parser.add_argument("--parallel", action="store_true", help="Mit zwei offenen Standortantworten beenden.")
    parser.add_argument("--durchlaeufe", type=int, default=1, choices=range(1, 51), metavar="1..50",
                        help="Server jeweils in einem neuen temporären Ordner prüfen.")
    args = parser.parse_args(argv)
    try:
        verify_files(vollstaendig=args.vollstaendig)
        for i in range(args.durchlaeufe):
            if args.durchlaeufe > 1:
                print(f"Durchlauf {i + 1} von {args.durchlaeufe}", flush=True)
            tmp = tempfile.TemporaryDirectory(prefix="ShapeMyGym-")
            try:
                folder = Path(tmp.name).resolve()
                if args.parallel:
                    check_start(folder, parallel=True)
                else:
                    check_start(folder)
            finally:
                with phase("Aufräumen"):
                    tmp.cleanup()
                    require(not Path(tmp.name).exists(), "Temporärer Ordner noch vorhanden.")
            print("OK  Server beendet und temporäre Daten entfernt")
        return 0
    except CheckError as error:
        print("FEHLER", error)
    except (TimeoutError, queue.Empty, subprocess.TimeoutExpired):
        print("FEHLER  Zeitlimit beim Start, HTTP-Test oder Beenden erreicht.")
    except Exception as error:
        print(f"FEHLER  Selbsttest abgebrochen ({type(error).__name__}).")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
