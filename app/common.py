"""Shared rules for the two-site local studio application."""
from datetime import datetime, timezone, date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import calendar
import re
import json
import math
import threading
from contextlib import contextmanager

with Path(__file__).with_name("Berlin.tzif").open("rb") as f:
    TZ=ZoneInfo.from_file(f,key="Europe/Berlin")
SITES=("Nord","Sued")

_clock = threading.local()


@contextmanager
def sim_time(at=None, elapsed=None, fold=0):
    """Geschäftszeit nur für die aktuelle Anfrage, auch bei verschachtelten Aufrufen."""
    previous = getattr(_clock, "at", None), getattr(_clock, "elapsed", 0)
    _clock.at = datetime.fromisoformat(at).replace(tzinfo=TZ,fold=fold) if at else None
    if elapsed is not None:
        _clock.elapsed = elapsed
    try:
        yield
    finally:
        _clock.at, _clock.elapsed = previous


def access_time(real):
    """Die kurze Doppelscansperre altert auch bei einem Sprung der Spieluhr."""
    return real + getattr(_clock, "elapsed", 0)


def berlin():
    return getattr(_clock, "at", None) or datetime.now(TZ)

def now():
    return berlin().astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def today():
    return berlin().date().isoformat()

class AppError(ValueError):
    """Only application-authored guidance may cross the HTTP boundary."""
    def __init__(self, message, *, code="RULE", field=None, line=None, status=400):
        super().__init__(message)
        self.code, self.field, self.line, self.status = code, field, line, status


def ensure(condition, message="Bitte alle Pflichtfelder und das angegebene Format prüfen.", **details):
    if not condition:
        raise AppError(message, **details)


def strict_json(raw):
    """Reject ambiguous objects and data that cannot round-trip to UTF-8/SQLite."""
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            ensure(key not in obj, "Ein JSON-Feld kommt mehrfach vor. Pro Feld nur einen Wert senden.",
                   code="JSON_DUPLICATE")
            obj[key] = value
        return obj

    def finite(text):
        value = float(text)
        ensure(math.isfinite(value), "JSON-Zahlen müssen endlich sein. Dezimalpunkt und Wertebereich prüfen.",
               code="JSON_NUMBER")
        return value

    try:
        if isinstance(raw, (bytes, bytearray)):
            raw = raw.decode("utf-8-sig")
        result = json.loads(raw, object_pairs_hook=unique, parse_float=finite, parse_constant=finite)
        json.dumps(result, ensure_ascii=False, allow_nan=False).encode("utf-8")
        return result
    except AppError:
        raise
    except json.JSONDecodeError as exc:
        raise AppError(f"JSON in Zeile {exc.lineno}, Spalte {exc.colno} prüfen. Auf doppelte Anführungszeichen, Kommas und Klammern achten.",
                       code="JSON_SYNTAX", line=exc.lineno) from None
    except UnicodeError:
        raise AppError("Der Text enthält ungültige Zeichen. Bitte als UTF-8 speichern und erneut einlesen.",
                       code="TEXT_ENCODING") from None
    except (ValueError, RecursionError, TypeError, OverflowError):
        raise AppError("JSON kann nicht gelesen werden. Verschachtelung und Länge der Zahlen prüfen.",
                       code="JSON_FORMAT") from None


def one(db,sql,args=()):
    r=db.execute(sql,args).fetchone()
    return dict(r) if r else None

def rows(db,sql,args=()):
    return [dict(r) for r in db.execute(sql,args)]

def audit(db,ctx,action,detail):
    db.execute("INSERT INTO audit(created,site,actor,action,detail) VALUES(?,?,?,?,?)",
        (now(),ctx['site'],ctx['user'],action,str(detail)[:400]))

def eligible(c,daystr):
    if not c or c['status'] not in ('active','cancelled') or c['start']>daystr:
        return False
    if c['end'] and daystr>c['end']:
        return False
    return not (c['pause_from'] and c['pause_from']<=daystr<=c['pause_to'])

def addmonths(d,n):
    y,m=divmod(d.year*12+d.month-1+n,12)
    return date(y,m+1,min(d.day,calendar.monthrange(y,m+1)[1]))

def iso(t):
    try:
        if isinstance(t, str) and len(t)==10:
            day = date.fromisoformat(t)
            if day.isoformat() == t and 1900 <= day.year <= 2150:
                return day
    except ValueError:
        pass
    raise AppError("Gültiges Datum zwischen 1900 und 2150 angeben. Für den Import JJJJ-MM-TT verwenden, zum Beispiel 2026-03-15.", code="DATE_FORMAT")


def amount(v):
    ensure(type(v) in (str,int) and re.fullmatch(r"[0-9]{1,7}", str(v)),
           "Betrag in ganzen Cent von 0 bis 9.999.999 eingeben. 34,90 € entsprechen 3490 Cent.", code="CENT_FORMAT")
    return int(v)


def clean(val,n=100,required=True):
    ensure(isinstance(val,str) and (not required or val.strip()),"Bitte das Pflichtfeld ausfüllen.",code="REQUIRED")
    ensure(len(val.strip())<=n, f"Text auf höchstens {n} Zeichen kürzen.",code="TEXT_LENGTH")
    return val.strip()


def bound(db,ctx,table,rid):
    ensure(table in ('contracts','members','tariffs','tasks','bookings','events','leads','notes','offers','plans','coupons','events','courses'))
    ensure(type(rid) in (str,int) and re.fullmatch(r"[0-9]{1,18}",str(rid)), "Die Auswahl ist ungültig. Bitte die Liste aktualisieren und den Eintrag erneut auswählen.", code="RECORD_ID")
    r=one(db,f"SELECT * FROM {table} WHERE site=? AND id=?",(ctx['site'],int(rid)))
    ensure(r,"Datensatz nicht verfügbar.")
    if ctx['role']=='member':
        ensure((r['id'] if table=='members' else r.get('member_id'))==ctx['member_id'],"Keine Berechtigung.")
    return r
