"""Lokale EML- und JSON-Testeingänge an die getrennt laufende Verwaltung übergeben."""
import argparse
from contextlib import closing
import getpass
from pathlib import Path
import sys
import time
import warnings

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.intake import Inbox, Manager, Retry, Stop, SITES


def address():
    prompt = "Vollständige Startadresse aus 09_Manager einfügen (verdeckt) und Enter drücken. "
    if sys.stdin.isatty():
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                return getpass.getpass(prompt).strip()
            except getpass.GetPassWarning:
                raise Stop("Kein geschützter Eingabemodus verfügbar. Ein eigenes Terminal öffnen.") from None
    return sys.stdin.readline(300).strip()


def item(key, receipt):
    label = {"neu":"Übernommen", "doppelt":"Bereits verbucht", "fehler":"Fehler"}[receipt["status"]]
    parts = [label, receipt["operation"], key]
    if "id" in receipt:
        parts.append("#"+str(receipt["id"]))
    if "reason" in receipt:
        parts.append(receipt["reason"])
    if "support" in receipt:
        parts.append(receipt["support"])
    print(" · ".join(parts),flush=True)


def process(inbox, manager, watch):
    manager.connect()
    print("Manager verbunden. Die Bearbeitung endet mit Strg+C." if watch else "Manager verbunden.", flush=True)
    waits = 0
    observed = {} if watch else None
    while True:
        try:
            stats = inbox.run(manager, item, observed)
        except Retry as exc:
            if not watch or waits >= 3:
                raise
            delay = 2 ** (waits + 1)
            print(f"{exc} Nächster Versuch nach {delay} Sekunden.", flush=True)
            waits += 1
            time.sleep(delay)
            continue
        waits = 0
        if sum(stats.values()) or not watch:
            print("Neu {neu} · Doppelt {doppelt} · Fehler {fehler}".format(**stats), flush=True)
        if not watch:
            return 3 if stats["fehler"] else 0
        time.sleep(3)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Optionen prüfen. Mit --help die Anleitung anzeigen.\n")


def main():
    parser = Parser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--standort",choices=SITES,default=SITES[0],help="Standard Nord")
    parser.add_argument("--slot",choices=list("123456789"),default="1",help="Spielstand 1 bis 9")
    parser.add_argument("--ordner",type=Path,default=ROOT/"daten"/"Eingang",help="Lokales Basisverzeichnis")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--menu",action="store_true",help="Auswahl im Terminal")
    mode.add_argument("--init",action="store_true",help="Nur Verzeichnisse einrichten")
    mode.add_argument("--beispiele",action="store_true",help="Nur drei Testdateien in Neu ablegen")
    mode.add_argument("--watch",action="store_true",help="Ordner alle drei Sekunden prüfen")
    args = parser.parse_args()
    if args.menu:
        print("\nShapeMyGym · Lokaler Dateieingang · Nur synthetische Daten")
        site = input("Standort wählen  [1] Nord  [2] Sued  > ").strip() or "1"
        if site not in ("1","2"):
            raise Stop("Ungültige Standortwahl.")
        args.standort = SITES[int(site)-1]
        args.slot = input("Spielstand 1 bis 9  [1] > ").strip() or "1"
        print("\n[1] Einmal übernehmen\n[2] Ordner überwachen\n"
              "[3] Drei Beispiele ablegen, ohne Übertragung\n[4] Nur Ordner vorbereiten")
        choice = input("Auswahl [1] > ").strip() or "1"
        if choice not in ("1","2","3","4"):
            raise Stop("Ungültige Auswahl.")
        args.watch, args.beispiele, args.init = choice=="2", choice=="3", choice=="4"
    with Inbox(args.ordner,args.slot,args.standort).opened() as queue:
        print(f"Spielstand {queue.slot} · {queue.site} · {queue.new}", flush=True)
        if args.beispiele:
            queue.examples(ROOT/"Beispiele"/"Eingang")
            print("Drei Beispiele bereit. Nächster Schritt im Menü ist die einmalige Übernahme.")
            return 0
        if args.init:
            return 0
        with closing(Manager(address(),queue.slot,queue.site)) as client:
            return process(queue,client,args.watch)


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nEingang angehalten. Offene Dateien werden beim nächsten Start zuerst bearbeitet.")
        raise SystemExit(130)
    except Stop as exc:
        print(str(exc), "Dateien unter Neu und InArbeit bleiben für den nächsten Lauf erhalten.", file=sys.stderr)
        raise SystemExit(4)
    except (OSError, EOFError, ValueError):
        print("Verzeichnis, Schreibrechte und Eingabemodus prüfen. Hinweise in docs/eingang37.md.",file=sys.stderr)
        raise SystemExit(4)
    except Exception:
        print("Unerwarteter Eingangsfehler. Vor dem Neustart Quittungen prüfen.", file=sys.stderr)
        raise SystemExit(4)
