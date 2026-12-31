"""Vertrag des lokalen App-Ports, HTTPS-Profil und Freigabe von Arbeitsplätzen."""
from email.message import Message
from http.server import ThreadingHTTPServer
from io import BytesIO
import os
from pathlib import Path
import ssl
import tempfile
from types import SimpleNamespace
import unittest

from app import mobile
from app.common import AppError
from scripts.teamprofil316 import create, executable, native_supported
from tests.ersatz import environment, substitute


class AppPort(unittest.TestCase):
    def test_worker_limit_and_release(self):
        class Window(mobile.PublicWindow):
            def shutdown_request(self,request):
                closed.append(request)

        closed=[]
        with Window(("127.0.0.1",0),mobile.AppHandler) as server:
            self.assertTrue(server.verify_request(None,server.server_address))
            self.assertFalse(server.verify_request(None,("192.0.2.1",0)))
            for _ in range(mobile.APP_WORKERS):
                self.assertTrue(server.gate.acquire(False))
            server.process_request(1,server.server_address)
            self.assertEqual(closed,[1])
            server.gate.release()
            def interrupted(*args):
                raise RuntimeError("Start unterbrochen")
            with substitute(ThreadingHTTPServer,"process_request",interrupted):
                with self.assertRaises(RuntimeError):
                    server.process_request(2,server.server_address)
            self.assertTrue(server.gate.acquire(False))
            self.assertFalse(server.gate.acquire(False))
            for _ in range(mobile.APP_WORKERS):
                server.gate.release()

    def test_body_is_single_complete_json_document(self):
        def read(headers):
            message=Message()
            message["Content-Type"]="application/json"
            for k,v in headers.items():
                message[k]=v
            return mobile.app_body(SimpleNamespace(headers=message,rfile=BytesIO(b"{}")),"member.home")
        self.assertEqual(read({"Content-Length":"2"}),("",{}))
        for header in ("Content-Range","Content-Encoding","Upgrade","Expect","Proxy-Authorization"):
            with self.subTest(header=header),self.assertRaises(AppError):
                read({"Content-Length":"2",header:"zusatz"})
        with self.assertRaises(AppError) as error:
            read({"Content-Length":"3"})
        self.assertEqual(error.exception.code,"BAD_SIZE")

    @unittest.skipUnless(native_supported() or executable(),"Lokale Zertifikatserstellung erforderlich")
    def test_https_configuration(self):
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work).resolve()/"Profil"
            create(folder,number=1,days=1)
            key=folder/"Server"/"station.key"
            with environment(dict(SHAPEMYGYM_APP_CERT=str(folder/"Server"/"station.crt"),
                                  SHAPEMYGYM_APP_KEY=str(key))):
                context=mobile._tls()
                self.assertEqual(context.minimum_version,ssl.TLSVersion.TLSv1_3)
                self.assertEqual(context.num_tickets,0)
                if os.name=="posix":
                    # Ausschließlich die leere Attrappe erhält andere Dateirechte.
                    dummy=folder/"attrappe"
                    dummy.write_bytes(b"leer")
                    dummy.chmod(0o644)
                    with environment(dict(SHAPEMYGYM_APP_KEY=str(dummy))), \
                         substitute(ssl,"SSLContext",lambda *a:self.fail("Dateirechte zuerst prüfen")), \
                         self.assertRaises(AppError):
                        mobile._tls()
