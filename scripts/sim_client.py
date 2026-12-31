"""Lokaler Beispielclient für den abschaltbaren ShapeMyGym-Testkanal.

Nur Loopback, synthetische Testkonten und HTTP-POST. Die private Startadresse
und ggf. der kurzlebige QR kommen über die Eingabe, nie als Befehlsargument.
Aufruf und Beispiele stehen in docs/simulator-api.md.
"""
import argparse
from contextlib import closing
import getpass
import http.client
import json
import re
import secrets
import sys


class LabError(Exception):
    """Diagnose für den Bediener, ohne Anmeldedaten oder Rohantwort."""


class LabClient:
    def __init__(self, address, site="Nord", channel="test01"):
        match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/spiel#([a-zA-Z0-9_-]{36})",
                             address.strip())
        if not match or int(match[1]) > 65535:
            raise LabError("Bitte die vollständige lokale Spieladresse aus dem Startfenster einsetzen.")
        if site not in ("Nord", "Sued") or not re.fullmatch("[a-z0-9-]{3,30}", channel):
            raise LabError("Standort oder Kanal ungültig.")
        self.site = site
        self._port = int(match[1])
        self._path = "/labor/" + channel
        self._headers = {"Origin": f"http://127.0.0.1:{self._port}",
                         "X-Start": match[2], "Content-Type": "application/json"}

    def _post(self, path, body):
        raw = json.dumps(body, allow_nan=False, separators=(",", ":")).encode("utf-8")
        try:
            with closing(http.client.HTTPConnection("127.0.0.1", self._port, timeout=15)) as conn:
                conn.request("POST", path, raw, self._headers)
                reply = conn.getresponse()
                result = json.loads(reply.read())
        except (OSError, http.client.HTTPException, ValueError):
            raise LabError("Lokalen Server prüfen. Ausgang unklar. Dieselbe Vorgangskennung verwenden.") from None
        if reply.status != 200:
            reason = {400: "Kanal, Eingaben oder aktuellen Studiozustand prüfen.",
                      401: "Sitzung abgelaufen. Erneut verbinden.",
                      403: "Spieladresse prüfen.",
                      409: "Doppelte Zuordnung oder widersprüchlicher Eintrag."}
            raise LabError(f"HTTP {reply.status} · " + reason.get(reply.status, "Lokalen Server prüfen."))
        return result

    def __enter__(self):
        if not self._post("/api", {"op": "info"}).get("simulator"):
            raise LabError("Der Server läuft ohne Spielwelt.")
        auth = self._post("/api", {"op": "login", "login": "admin"})
        self._headers["X-Session"] = auth["session"]
        return self

    def __exit__(self, *exc):
        try:
            self._post("/api", {"op": "logout"})
        except LabError:
            print("Abmeldung ohne Bestätigung. Bei Bedarf Testserver schließen.", file=sys.stderr)
        finally:
            self._headers.pop("X-Session", None)

    def state(self):
        return self._post(self._path, {"op": "sim.state", "_site": self.site})

    def action(self, action, params, request_id):
        """Die Kennung für einen Wiederholungsversuch unverändert weiterverwenden."""
        return self._post(self._path, {"op": "sim.action", "_site": self.site,
                                       "action": action, "params": params, "request_id": request_id})


def _private_line(prompt):
    if sys.stdin.isatty():
        return getpass.getpass(prompt)
    return sys.stdin.readline().rstrip("\r\n")


def _parse(items):
    values = {}
    for item in items:
        key, sep, val = item.partition("=")
        if not sep or key in values or not val:
            raise LabError("Jedes Feld einmal als schlüssel=wert angeben.")
        if key in ("member_id", "contract_id", "event_id", "course_id", "seconds", "amount"):
            if not re.fullmatch("[1-9][0-9]{0,14}", val):
                raise LabError("IDs, Sekunden und Cent als positive Ganzzahl angeben.")
            values[key] = int(val)
        elif key in ("zone", "name", "kind", "resolution", "scenario", "clock"):
            values[key] = val
        else:
            raise LabError("Unbekanntes Feld. QR nur auf Aufforderung einlesen.")
    return values


def main():
    parser = argparse.ArgumentParser(description="ShapeMyGym · lokaler Laborclient")
    parser.add_argument("--site", choices=["Nord", "Sued"], default="Nord")
    parser.add_argument("--channel", default="test01")
    parser.add_argument("--request-id", help="Bei Wiederholung identische Kennung und Parameter verwenden")
    parser.add_argument("action", nargs="?", default="state", help="state, visit, replay, scan, move, exit usw.")
    parser.add_argument("fields", nargs="*", help="z.B. contract_id=4 clock=14:00")
    args = parser.parse_args()
    params = _parse(args.fields)
    rid = args.request_id or "cli-" + secrets.token_hex(12)
    if not re.fullmatch("[A-Za-z0-9_-]{12,64}", rid):
        raise LabError("Kennung aus 12 bis 64 Buchstaben, Ziffern, Bindestrichen oder Unterstrichen wählen.")
    if args.action == "state" and params:
        raise LabError("state benötigt keine Parameter.")
    address = _private_line("Private Spieladresse aus dem Startfenster: ")
    if args.action == "scan":
        params["qr"] = _private_line("QR aus dem Testportal: ")
    with LabClient(address, args.site, args.channel) as client:
        brief = {"site": args.site, "channel": args.channel}
        if args.action == "state":
            state = client.state()
        else:
            print("Vorgangskennung", rid, file=sys.stderr, flush=True)
            result = client.action(args.action, params, rid)
            event, state = result["event"], result["state"]
            brief.update(duplicate=result["duplicate"], request_id=rid)
            fields = ("seq", "action", "contract_id", "member_id", "decision", "door",
                      "reason", "allowed", "event_id", "event_site", "pending", "status", "balance",
                      "course_id", "position", "replay")
            brief["event"] = {key: event[key] for key in fields if key in event}
        brief.update(seq=state["seq"], revision=state["revision"], inside=len(state["inside"]),
                     stats=state["stats"], alarm=state["door"]["alarm"], locked=state["door"]["locked"])
        print(json.dumps(brief, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (LabError, EOFError) as err:
        sys.exit("Laborclient beendet. " + str(err))
    except KeyboardInterrupt:
        sys.exit("Laborclient abgebrochen.")
