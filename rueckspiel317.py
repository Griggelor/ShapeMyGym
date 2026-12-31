"""Archivstand automatisch auswählen und isoliert prüfen. Kein Wechsel des laufenden Servers."""
import argparse
import json
from pathlib import Path
import sys

from app.recovery317 import run, MESSAGES

DEFAULT = Path(__file__).resolve().parent/'daten'/'Betrieb317'


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--root',type=Path,default=DEFAULT,help='Privater Serverordner mit profil.id')
    parser.add_argument('--key',type=Path,help='Gesonderter Schlüssel, nur zusammen mit --vault')
    parser.add_argument('--vault',type=Path,help='Archivordner, nur zusammen mit --key')
    parser.add_argument('--target',type=Path,help='Optional in neuem Ordner einen eigenen Offline-Bestand behalten')
    parser.add_argument('--json',action='store_true',help='Nur den pfadfreien Prüfbericht ausgeben')
    args=parser.parse_args()
    result=run(args.root,vault=args.vault,key=args.key,target=args.target)
    if args.json:
        print(json.dumps(result,ensure_ascii=True))
    else:
        print('ShapeMyGym 3.17 · Rückspielprobe')
        print(MESSAGES[result['code']],result['code'])
        print('Archive geprüft',result['checked'],'· verworfen',result['rejected'])
        if result['ready']:
            print('Geprüfter Stand UTC',result['createdAt'],'· Dauer in ms',result['durationMs'])
            print('Beide Standorte im getrennten Test gestartet. Testdienst wieder beendet.')
        if result['retained']:
            print('Separater Bestand abgelegt. Vor einer manuellen Nutzung beide Standorte prüfen.')
        print('Der bestehende Server wurde nicht umgeschaltet.')
    return 0 if result['ok'] else 1


if __name__=='__main__':
    sys.exit(main())
