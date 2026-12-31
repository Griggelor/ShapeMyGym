"""Lokaler Beitragslauf für die Lebensdauer des Studio-Prozesses."""
import logging
import sqlite3
import threading
from contextlib import closing, contextmanager
from pathlib import Path

from . import finance, diagnostics
from .errors import describe
from .common import SITES

INTERVAL = 60
LOG = logging.getLogger(__name__)


def _check(path, stop):
    for site in SITES:
        if stop.is_set():
            return
        t = diagnostics.Trace(path,"scheduler")
        try:
            # Nie eine verschobene oder gelöschte Datenbank neu anlegen.
            connection = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True,
                                         timeout=0.75, isolation_level=None)
            with closing(connection) as conn, conn:
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys=ON")
                # Regel, Tagesdatum und Buchungen gemeinsam mit dem Webzugriff serialisieren.
                conn.execute("BEGIN IMMEDIATE")
                ran = finance.daily(conn, dict(site=site, user="Tageslauf", role="finance", member_id=None))
            if ran:
                t.record("scheduler","daily","COMMIT",level="INFO")
        except Exception as exc:
            # Die nächste Prüfung versucht nur noch ausstehende Standorte erneut.
            code=describe(exc,t.op).code
            t.record("scheduler","daily",code,level="ERROR",exc=exc)
            LOG.error("Tageslauf für %s fehlgeschlagen (%s). Neuer Versuch bei der nächsten Prüfung. %s",
                      site, code, "Support-ID "+t.ref if t.available else "Diagnose nicht gespeichert.")


def _loop(path, stop):
    while not stop.wait(INTERVAL):
        _check(path, stop)


@contextmanager
def scheduler(path):
    """Erst nach Einrichtung der lokalen Datenbank und innerhalb der Studiosperre starten."""
    path = Path(path).resolve()
    stop = threading.Event()
    _check(path, stop)
    worker = threading.Thread(target=_loop, args=(path, stop), name="ShapeMyGym-Tageslauf")
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()
