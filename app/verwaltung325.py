"""HTTP-Vertrag der lokalen Verwaltungsfenster. Beide Pfade teilen die Fachlogik."""
from .common import ensure

LEGACY = "/api"
CURRENT = "/api/v1"
VERSIONS = {LEGACY: "0", CURRENT: "1"}
SUPPORTED = "X-ShapeMyGym-API-Supported"


def is_route(path):
    """Unbekannte Versionen erst nach Prüfung des lokalen Zugangs melden."""
    return path == LEGACY or path.startswith("/api/v")


def version(path):
    ensure(path in VERSIONS,
           "Diese Version der Verwaltungsschnittstelle wird nicht unterstützt. "
           "Bitte die Oberfläche aus dem aktuellen Projektordner neu öffnen.",
           code="API_VERSION")
    return VERSIONS[path]
