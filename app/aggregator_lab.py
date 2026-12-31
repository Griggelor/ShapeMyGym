"""Lokale Teststeuerung separat vom Aggregator-Protokoll. Kein Anbieter-Direktzugang."""
from . import aggregator_api as api, providers_wire as wire


def account(site, member):
    return "lab-" + wire.signature(["partner",site,member])[:28]


def alias(site, member):
    return "test-" + wire.signature(["registration",site,member])[:24]


def prepare(engine, request):
    from .providers_local import admission, integer, message_fields, require, Conflict
    site, op, provider, key, data = message_fields(request)
    require(op in ("link","admission") and provider=="epassi" and integer(data.get("member")))
    if op=="admission":
        admission(site,provider,data)
    else:
        require(set(data)=={"member"})
    previous=engine.replies.get((site,key))
    if previous and previous["digest"] != wire.signature(request):
        raise Conflict
    # Maximal je ein Auftrag je Standort. Die aufrufende Bridge serialisiert den gesamten Austausch.
    engine.prepared["aggregator",site]=request
    return dict(duplicate=bool(previous))


def answer(engine, site, path, payload):
    from .providers_local import require
    link = path==api.MEMBER
    require(set(payload)==({"aggregatorId"} if link else {"aggregatorId","customerId"})
            and api.identifier(payload["aggregatorId"]))
    if not link:
        require(api.customer(payload["customerId"]))
    req=engine.prepared.pop(("aggregator",site),None)
    if not req or (req["op"]=="link")!=link:
        return 404,None
    member=req["data"]["member"]
    if link:
        if payload["aggregatorId"]!=alias(site,member):
            return 404,None
        engine.exchange(req)
        return 200,dict(aggregatorId=account(site,member),firstName="Probe",lastName="Studio")
    if payload["customerId"]!=member or payload["aggregatorId"]!=account(site,member):
        return 403,None
    status=engine.exchange(req)["result"]["status"]
    if status in ("interrupted","lost"):
        return 500,None
    if status=="malformed":
        return 200,{"invalid":True}
    if status in ("missing","denied","stale"):
        return 403,None
    require(status in ("ok","late"))
    return 200,None


def exchange(transport, request):
    """Überträgt das Laborszenario außerhalb des Herstellerformats."""
    from .providers_local import ENDPOINT, require
    site, data = request["site"], request["data"]
    code, info, _=transport._http("POST","/v1/aggregator",{"X-Test-Key":transport._key},request)
    if code==404 and not info:
        # Nur bei alten Simulatorversionen ohne das neue Steuerkommando.
        return transport._control(ENDPOINT,request)
    require(code==200 and type(info) is dict and type(info.get("duplicate")) is bool)
    client=api.Client(transport._http,wire.credential(transport._key,site,"aggregator"))
    member=data["member"]
    stable=account(site,member)
    if request["op"]=="link":
        require(client.member(alias(site,member))==stable)
        result={"status":"ok"}
    else:
        mode=data["scenario"]
        try:
            valid=client.checkin(stable,member)
        except api.ProtocolError:
            if mode not in ("interrupted","lost","malformed"):
                raise
            result={"status":mode}
        else:
            if not valid:
                result={"status":"missing" if not data["receipt"] else ("denied" if mode=="denied" else "stale")}
            else:
                # Partnersignal ist nur HTTP 200. Erste Teilnahme und Zuordnung stammen aus dem Studio.
                result=dict(status="late" if mode=="late" else "ok",firstAdmission=data["first"],
                            site="?" if mode=="wrong_site" else site,
                            member=0 if mode=="wrong_account" else member,receipt=data["receipt"],
                            network="?" if mode=="wrong_net" else "epassi")
    return transport._answer(request,result,info["duplicate"])
