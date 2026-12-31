"""Gemeinsame Konstanten und Datentypen der geschlossenen HTTP-Testprofile."""
from hashlib import sha256
import json

class Conflict(Exception):
    """Widersprüchliche Wiederholung im Testpartnerdienst."""


ADDRESS = "127.0.0.1"
PAYMENTS = "/v2/payments"
ACCOUNTS = "/api/v2/accounts/"
HOOK_PATH = "/payments/webhook"
METHODS = {"card": "creditcard", "paypal": "paypal", "sepa": "directdebit"}
DELIVERIES = ("normal", "late", "lost", "duplicate")
PAYMENT_ID = r"tr_[a-f0-9]{22}"
REDIRECT = "https://studio.invalid/checkout"
# Reservierte Beispieladressen für den vollständigen HTTPS-Profiltest ohne externen Versand.
TEST_RETURN = "https://studio.example.com/checkout"
TEST_WEBHOOK = "https://studio.example.com/payments/webhook"
# Reservierte Testadresse. Der Partner hat genau ein vom Launcher gesetztes Rückrufziel.
WEBHOOK = "https://studio.invalid" + HOOK_PATH


def signature(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def credential(master, site, service):
    value = signature([master, site, service])
    return value if service in ("wellpass","aggregator") else "Bearer test_" + value


def account(site, member):
    return signature(["wellpass", site, member])[:32]


def payment_id(txn):
    return "tr_" + txn[:22]


def money(cents):
    return {"currency": "EUR", "value": f"{cents//100}.{cents%100:02d}"}


def order(method, txn, invoice, cents):
    payload = dict(description=f"ShapeMyGym {invoice}", amount=money(cents),
                   metadata=dict(reference=txn, invoice=invoice), webhookUrl=WEBHOOK)
    if method == "sepa":
        payload.update(sequenceType="recurring", customerId="cst_" + txn[:12], mandateId="mdt_" + txn[-12:])
    else:
        payload.update(method=METHODS[method], redirectUrl=REDIRECT)
    return payload


def registration(site, member):
    """Fester fiktiver Datensatz. Weder echte Stammdaten noch eine echte TAN anfordern."""
    ref = account(site, member)
    return dict(email=ref + "@studio.invalid", firstName="Test", lastName="Studio", gender="FEMALE",
                membership=dict(membershipType="CORPORATE_FITNESS", membershipId="WP-" + str(member),
                                startOfContract="2020-01-01", verificationTAN="123456789"))


DENIALS = {
    "corporateFitnessMembershipExpired": "denied",
    "corporateFitnessMembershipNotStarted": "denied",
    "corporateFitnessGymNotInNetwork": "denied",
    "corporateFitnessGymNotInNetworkPlus1": "denied",
    "admissionDeniedInAppCheckinRequired": "missing",
    "forbiddenAction": "stale",
}


def transaction(site, attempt):
    identity = attempt["request_id"] or [attempt["id"], attempt["created"]]
    return signature([site, identity])
