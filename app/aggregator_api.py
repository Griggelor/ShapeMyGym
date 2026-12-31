"""Sport Alliance Aggregator Client API. Kein Epassi-Schlüssel und kein Netzwerkziel."""
import time

MEMBER = "/member-validation"
VISIT = "/checkin-validation"
MEDIA = "application/json; charset=utf-8"
DEADLINE = .750


def identifier(value):
    return type(value) is str and 0 < len(value) <= 256 and value.isprintable() and value.strip() == value


def customer(value):
    return type(value) is int and 0 < value < 2**63


class ProtocolError(ValueError):
    pass


class Client:
    """Ein einziger Versuch pro Aufruf. Keine Ausgabe von Schlüssel, Namen oder Kennungen."""
    def __init__(self, send, key, *, clock=time.monotonic):
        if not identifier(key) or not key.isascii():
            raise ValueError("Standortschlüssel prüfen")
        self.send, self.clock, self._key = send, clock, key

    def _post(self, path, body):
        if not identifier(body["aggregatorId"]):
            raise ValueError("Partnerkennung prüfen")
        started = self.clock()
        code, result, _ = self.send("POST", path,
            {"X-API-Key": self._key, "Content-Type": MEDIA}, body)
        if self.clock() - started >= DEADLINE:
            raise TimeoutError("Zeitfenster für Zugangsprüfung überschritten")
        if type(code) is not int:
            raise ProtocolError("HTTP-Status prüfen")
        return code, result

    def member(self, temporary_id):
        code, data = self._post(MEMBER, {"aggregatorId": temporary_id})
        if code == 404:
            return None
        if code != 200 or type(data) is not dict or not all(
                identifier(data.get(k)) for k in ("aggregatorId", "firstName", "lastName")):
            raise ProtocolError("Mitgliedsantwort nicht eindeutig")
        # Nur die dauerhaft gültige Partnerkennung bleibt erhalten.
        return data["aggregatorId"]

    def checkin(self, account_id, customer_id):
        if not customer(customer_id):
            raise ValueError("Mitgliedsnummer prüfen")
        code, data = self._post(VISIT, {"aggregatorId": account_id, "customerId": customer_id})
        if code in (403, 404):
            return False
        if code != 200 or data not in (None, {}):
            raise ProtocolError("Zutrittsantwort nicht eindeutig")
        return True
