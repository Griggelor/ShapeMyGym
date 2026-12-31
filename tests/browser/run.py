"""Startet genau einen lokalen Browserlauf mit einer temporären Demodatenbank."""
import argparse
import hashlib
import json
import os
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEST_COUNT = 5
sys.path.insert(0, str(HERE.parents[1]))
from app.server import build


def main(argv=None, *, open_page=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true", help="Adresse zum manuellen Öffnen ausgeben")
    parser.add_argument("--devtools", action="store_true", help="Testskript erst in der Browserkonsole starten")
    parser.add_argument("--leitung", action="store_true", help="Standorte, Stammdatenkorrektur und Monatsprüfung")
    parser.add_argument("--operations", action="store_true", help="Posteingang, Geräte, Wartung und Kennzahlen prüfen")
    parser.add_argument("--recovery",action="store_true",help="Fehlende Quittung und kontoweite Geräteverwaltung")
    parser.add_argument("--device",action="store_true",help="Lokale Kopplung im zweiten App-Ursprung")
    parser.add_argument("--workout",action="store_true",help="Trainingstagebuch prüfen")
    parser.add_argument("--dialog",action="store_true",help="Servicegespräch und Lesestatus prüfen")
    parser.add_argument("--pilot",action="store_true",help="Gebündelte App mit zwei nachgebildeten Gerätebrücken")
    parser.add_argument("--privacy",action="store_true",help="Mitgliederdaten und Antragsprüfung")
    parser.add_argument("--member",action="store_true",help="Mitgliedervorschau, Buchung und Antwortfreigabe prüfen")
    parser.add_argument("--campaign", action="store_true", help="Kampagne und Fortschritt im Studio testen")
    parser.add_argument("--analysis", action="store_true", help="Messabdeckung, Sperren und Monatsvergleich testen")
    parser.add_argument("--events", action="store_true", help="Ereignisprofile, Ausbau und Verbindung zum Betrieb prüfen")
    parser.add_argument("--training", action="store_true", help="Trainingsrunde mit Eingriffen und Bilanz prüfen")
    parser.add_argument("--simulator", action="store_true", help="Spielwelt und Kopplung prüfen")
    parser.add_argument("--manager-011", type=Path, help="Oberfläche des Originals 0.1.1 aus dem angegebenen ShapeMyGym-Ordner gegen das Labor testen")
    parser.add_argument("--night", action="store_true", help="Ferndienst und Zuordnung am Beispiel einer Tageskarte")
    parser.add_argument("--partner",action="store_true",help="Lokale Partnerprofile, ohne Netzwerkzugang nach außen")
    parser.add_argument("--listen",action="store_true",help="Finanzlisten und ältere Antworten über Seitengrenzen")
    parser.add_argument("--altfaelle",action="store_true",help="Altfälle in beiden Studios prüfen")
    args = parser.parse_args(argv)
    if sum(map(bool, (args.altfaelle, args.listen, args.leitung, args.manager_011, args.simulator, args.night, args.partner, args.training, args.operations, args.events, args.campaign, args.analysis, args.pilot,args.privacy,args.member,args.workout,args.dialog,args.device,args.recovery))) > 1:
        parser.error("Bitte genau einen Testmodus wählen.")
    count = 28 if args.pilot else 15 if args.altfaelle or args.listen or args.leitung else 12 if args.privacy or args.recovery or args.device or args.member or args.workout or args.dialog or args.campaign or args.analysis or args.training or args.operations or args.events else 8 if args.partner else 9 if args.night else 17 if args.simulator else TEST_COUNT
    done = threading.Event()
    outcome = {}
    def start(folder):
        path=Path(folder)/"demo.sqlite3"
        if args.partner:
            from app.partner_manager import build as partner_build
            from app.partner_profile import settings
            config=settings(HERE.parents[1]/"Anbindungen"/"Lokal.json")
            if config.get("mode")!="local":
                raise ValueError("Für die Browserprüfung ist das lokale Profil erforderlich.")
            return partner_build(path,config)
        return build(path,simulator=bool(args.campaign or args.events or args.training or args.simulator or args.manager_011 or args.night))
    with tempfile.TemporaryDirectory(prefix="shapemygym-e2e-") as tmp, start(tmp) as srv:
        # Ausschließlich diese temporäre Serverinstanz kennt Skript und Rückmeldekanal.
        if args.manager_011:
            # Nie den Server, die Daten oder Startprogramme der Fremdinstallation übernehmen.
            hashes = json.loads((HERE / "manager-011.json").read_text())
            for name, digest in hashes.items():
                data = (args.manager_011 / "web" / name).read_bytes()
                if hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError(f"{name} entspricht nicht der Originalversion 0.1.1")
                srv.assets[name] = (data, srv.assets[name][1])
            srv.url = srv.url.replace("/spiel#", "/#")
        if args.altfaelle:
            from tests import altfaelle3222
            altfaelle3222.seed(srv.service)
        if args.listen:
            from tests import listen3221
            listen3221.seed(srv.service)
            listen3221.mail(srv.service)
        request = srv.service.request

        def test_request(session, op, data, **checks):
            if op == "browser.ready":
                return {"isolated": True, "count": count}
            if op == "browser.result":
                passed = data.get("passed")
                if type(passed) is not int or not 0 <= passed <= count:
                    raise ValueError("Ungültiges Testergebnis.")
                outcome.update(passed=passed, error=str(data.get("error", ""))[:300])
                done.set()
                return {}
            if args.analysis:
                from app.common import sim_time
                with sim_time("2026-12-27T09:00"):
                    return request(session,op,data,**checks)
            if args.partner:
                from app.common import sim_time,today
                with sim_time(today()+"T12:15"):
                    return request(session,op,data,**checks)
            return request(session, op, data, **checks)

        srv.service.request = test_request
        files = ["altfaelle_test.js"] if args.altfaelle else ["listen_test.js"] if args.listen else ["leitung_test.js"] if args.leitung else ["privacy_test.js"] if args.privacy else ["recovery_test.js"] if args.recovery else ["device_test.js"] if args.device else ["workout_test.js"] if args.workout else ["dialog_test.js"] if args.dialog else ["member_test.js"] if args.member else ["campaign_test.js"] if args.campaign else ["analysis_test.js"] if args.analysis else ["operations_test.js"] if args.operations else ["events_test.js"] if args.events else ["training.js"] if args.training else ["partner.js"] if args.partner else ["night.js"] if args.night else ["world.js","simulator.js"] if args.simulator else ["regression.js"]
        keys = ["index.html","member.html"] if args.listen or args.privacy or args.recovery or args.member or args.workout or args.dialog else ["index.html","sim/index.html"] if args.night else ["sim/index.html" if args.simulator or args.training or args.events or args.campaign else "index.html"]
        for key in keys:
            page, mime = srv.assets[key]
            for name in files:
                srv.assets[name] = ((HERE / name).read_bytes(), "text/javascript")
                if not args.devtools:
                    tag = f'<script defer src="/static/{name}"></script>'.encode()
                    page = page.replace(b"</head>", tag + b"</head>")
            srv.assets[key] = (page, mime)

        if args.pilot:
            # Exakt die gebündelten Skripte. Nur der Test-HTML-Rahmen erhält einen
            # lokalen Rückkanal und simulierte Betriebssystem-Aufrufe.
            folder=HERE.parents[1]/"mobile/Vorschau"
            page=(folder/"index.html").read_bytes().replace(b"connect-src 'none'",b"connect-src 'self'")
            page=page.replace(b'<script defer src="./static/demo311.js">',
                              b'<script defer src="./static/pilot_test.js"></script><script defer src="./static/demo311.js">')
            srv.assets["index.html"]=(page,"text/html")
            srv.assets["pilot_test.js"]=((HERE/"pilot_test.js").read_bytes(),"text/javascript")
            for f in (folder/"static").iterdir():
                srv.assets[f.name]=(f.read_bytes(),"text/css" if f.suffix==".css" else "text/javascript")

        if args.device:
            # Nur die isolierte Instanz kann eine Codeeingabe nachstellen und den
            # Abschluss aus dem getrennten Browserursprung bestätigen.
            control=srv.pairing.control
            device_call=srv.pairing.call
            js,mime=srv.assets["member.js"]
            def provision(session,op,data):
                result=control(session,op,data)
                if op=="devices.pair":
                    script=(HERE/"device_test.js").read_bytes().replace(b"__PAIR_CODE__",result["code"].encode())
                    srv.pairing.http.assets["member.js"]=(js+b"\n;"+script,mime)
                return result
            def observe(key,op,d):
                if op=="member.home" and set(d)=={"browserResult"}:
                    return test_request("", "browser.result", d["browserResult"])
                return device_call(key,op,d)
            srv.pairing.control=provision
            srv.pairing.call=observe

        # Auch eine ungenutzte, vom Browser vorab geöffnete Verbindung endet zeitnah.
        class TestHandler(srv.RequestHandlerClass):
            timeout = 5

        srv.RequestHandlerClass = TestHandler
        srv.daemon_threads = False
        worker = threading.Thread(target=srv.serve_forever, daemon=True)
        worker.start()
        try:
            if open_page is None:
                print("Isolierter Browsertest ohne externe Dienste. Bei Bedarf diese lokale Adresse öffnen.")
                print(srv.url, flush=True)
            if args.devtools:
                print("In der Konsole dieses Testtabs ausführen", ";".join("await import('/static/"+f+"')" for f in files), flush=True)
            if open_page is not None:
                open_page(srv.url)
            elif not args.no_browser:
                try:
                    if os.name == "nt":
                        os.startfile(srv.url)
                    else:
                        webbrowser.open(srv.url, new=2)
                except (OSError, webbrowser.Error):
                    print("Bitte die Adresse im Browser öffnen.", flush=True)
            if not done.wait(timeout=120):
                print("Zeitüberschreitung. Kein vollständiger Testbericht empfangen.")
                return 1
        finally:
            srv.shutdown()
            worker.join()
    print(f"{outcome['passed']}/{count} Browserprüfungen erfolgreich.")
    if outcome["error"]:
        print(outcome["error"])
    return int(outcome["passed"] != count or bool(outcome["error"]))


if __name__ == "__main__":
    raise SystemExit(main())
