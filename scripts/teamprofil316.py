"""Erzeugt einen isolierten Übungssatz mit kurzlebigen X.509-Zertifikaten."""
import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.team316 import fingerprint,context
from app.betriebsschutz331 import private_directory, write_new
from app.common import ensure,AppError


def executable():
    if os.name=='nt':
        # Keine Suche im aktuellen Arbeitsverzeichnis.
        paths=[Path(os.environ[k])/rel for k in ('ProgramFiles','ProgramW6432') if k in os.environ
               for rel in ('Git/usr/bin/openssl.exe','OpenSSL-Win64/bin/openssl.exe')]
        return next((str(f) for f in paths if f.is_absolute() and f.is_file()),None)
    return shutil.which('openssl',path='/usr/bin:/usr/local/bin:/bin')


def native_supported():
    return (os.name=='nt' and Path(sys.executable).resolve().parent==
            (Path(__file__).resolve().parents[1]/'runtime').resolve())


def validate_pair(folder):
    """Prüft Kette, Gültigkeitszeit und beide Rollen im Speicher vor dem Verbundstart."""
    ci,co,si,so=(ssl.MemoryBIO() for _ in range(4))
    client=context(folder/'Team-01',False).wrap_bio(ci,co,server_hostname='127.0.0.1')
    server=context(folder/'Server',True).wrap_bio(si,so,server_side=True)
    for _ in range(10):
        finished=True
        for participant,send,receive in ((client,co,si),(server,so,ci)):
            try:participant.do_handshake()
            except ssl.SSLWantReadError:finished=False
            if send.pending:receive.write(send.read())
        if finished:return
    raise AppError('Die Testprofile können keine gesicherte Verbindung herstellen.')


def create(target,*,openssl=None,number=2,days=7):
    dest=Path(target).absolute()
    ensure(not dest.exists() and not dest.is_symlink(),'Ziel existiert. Anderen Ordner wählen.')
    ensure(1<=number<=32 and 1<=days<=30,'Anzahl der Geräte oder Laufzeit prüfen.')
    if openssl is None and native_supported():
        from app.testcert316 import create_native
        return create_native(dest,number,days)
    exe=openssl or executable()
    ensure(exe and Path(exe).is_absolute() and Path(exe).is_file(),
           'Für die Erzeugung der Testzertifikate wird OpenSSL benötigt. Siehe Handbuch.')
    private_directory(dest.parent)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        t=Path(temp)
        def run(*args, output=subprocess.DEVNULL):
            return subprocess.run([str(exe),*map(str,args)],cwd=t,stdin=subprocess.DEVNULL,
                                  stdout=output,stderr=subprocess.DEVNULL,check=True,timeout=30).stdout
        days=str(days)
        pair=('req','-new','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1','-nodes','-sha256')
        run(*pair,'-x509','-days',days,'-subj','/CN=ShapeMyGym Test '+secrets.token_hex(8),
            '-addext','basicConstraints=critical,CA:TRUE,pathlen:0','-addext',
            'keyUsage=critical,keyCertSign,cRLSign','-keyout','ca.key','-out','ca.crt')
        package=t/'ausgabe'
        private_directory(package, windows_mode=0o777)
        catalog=[]
        for i in range(number+1):
            label=f'Team-{i:02}' if i else 'Server'
            folder=package/label
            folder.mkdir(mode=0o700)
            usage='clientAuth' if i else 'serverAuth\nsubjectAltName=IP:127.0.0.1'
            (t/'ext.cnf').write_text('basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n'
              'subjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid\nextendedKeyUsage='+usage+'\n',encoding='ascii')
            write_new(folder/'ca.crt',(t/'ca.crt').read_bytes())
            run(*pair,'-subj','/CN=ShapeMyGym '+label,'-keyout',folder/'station.key','-out','station.csr')
            (folder/'station.key').chmod(0o600)
            cert=run('x509','-req','-in','station.csr','-CA','ca.crt','-CAkey','ca.key','-set_serial',str(i+1),
                     '-days',days,'-sha256','-extfile','ext.cnf',output=subprocess.PIPE)
            write_new(folder/'station.crt',cert)
            context(folder,not i)
            if i:
                fp=fingerprint(folder/'station.crt')
                write_new(folder/'Kennung.txt',(fp+os.linesep).encode('ascii'))
                catalog.append(dict(label=label,device=fp))
        write_new(package/'Server'/'geraete.json',json.dumps(catalog,indent=2).replace('\n',os.linesep).encode('ascii'))
        ensure(not dest.exists(),'Anderen Zielordner verwenden.')
        package.rename(dest)
        return catalog


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument('--target',type=Path,required=True)
    p.add_argument('--devices',type=int,default=2)
    p.add_argument('--days',type=int,default=7)
    p.add_argument('--openssl',type=Path)
    args=p.parse_args()
    try:
        create(args.target,number=args.devices,days=args.days,openssl=args.openssl)
        print('Übungsprofile erstellt. Server bleibt beim Manager. Pro Gerät einen eigenen Team-Ordner verwenden.')
    except AppError as e:sys.exit(str(e))
    except Exception:sys.exit('Erstellung fehlgeschlagen. OpenSSL und Ordnerrechte prüfen.')
