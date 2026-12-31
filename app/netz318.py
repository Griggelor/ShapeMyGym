"""Direktverbindung für zwei begrenzte TLS-Dienste. Verwaltungs-HTTP bleibt lokal."""
from contextlib import closing,contextmanager
import hashlib
import hmac
import http.client
from ipaddress import IPv4Address, IPv4Network
import socket
import ssl

from .common import AppError,ensure

LOCAL='127.0.0.1'
PRIVATE=tuple(map(IPv4Network,('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')))
MAX_PEERS=8


def host(value):
    """Erlaubt nur einzelne, eindeutig geschriebene IPv4-Adressen ohne Namensauflösung."""
    message='Eine private IPv4-Adresse oder eine lokale Übungsadresse angeben.'
    ensure(type(value) is str and 7<=len(value)<=15,message)
    try:address=IPv4Address(value)
    except ValueError:raise AppError(message) from None
    ensure(str(address)==value and not value.endswith(('.0','.255')) and
           (value.startswith('127.0.0.') or any(address in net for net in PRIVATE)),message)
    return value


def validate(bind=LOCAL,peers=()):
    """Keine implizite Freigabe bei leerer oder fehlerhafter Geräteliste."""
    bind=host(bind)
    ensure(type(peers) in (tuple,list) and len(peers)<=MAX_PEERS,
           'Höchstens acht einzelne Gegenstellen angeben.')
    if bind==LOCAL:
        ensure(not peers,'Für den lokalen Start die Liste der Gegenstellen leer lassen.')
        return bind,()
    ensure(peers,'Für den Netzbetrieb die zugelassenen Gegenstellen einzeln angeben.')
    addresses=tuple(host(item) for item in peers)
    ensure(bind not in addresses and len(set(addresses))==len(addresses),
           'Server und Gegenstellen benötigen unterschiedliche Adressen.')
    ensure(all(item.startswith('127.')==bind.startswith('127.') for item in addresses),
           'Lokale Übungsadressen und Adressen im privaten Netz getrennt verwenden.')
    return bind,addresses


def check_peer(tls):
    """Nach dem regulären TLS-Handshake die tatsächlich verwendete Profil-CA prüfen."""
    ctx=tls.context
    anchor=getattr(ctx,'shapemygym_root',None)
    pin=getattr(ctx,'shapemygym_pin',None)
    try:
        # Im Paket ab Python 3.13 liefert die öffentliche Methode DER. Auf älteren
        # CPython-Laufzeiten gibt es die entsprechende OpenSSL-Kette als PEM.
        if hasattr(tls,'get_verified_chain'):
            root=tls.get_verified_chain()[-1]
        elif hasattr(getattr(tls,'_sslobj',None),'get_verified_chain'):
            root=ssl.PEM_cert_to_DER_cert(tls._sslobj.get_verified_chain()[-1].public_bytes())
        else:
            # Ohne Kettenzugriff nur einen einzigen expliziten Anker akzeptieren.
            root,=ctx.get_ca_certs(binary_form=True)
        if not anchor or not hmac.compare_digest(root,anchor):
            raise ssl.SSLCertVerificationError('Zertifizierungsstelle passt nicht zum Geräteprofil.')
        if pin is not None and not hmac.compare_digest(pin,hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest()):
            raise ssl.SSLCertVerificationError('Serverzertifikat passt nicht zum Geräteprofil.')
    except ssl.SSLError:raise
    except (AttributeError,IndexError,TypeError,ValueError) as err:
        raise ssl.SSLCertVerificationError('Zertifikatskette prüfen.') from err


@contextmanager
def connection(ctx,port,destination=LOCAL,*,timeout=3):
    """Nur das TCP-Ziel wechselt. Dienstidentität und Zertifikatsprüfung bleiben fest."""
    target=host(destination)
    ensure(type(port) is int and 1<=port<=65535,'TLS-Port prüfen.')
    if (ctx.verify_mode!=ssl.CERT_REQUIRED or not ctx.check_hostname or
            ctx.minimum_version<ssl.TLSVersion.TLSv1_3):
        raise ssl.SSLError('Gegenseitige Zertifikatsprüfung mit TLS 1.3 erforderlich.')
    # Die Testzertifikate enthalten die feste Dienstidentität 127.0.0.1. Die jeweilige
    # private CA aus dem Profil ist der Vertrauensanker für genau diesen Testverbund.
    with closing(http.client.HTTPSConnection(LOCAL,port,timeout=timeout,context=ctx)) as conn:
        with socket.create_connection((target,port),timeout=timeout) as raw:
            conn.sock=ctx.wrap_socket(raw,server_hostname=LOCAL)
            check_peer(conn.sock)
            conn.auto_open=False
            yield conn


def add_server_args(parser):
    parser.add_argument('--bind',default=LOCAL,help='Einzelne private IPv4-Adresse für die TLS-Dienste')
    parser.add_argument('--peer',action='append',default=[],help='Zugelassene Client-IP, einmal je Gegenstelle')
