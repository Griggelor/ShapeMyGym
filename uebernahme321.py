"""Rückspiel und Übernahme lokal prüfen. Der Vergleich schreibt keine Betriebsdaten."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import signal
import sys
import time
import webbrowser

from app import abgleich321 as business, uebernahme321 as transfer, zentrale318
from app.common import AppError, ensure
from archiv320 import viewer as window

PAGES = {'/':('web/uebernahme321.html','text/html'),
         '/vergleich.js':('web/uebernahme321.js','text/javascript'),
         '/vergleich.css':('web/uebernahme321.css','text/css'),
         '/marke.svg':('Marke/ShapeMyGym-auf-Dunkel.svg','image/svg+xml')}


def _sample(left,right,*,cancel=None):
    from app.uebernahmeprobe321 import exercise
    return exercise(cancel=cancel)


@contextmanager
def viewer(left=None,right=None,*,demo=False,executor=None):
    mode='DEMO' if demo else ('PAIR' if right else 'RESTORE')
    labels=dict(mode=mode,metrics=business.METRIC_LABELS,fields=business.FIELD_LABELS,
                groups=business.GROUP_LABELS,blocked=business.BLOCKER_LABELS,errors=transfer.ERRORS)
    def clean(raw):
        report=transfer.compact(raw)
        return report if report and report['mode']==mode else None
    with window(left,right,executor or (_sample if demo else transfer.check),sanitizer=clean,assets=PAGES) as srv:
        srv.pages['/texte.json']=(labels, 'application/json')
        yield srv


def cli(values=None):
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--root',type=Path,help='Privater Profilordner mit profil.id und server.key')
    parser.add_argument('--archive',type=Path,help='Eine bestimmte .studioarchiv-Datei als Quelle')
    parser.add_argument('--key',type=Path,help='Getrennt aufbewahrter Schlüssel zur Quelle')
    parser.add_argument('--against',type=Path,help='Zweiter Profilordner derselben Zentrale')
    parser.add_argument('--other-archive',type=Path,help='Eine bestimmte .studioarchiv-Datei als Vergleichsstand')
    parser.add_argument('--other-key',type=Path,help='Getrennt aufbewahrter Schlüssel zum Vergleichsstand')
    parser.add_argument('--demo',action='store_true',help='Ausschließlich erfundene Testdaten erzeugen')
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--open',action='store_true',help='Lokale Ansicht für 30 Minuten')
    group.add_argument('--json',action='store_true',help='Bereinigte Kennzahlen und Unterschiede als JSON')
    args=parser.parse_args(values)
    if args.demo and any((args.root,args.archive,args.key,args.against,args.other_archive,args.other_key)):
        parser.error('Die Übung erlaubt keine Ordner oder Dateien.')
    if args.other_key and not (args.against or args.other_archive):
        parser.error('Bitte auch den Vergleichsstand festlegen.')
    left=right=None
    if not args.demo:
        left=transfer.Source(args.root or zentrale318.DEFAULT,args.archive,args.key)
        if args.against or args.other_archive:
            other=args.other_key or (None if args.against else left.key)
            right=transfer.Source(args.against or left.root,args.other_archive,other)
    if args.open:
        with viewer(left,right,demo=args.demo) as srv:
            for sig in (signal.SIGINT,signal.SIGTERM):
                signal.signal(sig,lambda *unused:srv.review.stop.set())
            ensure(webbrowser.open(srv.url),'Browser nicht verfügbar. Textausgabe über --json wählen.')
            print('ShapeMyGym · Übernahmeprüfung geöffnet. Strg+C beendet die Prüfung.',flush=True)
            srv.timeout=.25
            while not srv.review.stop.is_set() and time.monotonic()<srv.review.deadline:
                srv.handle_request()
        return 0
    report=(_sample if args.demo else transfer.check)(left,right)
    code=report['code']
    if args.json:
        print(json.dumps(report,indent=2,ensure_ascii=False))
    elif code in transfer.ERRORS:
        print(code,transfer.ERRORS[code])
    else:
        print('ShapeMyGym · Übernahmeprüfung ·',code)
        print('Quelle',report['beforeAt'],'· Rückspiel',report['afterAt'])
        for site,data in report['sites'].items():
            print(site,'· offen in Cent',data['before']['openCent'],'→',data['after']['openCent'])
            print('   Geänderte Bereiche',', '.join(business.GROUP_LABELS[k] for k in data['records']) or 'keine')
            for k in data['blockers']:print('  ',business.BLOCKER_LABELS[k])
        if not report['partnerJournal']:print('Abweichendes Partnerjournal separat prüfen.')
        print('Keine automatische Übernahme. Einzelheiten mit --json oder --open prüfen.')
    if code in transfer.ERRORS:return 1
    return 0 if code=='MATCH' or args.demo and code=='DIFFERENT' else 3


if __name__=='__main__':
    try:sys.exit(cli())
    except KeyboardInterrupt:sys.exit('Prüfung abgebrochen.')
    except AppError as err:sys.exit(str(err))
    except Exception:sys.exit('Übernahmeprüfung fehlgeschlagen. Programmversion und private Ordner prüfen.')
