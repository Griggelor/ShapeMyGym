"""Kleine Statusberichte für die lokale Studioleitung. Keine Archivarbeit im Webaufruf."""
from datetime import datetime, timezone
import time
from . import archiv317, aufsicht317, monitor317, recovery317
from .alarm316 import private_file
from .server_backup import DEFAULT_INTERVAL
from .common import ensure, strict_json

SIGNAL='betrieb317.json'
REPORT_LIMIT=75*60
# Im beaufsichtigten Verbund gilt das Standardintervall. Für eine laufende
# Prüfung und die folgende Kopie bleibt ein zusätzliches Intervall.
DATA_LIMIT=2*DEFAULT_INTERVAL


def capacity(count, free):
    """Prognose nach Dateizahl. Frei verfügbarer Speicher wird separat gemeldet."""
    if type(count) is not int or count < 0:
        return None
    limit = recovery317.LIMIT
    state = ("blocked" if count>limit else "full" if count==limit else
             "warning" if 10*count >= 9*limit else "normal")
    return dict(count=count,limit=limit,state=state,seconds=max(0,limit-count)*DEFAULT_INTERVAL,
                freeMiB=free if type(free) is int and free>=0 else None)


def state(root):
    try:
        v=strict_json(private_file(root/SIGNAL))
        ensure(type(v) is dict and type(v['stamp']) is int and 0<=time.time()-v['stamp']<16)
        ensure(type(v['mirror']) is bool and type(v['port']) is int and 0<=v['port']<=65535)
        ensure(v['task'] in ('idle','restore','copy','failure','waiting'))
        return dict(active=True,mirror=v['mirror'],port=v['port'],task=v['task'],
                    initial=v.get('initial') is True,
                    sourceCapacity=capacity(v.get('archives'),v.get('freeMiB')))
    except (ValueError,OSError,KeyError,TypeError):
        return dict(active=False,mirror=False,port=0,task='failure')


def fresh(value,limit):
    try:
        checked=datetime.fromisoformat(value.replace('Z','+00:00'))
        age=(datetime.now(timezone.utc)-checked).total_seconds()
        return 0<=age<=limit
    except (ValueError,TypeError,AttributeError,OverflowError):return False


def freshness(report):
    stamp=report.get('createdAt',report.get('latest'))
    return fresh(report['at'],REPORT_LIMIT),fresh(stamp,DATA_LIMIT)


def overview(root):
    from .zentrale318 import redacted
    from .anlauf320 import report
    data=state(root)
    data["center"]=redacted(root)
    data["startup"]=report(root)
    data['watch']=aufsicht317.status(root)
    data['monitor']=monitor317.status(root)
    data['rehearsal']=recovery317.status(root)
    data['archive']=archiv317.status(root) if data['mirror'] else None
    mirror=data['archive'] or {}
    data['mirrorCapacity']=capacity(mirror.get('targetCount'),mirror.get('freeMiB'))
    data['copyDue']=((root/archiv317.TAG).exists() and not data['mirror'])
    for k in ('rehearsal','archive'):
        if data[k]:
            report_current,data_current=freshness(data[k])
            empty=data[k]['code'] in ('BACKUP_EMPTY','EMPTY')
            usable=data_current if data[k]['ok'] else not empty or data.get('initial',False)
            data[k].update(reportFresh=report_current,dataFresh=data_current,
                           fresh=report_current and usable)
    return data


def maintenance_fault(root):
    """Störungen im Prüfverbund weitergeben, ohne dem Prüfgerät Details zu nennen."""
    from .zentrale318 import redacted
    if not (root/SIGNAL).exists():
        from .anlauf320 import expected
        return expected(root) or (root/SIGNAL).is_symlink()
    center=redacted(root)
    if center and (not center['active'] or center['daysLeft']==0 and center['due']):return True
    s=state(root)
    if not s['active'] or s['task']=='failure':return True
    if (s.get('sourceCapacity') or {}).get('state')=='blocked':return True
    if not s['mirror'] and (root/archiv317.TAG).exists():return True
    reports=[(root/recovery317.REPORT,recovery317.status(root))]
    if s['mirror']:reports.append((root/archiv317.INFO,archiv317.status(root)))
    for path,report in reports:
        if not report:
            # Beim ersten Start ist erst nach der ersten Probe ein Bericht zu erwarten.
            if path.exists() or path.is_symlink() or (s['task']=='idle' and (root/'sicherung.aktiv').is_file()):
                return True
            continue
        if report.get('targetCount',0)>recovery317.LIMIT:return True
        report_current,data_current=freshness(report)
        if not report_current:return True
        if report['code'] in ('BACKUP_EMPTY','EMPTY'):
            if not s['initial'] or any(r and r['ok'] for _,r in reports):return True
        elif not data_current or not report['ok'] or report.get('fallback'):return True
    return False
