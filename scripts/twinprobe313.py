"""Abnahme des digitalen Zwillings in getrennten Prozessen mit temporären Übungsdaten."""
from contextlib import closing
import http.client
import json
from pathlib import Path
import secrets
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.generationstest import API, Failure, ROOT, action, attach, check, one, play, process

SITE = "Nord"
OTHER = "Sued"
CHANNELS = ["access", "counter", "epassi", "equipment", "studio", "world"]


def control(server, cmd="view", site=SITE, **params):
    return server.call("sim.twin", _site=site, cmd=cmd, **params)


def change(server, cmd, site=SITE, **params):
    revision = control(server, site=site)["revision"]
    return control(server, cmd, site, revision=revision, **params)


def configure(server, active, site=SITE, channels=CHANNELS):
    result = change(server, "configure", site, channels=channels, active=active)
    check(result["active"] is active, "Schalter der Spiegelung")


def issue(server, site=SITE):
    key = change(server, "key", site, issue=True)["token"]
    view = control(server, site=site)
    check(isinstance(key, str) and len(key) >= 32 and view["feed"] is True
          and key not in json.dumps(view), "Einmalige Schlüsselanzeige")
    return key


def post(server, key, bundle, status=200, **headers):
    # Der Maschineneingang benötigt weder Benutzersitzung noch Startschlüssel.
    # http.client ergänzt Host mit Port. Im Normalfall gibt es keinen Origin.
    fields = {"Authorization": "Bearer " + key, "Content-Type": "application/json", **headers}
    raw = json.dumps(bundle, allow_nan=False).encode("ascii")
    with closing(http.client.HTTPConnection("127.0.0.1", server.port, timeout=15)) as conn:
        conn.request("POST", "/twin/v1/events", raw, fields)
        response = conn.getresponse()
        check(response.status == status, f"Spiegeleingang · HTTP {response.status}, erwartet {status}")
        data = response.read(65537)
        check(len(data) <= 65536 and key.encode() not in data, "Größe oder Inhalt der Eingangsantwort")
        return json.loads(data)


def feed_test(server, manager):
    first = control(server)
    check(first["site"] == SITE and not first["active"] and not first["feed"] and not first["events"],
          "Neuer Zwilling muss leer und ausgeschaltet sein")
    manager.call("sim.twin", _site=SITE, cmd="view", expect=(403,))
    guest = API(server.port, server.headers["X-Start"], "server")
    control(guest, expect=(401,))
    guest.headers["X-Session"] = guest.call("login", login="mitglied")["session"]
    control(guest, expect=(403,))
    control(guest, "configure", active=True, channels=CHANNELS, revision=first["revision"], expect=(403,))
    guest.call("logout")
    change(server, "key", issue=True, expect=(400,))
    configure(server, True)
    control(server, "key", issue=True, revision=first["revision"], expect=(409,))
    key = issue(server)
    configure(server, True, OTHER)
    other_key = issue(server, OTHER)
    check(key != other_key, "Standortgebundene Eingangsschlüssel")

    event = dict(id=secrets.token_hex(16), at="2026-12-27T07:59:54Z", channel="access",
                 event="granted", alias=secrets.token_hex(12), profile="monthly", source="feed", value=0)
    packet = dict(format="shapemygym.stream/1", site=SITE, events=[event])
    fresh = dict(event, id=secrets.token_hex(16))
    blocked = dict(event, id=secrets.token_hex(16), channel="mail", event="received")
    post(server, key, packet, 403, Origin=server.origin)
    post(server, key, packet, 403, Host="localhost")
    post(server, key, packet, 415, **{"Content-Type": "text/plain"})
    post(server, key, dict(packet, site=OTHER), 403)
    post(server, other_key, packet, 403)
    post(server, key, dict(packet, events=[fresh, blocked]), 400)
    post(server, key, dict(packet, events=[dict(event, source="lab")]), 400)
    post(server, key, dict(packet, events=[dict(event, name="Test")]), 400)
    check(not control(server)["events"] and not control(server, site=OTHER)["events"],
          "Ablehnung muss die gesamte Lieferung verwerfen")
    configure(server, False, OTHER)
    check(post(server, key, packet) == dict(inserted=1, duplicates=0), "Erstlieferung")
    saved = control(server)
    check(saved["events"] == [event] and "events" not in control(server, since=saved["revision"]),
          "Gespeichertes Ereignis und unveränderte Folgeabfrage")
    check(post(server, key, packet) == dict(inserted=0, duplicates=1), "Doppelte Lieferung")
    post(server, key, dict(packet, events=[fresh, dict(event, event="denied")]), 409)
    check(control(server) == saved, "ID-Konflikt oder Wiederholung hat den Stand verändert")
    change(server, "key", issue=False)
    post(server, key, dict(packet, events=[fresh]), 403)
    check(not control(server)["feed"] and control(server)["events"] == [event], "Widerruf")
    return packet


def exercise(server, manager):
    # Genau eine automatisch geplante Ankunft in der ersten Minute. Ein
    # separater manueller Besuch und der Personenzähler dienen als Bezug.
    base = server.call("sim.state", _site=SITE)
    profile = base["events36"]
    settings = dict(profile["settings"], mode="test", seed=42, visits=1, automatic=False,
                    pilot=False, incidentRate=0, returnRate=0, scenes=[], faults=[], wear=False,
                    reviews=False, social=False, followRate=0, perDay=0, telemetry=False, counter=True)
    server.call("sim.life", _site=SITE, cmd="event_settings", request_id="twin313-settings",
                revision=profile["revision"], settings=settings, cancelArrivals=True)
    mix = {kind: int(kind == "epassi") for kind in base["game"]["mix"]}
    play(server, "twin-mix", "settings", settings=dict(mix=mix))
    visit = action(server, "twin-visit", "visit", contract_id=1, clock="13:15")
    check(visit["event"]["allowed"], "Manueller Zutritt im Labor")
    check(action(server, "twin-visit", "visit", contract_id=1, clock="13:15")["duplicate"], "Doppelter Besuchsauftrag")
    game = play(server, "twin-auto", "advance", minutes=1)
    check(game["counts"]["visits"] == game["counts"]["granted"] == 1, "Automatischer Partnerbesuch")
    snapshot = control(server)
    play(server, "twin-auto", "advance", minutes=1)
    check(snapshot == control(server) and snapshot["lost"] == 0, "Wiederholter Zeitsprung oder Signalverlust")
    rows = [e for e in snapshot["events"] if e["source"] == "lab"]
    check(all(set(e) == {"id", "at", "channel", "event", "profile", "alias", "value", "source"}
              and e["channel"] in CHANNELS for e in rows), "Datenminimierung der Laborereignisse")
    ids = set()
    for kind, at in (("monthly", "2026-12-27T12:15:00Z"), ("epassi", "2026-12-27T08:01:00Z")):
        grant = one(rows, channel="access", event="granted", profile=kind)
        arrival = one(rows, channel="world", event="arrival", profile=kind)
        check(grant["at"] == arrival["at"] == at, "UTC zum manuellen Lesertest und zur automatischen Spielzeit")
        check(len(grant["alias"]) == 24 and grant["alias"] == arrival["alias"],
              "Pseudonym für Freigabe und Ankunft")
        ids.add(grant["alias"])
    check(len(ids) == 2, "Unterschiedliche Gäste")
    check(any(e["channel"] == "epassi" and e["event"] == "ok" for e in rows), "Partnerrückmeldung fehlt")
    one(rows, channel="counter", event="count", value=1)
    check(len(server.call("sim.state", _site=SITE)["inside"]) == 2, "Belegung im Simulator")
    entries = manager.call("state", _site=SITE)["access"]["events"]
    one(entries, id=visit["event"]["event_id"], door="opened")
    check(not control(server, site=OTHER)["events"], "Laboraktion am falschen Standort")
    return len(rows)


def archive(server):
    sample = json.loads((ROOT / "Beispiele" / "Zwilling-Nord.json").read_text(encoding="utf-8"))
    check(control(server, "example") == sample and control(server, "example", OTHER)["site"] == OTHER,
          "Beispieldaten beider Standorte")
    count = len(sample["events"])
    before = control(server)
    change(server, "preview", OTHER, document=sample, expect=(400,))
    preview = change(server, "preview", document=sample)
    check(preview["inserted"] == count > 0 and not preview["backup"] and before == control(server),
          "Vorschau verändert den Bestand")
    check(change(server, "import", document=json.dumps(sample))["inserted"] == count, "Beispieldaten einlesen")
    check(change(server, "import", document=sample) == dict(inserted=0, duplicates=count),
          "Doppelte Beispieldaten")
    stream = control(server, "export")
    check(stream == dict(sample, events=before["events"] + sample["events"]), "Export ohne Datenverlust")
    backup = control(server, "backup")
    check(change(server, "preview", document=backup) == dict(backup=True, count=len(stream["events"])),
          "Sicherungsvorschau")
    change(server, "clear", expect=(400,))
    change(server, "restore", document=backup, expect=(400,))
    configure(server, False, channels=["access"])
    change(server, "clear")
    check(not control(server)["events"] and control(server)["undo"], "Leeren und Rücksprungpunkt")
    changed = dict(backup, body=dict(backup["body"], events=[]))
    change(server, "restore", document=changed, expect=(400,))
    check(not control(server)["events"], "Veränderte Sicherung abgewiesen")
    change(server, "undo")
    check(control(server, "export") == stream, "Rückkehr nach dem Leeren")
    change(server, "clear")
    change(server, "restore", document=backup)
    check(control(server, "backup") == backup and control(server)["channels"] == CHANNELS,
          "Sicherung samt Kanälen zurückspielen")
    return backup, count


def running_clock(server, baseline):
    # Der Hintergrunddienst läuft in einem anderen Thread als die HTTP-Aufrufe.
    # Er muss den aktiven Standort und dessen Kanalauswahl ebenfalls beachten.
    configure(server, True, channels=["counter"])
    play(server, "twin-speed", "settings", settings=dict(speed=1))
    clock = play(server, "twin-run", "start")
    end = time.monotonic() + 12
    try:
        while server.call("sim.state", _site=SITE)["game"]["at"] == clock["at"]:
            check(time.monotonic() < end, "Spieluhr läuft nicht")
            time.sleep(.15)
    finally:
        play(server, "twin-pause", "pause")
    rows = control(server)["events"]
    measured = rows[len(baseline):]
    check(rows[:len(baseline)] == baseline and measured and measured[0]["value"] == 3,
          "Personenzähler bei laufender Spieluhr")
    check(all(e["source"] == "lab" and e["channel"] == "counter" for e in measured),
          "Kanalauswahl bei laufender Spieluhr")
    check(not control(server, site=OTHER)["events"], "Laufende Uhr am falschen Standort")
    configure(server, False, channels=["counter"])


def roundtrip(folder):
    """Erst die drei Datenbanken in einen freien Ordner, dann beide Spiegel zurückspielen."""
    from labor_restore import install
    from app.twin import CHANNELS as available, PROFILES, SITES
    import zipfile
    schema=json.loads((ROOT/"docs/Zwilling-Eingang.schema.json").read_bytes())
    event=schema["properties"]["events"]["items"]
    mapped={item["properties"]["channel"]["const"]:item["properties"]["event"]["enum"]
            for item in event["oneOf"]}
    check(mapped=={k:flag.split() for k,(_,flag) in available.items()}
          and event["properties"]["profile"]["enum"]==list(PROFILES),"Eingangsvertrag und Simulator")
    states={}
    profiles={}
    src=folder/"Quelle"
    dst=folder/"Kopie"
    src.mkdir()
    with process(ROOT,src,"server",seed_date="2026-12-27") as server, attach(server,ROOT,src) as (mgr,_):
        for i, site in enumerate(SITES):
            view=mgr.call("state",_site=site)["facility"]
            profile=dict(view["profile"],label="Probebetrieb "+site,unstaffed=i==0,days=3+i,window=43+i)
            mgr.call("studio.profileSet",_site=site,profile=profile,revision=view["revision"],confirmed=True,
                     request_id="standort-rueckspiel-"+str(i))
            profiles[site]=profile
            sample=control(server,"example",site)
            change(server,"import",site,document=sample)
            configure(server, False,site,channels=["access","passage"] if not i else ["payment","sepa"])
            states[site]=control(server,"backup",site)
        file=src/"daten"/"Labor3"/"Sicherungen"/mgr.call("backup",_site=SITE)["name"]
    with zipfile.ZipFile(file) as z:
        check(len(z.namelist())==4 and not any("mirror" in name for name in z.namelist()),"Getrenntes ZIP")
    check(install(1,file,dst) is None,"Freies Ziel beim Rückspiel")
    with process(ROOT,dst,"server") as server, attach(server,ROOT,dst) as (mgr,_):
        for site in SITES:
            profile=mgr.call("state",_site=site)["facility"]["profile"]
            check(profile==profiles[site],"Wiederhergestelltes Standortprofil")
            check(not control(server,site=site)["events"],"Getrennte Archive")
            change(server,"restore",site,document=states[site])
            check(control(server,"backup",site)==states[site] and not control(server,site=site)["active"],
                  "Beide Archive samt Kanälen zurückspielen")


def run(folder):
    with process(ROOT, folder, "server", seed_date="2026-12-27") as server, attach(server, ROOT, folder) as (mgr, _):
        original = mgr.call("state", _site=SITE)
        check(original["ctx"]["demo"] is True, "Nur temporäre Übungsdaten verwenden")
        packet = feed_test(server, mgr)
        check(original["access"]["events"] == mgr.call("state", _site=SITE)["access"]["events"]
              and not server.call("sim.state", _site=SITE)["inside"], "Spiegeleingang löste einen Zutritt aus")
        recorded = exercise(server, mgr)
        before = mgr.call("state", _site=SITE)
        backup, imported = archive(server)
        after = mgr.call("state", _site=SITE)
        check(all(before[k] == after[k] for k in ("access", "finance", "contracts")),
              "Archivfunktion hat Geschäftsdaten verändert")
        configure(server, True)
        old_key = issue(server)
        check(old_key not in json.dumps(control(server, "backup")), "Schlüssel in der Sicherung")
    with process(ROOT, folder, "server") as server, attach(server, ROOT, folder):
        view = control(server)
        check(not view["feed"] and not view["active"] and not view["lost"], "Neustart ohne Freigabe")
        check(control(server, "backup") == backup and not control(server, site=OTHER)["events"],
              "Archiv oder Standorttrennung nach Neustart")
        post(server, old_key, packet, 403)
        check(action(server, "twin-off", "visit", contract_id=4)["event"]["allowed"],
              "Labor ohne aktiven Zwilling")
        check(control(server) == view, "Aufzeichnung nach Neustart unerwartet aktiv")
        running_clock(server, view["events"])
    roundtrip(folder)
    return dict(passed=True, databaseAndBothArchivesRestored=True, sites=2, feedEvents=1, labEvents=recorded, imported=imported,
                restored=len(backup["body"]["events"]), duplicateDelivery=True, revocation=True,
                restartInactive=True, businessDataUnchangedByImport=True, clockTickRecorded=True)


if __name__ == "__main__":
    try:
        with tempfile.TemporaryDirectory(prefix="ShapeMyGym Zwilling 313 ") as temp:
            report = run(Path(temp).resolve())
        print(json.dumps(report, indent=2))
    except Failure as exc:
        raise SystemExit("Zwillingsprobe fehlgeschlagen. " + str(exc)) from None
    except Exception:
        # Keine Pfade, Eingangsschlüssel, Prozessausgaben oder Nutzdaten ausgeben.
        raise SystemExit("Zwillingsprobe abgebrochen. Paket, Laufzeit und Schnittstellen prüfen.") from None
