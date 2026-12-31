"""Eigenständige EGYM-Gegenstelle mit Testkonten. Verwendet nur das Partnerjournal."""
from datetime import date, datetime, timedelta, timezone
import re
import time
from urllib.parse import parse_qsl
from .common import SITES, TZ, berlin, strict_json
from .providers_local import integer, require
from .providers_state import Bucket
from . import providers_wire as wire

OPTIONS = ("active", "ending", "expired", "future", "plus1", "network")
MISSING = {"errorCode": "notFound", "metadata": {"entity": "ACCOUNT"}}


def _account(site, marker):
    # Die vollständige Verwaltungsinstanz gehört zur Identität, die lokale Nummer allein reicht nicht.
    return wire.signature(["wp.dynamic", site, marker])[:32]


def _register(engine, site, payload):
    data = payload["membership"]
    marker = data["membershipId"]
    require(type(marker) is str)
    if marker.startswith("WP-"):
        require(re.fullmatch(r"WP-[1-9][0-9]{0,15}", marker))
        member = int(marker[3:])
        if Bucket(engine.db, "wp.dynamic").get((site, wire.account(site, member))):
            return 409, {"errorCode": "membershipExists"}
        return engine.register(site, payload)
    match = re.fullmatch(r"SMG-[0-9a-f]{16}-" + re.escape(site) + r"-([1-9][0-9]{0,15})", marker)
    require(match and integer(int(match[1])))
    require(set(payload) == {"firstName","lastName","gender","email","membership"}
            and set(data) == {"membershipType","membershipId","startOfContract","verificationTAN"})
    require(data["membershipType"] == "CORPORATE_FITNESS"
            and date.fromisoformat(data["startOfContract"]).isoformat() == data["startOfContract"]
            and payload["gender"] in ("MALE","FEMALE","NON_BINARY"))
    require(type(data["verificationTAN"]) is str and re.fullmatch("[0-9]{9}", data["verificationTAN"]))
    tan = data.pop("verificationTAN")
    names = [payload["firstName"], payload["lastName"]]
    require(all(type(s) is str and 0 < len(s) <= 64 and s == s.strip()
                and all(c.isalpha() or c in " -'." for c in s) for s in names))
    require(re.search(r"test|probe|demo|muster|fiktiv|beispiel|übung", " ".join(names), re.I))
    email = payload["email"]
    require(type(email) is str and tan not in email and len(email) <= 254 and re.fullmatch(
        r"[a-z0-9._+-]{1,64}@(?:[a-z0-9-]{1,63}\.)+invalid", email, re.I | re.ASCII))
    account = _account(site, marker)
    table = Bucket(engine.db, "wp.dynamic")
    if (site,account) in engine.accounts or (site,account) in table:
        return 409, {"errorCode":"membershipExists"}
    for gym in SITES:
        if any(row["email"].lower() == email.lower() for _,row in _entries(engine,"wp.dynamic",gym)):
            return 409, {"errorCode":"userEmailConflict"}
    item = dict(payload, accountId=account)
    table.put((site,account), item)
    return 201, item


def _dynamic(engine, site, account):
    return Bucket(engine.db, "wp.dynamic").get((site,account))


def _visit(engine, site, account):
    if not _dynamic(engine, site, account):
        return engine.visit(site, account)
    reason = denial(engine, site, account)
    if reason:
        return 403, {"errorCode":reason}
    key = "wp.dynamic", site, account
    if engine.prepared.pop(key, 0) <= time.monotonic():
        return 403, {"errorCode":"admissionDeniedInAppCheckinRequired"}
    first = key not in engine.admitted
    engine.admitted.put(key, True)
    return 200, {"firstAdmission":first}


def _moment(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def configure(engine, request):
    """Privater Testbefehl. Die Daten dieser Route haben in einem EGYM-Aufruf keinen Platz."""
    require(set(request) == {"site", "accountId", "scenario"})
    site, account, mode = request["site"], request["accountId"], request["scenario"]
    require(site in SITES and type(account) is str and re.fullmatch("[a-f0-9]{32}", account))
    dynamic = _dynamic(engine, site, account)
    if dynamic and mode == "appProof":
        engine.prepared["wp.dynamic", site, account] = time.monotonic() + 600
        return 200, {"ok":True}
    require(mode in OPTIONS and (dynamic or integer(engine.accounts.get((site, account)))))
    today = berlin().date()
    record = dict(scenario=mode)
    if mode == "future":
        start = datetime.combine(today + timedelta(days=1), datetime.min.time(), TZ)
        record["startTimestamp"] = start.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if mode in ("ending", "expired"):
        end = datetime.combine(today + timedelta(days=14 if mode == "ending" else -1),
                               datetime.max.time().replace(microsecond=0), TZ)
        record["endTimestamp"] = end.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    Bucket(engine.db, "wp.benefit").put((site, account), record)
    return 200, {"ok": True}


def denial(engine, site, account):
    record = Bucket(engine.db, "wp.benefit").get((site, account), {})
    now = berlin()
    if "endTimestamp" in record and _moment(record["endTimestamp"]) < now:
        return "corporateFitnessMembershipExpired"
    if "startTimestamp" in record and _moment(record["startTimestamp"]) > now:
        return "corporateFitnessMembershipNotStarted"
    return {"plus1": "corporateFitnessGymNotInNetworkPlus1",
            "network": "corporateFitnessGymNotInNetwork"}.get(record.get("scenario"))


def _member(engine, site, member):
    account = engine.accounts.get((site, member))
    if not account:
        return None
    require(engine.accounts[site, account] == member and account == wire.account(site, member))
    item = wire.registration(site, member)
    item["accountId"] = account
    item["membership"].pop("verificationTAN")
    return _details(engine, site, item)


def _details(engine, site, item):
    data, account = item["membership"], item["accountId"]
    fitness = Bucket(engine.db, "wp.benefit").get((site, account), {})
    fitness.pop("scenario", None)
    if "startTimestamp" in fitness and _moment(fitness["startTimestamp"]) <= berlin():
        del fitness["startTimestamp"]
    data["corporateFitness"] = fitness
    return item


def _entries(engine, bucket, site):
    for key, raw in engine.db.execute("SELECT ident,payload FROM journal WHERE bucket=? ORDER BY ident", (bucket,)):
        gym, account = strict_json(key)
        if gym == site:
            yield account, strict_json(raw)


def _expiring(engine, site, query):
    data = parse_qsl(query, keep_blank_values=True, strict_parsing=True, max_num_fields=2)
    require(len(data) == 2 and set(dict(data)) == {"endDateFrom", "endDateTo"})
    start, end = dict(data)["endDateFrom"], dict(data)["endDateTo"]
    require(all(date.fromisoformat(day).isoformat() == day for day in (start, end)))
    require(start <= end)
    items = []
    for account, record in _entries(engine, "wp.benefit", site):
        if "endTimestamp" not in record:
            continue
        day = _moment(record["endTimestamp"]).astimezone(TZ).date().isoformat()
        if start <= day <= end:
            dynamic = _dynamic(engine,site,account)
            items.append(_details(engine,site,dynamic) if dynamic else
                         _member(engine,site,engine.accounts[site,account]))
    return items


def _rfids(engine, site, account, method, data):
    if not integer(engine.accounts.get((site, account))) and not _dynamic(engine, site, account):
        return 404, MISSING
    cards = Bucket(engine.db, "wp.rfids")
    current = cards.get((site, account), [])
    if method == "GET":
        return 200, current
    if method == "PUT":
        require(set(data) == {"rfids"})
        update = data["rfids"]
    else:
        require(method == "POST")
        update = current + [data]
    require(type(update) is list and len(update) <= 64)
    unique = set()
    for item in update:
        require(type(item) is dict and set(item) <= {"tagFormat", "rfid"}
                and item.get("tagFormat") in (None, "HITAG1", "MIFARE", "LEGIC"))
        code = item.get("rfid")
        require(type(code) is str and re.fullmatch(r"0x(?:[0-9a-fA-F]{2}){1,64}", code)
                and code.lower() not in unique)
        unique.add(code.lower())
    for owner, tags in _entries(engine, "wp.rfids", site):
        if owner != account and any(row["rfid"].lower() in unique for row in tags):
            return 403, {"errorCode": "forbiddenAction"}
    # Erst bei vollständiger, konfliktfreier Prüfung die Liste atomar ersetzen.
    cards.put((site, account), update)
    return (204, None) if method == "PUT" else (200, data)


def handle(handler, site, empty):
    engine = handler.server.engine
    method, path = handler.command, handler.path
    try:
        if path == wire.ACCOUNTS.rstrip("/"):
            return _register(engine, site, handler._body())
        visit = re.fullmatch(wire.ACCOUNTS + r"([a-f0-9]{32})/admissions", path)
        if visit:
            require(method == "POST" and empty)
            return _visit(engine, site, visit[1])
        tags = re.fullmatch(wire.ACCOUNTS + r"([a-f0-9]{32})/rfids", path)
        if tags:
            require(method in ("POST", "PUT") or method == "GET" and empty)
            return _rfids(engine, site, tags[1], method, handler._body(method) if method != "GET" else None)
        require(method == "GET" and empty)
        if path.partition("?")[0] == wire.ACCOUNTS + "corporate-fitness":
            return 200, _expiring(engine, site, path.partition("?")[2])
        match = re.fullmatch(wire.ACCOUNTS + r"membership/WP-([1-9][0-9]{0,15})", path)
        if match:
            reply = _member(engine, site, int(match[1]))
            if reply:
                return 200, reply
        dynamic = re.fullmatch(wire.ACCOUNTS + r"membership/(SMG-[a-f0-9]{16}-[A-Za-z]+-[0-9]{1,16})", path)
        if dynamic:
            item = _dynamic(engine,site,_account(site,dynamic[1]))
            if item and item["membership"]["membershipId"] == dynamic[1]:
                return 200, _details(engine,site,item)
        return 404, MISSING
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
        # Auch eine abgebrochene lokale Validierung darf keine Teiländerung hinterlassen.
        engine.db.rollback()
        return 400, {"errorCode": "invalidArguments"}
