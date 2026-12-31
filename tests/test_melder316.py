"""HTTPS-Weiterleitung nur an den lokalen Testempfänger mit temporärer Zertifikatskette."""
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from app import alarm316
from app.common import AppError
import melder316 as relay
from scripts.teamprofil316 import create, executable, native_supported
from tests.test_alarm316 import running


def sample(site="Nord", revision=1):
    return dict(id="FD-1234567890AB",level=0,site=site,kind="reader",state="waiting",revision=revision,
                at=int(time.time()),current=1)


class Configuration(unittest.TestCase):
    def test_strict_settings(self):
        with tempfile.TemporaryDirectory() as path:
            f = Path(path).resolve()/"settings.json"
            f.touch(mode=0o600)
            valid = dict(test=True,url="https://127.0.0.1:443/test",token=secrets.token_urlsafe(27))
            for change in ({"test":False},{"token":"short"},{"token":"a"*32+"\n"},
                           {"url":"http://127.0.0.1/test"},{"url":"https://name@127.0.0.1/test"},
                           {"url":"https://127.0.0.1/t?value=a"},{"extra":1}):
                f.write_text(json.dumps(dict(valid,**change)))
                with self.assertRaises((AppError,ValueError)):
                    relay.configuration(f)
            if os.name!="nt":
                f.write_text(json.dumps(valid))
                f.chmod(0o644)
                with self.assertRaises(AppError):
                    relay.configuration(f)

    def test_contract(self):
        event = next(relay.events([dict(sample(),description="Privater Text",login="Testperson")]))
        self.assertEqual(set(event),{"type","event","unit","kind","level"})
        self.assertEqual(event["unit"],"A")
        self.assertRegex(event["event"],"^[0-9a-f]{64}$")
        self.assertNotIn("Privater Text",str(event))
        self.assertNotIn("Nord",str(event))
        self.assertEqual(event,next(relay.events([sample()])))
        self.assertNotEqual(event["event"],next(relay.events([sample("Sued")]))["event"])
        self.assertNotEqual(event["event"],next(relay.events([sample(revision=2)]))["event"])
        for state in ("closed","accepted"):
            self.assertEqual(list(relay.events([dict(sample(),state=state)])),[])
        with self.assertRaises(AppError):
            list(relay.events([dict(sample(),kind="Eigener Text")]))
        system = dict(sample(),site="Server",kind="offline",id="SYS-001122334455")
        self.assertEqual(next(relay.events([system]))["unit"],"S")


class Webhook(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        auth = self.headers.get("Authorization") == "Bearer "+self.server.token
        self.server.calls.append((self.path,auth,self.headers.get("Idempotency-Key"),payload))
        self.send_response(self.server.code)
        if self.server.code==302:
            self.send_header("Location","/anderes-ziel")
        self.send_header("Content-Length","0")
        self.end_headers()


@unittest.skipUnless(native_supported() or executable(), "Keine lokale Testzertifikatslaufzeit")
class HTTPS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name).resolve()/"profile"
        create(cls.folder,number=1)

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        profile = secrets.token_hex(8)
        (self.root/"profil.id").write_text(profile)
        local = stack.enter_context(running(self.root))
        local.inbox.probe = lambda: None
        self.inbox = local.inbox
        self.notice = sample()
        del self.notice["current"]
        alarm316.send(self.root,profile,[self.notice])
        hook = ThreadingHTTPServer(("127.0.0.1",0),Webhook)
        stack.callback(hook.server_close)
        cert = self.folder/"Server"
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert/"station.crt",cert/"station.key")
        hook.socket = ctx.wrap_socket(hook.socket,server_side=True)
        hook.calls = []
        hook.token = secrets.token_urlsafe(24)
        hook.code = 204
        self.hook = hook
        worker = threading.Thread(target=hook.serve_forever,args=(.025,),daemon=True)
        worker.start()
        stack.callback(worker.join)
        stack.callback(hook.shutdown)
        self.settings = self.root/"freigabe.json"
        self.settings.touch(mode=0o600)
        self.config = dict(test=True,url="https://127.0.0.1:"+str(hook.server_port)+"/test",
                           token=hook.token,ca=str(cert/"ca.crt"))
        self.settings.write_text(json.dumps(self.config))
        self.target = relay.configuration(self.settings)

    def command(self, *args):
        result = subprocess.run([sys.executable,"-B",str(relay.PACKAGE/"melder316.py"),
              "--root",str(self.root),"--config",str(self.settings),*args],capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0)
        for value in (self.config["url"], self.hook.token, self.notice["id"], "Nord"):
            self.assertNotIn(value.encode(),result.stdout+result.stderr)

    def test_cli_explicit_activation_then_restart(self):
        self.command()
        self.assertEqual(self.hook.calls,[])
        self.command("--send","--once")
        self.command("--send","--once")
        self.assertEqual(len(self.hook.calls),1)
        path,auth,identity,payload = self.hook.calls[0]
        self.assertEqual(path,"/test")
        self.assertTrue(auth)
        self.assertEqual(identity,payload["event"])
        self.assertNotIn(self.notice["id"],str(payload))
        self.assertIsNone(self.inbox.board()["cases"][0]["ack"])

    def test_outage_no_replay_after_resolution(self):
        self.hook.code = 503
        self.assertEqual(relay.cycle(self.root,self.target,clock=lambda:100),1)
        item = dict(self.notice,revision=2,state="closed")
        alarm316.send(self.root,(self.root/"profil.id").read_text(),[item])
        self.hook.code = 204
        self.assertEqual(relay.cycle(self.root,self.target,clock=lambda:200),0)
        self.assertEqual(len(self.hook.calls),1)

    def test_retry_idempotency_no_redirect(self):
        self.hook.code = 302
        self.assertEqual(relay.cycle(self.root,self.target,clock=lambda:100),1)
        self.assertEqual(relay.cycle(self.root,self.target,clock=lambda:102),1)
        self.hook.code = 503
        self.assertEqual(relay.cycle(self.root,self.target,clock=lambda:106),1)
        self.hook.code = 202
        self.assertEqual(relay.cycle(self.root,self.target,clock=lambda:117),0)
        self.assertEqual(relay.cycle(self.root,self.target,clock=lambda:300),0)
        self.assertEqual(len(self.hook.calls),3)
        self.assertTrue(all(call==self.hook.calls[0] for call in self.hook.calls))
        self.assertEqual(self.hook.calls[0][0],"/test")

    def test_wrong_trust_root_sends_nothing(self):
        self.config["ca"] = str(self.folder/"Team-01"/"station.crt")
        self.settings.write_text(json.dumps(self.config))
        context = relay.configuration(self.settings)
        self.assertTrue(context[2].check_hostname)
        self.assertEqual(context[2].verify_mode,ssl.CERT_REQUIRED)
        self.assertEqual(relay.cycle(self.root,context),1)
        self.assertEqual(self.hook.calls,[])


if __name__=="__main__":
    unittest.main()
