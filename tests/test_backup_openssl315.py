"""Interoperabilität der Windows-Bindung mit OpenSSL 3 und cryptography."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from app import server_backup as backup


class OpenSSLTests(unittest.TestCase):
    def test_windows_package(self):
        runtime = ROOT / "runtime"
        if not (runtime / "python.exe").is_file():
            self.skipTest("Keine Windows-Laufzeit in diesem Quellordner")
        for file in ("_ctypes.pyd", "libffi-8.dll", "libcrypto-3.dll"):
            self.assertTrue((runtime / file).is_file())
        if backup._WINDOWS_PACKAGE:
            from app import backup_openssl
            native = backup_openssl.bundled()
            self.assertEqual(native.apply("check", b"", b"", b"", b"probe"), b"")
        elif Path("/usr/bin/objdump").is_file():
            result = subprocess.check_output(["/usr/bin/objdump", "-p", str(runtime / "libcrypto-3.dll")])
            names = {line.split()[-1] for line in result.splitlines() if line.strip()}
            for symbol in ("OPENSSL_version_major", "EVP_aes_256_gcm", "EVP_CIPHER_CTX_new",
                           "EVP_CIPHER_CTX_free", "EVP_CIPHER_CTX_ctrl", "EVP_CipherInit_ex2",
                           "EVP_CipherUpdate", "EVP_CipherFinal_ex"):
                self.assertIn(symbol.encode(), names)
        else:
            self.skipTest("Exportprüfung benötigt objdump oder die Windows-Paketlaufzeit")

    def test_evp_interoperability(self):
        try:
            import ctypes
            from app import backup_openssl as native
        except ImportError:
            # Das Linux-Paket benötigt im Betrieb kein ctypes. Den identischen
            # Adapter für die Fachprobe beim vorhandenen System-Python laden.
            system = Path("/usr/bin/python3")
            if not sys.platform.startswith("linux"):
                raise
            if not system.is_file() or system.resolve() == Path(sys.executable).resolve():
                self.skipTest("Keine optionale Python-Laufzeit mit ctypes")
            result = subprocess.run([str(system), "-I", "-B", str(Path(__file__).resolve()),
                                     "OpenSSLTests.test_evp_interoperability"], capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            if b"skipped=" in result.stderr:
                self.skipTest("Keine optionale Systembibliothek für diesen Vergleich")
            return

        if backup._WINDOWS_PACKAGE:
            provider = native.bundled()
        elif sys.platform.startswith("linux"):
            try:
                lib = ctypes.CDLL("libcrypto.so.3")
            except OSError:
                self.skipTest("OpenSSL 3 fehlt")
            provider = native.AESGCM(lib)
        else:
            self.skipTest("Der DLL-Adapter wird nur unter Windows im Paket verwendet")
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        except ImportError:
            if not backup._WINDOWS_PACKAGE:
                self.skipTest("cryptography fehlt für den Linux-Vergleich")
            AESGCM = None

        # Den normalen Aufrufer samt Fehlerübersetzung einbeziehen.
        previous = backup._WINDOWS_PACKAGE, native.bundled
        configured = os.environ.pop("SHAPEMYGYM_BACKUP_PYTHON", None)
        try:
            backup._WINDOWS_PACKAGE = True
            native.bundled = lambda: provider
            self.assertTrue(backup.available())
            aad = backup._FORMAT.encode("ascii")
            for n in (0, 1, 15, 16, 17, 256, 282624):
                key = bytes(1) + secrets.token_bytes(31)
                nonce = bytes(1) + secrets.token_bytes(11)
                plain = secrets.token_bytes(n)
                blob = backup._cipher("seal", key, nonce, plain)
                self.assertEqual(len(blob), n + 16)
                self.assertTrue(backup._cipher("open", key, nonce, blob) == plain)
                if AESGCM:
                    reference = AESGCM(key)
                    self.assertTrue(blob == reference.encrypt(nonce, plain, aad))
                    self.assertTrue(plain == reference.decrypt(nonce, blob, aad))

            def altered(data):
                return bytes([data[0] ^ 1]) + data[1:]

            for k, iv, data in ((altered(key), nonce, blob), (key, altered(nonce), blob),
                                (key, nonce, altered(blob)), (key, nonce, blob[:-16]+altered(blob[-16:])),
                                (key, nonce, blob[:-1]), (key, nonce, b"")):
                with self.assertRaises(backup.BackupError) as err:
                    backup._cipher("open", k, iv, data)
                self.assertEqual(err.exception.code, "BACKUP_INVALID")
            with self.assertRaises(native.InvalidTag):
                provider.apply("open", key, nonce, blob, altered(aad))
            for k, iv in ((key[:-1], nonce), (key, nonce[:-1])):
                with self.assertRaises(backup.BackupError) as err:
                    backup._cipher("seal", k, iv, plain)
                self.assertEqual(err.exception.code, "BACKUP_LIBRARY")

            def unavailable():
                raise OSError("DLL fehlt")

            native.bundled = unavailable
            self.assertFalse(backup.available())
        finally:
            backup._WINDOWS_PACKAGE, native.bundled = previous
            if configured is not None:
                os.environ["SHAPEMYGYM_BACKUP_PYTHON"] = configured


if __name__ == "__main__":
    unittest.main()
