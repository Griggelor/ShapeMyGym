"""Kurzlebige Übungsprofile. Schlüsselerzeugung, Zertifikate und PEM über OpenSSL 3."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile

from .common import AppError, ensure
from .team316 import context, fingerprint

ROOT = Path(__file__).resolve().parents[1]
ERROR = "OpenSSL 3 konnte die lokalen Übungsprofile nicht erstellen."


def checked(value):
    ensure(value and value > 0, ERROR)
    return value


def private_file(path):
    return open(path,"xb",buffering=0,opener=lambda file,flags: os.open(file,flags,0o600))


def write_text(path, text):
    data = text.encode("ascii")
    with private_file(path) as f:
        ensure(f.write(data)==len(data), ERROR)


class Native:
    """Nur die öffentlichen OpenSSL-3-Funktionen aus evp.h, x509.h, x509v3.h und pem.h."""

    def __init__(self):
        import ctypes as c
        self.c = c
        if os.name == "nt":
            dll = ROOT/"runtime"/"libcrypto-3.dll"
            ensure(sys.version_info >= (3,13) and dll.is_file() and not dll.is_symlink() and
                   not dll.parent.is_symlink() and Path(sys.executable).resolve()==(dll.parent/"python.exe").resolve(),
                   "Windows-Paketlaufzeit prüfen.")
            # Nur der Paketordner und System32 werden nach Abhängigkeiten durchsucht.
            lib = c.CDLL(str(dll), winmode=0x100 | 0x800)
        else:
            ensure(sys.platform.startswith("linux"), ERROR)
            lib = c.CDLL("libcrypto.so.3")
        self.lib = lib
        ptr, name, num = c.c_void_p, c.c_char_p, c.c_int

        def bind(symbol, result, *args):
            fn = getattr(lib,symbol)
            fn.restype = result
            fn.argtypes = args

        bind("OPENSSL_version_major", c.c_uint)
        ensure(lib.OPENSSL_version_major()==3, ERROR)
        bind("EVP_PKEY_CTX_new_from_name", ptr, ptr, name, name)
        bind("EVP_PKEY_CTX_free", None, ptr)
        bind("EVP_PKEY_keygen_init", num, ptr)
        bind("EVP_PKEY_CTX_set_group_name", num, ptr, name)
        bind("EVP_PKEY_keygen", num, ptr, c.POINTER(ptr))
        bind("EVP_PKEY_free", None, ptr)
        bind("EVP_sha256", ptr)
        bind("X509_new", ptr)
        bind("X509_free", None, ptr)
        bind("X509_set_version", num, ptr, c.c_long)
        bind("X509_get_serialNumber", ptr, ptr)
        bind("ASN1_INTEGER_set_uint64", num, ptr, c.c_uint64)
        bind("X509_getm_notBefore", ptr, ptr)
        bind("X509_getm_notAfter", ptr, ptr)
        bind("X509_gmtime_adj", ptr, ptr, c.c_long)
        bind("X509_get_subject_name", ptr, ptr)
        bind("X509_NAME_add_entry_by_txt", num, ptr, name, num, name, num, num, num)
        bind("X509_set_issuer_name", num, ptr, ptr)
        bind("X509_set_pubkey", num, ptr, ptr)
        bind("X509V3_set_ctx", None, ptr, ptr, ptr, ptr, ptr, num)
        bind("X509V3_EXT_nconf", ptr, ptr, ptr, name, name)
        bind("X509_add_ext", num, ptr, ptr, num)
        bind("X509_EXTENSION_free", None, ptr)
        bind("X509_sign", num, ptr, ptr, ptr)
        bind("X509_verify", num, ptr, ptr)
        bind("BIO_s_secmem", ptr)
        bind("BIO_new", ptr, ptr)
        bind("BIO_free", num, ptr)
        bind("BIO_ctrl_pending", c.c_size_t, ptr)
        bind("BIO_read", num, ptr, ptr, num)
        bind("PEM_write_bio_X509", num, ptr, ptr)
        bind("PEM_write_bio_PrivateKey", num, ptr, ptr, ptr, ptr, num, ptr, ptr)

        # Öffentliches X509V3_CTX aus OpenSSL 3. Nur X509V3_set_ctx befüllt die Struktur.
        class ExtContext(c.Structure):
            _fields_ = [("flags",num)] + [(n,ptr) for n in
                ("issuer_cert","subject_cert","subject_req","crl","db_meth","db","issuer_pkey")]
        self.extension_context = ExtContext

    def key(self, stack):
        api, c = self.lib, self.c
        ctx = checked(api.EVP_PKEY_CTX_new_from_name(None,b"EC",None))
        try:
            checked(api.EVP_PKEY_keygen_init(ctx))
            checked(api.EVP_PKEY_CTX_set_group_name(ctx,b"prime256v1"))
            key = c.c_void_p()
            checked(api.EVP_PKEY_keygen(ctx,c.byref(key)))
            stack.callback(api.EVP_PKEY_free,checked(key.value))
            return key
        finally:
            api.EVP_PKEY_CTX_free(ctx)

    def issue(self, stack, label, days, serial, issuer=None):
        api = self.lib
        key = self.key(stack)
        cert = checked(api.X509_new())
        stack.callback(api.X509_free,cert)
        signing, parent = issuer or (key,cert)
        checked(api.X509_set_version(cert,2))
        checked(api.ASN1_INTEGER_set_uint64(checked(api.X509_get_serialNumber(cert)),serial))
        checked(api.X509_gmtime_adj(checked(api.X509_getm_notBefore(cert)),0))
        checked(api.X509_gmtime_adj(checked(api.X509_getm_notAfter(cert)),days*86400))
        subject = checked(api.X509_get_subject_name(cert))
        checked(api.X509_NAME_add_entry_by_txt(subject,b"CN",0x1001,("ShapeMyGym "+label).encode("ascii"),-1,-1,0))
        checked(api.X509_set_issuer_name(cert,checked(api.X509_get_subject_name(parent))))
        checked(api.X509_set_pubkey(cert,key))
        ctx = self.c.byref(self.extension_context())
        api.X509V3_set_ctx(ctx,parent,cert,None,None,0)

        def extension(name, value):
            ext = checked(api.X509V3_EXT_nconf(None,ctx,name,value))
            try:
                checked(api.X509_add_ext(cert,ext,-1))
            finally:
                api.X509_EXTENSION_free(ext)

        extension(b"basicConstraints",b"critical,CA:FALSE" if issuer else b"critical,CA:TRUE,pathlen:0")
        extension(b"keyUsage",b"critical,digitalSignature" if issuer else b"critical,keyCertSign,cRLSign")
        extension(b"subjectKeyIdentifier",b"hash")
        if issuer:
            extension(b"authorityKeyIdentifier",b"keyid:always")
            extension(b"extendedKeyUsage",b"serverAuth" if label=="Server" else b"clientAuth")
            if label=="Server":
                extension(b"subjectAltName",b"IP:127.0.0.1")
        checked(api.X509_sign(cert,signing,checked(api.EVP_sha256())))
        checked(api.X509_verify(cert,signing))
        return key,cert

    def write(self, path, item, private=False):
        api, c = self.lib, self.c
        bio = checked(api.BIO_new(checked(api.BIO_s_secmem())))
        try:
            if private:
                checked(api.PEM_write_bio_PrivateKey(bio,item,None,None,0,None,None))
            else:
                checked(api.PEM_write_bio_X509(bio,item))
            size = api.BIO_ctrl_pending(bio)
            ensure(0<size<=65536, ERROR)
            data = c.create_string_buffer(size)
            try:
                ensure(api.BIO_read(bio,data,size)==size, ERROR)
                with private_file(path) as f:
                    ensure(f.write(data)==size,ERROR)
            finally:
                c.memset(data,0,size)
        finally:
            api.BIO_free(bio)


def create_native(dest: Path, number: int, days: int):
    dest = Path(dest).absolute()
    ensure(not dest.exists() and not dest.is_symlink(),"Ziel existiert. Anderen Ordner wählen.")
    ensure(type(number) is int and 1<=number<=32 and type(days) is int and 1<=days<=30,
           "Anzahl der Geräte oder Laufzeit prüfen.")
    try:
        native = Native()
    except (ImportError, OSError, AttributeError):
        raise AppError(ERROR) from None
    dest.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
    catalog = []
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        output = Path(temp)/"ausgabe"
        output.mkdir(mode=0o700)
        with ExitStack() as authority:
            ca = native.issue(authority,"Test "+secrets.token_hex(8),days,number+2)
            for i in range(number+1):
                label = f"Team-{i:02}" if i else "Server"
                folder = output/label
                folder.mkdir(mode=0o700)
                with ExitStack() as leaf:
                    key,cert = native.issue(leaf,label,days,i+1,ca)
                    native.write(folder/"ca.crt",ca[1])
                    native.write(folder/"station.crt",cert)
                    native.write(folder/"station.key",key,True)
                context(folder,not i)
                if i:
                    fp = fingerprint(folder/"station.crt")
                    write_text(folder/"Kennung.txt",fp+"\n")
                    catalog.append(dict(label=label,device=fp))
        write_text(output/"Server"/"geraete.json",json.dumps(catalog,indent=2))
        ensure(not dest.exists() and not dest.is_symlink(),"Anderen Zielordner verwenden.")
        output.rename(dest)
        return catalog
