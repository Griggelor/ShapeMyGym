"""Lokaler, koordinierter Wechsel der zwei TLS-Profilsätze bei gestoppten Diensten."""
from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import shutil
import ssl
import tempfile
import time

from .alarm316 import private_file, private_folder
from .archiv317 import write_report
from .betriebsschutz331 import private_directory
from .common import AppError, ensure, strict_json
from .team316 import context, fingerprint
from .netz318 import check_peer
from restore import lock_database
from scripts.teamprofil316 import create

SETS = {'Teamprofile': 2, 'Pruefprofile': 1}
ACTIVE = 'zertifikate318.json'
JOURNAL = 'wechsel318.json'
DAY = 86400
ERROR = 'Zertifikatssätze, Rechte und Wechselprotokoll prüfen. Originale geschützt aufbewahren.'


def _check(condition):
    ensure(condition, ERROR, code='CERT_PROFILE')


def _direct(path):
    _check(not path.is_symlink() and not getattr(path, 'is_junction', lambda: False)())
    return path.exists()


def _root(path):
    path = Path(path).absolute()
    for part in (path, *path.parents):
        _direct(part)
    if path.exists():
        private_folder(path)
    return path


def _sync(path):
    if os.name == 'nt':
        return
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write(path, data):
    write_report(path, data)
    _sync(path.parent)


def _digest(folder, count, flush=False):
    """Genau die vorgesehenen Profile einschließen, keine unbeabsichtigten Zusatzdateien."""
    _check(_direct(folder))
    private_folder(folder)
    labels = ['Server'] + [f'Team-{i:02}' for i in range(1, count+1)]
    _check({p.name for p in folder.iterdir()} == set(labels))
    digest = hashlib.sha256()
    for label in labels:
        sub = folder / label
        _check(_direct(sub))
        private_folder(sub)
        names = ('station.key', 'ca.crt', 'station.crt',
                 'geraete.json' if label == 'Server' else 'Kennung.txt')
        _check({p.name for p in sub.iterdir()} == set(names))
        for name in names:
            path = sub / name
            _check(_direct(path) and path.is_file() and path.stat().st_nlink == 1)
            if os.name != 'nt':
                mask = 0o077 if name == 'station.key' else 0o022
                _check(path.stat().st_uid == os.geteuid() and not path.stat().st_mode & mask)
            with path.open('rb') as stream:
                raw = stream.read(65537)
                _check(0 < len(raw) <= 65536)
                digest.update(hashlib.sha256(raw).digest())
                if flush and os.name != 'nt':
                    os.fsync(stream.fileno())
        if flush:
            _sync(sub)
    if flush:
        _sync(folder)
    return digest.hexdigest()


def _expires(server, client, ca):
    """Gegenseitige TLS-Prüfung aller Rollen im Speicher. Kein Netzwerkzugriff."""
    ci, co, si, so = (ssl.MemoryBIO() for _ in range(4))
    a = client.wrap_bio(ci, co, server_hostname='127.0.0.1')
    b = server.wrap_bio(si, so, server_side=True)
    for _ in range(12):
        done = True
        for peer, send, receive in ((a, co, si), (b, so, ci)):
            try:
                peer.do_handshake()
            except ssl.SSLWantReadError:
                done = False
            if send.pending:
                receive.write(send.read())
        if done:
            check_peer(a)
            check_peer(b)
            # Eine Systemlaufzeit kann weitere lokale Vertrauensanker enthalten.
            # Für die Frist zählt ausschließlich die CA des vorliegenden Profils.
            anchors = [cert for raw, cert in zip(client.get_ca_certs(binary_form=True),
                                                client.get_ca_certs(), strict=True)
                       if hashlib.sha256(raw).hexdigest() == ca]
            _check(len(anchors) == 1 and a.version() == b.version() == 'TLSv1.3')
            return min(ssl.cert_time_to_seconds(cert['notAfter'])
                       for cert in (*anchors, a.getpeercert(), b.getpeercert()))
    raise AppError(ERROR)


def _record(folder, count, known=None, flush=False):
    digest = _digest(folder, count, flush)
    server = folder / 'Server'
    ca = fingerprint(server / 'ca.crt')
    if known is not None:
        _check(known['digest'] == digest and known['ca'] == ca)

    tls = context(server, True)
    catalog, expiries = [], []
    for i in range(1, count+1):
        label = f'Team-{i:02}'
        device = folder / label
        fp = fingerprint(device / 'station.crt')
        _check(fingerprint(device / 'ca.crt') == ca)
        _check((device / 'Kennung.txt').read_text('ascii').strip() == fp)
        catalog.append(dict(label=label, device=fp))
        try:
            expiries.append(_expires(tls, context(device, False), ca))
        except ssl.SSLCertVerificationError as error:
            # Nur die bereits geprüften, unveränderten Dateien bei echtem Ablauf erneuern.
            # Die TLS-Verbindung selbst bleibt abgewiesen.
            if getattr(error, 'verify_code', None) == 10 and known and known['expires'] <= time.time():
                return known
            raise
    _check(strict_json((server / 'geraete.json').read_bytes()) == catalog)
    _check(len({r['device'] for r in catalog}) == count)
    result = dict(ca=ca, digest=digest, expires=min(expiries))
    _check(known is None or known == result)
    return result


def _validate(records):
    _check(type(records) is dict and records.keys() == SETS.keys())
    for item in records.values():
        _check(type(item) is dict and set(item) == {'ca', 'digest', 'expires'})
        for key in ('ca', 'digest'):
            _check(type(item[key]) is str and re.fullmatch('[a-f0-9]{64}', item[key]))
        _check(type(item['expires']) is int and 0 < item['expires'] < 2**34)
    _check(len({v['ca'] for v in records.values()}) == len(SETS))
    return records


def _marker(root):
    if not _direct(root / ACTIVE):
        return None
    data = strict_json(private_file(root / ACTIVE, 4096))
    _check(type(data) is dict and data.keys() in ({'active', 'previous'}, {'active', 'previous', 'change'}))
    if 'change' in data:
        change=data['change']
        _check(type(change) is dict and change.keys()=={'id','created','until'} and
               type(change['id']) is str and re.fullmatch('[a-f0-9]{24}',change['id']) and
               type(change['created']) is int and type(change['until']) is int and
               0<change['created']<change['until']<=change['created']+72*3600)
    if data['previous'] is not None:
        _validate(data['previous'])
    return _validate(data['active'])


def _read(root, *, flush=False):
    known = _marker(root)
    if known is None:
        # Der Einrichtungsdialog schreibt die Konfiguration erst nach beiden TLS-Profilen.
        # Ein fehlender Prüfstand im eingerichteten Profil verlangt eine manuelle Prüfung.
        _check(not _direct(root / 'zentrale318.json'))
        if not any(_direct(root / name) for name in SETS):
            return None
    return _validate({name: _record(root / name, count, known and known[name], flush)
                      for name, count in SETS.items()})


def _summary(records=None, threshold=3, *, state='new', changed=False):
    result = dict(state=state, due=False, expiresAt=None, daysLeft=None,
                  teamExpiresAt=None, monitorExpiresAt=None, generation=None, changed=changed)
    if records:
        def utc(stamp):
            return datetime.fromtimestamp(stamp, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        team, monitor = (records[name] for name in SETS)
        earliest = min(team['expires'], monitor['expires'])
        remaining = earliest - time.time()
        due = remaining <= threshold * DAY
        generation = hashlib.sha256((team['ca'] + monitor['ca']).encode('ascii')).hexdigest()[:16]
        result.update(state='due' if due else 'ready', due=due, expiresAt=utc(earliest),
                      daysLeft=max(0, int(remaining // DAY)), teamExpiresAt=utc(team['expires']),
                      monitorExpiresAt=utc(monitor['expires']), generation=generation)
    return result


def inspect_profiles(root, threshold=3):
    """Lesende Auskunft, ohne Schlüssel, Verzeichnisse oder vollständige Gerätekennungen."""
    try:
        root = _root(root)
        _check(type(threshold) is int and 0 <= threshold <= 30)
        if _direct(root / JOURNAL):
            return _summary(state='recovery')
        result=_summary(_read(root), threshold)
        if _direct(root/'vormerkung320.json'):result['prepared']=True
        return result
    except Exception:
        return _summary(state='invalid')


def _rename(source, dest):
    _check(not _direct(dest))
    source.rename(dest)
    _sync(source.parent)
    _sync(dest.parent)


def _finish(root, plan):
    """Die vorbereitete Generation aus dem Journal fertigstellen, niemals Sätze mischen."""
    _check(type(plan) is dict and set(plan) == {'stage', 'old', 'new'})
    _check(type(plan['stage']) is str and re.fullmatch(r'\.(?:wechsel318-[a-z0-9_]{8}|vorgemerkt320-[a-f0-9]{24})', plan['stage']))
    stage = root / plan['stage']
    staged = _direct(stage)
    if staged:
        private_folder(stage)
    old, new = plan['old'], plan['new']
    prepared=plan['stage'].startswith('.vorgemerkt320-')
    if prepared:
        from .wechsel320 import _pending
        pending=_pending(root)
        _check(pending and pending['id']==plan['stage'].split('-')[1] and
               pending['old']==old and pending['new']==new and new)
    if old is not None:
        _validate(old)
    current = _marker(root)
    if new is not None:
        _validate(new)
        _check(current in (old, new))
        if current != new:
            _check(staged)
            # Vor dem ersten Umbenennen müssen beide Generationen noch vollständig vorliegen.
            actions = []
            for name, count in SETS.items():
                live, before, after = root / name, stage / ('alt-' + name), stage / name
                if _direct(after):
                    _check(_digest(after, count) == new[name]['digest'])
                    if _direct(live):
                        _check(old and not _direct(before) and _digest(live, count) == old[name]['digest'])
                        actions.append((live, before))
                    elif old:
                        _check(_digest(before, count) == old[name]['digest'])
                    actions.append((after, live))
                else:
                    _check(_digest(live, count) == new[name]['digest'])
                    if old:
                        _check(_digest(before, count) == old[name]['digest'])
            for source, dest in actions:
                _rename(source, dest)
            record=dict(active=new,previous=old)
            if prepared:
                record['change']={k:pending[k] for k in ('id','created','until')}
            _write(root / ACTIVE, record)
        _check(_read(root) == new)
    else:
        _check(current == old)
        _check(_read(root) == old)
    if staged:
        shutil.rmtree(stage)
    (root / JOURNAL).unlink()
    _sync(root)
    return new is not None


def _exchange(root, old, days):
    stage = Path(tempfile.mkdtemp(dir=root, prefix='.wechsel318-'))
    plan = dict(stage=stage.name, old=old, new=None)
    _write(root / JOURNAL, plan)
    try:
        for name, count in SETS.items():
            dest = stage / name
            create(dest, number=count, days=days)
            if os.name != 'nt':
                dest.chmod(0o700)
        new = _read(stage, flush=True)
        _check(new and all(row['expires'] > time.time() for row in new.values()))
        if old:
            _check(not {x['ca'] for x in old.values()} & {x['ca'] for x in new.values()})
        _sync(stage)
    except Exception:
        _finish(root, plan)
        raise
    plan['new'] = new
    _write(root / JOURNAL, plan)
    return _finish(root, plan)


def ensure_profiles(root, *, force=False, days=14, threshold=3, resume=False, confirm=None):
    """Nur ohne laufenden Verbund, Manager oder Prüfdienst aufrufen."""
    try:
        _check(type(resume) is bool and int(resume)+int(force is True)+int(confirm is not None)<=1)
        _check(type(force) is bool and type(days) is int and 1 <= days <= 30)
        _check(type(threshold) is int and 0 <= threshold < days)
        root = _root(root)
        _check(not (resume or confirm is not None) or root.is_dir())
        private_directory(root)
        private_folder(root)
        with ExitStack() as locks:
            for name in ('austausch318', 'betrieb', 'bestand', 'pruefdienst317.json'):
                _direct(root / name)
                _direct(root / (name + '.run'))
                locks.enter_context(lock_database(root / name))
            changed = False
            if _direct(root / JOURNAL):
                changed = _finish(root, strict_json(private_file(root / JOURNAL, 4096)))
            old = _read(root)
            if resume:
                _check(bool(old) and _marker(root)==old and all(v['expires']>time.time() for v in old.values()))
            from .wechsel320 import resolve,MARK
            prepared=_direct(root/MARK)
            result=resolve(root,old,force=force,confirm=confirm)
            if result is not None or resume:
                summary=_summary(_read(root),threshold,changed=changed or bool(result))
                if _direct(root/'vormerkung320.json'):summary['prepared']=True
                return summary
            if old and _marker(root) is None:
                _write(root / ACTIVE, dict(active=old, previous=None))
            if not old or (force and (not changed or prepared)) or _summary(old, threshold)['due']:
                changed = _exchange(root, old, days)
            return _summary(_read(root), threshold, changed=changed)
    except AppError:
        raise
    except Exception:
        raise AppError(ERROR, code='CERT_PROFILE') from None
