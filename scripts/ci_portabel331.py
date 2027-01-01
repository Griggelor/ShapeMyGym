"""Windows-x64-Probe aus HEAD und der bereits eingerichteten CPython-Installation."""
import hashlib
import ntpath
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import sysconfig
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'SHA256SUMS.txt'
MODULES = {
    'verwaltung': ('scripts/check_portable.py', '--vollstaendig'),
    'simulator': ('scripts/simulation341.py', '--pruefen', '--vollstaendig'),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unpack(folder, target):
    archive = folder / 'source.zip'
    subprocess.run(['git', 'archive', '--format=zip', '-o', archive, 'HEAD'],
                   cwd=ROOT, timeout=90, check=True)
    with zipfile.ZipFile(archive) as source:
        require(source.testzip() is None, 'Quellarchiv beschädigt.')
        seen = set()
        for entry in source.infolist():
            name = entry.filename.removesuffix('/')
            parts = name.split('/')
            key = name.casefold()
            require(key not in seen and not stat.S_ISLNK(entry.external_attr >> 16)
                    and not any(p in ('', '.', '..') or ntpath.isreserved(p) for p in parts)
                    and '\\' not in name and ':' not in name
                    and parts[0].casefold() not in {'runtime', 'runtime-linux', 'daten', MANIFEST.casefold()}
                    and (target / name).resolve().is_relative_to(target), 'Ungültiger Archivpfad.')
            seen.add(key)
        source.extractall(target)
    for path in target.rglob('*.cmd'):
        path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))


def runtime(target):
    base = Path(sys.base_prefix).resolve()
    dest = target / 'runtime'
    dest.mkdir()
    def checked(path):
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(base),
                'Unerwarteter Ursprung einer Laufzeitdatei.')
        return path
    files = [base / 'python.exe', base / 'python313.dll', base / 'python3.dll']
    files.extend(base.glob('vcruntime*.dll'))
    files.extend(p for p in (base / 'DLLs').iterdir() if p.suffix.lower() in {'.pyd', '.dll'}
                 and not p.name.lower().startswith(('_test', '_tkinter', 'tk8', 'tcl8')))
    for path in files:
        require(not (dest / path.name).exists(), 'Doppelte Laufzeitdatei.')
        shutil.copyfile(checked(path), dest / path.name)
    lib = base / 'Lib'
    omit = {'site-packages', 'test', 'tests', 'ensurepip', 'idlelib', 'tkinter', 'turtledemo'}
    with zipfile.ZipFile(dest / 'python313.zip', 'x', compression=zipfile.ZIP_STORED) as out:
        for directory, dirs, names in lib.walk():
            dirs[:] = [d for d in dirs if d.lower() not in omit and not (directory / d).is_junction()]
            for name in sorted(names):
                if name.endswith('.py'):
                    path = checked(directory / name)
                    out.write(path, path.relative_to(lib).as_posix())
    (dest / 'python313._pth').write_text('python313.zip\n.\n..\n', encoding='ascii')
    return dest / 'python.exe'


def inventory(target):
    rows = []
    require(target.is_dir() and not target.is_symlink() and not target.is_junction(),
            'Ungültiges Prüfverzeichnis.')
    # Wie beim Export nach den relativen POSIX-Namen sortieren. WindowsPath
    # würde dabei die Groß- und Kleinschreibung ignorieren.
    for path in sorted(target.rglob('*'), key=lambda p: p.relative_to(target).as_posix()):
        require(not path.is_symlink() and not path.is_junction() and path.resolve().is_relative_to(target),
                'Pfad außerhalb der Testkopie.')
        if path.is_dir():
            require(any(path.iterdir()), 'Leerer Ordner in der Testkopie.')
            continue
        require(path.is_file(), 'Unerwarteter Dateityp in der Testkopie.')
        name = path.relative_to(target).as_posix()
        if name != MANIFEST:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            rows.append(f'{digest}  {name}\n')
    return ''.join(rows).encode('utf-8')


def add_runtime(source, target, original):
    """Der einzige zulässige Zuwachs ist die bereits geprüfte Windows-Laufzeit."""
    manifest = target / MANIFEST
    before = inventory(target)
    require(before and manifest.read_bytes() == before, 'Quellmanifest des Einzelpakets prüfen.')
    additions = {row for row in original.splitlines() if row.partition(b'  ')[2].startswith(b'runtime/')}
    require(additions and not (target / 'runtime').exists(), 'Laufzeitbestand prüfen.')
    shutil.copytree(source / 'runtime', target / 'runtime', copy_function=shutil.copyfile)
    expected = inventory(target)
    require(manifest.read_bytes() == before and set(expected.splitlines()) == set(before.splitlines()) | additions,
            'Einzelpaket oder Laufzeit beim Ergänzen verändert.')
    manifest.write_bytes(expected)
    return expected


def unchanged(target, expected):
    require(inventory(target) == expected == (target / MANIFEST).read_bytes(), 'Testkopie geändert.')


PROBE = """
import sys, sqlite3, ssl, _sqlite3, _ssl, zoneinfo
from pathlib import Path
from app import db
root = Path(sys.argv[1]).resolve()
rt = root / 'runtime'
if sys.flags.optimize or not sys.flags.isolated or not sys.flags.no_site or 'site' in sys.modules:
    raise SystemExit('Python-Laufzeit nicht isoliert.')
assert Path(sys.executable).resolve() == rt / 'python.exe'
assert [Path(p).resolve() for p in sys.path] == [rt / 'python313.zip', rt, root]
assert db.ROOT == root and Path(db.__file__).resolve().is_relative_to(root / 'app')
assert all(Path(m.__file__).parent == rt for m in (_sqlite3, _ssl))
assert all(Path(m.__file__).is_relative_to(rt / 'python313.zip') for m in (sqlite3, ssl, zoneinfo))
assert hasattr(sqlite3.Connection, 'serialize') and hasattr(sqlite3.Connection, 'deserialize')
from app import server
if sys.argv[2] == 'simulator':
    from app import lab, manager_node, providers_local, twin
    from scripts import simulation341
elif sys.argv[2] == 'verwaltung':
    from scripts import check_portable
    assert not (root / 'app/simulator.py').exists() and not (root / 'web/sim').exists()
for name, module in tuple(sys.modules.items()):
    if name.startswith(('app.', 'scripts.')) and getattr(module, '__file__', None):
        assert Path(module.__file__).resolve().is_relative_to(root / name.partition('.')[0])
"""


def run(target, env, *args):
    subprocess.run([target / 'runtime/python.exe', '-B', '-X', 'utf8', *args],
                   env=env, cwd=target.parent, check=True, timeout=240)


def isolated(target, env, name):
    # Auch beim Kindprozess muss die mitkopierte ._pth die Herkunft festlegen.
    child = """
import subprocess
subprocess.run([sys.executable, '-B', '-X', 'utf8', '-c', sys.argv[3], root, sys.argv[2]],
               check=True, timeout=45)
"""
    run(target, env, '-c', PROBE + child, target, name, PROBE)
    print(name, '· isolierte Laufzeit und Kindprozess bestätigt', flush=True)


def main():
    require(sys.platform == 'win32' and sysconfig.get_platform() == 'win-amd64'
            and sys.version_info[:2] == (3, 13), 'Windows x64 mit CPython 3.13 erforderlich.')
    with tempfile.TemporaryDirectory(prefix='smg-') as name:
        folder = Path(name).resolve()
        target = folder / 'Studio Süd'
        unpack(folder, target)
        runtime(target)
        manifest = target / MANIFEST
        expected = inventory(target)
        manifest.write_bytes(expected)
        system = os.environ['SystemRoot']
        env = dict(SystemRoot=system, WINDIR=system, PATH=str(Path(system) / 'System32'),
                   TEMP=str(folder), TMP=str(folder), USERPROFILE=str(folder))
        print('Windows x64 · CPython', sys.version.split()[0], '· reine CI-Probe', flush=True)
        isolated(target, env, 'Vollausgabe')
        run(target, env, target / 'scripts/check_portable.py', '--vollstaendig')
        run(target, env, target / 'scripts/architekturprobe.py')
        # Der CI-Nachbau darf auch bei parallelen Antworten aus beiden Studios
        # keine Datenbank oder Prozessreste im nächsten Durchlauf hinterlassen.
        for group in range(5):
            print(f'Portable Abschaltungen · Gruppe {group+1} von 5', flush=True)
            run(target, env, target / 'scripts/check_portable.py', '--vollstaendig',
                '--parallel', '--durchlaeufe', '10')
        # Zusätzlich denselben Schalter wie im privaten Paket mit allen 50 Starts
        # und der Auswertung jeder einzelnen Phase prüfen.
        run(target, env, target / 'scripts/paket360.py')
        unchanged(target, expected)
        copies = {target: expected}
        for name, (entry, *flags) in MODULES.items():
            module = folder / ('Einzelpaket ' + name)
            export = (target / 'scripts/modulpaket335.py', name, '--ziel', module)
            run(target, env, *export)
            run(target, env, *export, '--pruefen')
            copies[module] = add_runtime(target, module, expected)
            isolated(module, env, name)
            run(module, env, module / entry, *flags)
        # Auch eine spätere Probe darf weder die Vollausgabe noch das andere Modul verändern.
        for path, before in copies.items():
            unchanged(path, before)
            print(path.name, '·', before.count(b'\n'), 'Dateien unverändert', flush=True)


if __name__ == '__main__':
    main()
