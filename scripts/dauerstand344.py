"""Liest ein eigenes 72-Stunden-Protokoll. Kein Dienststart und keine Protokolländerung."""
from datetime import timezone
import json
import os
from pathlib import Path
import stat
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import dauernachweis330 as proof


INTERVAL = proof.counters(proof.LONG)["intervalSeconds"]
EXPECTED = proof.LONG // INTERVAL + 1
FRESH_SECONDS = 4 * INTERVAL


class _Pending(Exception):
    """Der Prüfer verlangt eine weitere vollständige Mess- oder Abschlusszeile."""


class _Rows:
    def __init__(self, stream):
        self.stream = stream
        self.start = None
        self.last = None
        self.samples = self.elapsed = self.gap = 0

    def readline(self, limit):
        # verify fordert erst nach erfolgreicher Prüfung der vorigen Zeile
        # die nächste an. Nur solche Zeilen dürfen in die Anzeige eingehen.
        if self.last is not None:
            row = proof.strict_json(self.last)
            if self.start is None:
                self.start = proof.stamp(row["startedUtc"]).replace(tzinfo=timezone.utc).timestamp()
            else:
                self.samples = row["number"]
                self.elapsed = row["elapsedMs"]
                self.gap = max(self.gap, row["gapMs"])
        raw = self.stream.readline(limit)
        if self.start is not None and len(raw) < limit and not raw.endswith(b"\n"):
            # Der Schreiber beendet jedes Objekt mit LF. Eine offene letzte
            # Zeile bleibt außen vor, auch bei einer vollständigen Schlussklammer.
            if raw and not raw.lstrip().startswith(b"{"):
                raise ValueError
            raise _Pending
        self.last = raw
        return raw

    def read(self, size):
        # Auch hinter dem Abschluss darf kein weiteres Byte stehen.
        return self.stream.read(size)


def _check(stream):
    rows = _Rows(stream)
    try:
        result = proof.verify(rows)
    except _Pending:
        # Der Dateizeitstempel kann bei offener Schreibdatei unverändert bleiben.
        age = time.time() - rows.start - rows.elapsed / 1000
        if not -INTERVAL <= age <= FRESH_SECONDS:
            return 1, dict(status="STALE", continuous72h=False)
        return 2, dict(status="INCOMPLETE", continuous72h=False, samples=rows.samples,
                       expectedSamples=EXPECTED, elapsedMs=rows.elapsed, maxGapMs=rows.gap)
    if result["continuous72h"] is not True or time.time() + INTERVAL < rows.start + rows.elapsed / 1000:
        raise ValueError
    return 0, dict(status="VERIFIED", continuous72h=True, samples=result["samples"],
                   expectedSamples=EXPECTED, elapsedMs=result["elapsedMs"],
                   maxGapMs=result["maxGapMs"], backups=result["backups"])


def _identity(info):
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def inspect(path):
    try:
        path = Path(path).absolute()
        if path.anchor.startswith(("//", "\\\\")):
            raise ValueError
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
        # Genau ein neuer Versuch bei einer weiteren Zeile während des Lesens.
        for _ in range(2):
            first = _identity(path.lstat())
            with os.fdopen(os.open(path, flags), "rb") as stream:
                # Pfad- und Handle-Metadaten jeweils mit demselben Verfahren
                # ermitteln. Insbesondere Zeitstempel nicht quer vergleichen.
                opened = _identity(os.fstat(stream.fileno()))
                if opened[2] != first[2] or first != _identity(path.lstat()):
                    continue
                if os.name != "nt" and opened != first:
                    continue
                result = _check(stream)
                with os.fdopen(os.open(path, flags), "rb") as again:
                    if (opened == _identity(os.fstat(stream.fileno())) == _identity(os.fstat(again.fileno()))
                            and first == _identity(path.lstat())):
                        return result
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        pass
    return 1, dict(status="INVALID", continuous72h=False)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 1 and not str(args[0]).startswith("-"):
        code, result = inspect(args[0])
    else:
        code, result = 1, dict(status="INVALID", continuous72h=False)
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
