"""HTTP/1.0 der lokalen Testadapter mit genau einem Auftrag pro Verbindung."""
from http.server import BaseHTTPRequestHandler
import socket
from time import monotonic


def _finish_rejection(conn):
    """Antwort abschließen und verspätete Restdaten nur begrenzt verwerfen."""
    try:
        # Windows kann eine Antwort bei sofortigem close() mit noch
        # eintreffenden POST-Daten verwerfen. Die Schreibseite zuerst
        # schließen, damit der Client bereits die ganze Antwort lesen kann.
        conn.shutdown(socket.SHUT_WR)
    except OSError:
        return
    discard_pending(conn)


def discard_pending(conn):
    """Einen bereits beantworteten Auftrag abschließen. Restdaten nie auswerten."""
    try:
        until = monotonic() + 0.1
        remaining = 16384
        while remaining:
            timeout = until - monotonic()
            if timeout <= 0:
                return
            conn.settimeout(timeout)
            block = conn.recv(min(4096, remaining))
            if not block:
                return
            remaining -= len(block)
    except OSError:
        # Der Client ist schon weg oder das Zeitfenster ist abgelaufen.
        pass


class LoopbackHandler(BaseHTTPRequestHandler):
    _rejected = False

    def send_response(self, code, message=None):
        if code >= 400:
            self._rejected = True
            self.close_connection = True
        super().send_response(code, message)

    def finish(self):
        super().finish()
        if self._rejected:
            _finish_rejection(self.connection)
