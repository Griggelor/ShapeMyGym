"""Translate failures without forwarding input, SQL, file paths or third-party messages."""
import sqlite3

from .common import AppError
from .diagnostics import CODES, FIELDS, choice


class SessionExpired(PermissionError):
    pass


def describe(exc, operation):
    if isinstance(exc, SessionExpired):
        return AppError("Die Sitzung ist abgelaufen. Bitte erneut anmelden und vor dem Wiederholen den letzten Stand prüfen.",
                        code="SESSION", status=401)
    if isinstance(exc, AppError):
        return exc
    if isinstance(exc, sqlite3.IntegrityError):
        if getattr(exc,"sqlite_errorcode",None) in (sqlite3.SQLITE_CONSTRAINT_UNIQUE, sqlite3.SQLITE_CONSTRAINT_PRIMARYKEY):
            duplicate = {
                "studio.member": ("MEMBER_EXISTS","Ein Mitglied mit diesen Angaben ist bereits vorhanden. Bitte die Mitgliederliste prüfen.", "email"),
                "studio.user": ("LOGIN_TAKEN","Dieser Benutzername ist bereits vergeben. Bitte einen anderen wählen.", "login"),
                "register": ("DUPLICATE_ENTRY","Das Konto konnte mit diesen Angaben nicht angelegt werden. Bitte Anmeldung oder Zuordnung durch das Studioteam prüfen.", None),
                "studio.book": ("BOOKED","Es besteht bereits eine Buchung. Bitte die Kursliste aktualisieren.", None),
                "studio.coupon": ("COUPON_EXISTS","Der Gutscheincode ist schon vergeben. Bitte einen neuen Code wählen.", "code"),
            }.get(operation)
            if duplicate:
                code, message, field = duplicate
                return AppError(message,code=code,field=field,status=409)
        return AppError("Ein Eintrag steht mit dem gespeicherten Stand in Konflikt. Ansicht aktualisieren und Zuordnung prüfen.",
                        code="DB_CONFLICT",status=409)
    if isinstance(exc,sqlite3.Error):
        number = getattr(exc,"sqlite_errorcode",0) & 255
        code,message = {
            sqlite3.SQLITE_BUSY: ("DB_BUSY","Der Datenbestand ist gerade belegt. Kurz warten und die Ansicht aktualisieren."),
            sqlite3.SQLITE_LOCKED: ("DB_LOCKED","Der Zugriff ist blockiert. Andere laufende Vorgänge beenden und die Ansicht aktualisieren."),
            sqlite3.SQLITE_FULL: ("DB_FULL","Es fehlt Speicherplatz. Auf dem lokalen Laufwerk Platz schaffen und den letzten Stand prüfen."),
            sqlite3.SQLITE_CANTOPEN: ("DB_MISSING","Der Datenbestand lässt sich nicht öffnen. Ordner und Zugriffsrechte prüfen."),
            sqlite3.SQLITE_READONLY: ("DB_READONLY","Der Datenordner ist schreibgeschützt. Bitte die Schreibrechte prüfen."),
            sqlite3.SQLITE_CORRUPT: ("DB_CORRUPT","Die Datenbankprüfung ist fehlgeschlagen. Keine weiteren Buchungen ausführen. Bitte die Studioleitung informieren."),
            sqlite3.SQLITE_NOTADB: ("DB_CORRUPT","Die Datei ist kein lesbarer Studiobestand. Bitte die Sicherung in einer getrennten Kopie prüfen."),
        }.get(number,("DB_ERROR","Der Datenbestand konnte nicht verarbeitet werden. Bitte die letzte Buchung prüfen und die Studioleitung informieren."))
        return AppError(message,code=code,status=503)
    if isinstance(exc,TimeoutError):
        return AppError("Die Antwort ist ausgeblieben. Bitte zuerst den aktuellen Stand prüfen. Keine Zahlung erneut auslösen.",code="TIMEOUT",status=504)
    if isinstance(exc,PermissionError):
        return AppError("Der Zugriff auf eine lokale Datei wurde verweigert. Bitte die Schreibrechte im Programmordner prüfen.",code="FILE_ACCESS",status=503)
    if isinstance(exc,OSError):
        return AppError("Der Dateizugriff ist fehlgeschlagen. Bitte Speicherplatz, Ordner und Schreibrechte prüfen.",code="FILE_ERROR",status=503)
    if isinstance(exc,KeyError) and len(exc.args)==1 and choice(exc.args[0],FIELDS):
        return AppError("Ein Pflichtfeld fehlt. Bitte die markierte Angabe ergänzen.",code="FIELD_MISSING",field=exc.args[0])
    if isinstance(exc,(ValueError,TypeError,OverflowError)):
        return AppError("Das Datenformat passt nicht. Bitte Zahlen, Datumsfelder und Auswahl anhand der Vorlage prüfen.",code="FORMAT")
    return AppError("Der Vorgang konnte nicht abgeschlossen werden. Bitte den letzten Stand kontrollieren und die Support-ID an die Studioleitung geben.",
                    code="UNEXPECTED",status=500)


def failure(t,exc):
    issue=describe(exc,t.op)
    code=choice(issue.code,CODES,"RULE")
    field=choice(issue.field,FIELDS)
    level="ERROR" if issue.status>=500 else "WARN"
    component=t.op.partition(".")[0] if "." in t.op else "api"
    if code.startswith("DB_"):
        component="database"
    if t.step=="backup":
        component="backup"
    t.record(component,t.step,code,level=level,status=issue.status,exc=exc,field=field,line=issue.line)
    payload=dict(error=str(issue)[:420],code=code,ref=t.ref,logged=t.available)
    if field:
        payload["field"]=field
    if type(issue.line) is int:
        payload["line"]=issue.line
    return issue.status,payload
