"""Eigenes Mitgliederprofil im Wegwerfbestand. Kein Zugang zu einer laufenden Verwaltung."""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import secrets
import ssl
import sys
import tempfile
import threading
from types import MappingProxyType

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import mobile, team316
from app.common import SITES, ensure, strict_json
from app.server import Service
from scripts import teamprofil316


HOST = "127.0.0.1"
ROUTES = MappingProxyType({
    "/v1/signin": "devices.signin",
    "/v1/home": "member.home",
    "/v1/booking": "member.booking",
    "/v1/receipt": "member.receipt",
    "/v1/privacy": "member.privacy",
    "/v1/logout": "devices.logout",
})
PROFILE = MappingProxyType(dict(
    format="shapemygym.mitgliederdienst/1", service="members", host=HOST, port=0,
    identity="ephemeral-mtls", storage="temporary-demo", workers=4,
    transportTimeoutSeconds=8, requestBytes=32768,
))


def validate(settings):
    """Genau ein freigegebenes lokales Profil. Keine Mischformen oder Ersatzeinstellungen."""
    ensure(type(settings) is dict and settings.keys() == PROFILE.keys() and
           all(type(settings[k]) is type(v) and settings[k] == v for k, v in PROFILE.items()),
           "Vollständiges lokales Mitgliederprofil erforderlich.")
    ensure(all(mobile.ROUTES.get(path) == op for path, op in ROUTES.items()),
           "Mitgliedervertrag und Betriebsprofil stimmen nicht überein.")


class MemberHandler(mobile.AppHandler):
    timeout = PROFILE["transportTimeoutSeconds"]

    def do_GET(self):
        self.output(404, {})

    def _api(self, trace):
        ensure(self.path in ROUTES and mobile.ROUTES.get(self.path) == ROUTES[self.path],
               "Mitgliederweg nicht verfügbar.", code="OP_UNKNOWN", status=404)
        return super()._api(trace)


class MemberWindow(mobile.PublicWindow):
    workers = PROFILE["workers"]
    # Vor dem Aufräumen auch schon angenommene Anfragen vollständig beenden.
    daemon_threads = False


def identity(folder):
    """Je Versuch ein eigener Aussteller. Vor dem Öffnen beide Rollen im Speicher prüfen."""
    teamprofil316.create(folder, number=1, days=1)
    teamprofil316.validate_pair(folder)
    server_tls = team316.context(folder / "Server", True)
    device_tls = team316.context(folder / "Team-01", False)
    ensure(all(ctx.minimum_version >= ssl.TLSVersion.TLSv1_3 and
               ctx.verify_mode == ssl.CERT_REQUIRED for ctx in (server_tls, device_tls))
           and device_tls.check_hostname, "Gegenseitig geprüfte Identität erforderlich.")
    return server_tls, device_tls


def prepare(service):
    accounts = {}
    for site in SITES:
        login = "profil352-" + site.lower()
        password = secrets.token_urlsafe(27)
        member = service.request("", "register", dict(
            site=site, login=login, password=password, name="Test " + site,
            birth="1992-11-12", email=login + "@example.invalid", consent="yes"))
        ensure(member["role"] == "member" and member["site"] == site)
        service.request(member["session"], "logout", {})
        accounts[site] = dict(login=login, password=password, label="Lokaler Test")
    return accounts


@dataclass(frozen=True, repr=False)
class TestDevice:
    port: int
    context: ssl.SSLContext
    accounts: dict


@contextmanager
def serve(settings):
    validate(settings)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        server_tls, device_tls = identity(folder / "Identität")
        service = Service(folder / "probe.sqlite3", demo=True)
        accounts = prepare(service)
        with MemberWindow((HOST, 0), MemberHandler) as listener:
            listener.addr = f"{HOST}:{listener.server_port}"
            listener.origin = "https://" + listener.addr
            listener.tls = server_tls
            listener.service = service
            listener.pairing = mobile.Pairing(listener)
            listener.pairing.http = listener
            thread = threading.Thread(target=listener.serve_forever, args=(.05,))
            thread.start()
            try:
                yield TestDevice(listener.server_port, device_tls, accounts)
            finally:
                listener.pairing.close()
                thread.join()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--check", action="store_true", required=True,
                        help="Festes Profil und temporäre Identitäten ohne Listener prüfen.")
    parser.add_argument("--stdin", action="store_true", help="Eigene Profilbeschreibung als JSON einlesen.")
    args = parser.parse_args(argv)
    try:
        if args.stdin:
            data = sys.stdin.buffer.read(4097)
            ensure(len(data) <= 4096)
            validate(strict_json(data))
        else:
            validate(dict(PROFILE))
        with tempfile.TemporaryDirectory() as tmp:
            identity(Path(tmp).resolve() / "Identität")
        print(json.dumps(dict(profile=PROFILE["format"], routes=sorted(ROUTES), listener=False)))
        return 0
    except Exception:
        print("Lokales Mitgliederprofil oder temporäre Testidentität nicht verfügbar.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
