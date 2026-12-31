"""Zweitkopie einer eingerichteten ShapeMyGym-Testinstanz. Übernimmt ausschließlich geprüfte Archive."""
import argparse
import json
from pathlib import Path
import sys
from app import archiv317 as store
from app.common import AppError

DEFAULT=Path(__file__).resolve().parent/'daten'/'Betrieb317'

def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--root',type=Path,default=DEFAULT)
    parser.add_argument('--target',type=Path,required=True,help='Bestehender privater Zielordner')
    parser.add_argument('--bind',action='store_true',help='Leeren Zielordner einmalig zuordnen')
    args=parser.parse_args()
    if args.bind:
        store.bind(args.root,args.target)
        print('Zweitziel zugeordnet. Mit demselben Ziel ohne --bind kopieren.')
        return 0
    report=store.replicate(args.root,args.target)
    print(json.dumps(report,indent=2))
    return 0 if report['ok'] else 1


if __name__=='__main__':
    try:sys.exit(main())
    except AppError as err:sys.exit(str(err))
    except Exception:sys.exit('Zweitkopie nicht verfügbar. Ordner, Rechte und Zuordnung prüfen.')
