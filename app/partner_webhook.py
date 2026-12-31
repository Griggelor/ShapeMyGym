"""Klassische Mollie-Nachricht auf eigenem Loopback-Port. Kein Zugang zur Weboberfläche."""
from http.server import HTTPServer
from .loopback_http import LoopbackHandler
from socketserver import TCPServer
from threading import Thread
from urllib.parse import urlencode
import http.client
import re
from .common import SITES, ensure
from .mollie_api import webhook_id


class Hook(LoopbackHandler):
    timeout=3

    def log_message(self,*args):pass

    def do_POST(self):
        try:
            expected="127.0.0.1:"+str(self.server.server_port)
            ensure(self.headers.get_all("Host")==[expected] and not self.headers.get_all("Transfer-Encoding")
                   and not self.headers.get_all("Origin"))
            site=self.path.removeprefix("/payments/webhook/")
            ensure(site in SITES and self.path=="/payments/webhook/"+site)
            length=self.headers.get("Content-Length","")
            mime=self.headers.get("Content-Type","")
            ensure(self.headers.get_all("Content-Length")==[length] and re.fullmatch("[1-9][0-9]{0,2}",length)
                   and int(length)<=512 and self.headers.get_all("Content-Type")==[mime])
            body=self.rfile.read(int(length))
            ensure(len(body)==int(length))
            payment=webhook_id(body,mime)
        except (ValueError,OSError):
            status=400
        else:
            try:status=self.server.receive(site,payment)
            except Exception:status=503
        self.send_response(status)
        self.send_header("Content-Length","0")
        self.send_header("Connection","close")
        self.end_headers()


class Receiver(HTTPServer):
    allow_reuse_address=False

    def server_bind(self):
        TCPServer.server_bind(self)
        self.server_name,self.server_port=self.server_address

    def handle_error(self,*args):pass

    def __init__(self,receive,port=0):
        super().__init__(("127.0.0.1",port),Hook)
        self.receive=receive
        self.worker=Thread(target=self.serve_forever,args=(.1,),daemon=True)
        self.worker.start()

    def simulate(self,site,payment):
        """Die lokale Störungssimulation schickt nur die ID. Kein Zugriff auf das Journal."""
        ensure(site in SITES)
        conn=http.client.HTTPConnection("127.0.0.1",self.server_port,timeout=10)
        try:
            conn.request("POST","/payments/webhook/"+site,urlencode({"id":payment}).encode("ascii"),
                         {"Content-Type":"application/x-www-form-urlencoded"})
            response=conn.getresponse()
            ensure(response.status==200 and response.read(1)==b"")
        finally:conn.close()

    def close(self):
        self.shutdown()
        self.server_close()
        self.worker.join(timeout=3)
