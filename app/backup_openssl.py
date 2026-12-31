"""Kleine OpenSSL-3-Bindung für AES-256-GCM in der Windows-Paketlaufzeit."""
import ctypes as c
from functools import lru_cache
import os
from pathlib import Path
import secrets
import sys

# openssl/evp.h, EVP_CIPHER_CTX_ctrl für AEAD.
_GET_TAG = 0x10
_SET_TAG = 0x11
_TAG = 16


class InvalidTag(ValueError):
    """Die entschlüsselten Daten sind nicht authentifiziert."""


def _check(ok):
    if not ok:
        raise RuntimeError("OpenSSL 3 AES-256-GCM nicht verfügbar")


class AESGCM:
    """Die Bibliothek stellt alle Kryptofunktionen. Jeder Aufruf hat einen eigenen Kontext."""

    def __init__(self, lib):
        def bind(name, result, *args):
            fn = getattr(lib, name)
            fn.argtypes = args
            fn.restype = result
            return fn

        ptr, data, integer = c.c_void_p, c.c_char_p, c.c_int
        _check(bind("OPENSSL_version_major", c.c_uint)() == 3)
        self._aes = bind("EVP_aes_256_gcm", ptr)
        self._new = bind("EVP_CIPHER_CTX_new", ptr)
        self._free = bind("EVP_CIPHER_CTX_free", None, ptr)
        self._ctrl = bind("EVP_CIPHER_CTX_ctrl", integer, ptr, integer, integer, ptr)
        self._init = bind("EVP_CipherInit_ex2", integer, ptr, ptr, data, data, integer, ptr)
        self._update = bind("EVP_CipherUpdate", integer, ptr, ptr, c.POINTER(integer), data, integer)
        self._final = bind("EVP_CipherFinal_ex", integer, ptr, ptr, c.POINTER(integer))

    def apply(self, op, key, nonce, payload, aad):
        if op == "check":
            key, nonce = secrets.token_bytes(32), secrets.token_bytes(12)
            sealed = self.apply("seal", key, nonce, b"ShapeMyGym", aad)
            _check(self.apply("open", key, nonce, sealed, aad) == b"ShapeMyGym")
            return b""
        _check(op in ("seal", "open") and all(type(b) is bytes for b in (key, nonce, payload, aad)))
        _check(len(key) == 32 and len(nonce) == 12 and max(len(payload), len(aad)) <= 0x7fffffff - 32)
        seal = op == "seal"
        size = len(payload) if seal else len(payload) - _TAG
        if size < 0:
            raise InvalidTag()
        cipher = self._aes()
        _check(cipher)
        out = c.create_string_buffer(size + 32)
        length = c.c_int()
        ctx = self._new()
        _check(ctx)
        try:
            # Standard-IV-Länge von GCM ist 12 Byte. Für die Binärpuffer gelten
            # explizite Längen, eingebettete Nullbytes beenden die Eingabe nicht.
            _check(self._init(ctx, cipher, key, nonce, int(seal), None) == 1)
            if aad:
                _check(self._update(ctx, None, c.byref(length), aad, len(aad)) == 1)
            _check(self._update(ctx, out, c.byref(length), payload, size) == 1 and length.value == size)
            if not seal:
                tag = c.create_string_buffer(payload[-_TAG:], _TAG)
                _check(self._ctrl(ctx, _SET_TAG, _TAG, tag) == 1)
            status = self._final(ctx, c.byref(out, size), c.byref(length))
            if not seal and status != 1:
                raise InvalidTag()
            _check(status == 1 and length.value == 0)
            if seal:
                _check(self._ctrl(ctx, _GET_TAG, _TAG, c.byref(out, size)) == 1)
                size += _TAG
            return out[:size]
        finally:
            self._free(ctx)
            if not seal:
                c.memset(out, 0, len(out))


@lru_cache(maxsize=1)
def bundled():
    """Nur die DLL neben dem eingebetteten Windows-Python laden. Keine PATH-Suche."""
    _check(os.name == "nt")
    folder = Path(__file__).resolve().parents[1] / "runtime"
    dll = folder / "libcrypto-3.dll"
    _check(folder.resolve(strict=True) == folder == Path(sys.executable).resolve(strict=True).parent)
    _check(dll.is_file() and not dll.is_symlink() and dll.resolve(strict=True) == dll)
    # LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32
    return AESGCM(c.CDLL(str(dll), winmode=0x100 | 0x800))
