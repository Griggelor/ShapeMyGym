"""Rechte bei der Neuanlage im lokalen Betrieb. Bestehende Rechte bleiben erhalten."""
import os
from pathlib import Path


def private_directory(path, *, windows_mode=0o700):
    """Auch fehlende Zwischenordner privat anlegen, ohne die Prozess-Umask zu ändern."""
    path = Path(path)
    if os.name != "posix":
        # Windows behält die bisherige ACL-Behandlung des jeweiligen Aufrufers.
        path.mkdir(mode=windows_mode, parents=True, exist_ok=True)
        return
    try:
        path.mkdir(mode=0o700, exist_ok=True)
    except FileNotFoundError:
        if path.parent == path:
            raise
        private_directory(path.parent)
        path.mkdir(mode=0o700, exist_ok=True)


def private_opener(path, flags):
    """Opener für open(). Der Modus gilt nur beim Erzeugen der Datei."""
    return os.open(path, flags, 0o600 if os.name == "posix" else 0o666)


def write_new(path, data):
    """Genau eine neue Datei schreiben. Bestehende Ziele niemals ersetzen."""
    with open(path, "xb", opener=private_opener) as stream:
        stream.write(data)


def reserve_database(path):
    """Die leere SQLite-Datei exklusiv anlegen. Nur der Ersteller erhält True."""
    try:
        write_new(path, b"")
    except FileExistsError:
        return False
    return True
