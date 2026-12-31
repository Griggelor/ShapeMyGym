"""Anonyme Zählerintervalle in Echtminuten, Kalender und Tagesprofil in Berlin."""
from datetime import datetime, timedelta, timezone
import re

from .common import TZ, berlin, ensure


_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _local(minute):
    # Monatsanalysen beginnen 1900. Die Windows-Laufzeit akzeptiert keine
    # negativen Unix-Zeitstempel in fromtimestamp. In UTC addieren, dann
    # Berlins Ortszeit bestimmen, damit beide Herbststunden erhalten bleiben.
    return (_EPOCH + timedelta(minutes=minute)).astimezone(TZ)


def _parts(start, stop):
    # Auch in der doppelten bzw. fehlenden Stunde nach absoluter Zeit laufen.
    while start < stop:
        dt = _local(start)
        end = min(start + 60 - dt.minute, stop)
        yield dt, start, end
        start = end


def batches(samples):
    """Erlaubt lückenhafte Reihen. Vom Sensor gemeldete Nullwerte sind Messungen."""
    ensure(type(samples) is list and 1 <= len(samples) <= 512,
           "Eine bis 512 Messungen pro Übertragung senden.")
    limit = int(berlin().timestamp() // 60)
    buckets = {}
    for item in samples:
        ensure(type(item) is dict and set(item) == {"start","minutes","people","capacity"},
               "Pro Intervall Start, Dauer, Personen und Kapazität angeben.")
        stamp, n, p, c = (item[k] for k in ("start","minutes","people","capacity"))
        ensure(type(stamp) is str and re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?:Z|[+-](?:0[0-9]|1[0-4]):[0-5][0-9])",stamp),
               "Zeitstempel bis zur Minute mit UTC-Versatz angeben.")
        try:
            start = int(datetime.fromisoformat(stamp.replace("Z","+00:00")).timestamp() // 60)
        except (ValueError, OverflowError):
            ensure(False, "Startzeit der Messung prüfen.")
        ensure(type(n) is int and 1 <= n <= 1440 and start+n <= limit,
               "Nur abgeschlossene Messintervalle von 1 bis 1.440 Minuten senden.")
        ensure(type(p) is int and 0 <= p <= 100000 and type(c) is int and 1 <= c <= 100000,
               "Personenzahl und Platzkapazität prüfen.")
        for dt, a, b in _parts(start,start+n):
            buckets.setdefault(dt.date().isoformat(),[]).append([a,b,p,c])
    return buckets


def merge(existing, incoming):
    result = []
    for a,b,p,c in sorted(existing + incoming):
        if result:
            last = result[-1]
            if last[1] >= a and last[2:] == [p,c]:
                last[1] = max(last[1],b)
                continue
            ensure(last[1] <= a, "Widersprüchliche Zählerdaten für dieselbe Minute. Eingang überprüfen.")
        result.append([a,b,p,c])
    return result


def summarize(lookup, start, end):
    hours = [[0,0] for _ in range(24)]
    peak = peak_at = None
    minutes = days = over = 0
    day = start
    while day.isoformat() < end:
        intervals = lookup(day.isoformat())
        day += timedelta(days=1)
        if not intervals:
            continue
        days += 1
        for a,b,p,c in intervals:
            minutes += b-a
            if p > c:
                over += b-a
            if peak is None or p > peak:
                peak, peak_at = p, _local(a).isoformat(timespec="minutes")
            for dt, x, y in _parts(a,b):
                hours[dt.hour][0] += p*(y-x)
                hours[dt.hour][1] += c*(y-x)
    people = sum(x for x,_ in hours)
    places = sum(y for _,y in hours)
    def rate(x,y):
        return round(x*100/y,1) if y else None
    return dict(minutes=minutes,days=days,peopleMinutes=people,slotMinutes=places,overMinutes=over,
                rate=rate(people,places),average=round(people/minutes,2) if minutes else None,
                peak=peak,peakAt=peak_at,hours=[rate(x,y) for x,y in hours])
