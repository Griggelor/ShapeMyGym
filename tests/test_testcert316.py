"""Echte TLS-Verbindung ausschließlich innerhalb eines Wegwerfversuchs."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if __name__=="__main__":
    sys.path.insert(0,str(ROOT))

from app.common import AppError
from app import testcert316 as native


def handshake(server, device, host="127.0.0.1"):
    front, back = native.context(server,True), native.context(device,False)
    front.verify_flags |= ssl.VERIFY_X509_STRICT
    back.verify_flags |= ssl.VERIFY_X509_STRICT

    def exchange(sock, ctx, client=False):
        sock.settimeout(4)
        with ctx.wrap_socket(sock,server_side=not client,server_hostname=host if client else None) as tls:
            if client:
                tls.sendall(b"C")
                answer = tls.recv(1)
            else:
                answer = tls.recv(1)
                tls.sendall(b"S")
            return tls.version(),hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest(),answer

    a,b = socket.socketpair()
    with a,b,ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(exchange,a,front)
        try:
            result = exchange(b,back,True)
        except ConnectionError:
            # Bei einer abgelehnten Clientidentität kann der Server schließen, bevor
            # der Client den TLS-Fehler liest. Nur ein dort nachgewiesener TLS-Fehler
            # erfüllt die Negativprobe. Ein bloßer Verbindungsabbruch bleibt ein Fehler.
            future.result(timeout=5)
            raise
        return future.result(timeout=5),result


class Profiles(unittest.TestCase):
    def test_windows_exports(self):
        runtime = ROOT/"runtime"
        if not (runtime/"python.exe").is_file():
            self.skipTest("Keine Windows-Paketlaufzeit.")
        for name in ("_ctypes.pyd","libffi-8.dll","libcrypto-3.dll"):
            self.assertTrue((runtime/name).is_file())
        if os.name=="nt":
            native.Native()
        elif Path("/usr/bin/objdump").is_file():
            raw = subprocess.check_output(["/usr/bin/objdump","-p",str(runtime/"libcrypto-3.dll")],timeout=15)
            names = {line.split()[-1] for line in raw.splitlines() if line.strip()}
            symbols = re.findall(r'bind\("(\w+)"',Path(native.__file__).read_text("utf-8"))
            self.assertGreater(len(symbols),30)
            self.assertTrue(all(name.encode() in names for name in symbols))
        else:
            self.skipTest("Statische Prüfung erfordert objdump.")

    def test_no_overwrite_and_bounds(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root)/"Test"
            for n,d in ((0,1),(33,1),(1,0),(1,31),(True,1)):
                with self.assertRaises(AppError):
                    native.create_native(target,n,d)
            self.assertFalse(target.exists())
            target.mkdir()
            with self.assertRaises(AppError):
                native.create_native(target,1,1)
            self.assertFalse(list(target.iterdir()))

    def test_mutual_tls(self):
        try:
            import ctypes
        except ImportError:
            system = Path("/usr/bin/python3")
            if not sys.platform.startswith("linux") or not system.is_file() or system.resolve()==Path(sys.executable).resolve():
                self.skipTest("Keine optionale Python-Laufzeit mit ctypes.")
            result = subprocess.run([str(system),"-I","-B",str(Path(__file__).resolve()),
                                     "Profiles.test_mutual_tls"],capture_output=True,timeout=35)
            self.assertEqual(result.returncode,0,result.stderr)
            if b"skipped=" in result.stderr:
                self.skipTest("Keine OpenSSL-3-Testlaufzeit.")
            return
        if os.name=="nt" and Path(sys.executable).resolve()!=(ROOT/"runtime"/"python.exe").resolve():
            self.skipTest("Unter Windows nur mit der Paketlaufzeit.")
        if os.name!="nt":
            if not sys.platform.startswith("linux"):
                self.skipTest("Linux- oder Windows-Probe.")
            try:
                ctypes.CDLL("libcrypto.so.3")
            except OSError:
                self.skipTest("OpenSSL 3 fehlt.")
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)/"Übung mit Leerzeichen"
            result = native.create_native(dest,2,2)
            server = dest/"Server"
            self.assertEqual(json.loads((server/"geraete.json").read_text("ascii")),result)
            self.assertEqual({p.name for p in dest.iterdir()},{"Server","Team-01","Team-02"})
            self.assertEqual(len(set(r["device"] for r in result)),2)
            self.assertEqual(len(list(dest.rglob("*.key"))),3)
            self.assertFalse(list(dest.rglob("ca.key")))
            for sub in dest.iterdir():
                if os.name!="nt":
                    self.assertFalse(sub.stat().st_mode & 0o077)
                    self.assertFalse((sub/"station.key").stat().st_mode & 0o077)
                self.assertEqual((sub/"ca.crt").read_bytes(),(server/"ca.crt").read_bytes())
            for record in result:
                client = dest/record["label"]
                self.assertEqual((client/"Kennung.txt").read_text("ascii").strip(),record["device"])
                a,b = handshake(server,client)
                self.assertEqual(a,("TLSv1.3",record["device"],b"C"))
                self.assertEqual(b,("TLSv1.3",native.fingerprint(server/"station.crt"),b"S"))
            with self.assertRaises(ssl.SSLError):
                handshake(server,client,"127.0.0.2")
            with self.assertRaises(ssl.SSLError):
                handshake(server,server)
            other = Path(folder)/"Zweite"
            native.create_native(other,1,1)
            with self.assertRaises(ssl.SSLError):
                handshake(server,other/"Team-01")


if __name__=="__main__":
    unittest.main()
