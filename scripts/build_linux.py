"""Private Linux-Laufzeit aus den lokalen Debian-Paketen zusammenstellen."""
from pathlib import Path
import os
import platform
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "runtime-linux"
PY = Path("/usr/bin/python3.13")
LIB = Path("/usr/lib/python3.13/lib-dynload")
MODULES = ("_bz2", "_hashlib", "_lzma", "_queue", "_sqlite3", "_ssl", "_zoneinfo", "termios")
COPYRIGHT = Path("/usr/share/doc/python3.13/copyright")


def assemble():
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("Dieser Nachbau benötigt Debian Linux x86-64.")
    if TARGET.exists() or TARGET.is_symlink():
        raise FileExistsError("Zielordner bereits vorhanden. Für den Bau eine neue Kopie verwenden.")
    if not (ROOT / "runtime/python313.zip").is_file():
        raise FileNotFoundError("Gemeinsame private Standardbibliothek fehlt.")
    version = subprocess.check_output([PY, "-I", "-V"], text=True).strip()
    if version != "Python 3.13.5":
        raise RuntimeError("Die private Standardbibliothek gehört zu Python 3.13.5.")
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".linux-") as work:
        staging = Path(work)
        for src in [PY] + [LIB / (m + ".cpython-313-x86_64-linux-gnu.so") for m in MODULES]:
            if src.is_symlink() or not src.is_file():
                raise FileNotFoundError(src)
            dest = staging / src.name
            shutil.copyfile(src, dest)
            dest.chmod(0o755 if src == PY else 0o644)
        shutil.copyfile(COPYRIGHT, staging / "COPYRIGHT-Debian-Python.txt")
        (staging / "python3.13._pth").write_text("../runtime/python313.zip\n.\n..\n", encoding="ascii")
        (staging / "HERKUNFT.txt").write_text(
            version + " · Debian Linux x86-64\n"
            "Privater Testbetrieb. Unveränderte lokale Originaldateien aus /usr/bin/python3.13\n"
            "und /usr/lib/python3.13/lib-dynload/. Lizenztext aus /usr/share/doc/python3.13/copyright.\n"
            "Angepasster Suchpfad über python3.13._pth und gemeinsame Standardbibliothek\n"
            "aus ../runtime/python313.zip. Abhängigkeiten und Anleitung in ../docs/linux.md.\n",
            encoding="utf-8")
        check = ("import " + ", ".join(MODULES) + "\n"
                 "import app.server, app.simulator, app.sim_actions, app.sim_cases, sqlite3, sys\n"
                 "assert sys.flags.isolated and len(sys.path)==3\n"
                 "print(sys.version.split()[0], 'SQLite', sqlite3.sqlite_version)")
        subprocess.run([staging / PY.name, "-B", "-c", check], check=True,
                       env={**os.environ, "PYTHONTZPATH": ""}, cwd=staging)
        staging.chmod(0o755)
        staging.rename(TARGET)
    print("Private Linux-Laufzeit erstellt:", TARGET)


if __name__ == "__main__":
    assemble()
