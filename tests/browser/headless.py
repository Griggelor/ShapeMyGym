"""Reale Browsertests mit isoliertem Profil und ohne Startadressen im CI-Protokoll."""
import argparse
from contextlib import contextmanager
import errno
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

import run

MODES = ("standard", "leitung", "simulator", "altfaelle", "listen", "member", "pilot",
         "operations", "recovery", "device", "workout", "dialog", "privacy", "campaign",
         "analysis", "events", "training", "night", "partner")


@contextmanager
def browser_profile():
    """Nach dem Browserende können Unterprozesse noch kurz Profildaten schreiben."""
    folder = tempfile.mkdtemp(prefix="studio-browser-")
    try:
        yield folder
    finally:
        for attempt in range(8):
            try:
                shutil.rmtree(folder)
                break
            except OSError as exc:
                if exc.errno == errno.ENOENT and not Path(folder).exists():
                    break
                if attempt == 7 or exc.errno not in (errno.ENOENT, errno.ENOTEMPTY, errno.EBUSY):
                    raise
                time.sleep(0.05 * (attempt + 1))


def check(mode, binary):
    print("Browsertest", mode, flush=True)
    with browser_profile() as folder:
        process = None

        def start(address):
            nonlocal process
            process = subprocess.Popen(
                [binary, "--headless", "--no-first-run", "--no-default-browser-check",
                 "--disable-background-networking", "--disable-background-timer-throttling",
                 "--disable-renderer-backgrounding", "--window-size=1366,900",
                 "--user-data-dir=" + folder, address],
                cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            try:
                process.wait(timeout=0.25)
            except subprocess.TimeoutExpired:
                return
            raise RuntimeError("Browser konnte nicht gestartet werden. Installation und Testumgebung prüfen.")

        try:
            return run.main([] if mode == "standard" else ["--" + mode], open_page=start)
        finally:
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="Alle Gruppen ausführen")
    parser.add_argument("modes", nargs="*", help=", ".join(MODES))
    args = parser.parse_args()
    if args.all and args.modes or set(args.modes) - set(MODES):
        parser.error("Gültige Gruppen oder --all angeben.")
    browser = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not browser:
        parser.error("Chrome oder Chromium fehlt.")
    selected = MODES if args.all else (args.modes or ["standard"])
    for mode in selected:
        status = check(mode, str(Path(browser).absolute()))
        if status:
            return status
    return 0


if __name__ == "__main__":
    sys.exit(main())
