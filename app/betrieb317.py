"""Kleine Statusberichte für die lokale Studioleitung. Keine Archivarbeit im Webaufruf."""
from datetime import datetime, timezone
import time
from . import archiv317, aufsicht317, monitor317, recovery317
from .alarm316 import private_file
from .common import ensure, strict_json

SIGNAL='betrieb317.json'


def state(root):
    try:
        v=strict_json(private_file(root/SIGNAL))
        ensure(type(v) is dict and type(v['stamp']) is int and 0<=time.time()-v['stamp']<16)
        ensure(type(v['mirror']) is bool and type(v['port']) is int and 0<=v['port']<=65535)
        ensure(v['task'] in ('idle','restore','copy','failure','waiting'))
        return dict(active=True,mirror=v['mirror'],port=v['port'],task=v['task'])
    except (ValueError,OSError,KeyError,TypeError):
        return dict(active=False,mirror=False,port=0,task='failure')


def fresh(value,limit):
    try:
        checked=datetime.fromisoformat(value.replace('Z','+00:00'))
        age=(datetime.now(timezone.utc)-checked).total_seconds()
        return 0<=age<=limit
    except (ValueError,TypeError,AttributeError,OverflowError):return False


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
    data['copyDue']=((root/archiv317.TAG).exists() and not data['mirror'])
    for k in ('rehearsal','archive'):
        if data[k]:data[k]['fresh']=fresh(data[k]['at'],4500)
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
    if not s['mirror'] and (root/archiv317.TAG).exists():return True
    reports=[(root/recovery317.REPORT,recovery317.status(root))]
    if s['mirror']:reports.append((root/archiv317.INFO,archiv317.status(root)))
    for path,report in reports:
        if not report:
            # Beim ersten Start ist erst nach der ersten Probe ein Bericht zu erwarten.
            if path.exists() or path.is_symlink() or (s['task']=='idle' and (root/'sicherung.aktiv').is_file()):
                return True
            continue
        if not fresh(report['at'],4500):return True
        if report['code'] not in ('BACKUP_EMPTY','EMPTY'):
            if not report['ok'] or report.get('fallback'):return True
    return False
