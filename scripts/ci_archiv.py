"""Startprobe aus dem Git-Archiv. Lokale Dateien außerhalb von HEAD bleiben außen vor."""
from pathlib import Path
import os
import platform
import subprocess
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "LICENSE.md", "DRITTKOMPONENTEN.md", "README.md", "studio.py",
    "mobile/Vorschau/index.html", "scripts/check_portable.py", "scripts/architekturprobe.py",
    "site/index.html", "site/site.css", "site/site.js", "site/studio.webp",
)


def main():
    print(f"{platform.system()} {platform.machine()}, Python {platform.python_version()}", flush=True)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("SHAPEMYGYM_", "PYTHONPATH", "PYTHONHOME", "PYTHONOPTIMIZE"))}
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
    with tempfile.TemporaryDirectory(prefix="smg-") as tmp:
        target = Path(tmp) / "Studio Süd"
        archive = Path(tmp) / "source.zip"
        subprocess.run(["git", "archive", "--format=zip", "-o", str(archive), "HEAD"],
                       cwd=ROOT, check=True)
        with zipfile.ZipFile(archive) as source:
            names = source.namelist()
            if source.testzip() is not None or len(names) != len(set(names)):
                raise ValueError("Fehlerhaftes Quellarchiv.")
            if any(not source.read(name).strip() for name in REQUIRED):
                raise ValueError("Leere Pflichtdatei im Quellarchiv.")
            source.extractall(target)
        print(f"{len(names)} Archiveinträge geprüft. Start aus der entpackten Kopie.", flush=True)
        for args in (["scripts/check_portable.py"], ["scripts/architekturprobe.py"],
                     ["scripts/verbundprobe329.py"], ["scripts/journalprobe330.py"],
                     ["-m", "unittest", "-v", "tests.test_architektur322", "tests.test_standorte323",
                      "tests.test_archivfenster320", "tests.test_attach_provider.LoopbackResponse"]):
            subprocess.run([sys.executable, "-B", "-X", "utf8", *args], cwd=target,
                           env=env, check=True, timeout=240)


if __name__ == "__main__":
    main()
