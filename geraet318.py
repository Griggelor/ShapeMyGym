"""Startet ein bereits lokal übernommenes Teamgerät oder die unabhängige Kontrollstelle."""
import argparse
import os
import sys
from pathlib import Path

from app.geraet318 import current, inventory, ROLES
from app.zentrale318 import DEVICES
from app.common import ensure, AppError


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--devices',type=Path,default=DEVICES)
    parser.add_argument('--device',choices=ROLES)
    parser.add_argument('--headless',action='store_true',help='Kontrollstelle ohne Browser starten')
    args=parser.parse_args()
    folder=args.devices.absolute()
    label=args.device
    if not label:
        choices=[item['device'] for item in inventory(folder) if not item.get('invalid')]
        ensure(choices,'Kein gültiges Gerät. Mit Starter 49 ein Geräteprofil übernehmen.')
        if len(choices)==1:label=choices[0]
        else:
            for i,name in enumerate(choices):print(i+1,name)
            x=input('Gerät auswählen (Nummer) ').strip()
            ensure(x in [str(i+1) for i in range(len(choices))],'Auswahl prüfen.')
            label=choices[int(x)-1]
    info,profile=current(folder,label)
    control=label=='Kontrolle'
    ensure(control or not args.headless,'Nur die Kontrollstelle kann ohne Browser laufen.')
    command='monitor317.py' if control else 'team316.py'
    opts=['--profile',str(profile),'--host',info['host'],'--port',str(info['port'])]
    if control:
        opts+=['--root',str(folder/'Pruefplatz'/info['fingerprint'])]
        if not args.headless:opts+=['--open']
    os.execv(sys.executable,[sys.executable,'-X','utf8','-B',str(Path(__file__).with_name(command)),*opts])


if __name__=='__main__':
    try:main()
    except AppError as err:sys.exit(str(err))
    except Exception:sys.exit('Geräteprofil nicht verfügbar. Ordner, Gültigkeit und Zuordnung prüfen.')
