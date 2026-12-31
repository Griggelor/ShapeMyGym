"""Eigene, begrenzte Abnahmesequenzen auf einer isolierten Demonstrationsdatenbank."""
from pathlib import Path
import tempfile

from . import access, simulator
from .common import SITES, ensure


_LIMIT = 30
_VISITS = ("visit", "replay", "expired", "foreign")
_MEMBER = ("move_cardio", "move_weights", "move_course", "move_desk", "move_lockers", "locker", "exit")
_CONTRACT = (*_VISITS, "pay", "confirm", "fail", "refund", "clear_payment", "link", "checkin",
             "book", "unbook", "resolve_used", "resolve_failed")
_NUMBERED = (*_CONTRACT, *_MEMBER)
_ACTIONS = {
    "visit": "Besuch", "replay": "Doppelscan", "expired": "Abgelaufener QR",
    "foreign": "Fremder Standort", "link": "Partnerkonto verknüpfen", "checkin": "App-Check-in",
    "pay": "Bezahlen", "confirm": "Zahlung bestätigen", "fail": "Zahlung fehlgeschlagen",
    "refund": "Zahlung zurückbuchen", "clear_payment": "Erstbeleg freigeben",
    "resolve_used": "Besuch bestätigen", "resolve_failed": "Kein Besuch",
    "book": "Kurs buchen", "unbook": "Kurs absagen",
    "move_cardio": "Zum Cardio-Bereich", "move_weights": "Zum Kraftbereich",
    "move_course": "Zum Kursraum", "move_lockers": "Zur Umkleide", "move_desk": "Zum Empfang",
    "locker": "Spind nehmen oder abgeben", "exit": "Auschecken",
    "hold": "Tür offen halten", "close": "Tür schließen", "advance": "Meldezeit vorspulen",
    "emergency": "Nottaste drücken", "release": "Nottaste entriegeln", "reset": "Alarm zurückstellen",
    "fire": "Brandmeldung auslösen", "clear_fire": "Brandmeldung beenden",
    "power_off": "Netzausfall", "power_on": "Netz zurück", "psu_off": "N1 fällt aus",
    "psu_on": "N1 wieder bereit", "relay_off": "K1 gestört", "relay_on": "K1 wieder bereit",
    "wifi_off": "WLAN aus", "wifi_on": "WLAN an", "bond_off": "Haftkontakt fehlt",
    "bond_on": "Haftkontakt zurück", "sensor_off": "B2 unterbrochen", "sensor_on": "B2 wieder bereit",
}
_EXPECT = {
    "granted": "Freigabe", "denied": "Ablehnung", "unclear": "Prüffall",
    "opened": "Türöffnung bestätigt", "no_contact": "Türkontakt fehlt", "stuck": "Tür klemmt",
    "open_alarm": "Offenalarm", "rejected_copy": "Zweiter Scan abgelehnt",
    "paid": "Zahlung bestätigt", "failed": "Zahlung gescheitert", "unknown": "Zahlung unklar",
    "pending": "Zahlung ausstehend", "refunded": "Erstattet", "returned": "Lastschrift zurückgegeben",
    "locked": "Verriegelt", "unlocked": "Entriegelt", "alarm": "Alarm aktiv", "quiet": "Kein Alarm",
    "online": "Meldeweg online", "offline": "Meldeweg offline", "notified": "Testmeldung ausgelöst",
    "visits_10": "10 Einheiten übrig", "visits_9": "9 Einheiten übrig",
    "occupied": "Spind belegt", "free": "Spind frei", "ok": "Ausgeführt", "blocked": "Aktion gesperrt",
}
_DEFAULTS = {
    "hold": "unlocked", "close": "locked", "advance": "alarm", "reset": "locked",
    "fire": "alarm", "emergency": "alarm", "release": "unlocked", "clear_fire": "unlocked",
    "wifi_on": "online", "wifi_off": "offline", "power_off": "unlocked", "power_on": "locked",
    "psu_off": "unlocked", "psu_on": "locked", "bond_off": "alarm", "bond_on": "locked",
}
_FLAGS = {"locked": ("locked", True), "unlocked": ("locked", False),
          "alarm": ("alarm", True), "quiet": ("alarm", False),
          "online": ("online", True), "offline": ("online", False), "notified": ("notified", True)}
_OPTIONS = {
    "visit": ["granted", "denied", "unclear", "opened", "no_contact", "stuck", "open_alarm"],
    "expired": ["denied"], "foreign": ["denied"],
    "replay": ["rejected_copy", "granted", "denied", "unclear"],
    "pay": ["paid", "pending", "unknown", "failed"], "confirm": ["paid"], "fail": ["failed"],
    "refund": ["refunded", "returned"], "locker": ["occupied", "free", "ok"],
}
for _key in _ACTIONS:
    if _key not in _NUMBERED:
        _OPTIONS[_key] = list(dict.fromkeys([_DEFAULTS.get(_key, "ok"), "ok", *_FLAGS]))
    if _key in ("visit", "replay", "resolve_failed"):
        _OPTIONS.setdefault(_key, ["ok"]).extend(["visits_10", "visits_9"])
    _OPTIONS.setdefault(_key, ["ok"]).append("blocked")


def catalog():
    """Unabhängige Kopien für den Ablaufeditor."""
    return dict(actions=dict(_ACTIONS), expectations=dict(_EXPECT),
                options={key: list(options) for key, options in _OPTIONS.items()},
                needsNumber=list(_NUMBERED), scenarios=list(access.SCENARIOS), maxSteps=_LIMIT)


def _validate(steps, site, config):
    ensure(site in SITES, "Standort prüfen.")
    ensure(type(steps) is list and 1 <= len(steps) <= _LIMIT, "Bitte 1 bis 30 Schritte angeben.")
    ensure(config is None or type(config) is dict, "Konfiguration prüfen.")
    cfg = simulator.validated(simulator.DEFAULT, {**(config or {}), "bridge": False})
    for i, step in enumerate(steps, 1):
        err = f"Schritt {i} · "
        ensure(type(step) is dict and step.keys() <= {"action", "expect", "number", "clock",
                                                      "scenario", "seconds", "amount"}, err + "Felder prüfen.")
        action, expected = step.get("action"), step.get("expect")
        ensure(type(action) is str and action in _ACTIONS, err + "Aktion prüfen.")
        ensure(type(expected) is str and expected in _OPTIONS[action], err + "Erwartung prüfen.")
        number = step.get("number", 1)
        ensure(type(number) is int and 1 <= number <= 7, err + "Vertragsnummer von 1 bis 7 wählen.")
        for name in ("clock", "scenario"):
            if name in step:
                simulator.validated(cfg, {name: step[name]})
        for name, owner, limit in (("seconds", "advance", 3600), ("amount", "pay", 9999999)):
            if name in step:
                ensure(action == owner and type(step[name]) is int and 1 <= step[name] <= limit,
                       err + "Betrag oder Zeitspanne prüfen.")
    return cfg


def _prepare(step, offset, cfg):
    action = step["action"]
    number = step.get("number", 1)
    label = _ACTIONS[action]
    params = {}
    if action in _NUMBERED:
        label += f" · Vertrag {number}"
    if action in _CONTRACT:
        params["contract_id"] = offset + number
    if action in _MEMBER:
        # Der Tagespass Nr. 7 gehört der Person mit dem Jahresabo Nr. 1.
        params["member_id"] = offset + (1 if number == 7 else number)
    if action in _VISITS:
        params.update({k: step[k] for k in ("scenario", "clock") if k in step})
        label += " · " + step.get("clock", cfg["clock"])
    elif action.startswith("move_"):
        params["zone"] = action[5:]
        action = "move"
    elif action.startswith("resolve_"):
        params["resolution"] = action[8:]
        action = "resolve"
    elif action == "advance":
        params["seconds"] = step.get("seconds", cfg["alarmSeconds"])
        label += f" · {params['seconds']} s"
    elif action == "pay" and "amount" in step:
        params["amount"] = step["amount"]
        label += f" · {params['amount']} Cent"
    return action, params, label


def _evaluate(action, expected, params, result):
    e, state = result["event"], result["state"]
    if expected in _FLAGS:
        attr, flag = _FLAGS[expected]
        observed = state["door"][attr]
        return observed is flag, _EXPECT[expected] if observed is flag else {
            "locked": "Entriegelt", "unlocked": "Verriegelt", "alarm": "Kein Alarm", "quiet": "Alarm aktiv",
            "online": "Meldeweg offline", "offline": "Meldeweg online", "notified": "Keine Testmeldung"
        }[expected]
    if expected in ("visits_10", "visits_9"):
        card = next(x for x in state["people"] if x["id"] == params["contract_id"])
        if card["kind"] != "ten":
            return False, "Keine 10er-Karte · bitte Vertrag 4 wählen."
        if action == "resolve" and (card["pending"] or e.get("resolution") != "failed"):
            return False, "Der offene Besuch wurde nicht als ausgefallen geklärt."
        balance = card["visits"]
        return balance == int(expected[7:]), f"{balance} Einheiten übrig · " + e["reason"]
    if expected == "rejected_copy":
        repeat = e.get("replay")
        if not repeat:
            return False, "Kein zweiter Scan · " + e["reason"]
        denied = repeat["decision"] == "denied" and repeat["door"] == "none"
        ok = denied and e["allowed"]
        return ok, _EXPECT[expected] if ok else "Erste Öffnung oder Wiederholsperre fehlt"
    if expected in ("occupied", "free"):
        person = next(x for x in state["inside"] if x["member_id"] == params["member_id"])
        value = "occupied" if person["locker"] is not None else "free"
    elif expected in ("opened", "no_contact", "stuck", "open_alarm"):
        value = e["door"]
    else:
        value = e.get("status", e["decision"])
    return value == expected, _EXPECT.get(value, "Keine Öffnung") + " · " + e["reason"]


def run(steps, site, config=None, *, connected=False, factory=None):
    """Erst vollständig prüfen, dann ausschließlich die freigegebenen Spielzüge ausführen."""
    from .server import Service
    cfg = _validate(steps, site, config)
    results = []
    from contextlib import ExitStack
    with tempfile.TemporaryDirectory(prefix="smg-folge-") as tmp,ExitStack() as stack:
        path=Path(tmp) / "simulator.sqlite3"
        if connected:
            from .lab import Gateway
            service=(factory or Gateway)(path)
            stack.callback(service.backend.close)
        else:
            service = Service(path, simulator=True)
        token = service.request("", "login", {"login": "admin"})["session"]
        service.request(token, "sim.config", dict(_site=site, config=cfg))
        for index, step in enumerate(steps, 1):
            action, params, label = _prepare(step, SITES.index(site) * 10, cfg)
            expected = step["expect"]
            try:
                result = service.request(token, "sim.action", dict(_site=site, action=action, params=params,
                                         request_id=f"eigener-test-{index:02}"))
            except ValueError as exc:
                # Eingaben und Aktionsnamen wurden bereits vor dem Lauf validiert.
                # Nur bekannte fachliche Sperrgründe dürfen als erwartete Sperre zählen.
                reason = str(exc)
                matched = reason.startswith(_BLOCKS)
                passed = expected == "blocked" and matched
                actual = "Gesperrt · " + reason if matched else "Unerwartete Ablehnung"
            else:
                passed, actual = _evaluate(action, expected, params, result)
            results.append(dict(label=f"{index}. {label}", expected=_EXPECT[expected], actual=actual, passed=passed))
            if not passed:
                break
    return dict(site=site, passed=all(row["passed"] for row in results), steps=results, checks=len(results))


_BLOCKS = (
    "Netz aus", "Alarmsperre", "Tür offen", "Störung im Verriegelungsmodell", "Kapazität erreicht",
    "Für diese Funktion Magnetvariante wählen", "Keine Rückstellung erforderlich", "Zuerst Alarmursache",
    "Nur bei offenem Meldekontakt", "Diese Person ist nicht eingecheckt", "Zuerst einchecken",
    "Alle Spinde belegt", "Zuerst die Tür schließen", "Kein offener Zutrittsfall", "Türschluss bestätigen",
    "Firmenfitness-Vertrag wählen", "Zuerst den ausstehenden Zutritt klären", "Zuerst das Testkonto verknüpfen",
    "Dieser Vertrag hat keinen Erstbeleg", "Freigabe nicht möglich", "Kein offener Zahlungsversuch",
    "Zahlungsstatus zuerst klären", "Keine bestätigte Zahlung zur Rückbuchung", "Kein offener Betrag",
    "Betrag oder Freigabe prüfen", "Schon für diesen Kurs angemeldet", "Keine Anmeldung zu diesem Kurs",
)
