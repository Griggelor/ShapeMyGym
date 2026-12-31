"""Profilwechsel der Testzentrale vorbereiten, bestätigen oder verwerfen."""
import argparse
import json
from pathlib import Path
import sys

from app import wechsel320 as change, erneuerung318 as cert, zentrale318 as center
from app.common import AppError


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--root',type=Path,default=center.DEFAULT)
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--status',action='store_true',help='Stand anzeigen (Voreinstellung)')
    action.add_argument('--prepare',type=int,metavar='STUNDEN',help='Profile für 1 bis 72 Stunden vormerken')
    action.add_argument('--commit',metavar='KENNUNG',help='Vorgemerkte Profile nach Stopp einsetzen')
    action.add_argument('--cancel',metavar='KENNUNG',help='Vorbereitete Profile verwerfen')
    args=parser.parse_args()
    root=args.root.absolute()
    success=True
    if args.prepare is not None:
        result=change.prepare(root,args.prepare)
        print('Mit Starter 49 nacheinander die vorgemerkten Geräteprofile ausgeben.')
    elif args.commit is not None:
        result=change.commit(root,args.commit)
        print('Zentrale neu starten. Vormerkung auf jedem Gerät mit Starter 49 bestätigen und Teamfreigaben neu prüfen.')
    elif args.cancel is not None:
        result=change.cancel(root,args.cancel)
        print('Auch auf den betroffenen Geräten die Vormerkung verwerfen.')
    else:
        center.load(center.directory(root))
        result=dict(certificates=cert.inspect_profiles(root),change=change.status(root))
        success=(result['certificates']['state'] in ('ready','due') and result['change']['state'] in ('none','prepared'))
        print('Für die geführte Vorbereitung Starter 49 und „Profil ausgeben“ öffnen.')
    print(json.dumps(result,indent=2))
    return 0 if success else 2


if __name__=='__main__':
    try:sys.exit(main())
    except AppError as err:
        print(str(err),file=sys.stderr)
        sys.exit(2)
    except Exception:
        print('Wechsel nicht bestätigt. Profilordner, laufende Dienste und Rechte prüfen.',file=sys.stderr)
        sys.exit(2)
