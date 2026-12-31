"""Privater Android-Testbau. Die einmalige Testidentität verlässt nie den Prozess."""
import argparse
import base64
import datetime as dt
import hashlib
from io import BytesIO
from pathlib import Path
import struct
import sys
import zipfile

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as enc
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs7

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scripts.mobile_assets311 import sync
from scripts.offline312 import page
import host


def u32(n):
    return struct.pack("<I", n)


def u64(n):
    return struct.pack("<Q", n)


def sized(value):
    return u32(len(value)) + value


def identity():
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "ShapeMyGym Offline Test 3.25.0")])
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .not_valid_before(dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc))
            .not_valid_after(dt.datetime(2045, 1, 1, tzinfo=dt.timezone.utc))
            .public_key(private.public_key()).serial_number(x509.random_serial_number())
            .sign(private, hashes.SHA256()))
    return private, cert


def jar_entries(files, private, cert):
    # Die festen Pfade sind kurz genug für JAR-Kopfzeilen ohne Umbrüche.
    def digest(b):
        return base64.b64encode(hashlib.sha256(b).digest())

    def row(path, data):
        prefix = ("Name: " + path).encode("ascii")
        if len(prefix) > 70 or b"\n" in prefix or b"\r" in prefix:
            raise ValueError("Unerwarteter APK-Pfad")
        return prefix + b"\r\nSHA-256-Digest: " + digest(data) + b"\r\n\r\n"

    sections = {n: row(n, files[n]) for n in sorted(files)}
    mf = b"Manifest-Version: 1.0\r\nCreated-By: ShapeMyGym\r\n\r\n" + b"".join(sections.values())
    sf = (b"Signature-Version: 1.0\r\nCreated-By: ShapeMyGym\r\nX-Android-APK-Signed: 2\r\n"
          b"SHA-256-Digest-Manifest: " + digest(mf) + b"\r\n\r\n"
          + b"".join(row(n, section) for n, section in sections.items()))
    signature = (pkcs7.PKCS7SignatureBuilder().set_data(sf).add_signer(cert, private, hashes.SHA256())
                 .sign(enc.Encoding.DER, [pkcs7.PKCS7Options.Binary,
                                         pkcs7.PKCS7Options.DetachedSignature,
                                         pkcs7.PKCS7Options.NoAttributes]))
    return {"META-INF/MANIFEST.MF": mf, "META-INF/SMG.SF": sf, "META-INF/SMG.RSA": signature}


def archive(files):
    stream = BytesIO()
    with zipfile.ZipFile(stream, "w", allowZip64=False) as out:
        for path, data in files.items():
            entry = zipfile.ZipInfo(path, (2026, 12, 31, 0, 0, 0))
            entry.create_system = 0
            entry.external_attr = 0x20
            # Einschließlich resources.arsc alle Inhalte unkomprimiert auf 4-Byte-Grenzen legen.
            n = -(stream.tell() + 30 + len(path.encode("ascii")) + 6) % 4
            entry.extra = struct.pack("<HHH", 0xd935, 2+n, 4) + bytes(n)
            out.writestr(entry, data, compress_type=zipfile.ZIP_STORED)
    return stream.getvalue()


def content_digest(*areas):
    # AOSP APK Signature Scheme v2, pro Abschnitt mit neuem Block beginnen.
    chunks = []
    for area in areas:
        for pos in range(0, len(area), 1 << 20):
            part = area[pos:pos + (1 << 20)]
            chunks.append(hashlib.sha256(b"\xa5" + sized(part)).digest())
    return hashlib.sha256(b"\x5a" + u32(len(chunks)) + b"".join(chunks)).digest()


def signed_apk(files):
    key, cert = identity()
    # Auch ein sequenzieller JAR-Leser muss das Manifest vor den Nutzdaten vorfinden.
    raw = archive({**jar_entries(files, key, cert), **files})
    start = struct.unpack_from("<I", raw, len(raw)-6)[0]
    contents, directory, end = raw[:start], raw[start:-22], raw[-22:]
    if end[:4] != b"PK\x05\x06" or end[-2:] != b"\0\0":
        raise ValueError("Unzulässiges Archivende")
    algorithm = u32(0x0103)
    digest = content_digest(contents, directory, end)
    signed = (sized(sized(algorithm + sized(digest))) +
              sized(sized(cert.public_bytes(enc.Encoding.DER))) + sized(b""))
    signature = key.sign(signed, padding.PKCS1v15(), hashes.SHA256())
    public = cert.public_key().public_bytes(enc.Encoding.DER, enc.PublicFormat.SubjectPublicKeyInfo)
    signer = sized(signed) + sized(sized(algorithm + sized(signature))) + sized(public)
    entry = u32(0x7109871a) + sized(sized(signer))
    prefix = u64(len(entry) + 32)
    block = prefix + u64(len(entry)) + entry + prefix + b"APK Sig Block 42"
    end = end[:16] + u32(start + len(block)) + end[20:]
    return contents + block + directory + end, cert.fingerprint(hashes.SHA256()).hex()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="Freier Dateiname mit Endung .apk")
    args = parser.parse_args()
    if args.out.suffix.lower() != ".apk" or args.out.exists():
        parser.error("Bitte einen freien APK-Dateinamen wählen.")
    shared = sync(True)
    files = host.build()
    if set(files) != {"AndroidManifest.xml", "classes.dex", "resources.arsc",
                      "res/drawable-nodpi/club_mark.png"}:
        raise ValueError("Unerwartete Host-Dateien")
    files["assets/club/index.html"] = page(shared)
    apk, fingerprint = signed_apk(files)
    with zipfile.ZipFile(BytesIO(apk)) as checked:
        if checked.testzip() is not None or any(checked.read(n) != v for n, v in files.items()):
            raise ValueError("Testpaket unvollständig")
    with args.out.open("xb") as f:
        f.write(apk)
    print("Zertifikat SHA-256", fingerprint)
    print("APK SHA-256", hashlib.sha256(apk).hexdigest())
    print(len(apk), "Byte", args.out.name)


if __name__ == "__main__":
    main()
