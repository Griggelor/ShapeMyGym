"""Lesender Mollie-Testabruf. Bankverbindung und Rohantwort bleiben beim Transport."""
import re
from datetime import datetime, date
from .common import SITES
from .providers_state import Bucket
from . import providers_wire as wire

ROUTE = re.compile(r"/v2/customers/(cst_[a-zA-Z0-9_-]{1,128})/mandates/(mdt_[a-zA-Z0-9_-]{1,128})")
STATES = ("valid","pending","invalid")
SAMPLES = STATES + ("other","missing","restricted")


def path(customer, mandate):
    if type(customer) is not str or type(mandate) is not str:
        raise ValueError("Testkennungen prüfen")
    route="/v2/customers/"+customer+"/mandates/"+mandate
    if not ROUTE.fullmatch(route):
        raise ValueError("Testkennungen prüfen")
    return route


def check(send, customer, mandate):
    status, data, _ = send("GET",path(customer,mandate),{},None)
    if type(status) is not int:
        raise ValueError("Antwort prüfen")
    if status in (404,410):
        return {"status":"missing","usable":False}
    if not (status==200 and type(data) is dict and data.get("resource")=="mandate"
            and data.get("id")==mandate and data.get("customerId")==customer and data.get("mode")=="test"
            and data.get("status") in STATES and data.get("method") in ("directdebit","creditcard","paypal")):
        raise ValueError("Mandat nicht zugeordnet")
    if (not {"details","signatureDate","mandateReference","createdAt","_links"}<=data.keys()
            or type(data["details"]) is not dict or type(data["_links"]) is not dict
            or not {"self","customer","documentation"}<=data["_links"].keys()
            or type(data["createdAt"]) is not str or datetime.fromisoformat(data["createdAt"]).tzinfo is None
            or data["mandateReference"] is not None and type(data["mandateReference"]) is not str
            or data["signatureDate"] is not None and (type(data["signatureDate"]) is not str
                or date.fromisoformat(data["signatureDate"]).isoformat()!=data["signatureDate"])):
        raise ValueError("Unvollständige Mandatsantwort")
    scopes=data.get("scopes")
    if scopes is not None and (type(scopes) is not list
            or any(x not in ("customer-present","customer-not-present") for x in scopes)
            or len(scopes)!=len(set(scopes))):
        raise ValueError("Ungültige Mandatsberechtigung")
    result=data["status"] if data["method"]=="directdebit" else "other"
    if result=="valid" and scopes is not None and "customer-not-present" not in scopes:
        result="restricted"
    return {"status":result,"usable":result=="valid"}


def sample(site, scenario):
    if site not in SITES or scenario not in SAMPLES:
        raise ValueError("Testfall prüfen")
    return "cst_Probe"+site, "mdt_Test"+scenario


def reply(engine,site,route):
    customer,mid=ROUTE.fullmatch(route).groups()
    state=next((x for x in SAMPLES if sample(site,x)==(customer,mid)),None)
    if state is None and Bucket(engine.db,"mandates").get((site,route)) is True:
        state="valid"
    if not state or state=="missing":
        return 404,{"status":404,"title":"Not Found"}
    card=state=="other"
    stub="https://studio.invalid"
    def link(url):
        return {"href":url,"type":"application/hal+json"}
    return 200,dict(resource="mandate",id=mid,customerId=customer,mode="test",
                    details=({"cardHolder":"Test","cardNumber":"0000"} if card else
                             {"consumerName":"Test","consumerAccount":None,"consumerBic":None}),
                    _links={"self":link(stub+route),"customer":link(stub+"/v2/customers/"+customer),
                            "documentation":{"href":"https://docs.mollie.com/reference/get-mandate","type":"text/html"}},
                    signatureDate=None if card else "2026-01-02",mandateReference=None if card else "TEST-"+mid,
                    scopes=["customer-present"] if state=="restricted" else ["customer-not-present"],
                    method="creditcard" if state=="other" else "directdebit",
                    status="valid" if state in ("other","restricted") else state,
                    createdAt="2026-01-02T09:00:00+00:00")


def local_sender(transport,site):
    def send(method,route,headers,body):
        if method!="GET" or headers or body is not None or not ROUTE.fullmatch(route):
            raise ValueError("Nur Mandatsabruf zulässig")
        return transport._http("GET",route,{"Authorization":wire.credential(transport._key,site,"mollie")})
    return send


def before_collection(transport, site, ref, options):
    # Die Testdaten des bestehenden Spielmandats werden getrennt von der fachlichen API angelegt.
    code, info, _=transport._http("POST","/v1/mandate",{"X-Test-Key":transport._key},{"site":site,"txn":ref})
    if code==404 and not info:
        return  # Spielwelt vor 3.4, bisheriger Vertrag
    if code!=200 or info!={"prepared":True} or not check(local_sender(transport,site),
            options["customer_id"],options["mandate_id"])["usable"]:
        raise ValueError("Keine bestätigte Folgezahlung")
