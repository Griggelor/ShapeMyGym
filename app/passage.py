"""Anonyme Testmessung im Partnerprozess. Keine Bild-, Identitäts- oder Zutrittsdaten."""
from datetime import datetime
import re

SIGNALS = ("normal", "late", "offline", "uncertain", "missed")
READERS = ("Eingang", "Zweitleser")


def analyze(p):
    """Einen Zählimpuls modellieren. Die virtuelle Uhr und die Zustellung liegen im Studio."""
    if not (type(p) is dict and set(p) == {"source", "at", "reader", "signal", "count", "direction", "deferred"}
            and p["source"] in ("sensor", "video") and p["signal"] in SIGNALS
            and p["reader"] in READERS and p["direction"] in ("entry", "unknown")
            and type(p["count"]) is int and 1 <= p["count"] <= 100
            and type(p["deferred"]) is bool and (not p["deferred"] or p["signal"] == "late")
            and isinstance(p["at"], str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", p["at"])):
        raise ValueError("Format")
    datetime.strptime(p["at"], "%Y-%m-%dT%H:%M:%SZ")
    if p["signal"] in ("offline", "missed") or (p["signal"] == "late" and not p["deferred"]):
        return dict(status=p["signal"])
    unclear = p["signal"] == "uncertain" or p["direction"] == "unknown"
    return dict(status="uncertain" if unclear else "reported",
                source=p["source"], reader=p["reader"], at=p["at"], count=p["count"],
                confidence=35 if unclear else (93 if p["source"] == "video" else 85),
                direction="unknown" if unclear else "entry")
