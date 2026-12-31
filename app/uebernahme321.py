"""Vergleich geschützter Serverarchive mit einer isolierten Rückspielkopie."""
from contextlib import ExitStack, closing
from dataclasses import dataclass
import errno
import hashlib
from pathlib import Path
import shutil
import sqlite3
import tempfile
import time

from . import abgleich321 as business, archiv320 as files, recovery317 as restore, server_backup as backup
from .alarm316 import private_folder
from .common import SITES, now

ERRORS = {
    'CANCELLED':'Prüfung abgebrochen. Es gibt keine Teilergebnisse.',
    'PROFILE':'Die Bestände gehören nicht zur selben Zentrale. Profilkennung und Herkunft prüfen.',
    'EMPTY':'Für den gewählten Stand fehlt eine Sicherung mit eingerichteter Leitung.',
    'AMBIGUOUS':'Mehrere verschiedene Sicherungen aus derselben Sekunde. Bitte eine Datei gezielt wählen.',
    'KEY':'Schlüssel fehlt oder ist nicht verwendbar. Die zur Sicherung gehörende Datei prüfen.',
    'ARCHIVE':'Sicherung oder Schlüssel unpassend. Die Ablage mit Starter 58 prüfen oder eine Datei gezielt wählen.',
    'CHANGED':'Eine Datei oder die Ablage wurde während der Prüfung geändert. Erneut prüfen.',
    'DATA':'Der Inhalt ist unvollständig oder widersprüchlich. Den Quellbestand prüfen.',
    'SCHEMA':'Die Datenstruktur wird von dieser Version nicht unterstützt.',
    'LIMIT':'Prüfgrenze erreicht. Eine einzelne Sicherung auswählen und deren Größe prüfen.',
    'SPACE':'Zu wenig Speicher für die temporäre Rückspielkopie.',
    'REVOKE':'Die Rückspielkopie hat frühere Berechtigungen nicht vollständig gesperrt.',
    'IO':'Private Serverordner, Dateien und Zugriffsrechte prüfen.',
    'CLOCK':'Eine Archivzeit liegt in der Zukunft. Die Uhren der beteiligten Rechner prüfen.',
    'INTERNAL':'Prüfung unvollständig. Testumgebung und Programmversion überprüfen.',
}
MODES = ('RESTORE', 'PAIR', 'DEMO')


@dataclass(frozen=True)
class Source:
    root: Path
    archive: Path | None = None
    key: Path | None = None

    def __post_init__(self):
        root = Path(self.root).absolute()
        object.__setattr__(self,'root',root)
        object.__setattr__(self,'key',Path(self.key).absolute() if self.key else root/'server.key')
        if self.archive is not None:
            object.__setattr__(self,'archive',Path(self.archive).absolute())

    @property
    def vault(self):
        return self.archive.parent if self.archive is not None else self.root/'sicherungen'


class Problem(Exception):
    pass


def _need(condition,code):
    if not condition:
        raise Problem(code)


def _poll(cancel):
    if cancel is not None and cancel():
        raise Problem('CANCELLED')


def _tag(source,cancel):
    """Eingaben identifizieren. Explizite Wahl ist unabhängig von anderen Archiven."""
    root, key, vault = source.root, source.key, source.vault
    for p in (root, vault, key.parent):
        _need('..' not in p.parts and restore._direct(p),'IO')
        private_folder(p)
    _need(vault.resolve()!=key.parent.resolve(),'KEY')
    profile = restore._identity(root)
    marker = files._identity(root/'profil.id')
    _need(marker[3]==1,'PROFILE')
    try:
        private = backup._input(key,256,'BACKUP_KEY',private=True)
        _need(restore._direct(key) and files._identity(key)[3]==1,'KEY')
        backup._key(key)
    except (OSError,ValueError,backup.BackupError):
        raise Problem('KEY') from None
    if source.archive:
        _need(source.archive.suffix.lower()=='.studioarchiv','ARCHIVE')
        entries={source.archive:files._identity(source.archive)}
    else:
        entries=files._inventory(vault,cancel)
    for path,stat in entries.items():
        _poll(cancel)
        _need(stat[3]==1 and path.is_file() and restore._direct(path),'ARCHIVE')
        _need(0 < stat[4] <= backup._MAX_ARCHIVE,'LIMIT' if stat[4] else 'ARCHIVE')
    _need(entries,'EMPTY')
    return (profile, files._identity(root)[:2], marker, files._identity(vault)[:2],
            files._identity(key), hashlib.sha256(private).digest(), entries)


def _select(source,tag,slot,cancel):
    """Kein stiller Rückfall bei unlesbarer, neuerer oder mehrdeutiger Sicherung."""
    latest, chosen, ambiguous, empty = '',None,False,''
    probe=slot.with_suffix('.probe')
    for path in tag[-1]:
        _poll(cancel)
        digest=restore._materialize(path,probe)
        try:
            with ExitStack() as stage:
                info,(db,_)=backup._read_archive(probe,source.key,stage)
                restore._check_profile(db,tag[0])
                stamp=info['createdAt']
                _need(stamp<=now(),'CLOCK')
                admin=db.execute("SELECT 1 FROM users WHERE role='admin' AND enabled=1 AND demo=0 "
                                 "AND site='*' AND length(password_hash)>0").fetchone()
        finally:
            probe.unlink(missing_ok=True)
        if not admin:
            empty=max(empty,stamp)
        elif stamp>latest:
            latest,chosen,ambiguous=stamp,(path,digest),False
        elif stamp==latest and chosen[1]!=digest:
            ambiguous=True
    _need(chosen and empty<=latest,'EMPTY')
    _need(not ambiguous,'AMBIGUOUS')
    _need(restore._materialize(chosen[0],slot)==chosen[1],'CHANGED')
    return latest


def _same_journal(left,right,cancel):
    # Nachweise zu Besuchen werden beim Rückspiel absichtlich ungültig.
    sql="""SELECT bucket,ident,payload FROM journal
           WHERE bucket NOT IN ('checkins','latest') ORDER BY bucket,ident"""
    a,b=left.execute(sql),right.execute(sql)
    while True:
        _poll(cancel)
        x,y=a.fetchmany(128),b.fetchmany(128)
        if x!=y:return False
        if not x:return True


def _code(sites,journal,earlier):
    if not journal or any(not s['unchanged'] for s in sites.values()):return 'DIFFERENT'
    if earlier or any(s['blockers'] or s['review'] for s in sites.values()):return 'REVIEW'
    return 'MATCH'


def compact(raw):
    """Ausschließlich feste Codes, Zeiten, Zähler und fachlich bereinigte Summen."""
    try:
        if type(raw) is not dict or raw['mode'] not in MODES:return None
        code,mode,at,ms=raw['code'],raw['mode'],raw['at'],raw['durationMs']
        if type(code) is not str or type(mode) is not str or not files._stamp(at) or not files._number(ms):
            return None
        summary=dict(mode=mode,code=code,at=at,durationMs=ms)
        if code in ERRORS:return summary
        a,b=raw['beforeAt'],raw['afterAt']
        if not (files._stamp(a) and files._stamp(b) and max(a,b)<=at):return None
        photos=raw['excludedPhotos']
        if type(photos) is not list or len(photos)!=2 or not all(files._number(n) for n in photos):return None
        journal=raw['partnerJournal']
        if type(journal) is not bool:return None
        if mode=='RESTORE' and (a!=b or photos[0]!=photos[1]):return None
        sites=business.compact(raw['sites'])
        if not sites or set(sites)!=set(SITES) or code!=_code(sites,journal,b<a):return None
        return dict(summary,beforeAt=a,afterAt=b,partnerJournal=journal,excludedPhotos=list(photos),sites=sites)
    except (ValueError,KeyError,TypeError,OverflowError,RecursionError):
        return None


def _check(left,right,cancel):
    sources = (left,right) if right else (left,)
    _poll(cancel)
    tags=[_tag(s,cancel) for s in sources]
    _need(tags[0][0]==tags[-1][0],'PROFILE')
    scratch=files._scratch(left.root,right.root if right else None)
    for src in sources:
        _need(not scratch.is_relative_to(src.vault.resolve()),'IO')
    largest=[max(stat[4] for stat in t[-1].values()) for t in tags]
    _need(shutil.disk_usage(scratch).free >= sum(largest)+largest[-1]+files.MIN_FREE,'SPACE')
    with tempfile.TemporaryDirectory(prefix='.shapemygym-vergleich321-',dir=scratch) as location, ExitStack() as stack:
        work=Path(location)
        private_folder(work)
        slots=[work/f'{n}.studioarchiv' for n in range(len(sources))]
        times=[_select(src,tag,path,cancel) for src,tag,path in zip(sources,tags,slots)]
        _poll(cancel)
        before,(reference,original)=backup._read_archive(slots[0],left.key,stack)
        _need(before['createdAt']==times[0],'CHANGED')
        dst=work/'Probe'
        after=backup.restore_backup(slots[-1],dst,sources[-1].key)
        _need(after['createdAt']==times[-1],'CHANGED')
        restore._offline(dst,tags[0][0])
        _poll(cancel)
        def read(name):
            db=stack.enter_context(closing(sqlite3.connect((dst/name).as_uri()+'?mode=ro',uri=True)))
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA temp_store=MEMORY")
            return db
        restored,external=read('manager.sqlite3'),read('partner.sqlite3')
        for db in (reference,original,restored,external):db.execute("PRAGMA query_only=ON")
        journal=_same_journal(original,external,cancel)
        sites=business.compare(reference,restored,cancel=cancel)
        _poll(cancel)
        for src,tag in zip(sources,tags):
            try:
                current=_tag(src,cancel)
            except (OSError,Problem,ValueError,restore.Problem,backup.BackupError,files._Stop):
                _poll(cancel)
                raise Problem('CHANGED') from None
            _need(current==tag,'CHANGED')
        _need(max(times)<=now(),'CLOCK')
        return dict(code=_code(sites,journal,times[-1]<times[0]),sites=sites,
                    partnerJournal=journal,beforeAt=times[0],afterAt=times[-1],
                    excludedPhotos=[before['photosExcluded'],after['photosExcluded']])


def check(left,right=None,*,cancel=None,demo=False):
    start=time.monotonic()
    mode='DEMO' if demo else ('PAIR' if right else 'RESTORE')
    try:
        raw=_check(left,right,cancel)
        _poll(cancel)
    except (Problem,files._Stop) as exc:
        raw=dict(code=str(exc))
    except business.ComparisonError as exc:
        raw=dict(code=exc.code)
    except (backup.BackupError,restore.Problem) as exc:
        raw=dict(code={'BACKUP_KEY':'KEY','BACKUP_PROFILE':'PROFILE','BACKUP_INVALID':'ARCHIVE',
                       'BACKUP_REVOKE':'REVOKE','BACKUP_LIMIT':'LIMIT'}.get(exc.code,'IO'))
    except OSError as exc:
        raw=dict(code='SPACE' if exc.errno==errno.ENOSPC else 'IO')
    except (sqlite3.Error,ValueError,OverflowError,RuntimeError,TypeError,KeyError):
        raw=dict(code='IO')
    stamp=dict(mode=mode,at=now(),durationMs=int((time.monotonic()-start)*1000))
    return compact(dict(stamp,**raw)) or dict(stamp,code='INTERNAL')
