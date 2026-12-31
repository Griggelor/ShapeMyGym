"""Vertrag 1 zwischen lokalem Labor und separat gestarteter Verwaltung.

Ein Datensatz pro Zeile, JSON in UTF-8. Die Verbindungsdatei bleibt am Spielstand.
Keine entfernten Adressen oder frei wählbare Datenbankpfade im Protokoll.
"""
import json
import re
import secrets
import socket
from pathlib import Path
from .common import AppError, ensure, strict_json

V = 1
STORAGE = 1
SIM_VERSION = "3.25.0"
MANAGER_VERSION = "0.24.0"
REQUIRED = ("access.v1","finance.v1","incidents.v1","clock.v1","transactions.v1",
            "partners.v1","backup.v1","studio.v1","trial.v1")
ADDRESS = "127.0.0.1"
NAME = "Manager.fitlink"
OFFLINE = "Keine Verbindung zum Labor. Beide Startfenster prüfen. Vor einer Wiederholung den letzten Stand kontrollieren."
MISMATCH = "Die Schnittstellen passen nicht zusammen. Protokoll 1 und Spielstandformat 1 erforderlich."
TOKEN = re.compile(r"[a-f0-9]{64}")
BUILD = re.compile(r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}(?:-[a-zA-Z0-9.-]{1,20})?")
WEBKEY = re.compile(r"[A-Za-z0-9_-]{36}")
SLOT = re.compile(r"[1-9]")
SUPPORT = re.compile(r"SMG-[A-F0-9]{12}")
# Bilder der zwei Datenbanken in Base64, nur für angeforderte Sicherungen.
BACKUP_BYTES = 360*1024*1024
MAX_REPLY = 32*1024*1024
MAX_REQUEST = 3*1024*1024


def offline():
    return AppError(OFFLINE, code="PROVIDER_UNAVAILABLE", status=503)


def valid_port(value):
    return type(value) is int and 1 <= value <= 65535


def matches(pattern, value):
    return type(value) is str and bool(pattern.fullmatch(value))


def auth(key, supplied):
    return matches(TOKEN,supplied) and secrets.compare_digest(key,supplied)


def verify(message):
    ensure(type(message) is dict and type(message.get("v")) is int and message["v"]==V
           and type(message.get("storage")) is int and message["storage"]==STORAGE
           and type(message.get("features")) is list and all(x in message["features"] for x in REQUIRED),
           MISMATCH,code="PROVIDER_MISMATCH",status=409)


def profile(**data):
    return dict(v=V,storage=STORAGE,features=list(REQUIRED),**data)


def read_link(path):
    path=Path(path).absolute()
    msg="Keine gültige Verbindungsdatei. Zuerst 08_Simulator_Server starten und den Spielstand prüfen."
    ensure(path.name==NAME and not path.is_symlink() and path.is_file()
           and not path.parent.is_symlink() and path.stat().st_size<=4096,msg)
    try:
        link=strict_json(path.read_bytes())
    except (OSError,ValueError):
        raise AppError(msg) from None
    verify(link)
    ensure(set(link)=={"v","storage","features","slot","key","port","simulatorVersion"}
           and matches(SLOT,link["slot"]) and path.parent.name=="spiel-"+link["slot"]
           and path.parent.parent.name=="Labor3" and path.parent.parent.parent.name=="daten"
           and matches(TOKEN,link["key"]) and valid_port(link["port"])
           and matches(BUILD,link["simulatorVersion"]),msg)
    return link


def connect(port,timeout=15):
    ensure(valid_port(port))
    sock=socket.create_connection((ADDRESS,port),timeout=timeout)
    sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
    return sock


def send(sock, data, cap=MAX_REPLY):
    body=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode("utf-8")+b"\n"
    if len(body)>cap:raise ValueError("Größenlimit")
    sock.sendall(body)


def read(reader, cap=MAX_REQUEST):
    raw=reader.readline(cap+1)
    if not raw or len(raw)>cap or not raw.endswith(b"\n"):
        raise OSError("Unvollständige Übertragung")
    data=strict_json(raw)
    if type(data) is not dict:
        raise ValueError("Format")
    return data


def error(issue):
    return dict(message=str(issue)[:420],code=issue.code,field=issue.field,
                line=issue.line,status=issue.status)


def result(reply):
    if "error" in reply:
        item=reply["error"]
        if (type(item) is not dict or set(item)!={"message","code","field","line","status"}
                or type(item["message"]) is not str or type(item["code"]) is not str
                or type(item["status"]) is not int or not 400<=item["status"]<=599):
            raise offline()
        raise AppError(**item)
    if "result" not in reply:raise offline()
    return reply["result"]


def location_tag(path):
    """Verhindert, dass eine verschobene Kopplungsdatei zwei Spielstände vermischt."""
    import hashlib
    import os
    return hashlib.sha256(os.fsencode(os.path.normcase(str(Path(path).resolve())))).hexdigest()
