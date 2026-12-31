"""Aufbewahrungsvorschau für verschlüsselte ShapeMyGym-Sicherungen.

Liest Originale und Zweitziel. Nur ein privater temporärer Prüfbestand wird
beschrieben. Das Ergebnis enthält weder Dateinamen noch Profilkennungen.
"""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import tempfile
import time

from . import archiv317 as mirror, recovery317 as restore, server_backup as backup
from .alarm316 import private_file, private_folder
from .common import TZ, now

CODES = ('OK', 'LOCAL', 'LIMITED', 'REJECTED', 'EMPTY', 'TARGET', 'SPACE',
         'CHANGED', 'CANCELLED', 'LIMIT', 'KEY', 'IO')
LIMIT = restore.LIMIT
MIN_FREE = mirror.MIN_FREE
_SAFE = 2**53 - 1
_KEYS = ('files', 'bytes', 'valid', 'duplicates', 'empty', 'rejected', 'failedStarts',
         'standalone', 'tested', 'protected', 'review', 'reviewBytes', 'freeBytes')
_AMOUNTS = ('missingBytes', 'requiredBytes', 'shortfallBytes')
_BAD = (OSError, ValueError, RuntimeError, sqlite3.Error, backup.BackupError, restore.Problem)


class _Stop(Exception):
    pass


def _check(condition, code):
    if not condition:
        raise _Stop(code)


def _poll(cancel):
    if cancel is not None and cancel():
        raise _Stop('CANCELLED')


def _number(n):
    return type(n) is int and 0 <= n <= _SAFE


def _stamp(value):
    return (type(value) is str and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', value)
            and datetime.fromisoformat(value).utcoffset() == timedelta(0))


def _blank():
    return dict(**dict.fromkeys(_KEYS, 0), latest=None, older=None)


def _safe_side(data, at):
    if type(data) is not dict or not all(_number(data[k]) for k in _KEYS):
        return None
    if not (data['files'] == data['valid'] + data['empty'] + data['duplicates'] + data['rejected']
            == data['protected'] + data['review'] <= LIMIT
            and data['standalone'] <= data['valid']
            and data['tested'] + data['failedStarts'] <= data['valid']
            and data['review'] <= data['valid'] and data['reviewBytes'] <= data['bytes']
            and bool(data['review']) == bool(data['reviewBytes'])):
        return None
    latest, older = data['latest'], data['older']
    if latest is not None and not (_stamp(latest) and latest <= at):
        return None
    if older is not None and not (latest and _stamp(older) and older < latest and data['tested'] >= 2):
        return None
    if bool(latest) != bool(data['tested']):
        return None
    return {k: data[k] for k in _blank()}


def compact(report):
    """Erlaubte öffentliche Summen für das lokale Fenster. Keine Freitexte übernehmen."""
    try:
        if type(report) is not dict:
            return None
        code, at = report['code'], report['at']
        same = report['sameDevice']
        if (type(code) is not str or code not in CODES or report['ok'] is not (code in ('OK','LOCAL'))
                or not _stamp(at) or not _number(report['durationMs'])
                or not all(_number(report[k]) for k in _AMOUNTS)
                or (same is not None and type(same) is not bool)):
            return None
        source = _safe_side(report['source'], at)
        target = _safe_side(report['target'], at) if report['target'] is not None else None
        if not source or (target is None) != (report['target'] is None):
            return None
        if target is None:
            if same is not None or any(report[k] for k in _AMOUNTS) or code == 'OK':
                return None
        elif (same is None or code == 'LOCAL' or report['requiredBytes'] != report['missingBytes'] + MIN_FREE
              or report['shortfallBytes'] != max(0, report['requiredBytes'] - target['freeBytes'])):
            return None
        for side in (source, target):
            if side and ((not report['ok'] and side['review']) or
                         (report['ok'] and (not side['older'] or side['rejected'] or side['failedStarts']))):
                return None
        if report['ok'] and (report['missingBytes'] or report['shortfallBytes']):
            return None
        return dict(ok=report['ok'], code=code, at=at, durationMs=report['durationMs'],
                    sameDevice=same, source=source, target=target,
                    **{k:report[k] for k in _AMOUNTS})
    except (ValueError, KeyError, TypeError, OverflowError):
        return None


def bucket(stamp, at):
    """Zeitfenster für einen geprüften UTC-Zeitpunkt, jeweils inklusive Obergrenze."""
    if stamp.tzinfo is None or at.tzinfo is None:
        raise ValueError('UTC-Zeiten angeben.')
    elapsed = at.astimezone(timezone.utc) - stamp.astimezone(timezone.utc)
    if elapsed < timedelta():
        raise ValueError('Archiv liegt in der Zukunft.')
    if elapsed <= timedelta(hours=24):
        return ('recent', stamp.astimezone(timezone.utc))
    day = stamp.astimezone(TZ).date()
    age = (at.astimezone(TZ).date() - day).days
    if age <= 30:
        return ('day', day)
    if age <= 84:
        return ('week', day.isocalendar()[:2])
    return ('old',)


def _identity(path):
    s = path.lstat()
    return s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def _seal(root, target):
    """Verzeichnisidentitäten, Schlüssel und Zielmarken über den gesamten Lauf binden."""
    source = root / 'sicherungen'
    _check(restore._direct(root) and restore._direct(source), 'IO')
    private_folder(source)
    profile = restore._identity(root)
    _check((root/'profil.id').lstat().st_nlink == 1, 'IO')
    key = root / 'server.key'
    try:
        _check(restore._direct(key) and key.lstat().st_nlink == 1, 'KEY')
        key_tag = hashlib.sha256(backup._input(key, 256, 'BACKUP_KEY', private=True)).digest()
    except _BAD:
        raise _Stop('KEY') from None
    binding = None
    if target is not None:
        try:
            mirror.folders(root, target)
            mirror.check_binding(root, target)
            binding = (_identity(target)[:2], _identity(target/mirror.TAG), private_file(target/mirror.TAG,64))
        except _BAD:
            raise _Stop('TARGET') from None
    marker = root / mirror.TAG
    if marker.is_symlink():
        raise _Stop('TARGET')
    return (profile, _identity(root)[:2], _identity(source)[:2], _identity(key), key_tag,
            _identity(marker) if marker.exists() else None, binding)


def _inventory(folder, cancel):
    entries = {}
    for p in folder.iterdir():
        _poll(cancel)
        if p.name.startswith('.shapemygym-') and p.suffix.lower() == '.part':
            raise _Stop('CHANGED')
        if p.suffix.lower() == '.studioarchiv':
            _check(len(entries) < LIMIT, 'LIMIT')
            entries[p] = _identity(p)
    return entries


def _scratch(root, target):
    # Die Testdatenbanken dürfen weder im Profil noch auf dem Spiegel angelegt werden.
    protected = [p.resolve() for p in (root, target) if p is not None]
    for name in ('TMPDIR', 'TEMP', 'TMP'):
        if os.environ.get(name):
            base = Path(os.environ[name]).resolve()
            _check(not any(base.is_relative_to(p) for p in protected), 'IO')
    base = Path(tempfile.gettempdir()).resolve()
    _check(not any(base.is_relative_to(p) for p in protected), 'IO')
    return base


def _read_side(folder, entries, key, profile, at, work, cancel, mirrored):
    """Prüft jedes Exemplar. Gleiche verschlüsselte Bytes zählen nur einmal."""
    result = _blank()
    result['files'] = len(entries)
    records, unique, fingerprints = [], {}, {}
    image = work/'probe.studioarchiv'
    for path, meta in sorted(entries.items()):
        _poll(cancel)
        size = meta[4]
        result['bytes'] += size
        _check(_number(result['bytes']), 'LIMIT')
        record = dict(bytes=size, createdAt=None, reason='invalid', tested=False)
        records.append(record)
        try:
            if (not stat.S_ISREG(meta[2]) or meta[3] != 1 or not 0 < size <= backup._MAX_ARCHIVE
                    or not restore._direct(path)):
                result['rejected'] += 1
                continue
            _check(shutil.disk_usage(work).free >= size + MIN_FREE, 'SPACE')
            digest = restore._materialize(path, image)
            fingerprints[path] = digest
            _check(_identity(path) == meta, 'CHANGED')
            if mirrored and path.name != 'Stand-' + digest.hex() + '.studioarchiv':
                record['reason'] = 'name'
                result['rejected'] += 1
                continue
            if digest in unique:
                record.update(reason='duplicate', createdAt=unique[digest][1]['createdAt'])
                result['duplicates'] += 1
                continue
            stamp, admin = restore._inspect(image, key, profile)
            if not _stamp(stamp) or stamp > at:
                result['rejected'] += 1
                continue
            record['createdAt'] = stamp
            if not admin:
                record['reason'] = 'empty'
                result['empty'] += 1
                continue
            record['reason'] = 'keep'
            unique[digest] = (path, record)
        except (backup.BackupError, restore.Problem) as e:
            if e.code not in ('BACKUP_INVALID','BACKUP_PROFILE','BACKUP_EMPTY'):
                raise
            result['rejected'] += 1
        finally:
            image.unlink(missing_ok=True)
    result['valid'] = len(unique)
    return dict(info=result, records=records, unique=unique, fingerprints=fingerprints, folder=folder)


def _trial(path, digest, key, profile, work, cancel):
    """Einen einzelnen Stand tatsächlich starten, ausschließlich über eine Wegwerfkopie."""
    _poll(cancel)
    _check(shutil.disk_usage(work).free >= 3 * path.lstat().st_size + MIN_FREE, 'SPACE')
    with tempfile.TemporaryDirectory(dir=work) as name:
        base = Path(name)
        image = base/'probe.studioarchiv'
        _check(restore._materialize(path, image) == digest, 'CHANGED')
        _poll(cancel)
        try:
            backup.restore_backup(image, base/'bestand', key)
            restore._offline(base/'bestand', profile)
            _poll(cancel)
            restore._start(base, profile)
        except (restore.Problem, backup.BackupError) as e:
            if e.code in ('BACKUP_START', 'BACKUP_INVALID', 'BACKUP_PROFILE', 'BACKUP_EMPTY', 'BACKUP_REVOKE'):
                return False
            raise
        _poll(cancel)
        return True


def _plan(side, peer, at, trial):
    """Die ersten zwei startfähigen Zeitpunkte und die Kalenderauswahl schützen.

    Bei mehreren Dateien für dieselbe Sekunde bleibt die gesamte Gruppe
    erhalten. Ein Fehlstart verbraucht keinen Platz in einer Auswahlgruppe.
    """
    info = side['info']
    by_time = defaultdict(list)
    for digest, (path, record) in side['unique'].items():
        by_time[record['createdAt']].append((digest, path, record))
    active = set()
    points = []
    for stamp in sorted(by_time, reverse=True):
        group = bucket(datetime.fromisoformat(stamp), at)
        kind = group[0]
        need_point = len(points) < 2
        select = kind in ('day','week') and group not in active
        succeeded = False
        for digest, path, record in by_time[stamp]:
            if peer is None or digest not in peer['unique']:
                info['standalone'] += 1
            if need_point or select:
                if not trial(path,digest):
                    record['reason'] = 'failed'
                    info['failedStarts'] += 1
                    continue
                record['tested'] = True
                info['tested'] += 1
                succeeded = True
            if need_point:
                record['reason'] = 'recovery'
            elif kind == 'recent' or select:
                record['reason'] = kind
            elif peer is None or digest not in peer['unique']:
                record['reason'] = 'single'
            else:
                record['reason'] = 'review'
        if succeeded:
            points.append(stamp)
            active.add(group)
    info['latest'] = points[0] if points else None
    info['older'] = points[1] if len(points) > 1 else None
    info['protected'] = info['files']


def _recheck(root, target, seal, sides, entries, cancel):
    try:
        for side, initial in zip(sides, entries):
            _poll(cancel)
            for path, old in side['fingerprints'].items():
                _poll(cancel)
                _check(_identity(path) == initial[path], 'CHANGED')
                current = backup._input(path, backup._MAX_ARCHIVE, 'BACKUP_INVALID')
                _check(hashlib.sha256(current).digest() == old, 'CHANGED')
                del current
            side['info']['freeBytes'] = shutil.disk_usage(side['folder']).free
            _check(_number(side['info']['freeBytes']), 'LIMIT')
        # Auch eine Änderung auf der Quelle während der Prüfung des Zweitziels erkennen.
        for side, initial in zip(sides, entries):
            _check(_inventory(side['folder'],cancel) == initial, 'CHANGED')
        _check(seal == _seal(root, target), 'CHANGED')
    except _BAD:
        raise _Stop('CHANGED') from None


def _result(sides, bound, missing, shortfall):
    source = sides[0]['info']
    if any(side['info']['rejected'] or side['info']['failedStarts'] for side in sides):
        return 'REJECTED'
    if shortfall:
        return 'SPACE'
    if not source['latest']:
        return 'EMPTY'
    if missing or (len(sides) == 1 and bound):
        return 'LIMITED'
    for side in sides:
        if not side['info']['older']:
            return 'LIMITED'
        if any(r['reason']=='empty' and r['createdAt'] >= side['info']['latest'] for r in side['records']):
            return 'LIMITED'
    return 'OK' if len(sides) == 2 else 'LOCAL'


def _preview(root, target, at, cancel):
    _poll(cancel)
    root = Path(root).absolute()
    target = Path(target).absolute() if target is not None else None
    key = root/'server.key'
    seal = _seal(root, target)
    backup.check_key(key)
    folders = [root/'sicherungen'] + ([target] if target is not None else [])
    inventories = [_inventory(folder,cancel) for folder in folders]
    with tempfile.TemporaryDirectory(prefix='.shapemygym-archiv320-', dir=_scratch(root,target)) as tmp:
        work = Path(tmp)
        sides = [_read_side(folder, entries, key, seal[0], at, work, cancel, folder==target)
                 for folder, entries in zip(folders,inventories)]
        source = sides[0]
        mirror_side = sides[1] if target is not None else None
        def trial(path, digest):
            return _trial(path, digest, key, seal[0], work, cancel)
        _plan(source, mirror_side, datetime.fromisoformat(at), trial)
        if mirror_side is not None:
            _plan(mirror_side, source, datetime.fromisoformat(at), trial)
            # Einen Rückspielpunkt immer auf beiden Medien gemeinsam schützen.
            for digest in source['unique'].keys() & mirror_side['unique'].keys():
                pair = [s['unique'][digest][1] for s in sides]
                if any(r['reason'] != 'review' for r in pair):
                    for r in pair:
                        if r['reason'] == 'review':
                            r['reason'] = 'linked'
    _poll(cancel)
    _recheck(root, target, seal, sides, inventories, cancel)
    missing = needed = shortage = 0
    same = None
    if mirror_side is not None:
        same = seal[2][0] == seal[6][0][0]
        missing = sum(r['bytes'] for digest, (_, r) in source['unique'].items()
                      if digest not in mirror_side['unique'])
        needed = missing + MIN_FREE
        shortage = max(0, needed - mirror_side['info']['freeBytes'])
    code = _result(sides, seal[5] is not None, missing, shortage)
    ok = code in ('OK','LOCAL')
    details = {}
    for side, label in zip(sides, ('source','target')):
        info = side['info']
        for r in side['records']:
            if r['reason'] == 'review':
                if ok:
                    info['review'] += 1
                    info['reviewBytes'] += r['bytes']
                    info['protected'] -= 1
                else:
                    r['reason'] = 'blocked'
        details[label] = sorted(side['records'], key=lambda r:r['createdAt'] or '', reverse=True)
    _poll(cancel)
    return dict(ok=ok, code=code, at=at, source=source['info'],
                target=mirror_side['info'] if mirror_side else None, sameDevice=same,
                missingBytes=missing, requiredBytes=needed, shortfallBytes=shortage, details=details)


def preview(root, target=None, *, cancel=None):
    """Abbruch über eine parameterlose Funktion, z. B. threading.Event().is_set."""
    start = time.monotonic()
    at = now()
    try:
        result = _preview(root, target, at, cancel)
        result['durationMs'] = int((time.monotonic() - start) * 1000)
        if compact(result) is not None:
            return result
        code = 'IO'
    except _Stop as exc:
        code = str(exc) if str(exc) in CODES else 'IO'
    except KeyboardInterrupt:
        code = 'CANCELLED'
    except backup.BackupError as exc:
        code = {'BACKUP_KEY':'KEY','BACKUP_LIMIT':'LIMIT'}.get(exc.code, 'IO')
    except (_BAD + (TypeError, OverflowError, MemoryError)):
        code = 'IO'
    # Bei Abbruch keine Teilzahlen als vollständigen Bestand darstellen.
    return dict(ok=False, code=code, at=at, durationMs=int((time.monotonic()-start)*1000),
                source=_blank(), target=None, sameDevice=None,
                missingBytes=0, requiredBytes=0, shortfallBytes=0, details={})
