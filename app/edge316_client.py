"""Lokaler Standortprozess. Weder Türanschluss noch lokaler Mitgliederdatenbestand."""
from contextlib import contextmanager
import hmac
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
import secrets
import threading
import time

from .common import SITES, now, strict_json
from .edge316 import (PATH, PULSE, MAX_BYTES, DOORS, TIMEOUT, QR, canonical, signed,
                      private_info, private_root, publish, require, body)
from .server import Handler
from restore import lock_database

ROOT = Path(__file__).resolve().parents[1]
PULSE_DURATION = .75


class Reader:
    def __init__(self, root, site):
        require(site in SITES)
        self.root, self.site = private_root(root), site
        self.config = self.root / ("edge-"+site+".json")
        self.guard = threading.Lock()
        self.gate = threading.Lock()
        self.ok = False
        self.pending = 0
        self.last = None
        self.connected = 0
        self.until = 0
        self.openings = 0

    def _exchange(self, op, data):
        config = private_info(self.config,self.site)
        key = bytes.fromhex(config["key"])
        rid = secrets.token_hex(16)
        msg = dict(site=self.site, id=rid, op=op, at=int(time.time()*1000), data=data)
        packet = canonical(dict(message=msg,mac=signed(key,b"request",msg)))
        started = time.monotonic()
        client = HTTPConnection("127.0.0.1",config["port"],timeout=TIMEOUT)
        try:
            if op == "scan":
                msg = dict(site=self.site,probe=rid)
                hello = canonical(dict(message=msg,mac=signed(key,b"probe",msg)))
                client.request("POST",PATH,hello,{"Content-Type":"application/json"})
                proof = client.getresponse()
                require(proof.status==200 and not proof.will_close)
                expected = signed(key,b"ready",msg)
                require(hmac.compare_digest(strict_json(proof.read(256))["mac"],expected)
                        and time.monotonic()-started<TIMEOUT)
                client.auto_open = False
            client.request("POST",PATH,packet,{"Content-Type":"application/json"})
            response = client.getresponse()
            require(response.status == 200)
            raw = response.read(MAX_BYTES+1)
        finally:
            client.close()
        require(len(raw)<=MAX_BYTES and time.monotonic()-started < TIMEOUT)
        reply = strict_json(raw)
        require(type(reply) is dict and reply.keys()=={"message","mac"})
        result = reply["message"]
        require(type(result) is dict and result.keys()=={"op","site","id","result"}
                and result["site"]==self.site and result["id"]==rid and result["op"]==op
                and type(result["result"]) is dict and type(reply["mac"]) is str
                and hmac.compare_digest(signed(key,b"reply",result),reply["mac"])
                and private_info(self.config,self.site)==config)
        return rid, result["result"]

    def pulse(self):
        try:
            _, info = self._exchange("pulse",{})
            require(info["online"] is True and type(info["pending"]) is int)
            with self.guard:
                self.ok = True
                self.connected = time.monotonic()
                self.last = now()
                self.pending = info["pending"]
        except Exception:
            with self.guard:
                self.ok = False

    def status(self):
        with self.guard:
            current = time.monotonic()
            return dict(site=self.site,online=self.ok and current-self.connected < 2*PULSE+TIMEOUT,
                        seen=self.last, pending=self.pending, active=current<self.until, openings=self.openings)

    def simulate(self, door):
        # Kein Geräteausgang. Die Anzeige hängt an der monotonen Uhr, auch
        # wenn der Rückkanal blockiert. Ein Öffnungsimpuls wird nie nachgeholt.
        if door in ("opened","open_alarm"):
            with self.guard:
                self.openings += 1
                self.until = time.monotonic()+PULSE_DURATION
            time.sleep(PULSE_DURATION)

    def scan(self, token, door="opened", *, submitted=None):
        require(type(token) is str and QR.fullmatch(token) and (door in DOORS or door=="lost"))
        started = time.monotonic()
        at = time.time() if submitted is None else submitted
        if not self.gate.acquire(blocking=False):
            return dict(result="busy")
        event = None
        try:
            if not self.status()["online"] or not 0 <= time.time()-at < TIMEOUT:
                return dict(result="offline")
            rid, reply = self._exchange("scan",dict(token=token))
            if reply == {"decision":"blocked"}:
                return dict(result="blocked")
            event = reply["event"]
            require(type(event) is int and event>0)
            if reply["decision"] in ("denied","unclear"):
                return dict(result=reply["decision"],event=event)
            require(reply.keys()=={"decision","event","until"} and reply["decision"]=="granted"
                    and type(reply["until"]) is int)
            if (door=="lost" or not 0 <= time.time()-at < TIMEOUT or time.monotonic()-started>=TIMEOUT
                    or time.time()*1000>=reply["until"] or not self.status()["online"]):
                return dict(result="unclear",event=event)
            self.simulate(door)
            _, ack = self._exchange("contact",dict(event=event,door=door,scan=rid))
            require(ack == {"confirmed":True})
            with self.guard:
                self.pending = int(door!="opened")
            return dict(result=door,event=event)
        except Exception:
            with self.guard:
                self.ok = False
            return dict(result="unclear",event=event)
        finally:
            self.gate.release()


INDEX = """<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ShapeMyGym · Standortdienst</title><link rel="stylesheet" href="/edge316.css">
<script src="/edge316.js" defer></script></head><body>
<header><div><img src="/marke.svg" alt="ShapeMyGym"><span>Standortdienst</span></div></header>
<main><div class="top"><div><span class="over">Eingang · Lesertest</span>
<h1 id="site">Standort</h1></div><strong id="link">Verbinde …</strong></div>
<div class="grid"><section><h2>Einlass prüfen</h2>
<p>Den aktuellen QR-Inhalt aus ShapeMyGym einfügen oder mit dem Testleser scannen.</p>
<form id="scan" autocomplete="off"><label for="token">QR-Inhalt</label>
<input id="token" autocomplete="off" type="password" maxlength="30" spellcheck="false"
placeholder="SMG-…" required aria-describedby="hint">
<small id="hint">Der Code ist 60 Sekunden gültig und nur einmal verwendbar.</small>
<label for="door">Türkontakt simulieren</label>
<select id="door"><option value="opened">Öffnet und schließt</option>
<option value="stuck">Tür bleibt geschlossen</option><option value="no_contact">Kontakt fehlt</option>
<option value="open_alarm">Tür bleibt zu lange offen</option><option value="lost">Antwort geht verloren</option>
</select><button id="submit" disabled>Einlass testen</button></form></section>
<aside><section id="answer" role="status"><span class="over">Letzter Versuch</span>
<h2 id="decision">Noch kein Scan</h2><p id="detail">Die Entscheidung erscheint nach der Prüfung.</p>
<small id="number"></small></section><section><h2>Verbindung</h2>
<dl><div><dt>Letztes Signal</dt><dd id="seen">–</dd></div>
<div><dt>Offene Türprüfungen</dt><dd id="count">–</dd></div>
<div><dt>Testimpulse seit Start</dt><dd id="total">0</dd></div></dl>
</section></aside></div><footer>Lokaler Testbetrieb · Kein Türanschluss. Offline bleibt der Eingang gesperrt.</footer>
</main></body></html>""".encode("utf-8")


class ReaderHandler(Handler):
    def do_GET(self):
        if self.headers.get_all("Host")!=[self.server.addr]:
            return self.output(403,{})
        if self.path not in self.server.assets:
            return self.output(404,{})
        self.output(200,*self.server.assets[self.path])

    def do_POST(self):
        try:
            require(self.headers.get_all("Origin")==["http://"+self.server.addr]
                    and self.headers.get_all("X-Start")==[self.server.secret])
            data = body(self)
            reader = self.server.reader
            if self.path=="/state" and not data:
                result = reader.status()
            else:
                require(self.path=="/scan" and data.keys()=={"door","token","at"} and type(data["at"]) is int)
                result = reader.scan(data["token"],data["door"],submitted=data["at"]/1000)
        except Exception:
            return self.output(403,{})
        self.output(200,result)


class Loopback(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass  # Keine Anfragedaten oder Ausnahmen ins Terminal schreiben.


def ui_path(root, site):
    require(site in SITES)
    return private_root(root) / ("edge-"+site+"-ui.json")


@contextmanager
def serve_reader(root, site, port=0):
    path = ui_path(root,site)
    with lock_database(path), Loopback(("127.0.0.1",port),ReaderHandler) as server:
        server.reader = Reader(root,site)
        server.addr = "127.0.0.1:"+str(server.server_port)
        server.secret = secrets.token_hex(32)
        server.url = "http://"+server.addr+"/#"+server.secret
        server.assets = {"/":(INDEX,"text/html"),
            "/edge316.js":((ROOT/"web"/"edge316.js").read_bytes(),"text/javascript"),
            "/edge316.css":((ROOT/"web"/"edge316.css").read_bytes(),"text/css"),
            "/marke.svg":((ROOT/"Marke"/"ShapeMyGym-auf-Dunkel.svg").read_bytes(),"image/svg+xml")}
        stop = threading.Event()

        def run():
            while not stop.wait(PULSE):
                server.reader.pulse()

        server.reader.pulse()
        thread = threading.Thread(target=run, daemon=True)
        with publish(path,dict(site=site,port=server.server_port,key=server.secret)):
            thread.start()
            try:
                yield server
            finally:
                stop.set()
                thread.join(TIMEOUT+1)
