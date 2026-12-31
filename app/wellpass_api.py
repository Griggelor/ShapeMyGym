"""EGYM MMS API v2 für Wellpass. Der Aufrufer bindet den Transport an einen Standort.

send(method, path, headers, body) sendet höchstens einmal. Er überträgt ein
vorhandenes Objekt als application/json und liefert (HTTP-Status, JSON, replayed).
Transport, Kontospeicher und Entscheidung über einen Zutritt bleiben getrennt.
"""
from datetime import date, datetime
import http.client
import re
from urllib.parse import quote, unquote
from .common import TZ


ACCOUNTS = "/api/v2/accounts"
_ACCOUNT = {"email", "firstName", "lastName", "gender", "membership"}
_MEMBERSHIP = {"membershipType", "membershipId", "startOfContract"}
_DENIALS = {
    "admissionDeniedInAppCheckinRequired": "missing",
    "corporateFitnessMembershipExpired": "denied",
    "corporateFitnessMembershipNotStarted": "denied",
    "corporateFitnessGymNotInNetwork": "denied",
    "corporateFitnessGymNotInNetworkPlus1": "denied",
}
_ERRORS = {
    400: {"invalidRequest", "invalidArguments"},
    403: {"forbiddenAction", "missingPermission", *_DENIALS},
    404: {"notFound"},
    409: {"membershipExists", "tanAssociatedWithAnotherAccount", "userEmailConflict",
          "userEmailUsedByAnotherAccountConflict", "generalConflict", "forbiddenAccountMerge"},
}
_DEFAULT = {
    400: "badRequest", 401: "unauthorized", 403: "forbidden", 404: "notFound",
    409: "conflict", 429: "rateLimited",
}


class Error(ValueError):
    """Diagnose enthält nur lokale oder bekannte Codes, keine Personen- oder Zugangsdaten."""

    def __init__(self, status, code):
        self.status = status
        self.code = code
        self.denial = _DENIALS.get(code) if status == 403 else None
        super().__init__(f"Wellpass · {status} · {code}")


def _require(ok, status=0):
    if not ok:
        raise Error(status, "invalidResponse" if status else "invalidInput")


def _text(value):
    return (type(value) is str and 0 < len(value) <= 512
            and value == value.strip() and value.isprintable())


def _segment(value, status=0):
    _require(_text(value) and value not in (".", "..")
             and not any(c in value for c in "/\\%?#"), status)
    return quote(value, safe="")


def _date(value):
    if not _text(value):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _profile(profile, register):
    # Bewusst begrenztes Profil. Unbekannte Felder nie unverändert an den Dienst senden.
    _require(type(profile) is dict and _ACCOUNT <= profile.keys() <= _ACCOUNT | {"dateOfBirth"})
    _require(all(_text(profile[k]) for k in ("firstName", "lastName", "email")))
    _require(re.fullmatch(r"[^@\s]+@[^@\s]+", profile["email"]))
    _require(profile["gender"] in ("MALE", "FEMALE", "NON_BINARY"))
    _require("dateOfBirth" not in profile or _date(profile["dateOfBirth"]))
    member = profile["membership"]
    _require(type(member) is dict and _MEMBERSHIP <= member.keys() <= _MEMBERSHIP | {"verificationTAN"})
    _require(member["membershipType"] == "CORPORATE_FITNESS" and _date(member["startOfContract"]))
    _segment(member["membershipId"])
    if register:
        tan = member.get("verificationTAN")
        _require(type(tan) is str and re.fullmatch(r"[0-9]{9}", tan))
    return dict(profile, membership=dict(member))


def _account_id(profile, payload, status):
    # Zusatzfelder wie corporateFitness dürfen zurückkommen. Nur die geprüfte ID verlässt den Client.
    for field in profile.keys() - {"membership"}:
        _require(payload.get(field) == profile[field], status)
    member = payload.get("membership")
    _require(type(member) is dict and
             all(member.get(k) == profile["membership"][k] for k in _MEMBERSHIP), status)
    account = payload.get("accountId")
    _segment(account, status)
    return account


def _instant(value):
    _require(_text(value) and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:[0-5][0-9])",
        value), 200)
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(TZ)
    except (ValueError, OverflowError):
        raise Error(200, "invalidResponse") from None


def _benefit(item):
    """Einzelne Antwort auf das erforderliche Minimum reduzieren. Zeiten in Berlin."""
    _require(type(item) is dict and "errorCode" not in item and "error" not in item, 200)
    _segment(item.get("accountId"), 200)
    _require(all(_text(item.get(k)) for k in ("firstName", "lastName", "email"))
             and item.get("gender") in ("MALE", "FEMALE", "NON_BINARY"), 200)
    member = item.get("membership")
    _require(type(member) is dict and member.get("membershipType") == "CORPORATE_FITNESS"
             and _date(member.get("startOfContract")), 200)
    _segment(member.get("membershipId"), 200)
    fitness = member.get("corporateFitness", {})
    _require(type(fitness) is dict, 200)
    start = _instant(fitness["startTimestamp"]) if "startTimestamp" in fitness else None
    end = _instant(fitness["endTimestamp"]) if "endTimestamp" in fitness else None
    _require(not (start and end) or start.timestamp() <= end.timestamp(), 200)
    return dict(accountId=item["accountId"], membershipId=member["membershipId"],
                start=start.date().isoformat() if start else "", end=end.date().isoformat() if end else "")


def _tags(items, status=0):
    _require(type(items) is list and len(items) <= 64, status)
    result, known = [], set()
    for row in items:
        _require(type(row) is dict and set(row) <= {"rfid", "tagFormat"}, status)
        code = row.get("rfid")
        kind = row.get("tagFormat")
        _require(type(code) is str and re.fullmatch(r"0x(?:[0-9a-fA-F]{2}){1,64}", code)
                 and kind in (None, "HITAG1", "MIFARE", "LEGIC") and code.lower() not in known, status)
        known.add(code.lower())
        result.append(dict(row))
    return result


def _dates(start, end):
    _require(_date(start) and _date(end) and start <= end)
    return ACCOUNTS + "/corporate-fitness?endDateFrom=" + start + "&endDateTo=" + end


def permitted(method, path, body):
    """Erlaubte Testanfragen, inklusive kanonisch kodierter, einzelner Pfadsegmente."""
    try:
        if path == ACCOUNTS:
            return method == "POST" and bool(_profile(body, True))
        window = re.fullmatch(ACCOUNTS + r"/corporate-fitness\?endDateFrom=([^&]+)&endDateTo=([^&]+)", path)
        if window:
            return method == "GET" and body is None and _dates(*window.groups()) == path
        member = re.fullmatch(ACCOUNTS + "/membership/([^/]+)", path)
        tag = re.fullmatch(ACCOUNTS + "/([^/]+)/(admissions|rfids)", path)
        if not (member or tag):
            return False
        segment = (member or tag)[1]
        if _segment(unquote(segment, errors="strict")) != segment:
            return False
        if member:
            return method == "GET" and body is None
        if tag[2] == "admissions":
            return method == "POST" and body is None
        if method == "GET":
            return body is None
        if method == "POST":
            return bool(_tags([body]))
        return (method == "PUT" and type(body) is dict and set(body) == {"rfids"}
                and _tags(body["rfids"]) == body["rfids"])
    except (ValueError, TypeError):
        return False


class Client:
    """Ein Client pro Standort und Zielumgebung. Keine automatische Wiederholung."""

    __slots__ = ("_send", "_key")

    def __init__(self, send, api_key):
        _require(callable(send) and type(api_key) is str and re.fullmatch(r"[!-~]{1,1024}", api_key))
        self._send = send
        self._key = api_key

    def _request(self, method, path, expected, body=None, *, multiple=False):
        try:
            status, payload, replayed = self._send(method, path, {"x-api-key": self._key}, body)
        except (OSError, http.client.HTTPException):
            raise OSError("Wellpass nicht erreichbar. Ergebnis vor Wiederholung klären.") from None
        except (ValueError, TypeError, RecursionError, OverflowError):
            raise Error(0, "invalidResponse") from None
        if type(status) is not int or not 100 <= status <= 599 or replayed is not False:
            raise Error(0, "invalidResponse")
        if status not in (expected if type(expected) is tuple else (expected,)):
            code = payload.get("errorCode") if type(payload) is dict else None
            if type(code) is not str or code not in _ERRORS.get(status, ()):
                code = "serverError" if status >= 500 else _DEFAULT.get(status, "unexpectedStatus")
            raise Error(status, code)
        if method == "PUT":
            _require(payload is None, status)
        elif multiple:
            _require(type(payload) is list, status)
        else:
            _require(type(payload) is dict and "errorCode" not in payload and "error" not in payload, status)
        return payload

    def register(self, profile):
        """Übermittelt eine einmalige TAN und liefert nur die geprüfte externe accountId."""
        data = _profile(profile, register=True)
        payload = self._request("POST", ACCOUNTS, 201, data)
        return _account_id(profile, payload, 201)

    def lookup(self, profile):
        """Abgleich nach Mitgliedsnummer. Kein TAN-Versand und keine automatische Verknüpfung."""
        data = _profile(profile, register=False)
        path = ACCOUNTS + "/membership/" + _segment(data["membership"]["membershipId"])
        payload = self._request("GET", path, 200)
        _benefit(payload)
        return _account_id(data, payload, 200)

    def benefit(self, account_id, membership_id):
        """Nur die Laufzeit des bereits gebundenen Kontos. Keine Freigabe am Leser."""
        _segment(account_id)
        path = ACCOUNTS + "/membership/" + _segment(membership_id)
        row = _benefit(self._request("GET", path, 200))
        _require(row["accountId"] == account_id and row["membershipId"] == membership_id, 200)
        return dict(start=row["start"], end=row["end"])

    def expiring(self, start, end):
        """Vollständige Liste im angefragten Intervall, keine Teilübernahme bei Abweichung."""
        payload = self._request("GET", _dates(start, end), 200, multiple=True)
        rows, accounts, members = [], set(), set()
        for item in payload:
            row = _benefit(item)
            _require(start <= row["end"] <= end and row["accountId"] not in accounts
                     and row["membershipId"] not in members, 200)
            members.add(row["membershipId"])
            accounts.add(row["accountId"])
            rows.append(row)
        return rows

    def rfids(self, account_id):
        path = ACCOUNTS + "/" + _segment(account_id) + "/rfids"
        return _tags(self._request("GET", path, 200, multiple=True), 200)

    def add_rfid(self, account_id, tag):
        """Einzelne Karte ergänzen, ohne parallele Änderungen der Liste zu überschreiben."""
        path = ACCOUNTS + "/" + _segment(account_id) + "/rfids"
        item = _tags([tag])[0]
        saved = _tags([self._request("POST", path, 200, item)], 200)[0]
        _require(saved["rfid"].lower() == item["rfid"].lower()
                 and saved.get("tagFormat") == item.get("tagFormat"), 200)

    def replace_rfids(self, account_id, tags):
        """PUT ersetzt alle MMS-Karten. Nur für ausdrückliche Protokolltests."""
        path = ACCOUNTS + "/" + _segment(account_id) + "/rfids"
        self._request("PUT", path, (200, 204), dict(rfids=_tags(tags)))

    def admission(self, account_id):
        """Ein POST je Eintritt. True und False sind beide erfolgreiche Partnerprüfungen."""
        path = ACCOUNTS + "/" + _segment(account_id) + "/admissions"
        payload = self._request("POST", path, 200)
        _require(set(payload) == {"firstAdmission"} and type(payload["firstAdmission"]) is bool, 200)
        return payload["firstAdmission"]
