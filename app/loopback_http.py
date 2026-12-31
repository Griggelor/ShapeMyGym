"""HTTP/1.0 der lokalen Testadapter mit genau einem Auftrag pro Verbindung."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from socketserver import TCPServer
import threading
import socket
from time import monotonic


class LocalWindow(ThreadingHTTPServer):
    """Arbeitsplätze vor der Verarbeitung von Anfragen und TLS begrenzen."""
    workers=32
    allow_reuse_address=os.name!="nt"
    allow_reuse_port=False

    def server_bind(self):
        if self.server_address[0]!="127.0.0.1":
            raise OSError("Das Browserfenster bleibt lokal.")
        self.gate=threading.BoundedSemaphore(self.workers)
        if os.name=="nt":
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        TCPServer.server_bind(self)
        self.server_name,self.server_port=self.server_address

    def verify_request(self,request,address):
        return address[0]=="127.0.0.1"

    def process_request(self,request,address):
        if not self.gate.acquire(False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request,address)
        except BaseException:
            self.gate.release()
            raise

    def process_request_thread(self,request,address):
        try:
            self._serve_request(request,address)
        finally:
            self.gate.release()

    def _serve_request(self,request,address):
        super().process_request_thread(request,address)


def response_headers(handler, *, html=False, camera=False, fullscreen=False, clipboard=False):
    """Gemeinsame Antwortregeln für Browserfenster und ihre API, auch bei Fehlern."""
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Pragma", "no-cache")
    handler.send_header("Expires", "Thu, 01 Jan 1970 00:00:00 GMT")
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("Referrer-Policy", "no-referrer")
    handler.send_header("X-Frame-Options", "DENY")
    handler.send_header("Cross-Origin-Resource-Policy", "same-origin")
    policy = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    if html:
        policy += ("; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
                   "; connect-src 'self'; form-action 'self'; font-src 'self'")
    else:
        policy += "; form-action 'none'"
    handler.send_header("Content-Security-Policy", policy)

    def allow(enabled):
        return "(self)" if html and enabled else "()"

    handler.send_header("Permissions-Policy",
                        "microphone=(), geolocation=(), display-capture=(), payment=(), usb=(), "
                        f"clipboard-read=(), clipboard-write={allow(clipboard)}, "
                        f"camera={allow(camera)}, fullscreen={allow(fullscreen)}")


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
