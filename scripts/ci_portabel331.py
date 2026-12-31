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
    for path in sorted(target.rglob('*')):
        require(not path.is_symlink() and not path.is_junction() and path.resolve().is_relative_to(target),
                'Pfad außerhalb der Testkopie.')
        if path.is_file() and path != target / MANIFEST:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            rows.append(f'{digest}  {path.relative_to(target).as_posix()}\n')
    return ''.join(rows).encode('utf-8')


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
"""


def main():
    require(sys.platform == 'win32' and sysconfig.get_platform() == 'win-amd64'
            and sys.version_info[:2] == (3, 13), 'Windows x64 mit CPython 3.13 erforderlich.')
    with tempfile.TemporaryDirectory(prefix='smg-') as name:
        folder = Path(name).resolve()
        target = folder / 'Studio Süd'
        unpack(folder, target)
        python = runtime(target)
        manifest = target / MANIFEST
        expected = inventory(target)
        manifest.write_bytes(expected)
        system = os.environ['SystemRoot']
        env = dict(SystemRoot=system, WINDIR=system, PATH=str(Path(system) / 'System32'),
                   TEMP=str(folder), TMP=str(folder), USERPROFILE=str(folder))
        def run(*args):
            subprocess.run([python, '-B', '-X', 'utf8', *args], env=env, cwd=folder,
                           check=True, timeout=240)
        # Derselbe Kindprozessaufruf wie in check_portable.py, ohne -I oder -S als Ersatz für ._pth.
        child = "import subprocess; subprocess.run([sys.executable, '-B', '-X', 'utf8', '-c', sys.argv[2], root], check=True, timeout=45)"
        run('-c', PROBE + child, target, PROBE)
        print('CPython', sys.version.split()[0], '· isolierte Laufzeit und Kindprozess bestätigt', flush=True)
        run(target / 'scripts/check_portable.py', '--vollstaendig')
        run(target / 'scripts/architekturprobe.py')
        require(manifest.read_bytes() == expected == inventory(target), 'Testkopie geändert.')
        print('Windows x64 ·', expected.count(b'\n'), 'Dateien unverändert · reine CI-Probe')


if __name__ == '__main__':
    main()
