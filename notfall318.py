"""Ersatzserver prüfen oder nach Freigabe in einem neuen privaten Ordner anlegen."""
import argparse
import getpass
import json
import os
from pathlib import Path
import sys
import warnings

from app.common import SITES
from app import notfall318 as emergency


def ask(prompt):
    # Kein Wechsel auf sichtbare Eingabe bei fehlender Konsole.
    if not sys.stdin.isatty():
        raise emergency.Stop('NOTFALL_PASSWORD')
    with warnings.catch_warnings():
        warnings.simplefilter('error',getpass.GetPassWarning)
        return getpass.getpass(prompt)


def new_password():
    first = ask('Neues Kennwort eingeben  ')
    if first != ask('Neues Kennwort wiederholen  '):
        raise emergency.Stop('NOTFALL_PASSWORD')
    return first


def show(result, interactive=False):
    print(result['code']+' · '+emergency.MESSAGES[result['code']])
    if not result.get('ok') or 'ready' not in result:
        return
    print('Verwendeter Stand (UTC)  '+result['createdAt'])
    print('Geprüft  '+str(result['checked'])+'    Ausgeschieden  '+str(result['rejected']))
    for site,entry in result['sites'].items():
        print(site+' · Mitglieder {members} · offene Fälle {cases} · ungeklärte Türkontakte {contacts}'
              ' · offene Zahlungsversuche {payments}'.format(**entry))
    print('Gesperrte weitere Konten  '+str(result['disabled']))
    if result['fallback']:
        print('Warnung · Mindestens ein Archiv wurde verworfen oder eine ältere Sicherung gewählt.')
    if result['stale']:
        print('Warnung · Der ausgewählte Stand ist älter als 30 Minuten.')
    if result['promoted']:
        print('Neue server.key und profil.id getrennt von den Archiven sichern.')
        print('Nur das neue Ziel mit 49_Einrichtung.cmd --root ZIEL öffnen. Anschließend 50_Zentrale.cmd --root ZIEL.')
    else:
        print('Nur die Probe ist abgeschlossen. Es wurde kein Ersatzserver angelegt.')
        print('An beiden Standorten Änderungen seit dem Archiv prüfen und bisherigen Server abgeschaltet lassen.')
        if interactive:
            print('Freigabenummer  '+result['reference'])
            return
        args='--confirm '+result['reference']+' --offline'
        if result['fallback'] or result['stale']:
            args+=' --accept-risk'
        print('Erst nach Prüfung denselben Aufruf ergänzen um '+args)


def reactivate(root, site):
    login = ask('Anmeldename des freizugebenden Kontos (verdeckt)  ').strip().lower()
    admin_password = ask('Aktuelles Kennwort von admin  ')
    return emergency.renew_account(root,site=site,login=login,admin_password=admin_password,
                                   password=new_password())


def location(prompt):
    entry = input(prompt+'  ').strip()
    if len(entry)>=2 and entry[0]==entry[-1] and entry[0] in ('"',"'"):
        entry = entry[1:-1]
    if not entry or not Path(entry).is_absolute():
        raise emergency.Stop('BACKUP_TARGET')
    return Path(entry)


def assist():
    if not sys.stdin.isatty():
        raise emergency.Stop('NOTFALL_OFFLINE')
    print('ShapeMyGym 3.24.0  ·  Notfallhilfe für lokale Testdaten')
    print('Den bisherigen Server samt Aufsicht zuerst beenden. Im Zweifel die Probe abbrechen.')
    print('1  Sicherung prüfen und optional einen neuen Ersatzserver anlegen')
    print('2  Ein gesperrtes Konto im Ersatzbestand freigeben')
    mode = input('Auswahl oder Eingabetaste zum Beenden  ').strip()
    if mode=='2':
        root = location('Vollständiger Pfad zum gestoppten Ersatzserver')
        site = input('Standort (Nord oder Sued)  ').strip()
        if site not in SITES:
            raise emergency.Stop('NOTFALL_ACCOUNT')
        return reactivate(root,site)
    if mode!='1':
        return None
    print('Vollständige Pfade eingeben. Nur eigene vertrauenswürdige Sicherungen verwenden.')
    root=location('Ordner des gestoppten Servers oder separater Ordner mit profil.id')
    choice=input('1  Lokale Sicherungen des Servers    2  Separate Zweitkopie    Auswahl  ').strip()
    if choice not in ('1','2'):
        return None
    vault=location('Ordner mit den verschlüsselten Archiven') if choice=='2' else None
    key=location('Getrennt verwahrte Datei server.key') if choice=='2' else None
    target=location('Neuer Zielordner, der noch nicht existiert')
    print('Prüfe beide Studios in einem isolierten Ordner.')
    opts=dict(target=target,key=key,vault=vault)
    trial=emergency.run(root,**opts)
    if not trial['ok']:
        return trial
    show(trial,interactive=True)
    print('Im Ersatzbestand bekommt admin ein neues Kennwort. Alle anderen Konten bleiben gesperrt.')
    print('Nur fortfahren, wenn der alte Server abgeschaltet bleibt und die Änderungen abgeglichen sind.')
    answer=input('Freigabenummer eingeben oder mit der Eingabetaste nach der Probe beenden  ').strip()
    if not answer:
        return None
    if answer!=trial['reference']:
        raise emergency.Stop('NOTFALL_CONFIRM')
    risk = trial['stale'] or trial['fallback']
    if risk and input('Älteren oder unsicheren Stand ausdrücklich mit GEPRUEFT bestätigen  ').strip()!='GEPRUEFT':
        raise emergency.Stop('NOTFALL_RISK')
    return emergency.run(root,**opts,confirm=answer,password=new_password(),offline=True,accept_risk=risk)


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--assist',action='store_true',help='Geführte lokale Notfallhilfe')
    parser.add_argument('--root',type=Path,help='Gestoppter Server oder privater Ordner mit profil.id')
    parser.add_argument('--target',type=Path,help='Neuer, noch nicht existierender Zielordner')
    parser.add_argument('--vault',type=Path,help='Separater Archivordner, nur zusammen mit --key')
    parser.add_argument('--key',type=Path,help='Separate Schlüsseldatei, nur zusammen mit --vault')
    parser.add_argument('--confirm',help='Geprüfte Freigabenummer der Probe')
    parser.add_argument('--offline',action='store_true',help='Alter Server samt Aufsicht ist abgeschaltet')
    parser.add_argument('--accept-risk',action='store_true',help='Warnung über Alter oder Rückfall ausdrücklich akzeptieren')
    parser.add_argument('--renew-account',action='store_true',help='Gesperrtes Konto im gestoppten Ersatzbestand erneuern')
    parser.add_argument('--site',choices=SITES,help='Standort für die Kontofreigabe')
    parser.add_argument('--json',action='store_true',help='Anonymisierte Ausgabe')
    args=parser.parse_args()
    if os.name!='nt':
        os.umask(0o077)
    try:
        if args.assist:
            if len(sys.argv)!=2:
                parser.error('Die geführte Notfallhilfe separat aufrufen.')
            result=assist()
            if result is None:
                print('Keine dauerhafte Änderung beauftragt.')
                return 0
        elif not args.root:
            parser.error('Den Quellordner mit --root angeben.')
        elif args.renew_account:
            if not args.site or any((args.target,args.vault,args.key,args.confirm is not None,args.offline,args.accept_risk)):
                parser.error('Für die Kontofreigabe nur --root des Ersatzservers und --site verwenden.')
            result=reactivate(args.root,args.site)
        else:
            if not args.target or args.site:
                parser.error('Für die Probe oder Freigabe --root und --target verwenden.')
            if args.confirm is not None and not args.offline:
                raise emergency.Stop('NOTFALL_OFFLINE')
            if args.confirm is not None:
                print('Neues Kennwort für admin auf dem Ersatzserver festlegen.',file=sys.stderr)
            result=emergency.run(args.root,target=args.target,vault=args.vault,key=args.key,
                                 confirm=args.confirm,offline=args.offline,accept_risk=args.accept_risk,
                                 password=new_password() if args.confirm is not None else None)
    except emergency.Stop as exc:
        result=dict(ok=False,code=exc.code)
    except (KeyboardInterrupt,EOFError):
        print('Abgebrochen. Einen eventuell angelegten Zielordner getrennt lassen.',file=sys.stderr)
        return 1
    except (OSError,getpass.GetPassWarning):
        result=dict(ok=False,code='NOTFALL_PASSWORD')
    if args.json:
        print(json.dumps(result,ensure_ascii=True))
    else:
        show(result)
    return 0 if result['ok'] else 1


if __name__=='__main__':
    sys.exit(main())
