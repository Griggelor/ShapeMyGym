"""Eigenständiges lokales Übungslabor mit digitalem Zwilling und getrenntem Spielstand."""
import argparse
from contextlib import closing, contextmanager
import http.client
import os
from pathlib import Path
import signal
import stat
import sys
import tempfile
import threading
import webbrowser

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import lab_store, server
from app.betriebsschutz331 import write_new
from app.common import SITES
from restore import lock_database
from scripts import check_portable
from scripts.generationstest import API, check

MARKER = b"shapemygym.simulation/1\n"


def local(path, *, folder=False):
    info = path.lstat()
    kind = stat.S_ISDIR(info.st_mode) if folder else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    check(kind and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
          "Verknüpfung oder unerwarteter Eintrag im Übungsordner.")


def slot(directory, number):
    """Nur einen neuen, leeren oder bereits als Übungslabor markierten Ordner verwenden."""
    check(directory.name not in ("", ".", ".."), "Einen eigenen Übungsordner angeben.")
    root = directory.parent.resolve(strict=True) / directory.name
    path = lab_store.slot_path(number, root)
    root.mkdir(mode=0o700, exist_ok=True)
    local(root, folder=True)
    marker = root / "Simulation.txt"
    if not any(root.iterdir()):
        write_new(marker, MARKER)
    local(marker)
    check(marker.stat().st_size == len(MARKER) and marker.read_bytes() == MARKER, "Fremder Bestand.")
    for folder in (path.parent.parent.parent, path.parent.parent, path.parent):
        if os.path.lexists(folder):
            local(folder, folder=True)
    lock = path.parent.with_suffix(".run")
    if os.path.lexists(lock):
        local(lock)
    return path


@contextmanager
def laboratory(directory, number):
    path = slot(directory, number)
    with lock_database(path.parent):
        if path.parent.exists():
            for entry in path.parent.rglob("*"):
                local(entry, folder=entry.is_dir())
        with server.build(path, simulator=True) as httpd:
            yield httpd


def run(directory, number, *, no_browser, stop_on_eof):
    with laboratory(directory, number) as httpd:
        print(f"ShapeMyGym · Simulator und digitaler Zwilling · Spielstand {number}")
        print("Nur Übungsdaten verwenden. Startadresse privat halten. Beenden mit Strg+C.")
        print(httpd.url, flush=True)
        if not no_browser:
            try:
                if os.name == "nt":
                    os.startfile(httpd.url)
                else:
                    webbrowser.open(httpd.url)
            except (OSError, webbrowser.Error):
                print("Bitte die Startadresse im Browser öffnen.")
        if not stop_on_eof:
            httpd.serve_forever()
            return
        stop = threading.Event()

        def wait_for_eof():
            while os.read(sys.stdin.fileno(), 1):
                pass
            stop.set()

        threading.Thread(target=wait_for_eof, daemon=True).start()
        httpd.timeout = .2
        while not stop.is_set():
            httpd.handle_request()


def smoke(directory, repeated):
    with laboratory(directory, "1") as httpd:
        client = API(httpd.server_port, httpd.secret, "server")
        worker = threading.Thread(target=httpd.serve_forever, args=(.05,), daemon=True)
        worker.start()
        try:
            for url in ("/spiel", "/static/sim/twin.html", "/static/sim/twin.js", "/"):
                with closing(http.client.HTTPConnection("127.0.0.1", client.port, timeout=10)) as conn:
                    conn.request("GET", url)
                    reply = conn.getresponse()
                    check(reply.status == 200 and reply.read(), "Spieloberfläche unvollständig.")
            client.login()
            for index, site in enumerate(SITES):
                member = 10 * index + 1
                course, = client.call("state", _site=site)["courses"]
                expected = [member] if repeated else []
                check([b["member_id"] for b in course["bookings"]] == expected, "Kursbestand.")
                result = client.call("sim.action", _site=site, action="book", request_id="probe-341-" + site,
                                     params={"contract_id": member, "course_id": course["id"]})
                check(result["duplicate"] is repeated, "Buchungsquittung.")
                view = client.call("sim.twin", _site=site, cmd="view")
                example = client.call("sim.twin", _site=site, cmd="example")
                check(example["site"] == site and len(example["events"]) == 40, "Beispieltag.")
                check(not view["active"] and not view["feed"]
                      and view["events"] == (example["events"] if repeated else []), "Zeitachse.")
                outcome = client.call("sim.twin", _site=site, cmd="import", document=example,
                                      revision=view["revision"])
                check(outcome["inserted"] == (0 if repeated else 40), "Ereigniswiederholung.")
        finally:
            httpd.shutdown()
            worker.join()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--daten", type=Path, help="Eigener Ordner ausschließlich für Spielstände")
    mode.add_argument("--pruefen", action="store_true", help="Wegwerfspielstand zweimal starten")
    parser.add_argument("--vollstaendig", action="store_true", help="Nur für frische Pakete")
    parser.add_argument("--slot", choices=list("123456789"), default="1")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--stop-on-eof", action="store_true")
    args = parser.parse_args(argv)
    if args.vollstaendig and not args.pruefen:
        parser.error("--vollstaendig erfordert --pruefen")
    try:
        if args.pruefen:
            check_portable.verify_files(vollstaendig=args.vollstaendig)
            with tempfile.TemporaryDirectory(prefix="ShapeMyGym-") as tmp:
                for repeated in (False, True):
                    smoke(Path(tmp) / "Probe", repeated)
            print("OK · Neustart, je eine Buchung und 40 Ereignisse in Nord und Sued")
        else:
            run(args.daten, args.slot, no_browser=args.no_browser, stop_on_eof=args.stop_on_eof)
    except KeyboardInterrupt:
        return 1 if args.pruefen else 0
    except Exception:
        print("FEHLER · Paket, Übungsordner, Schreibrechte und laufende Spielstände prüfen.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.default_int_handler)
    sys.exit(main())
