"""Paket und echten lokalen Studiostart mit einer Wegwerf-Datenbank prüfen."""
import sys

sys.dont_write_bytecode = True

import hashlib
import http.client
import json
import os
from pathlib import Path
import queue
import re
import signal
import subprocess
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]


class CheckError(Exception):
    """Nur feste Diagnosetexte ausgeben, nie Serverausgaben oder Sitzungsschlüssel."""


def require(ok, message):
    if not ok:
        raise CheckError(message)


def verify_files():
    manifest = ROOT / "SHA256SUMS.txt"
    if not manifest.exists():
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
            path = (ROOT / name).resolve()
            require(path.is_relative_to(ROOT) and path not in seen and path.is_file(), error)
            seen.add(path)
            actual = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    actual.update(block)
            require(actual.hexdigest() == digest.lower(), f"Datei verändert oder beschädigt. {error}")
    require(seen, "SHA256SUMS.txt ist leer.")
    print(f"OK  SHA-256 für {len(seen)} Dateien")


def listen(stream, ready):
    # Nur die lokale Adresse in den Arbeitsspeicher übernehmen, die Pipe leeren.
    for line in stream:
        match = re.fullmatch(rb"http://127\.0\.0\.1:(\d+)/#([A-Za-z0-9_-]+)", line.strip())
        if match:
            ready.put((int(match[1]), match[2].decode("ascii")))
    ready.put(None)


def check_http(port, secret):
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


def stop(server):
    if server.poll() is not None:
        raise CheckError("Der Server wurde unerwartet beendet.")
    try:
        if os.name == "nt":
            server.stdin.close()
        else:
            server.send_signal(signal.SIGINT)
        require(server.wait(timeout=8) == 0, "Kein reguläres Serverende.")
    finally:
        if server.poll() is None:
            server.kill()
            server.wait()


def check_start(folder):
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
    command.extend([str(ROOT / "studio.py"), "--no-browser", "--db", str(db)])
    with subprocess.Popen(command, cwd=folder, env=env, stdin=stdin, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as server:
        ready = queue.Queue()
        reader = threading.Thread(target=listen, args=(server.stdout, ready), daemon=True)
        try:
            reader.start()
            address = ready.get(timeout=40)
            require(address and db.is_file(), "Server oder temporäre Datenbank nicht gestartet.")
            check_http(*address)
        finally:
            if server.poll() is None:
                stop(server)
            reader.join(timeout=3)
        require(server.returncode == 0, "Server unerwartet beendet.")


def main():
    try:
        verify_files()
        with tempfile.TemporaryDirectory(prefix="ShapeMyGym-") as tmp:
            check_start(Path(tmp).resolve())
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
