"""Ein bestätigter Kursbeginn als eigenständige Kalenderdatei."""
from datetime import datetime, timezone
from hashlib import sha256
from .common import TZ, ensure, now
from .member import handle


def _text(value):
    clean="".join(c for c in value if c >= " " or c in "\r\n")
    return (clean.replace("\\","\\\\").replace("\r\n","\n").replace("\r","\n")
            .replace("\n","\\n").replace(";","\\;").replace(",","\\,"))


def _fold(line):
    parts=[]
    size=0
    for char in line:
        width=len(char.encode("utf-8"))
        if size+width>75:
            parts.append("\r\n ")
            size=1
        size+=width
        parts.append(char)
    return "".join(parts)


def export(db,ctx,d):
    ensure(set(d)=={"id","version","revision"} and type(d["id"]) is int and type(d["revision"]) is int,
           "Bitte den bestätigten Kurs wählen.")
    home=handle(db,ctx,"member.home",dict(version=d["version"]))
    course=next((x for x in home["courses"] if x["id"]==d["id"]),None)
    ensure(course and course["position"] and not course["waiting"] and course["revision"]==d["revision"],
           "Die Buchung hat sich geändert. Bitte den Kursplan aktualisieren.")
    starts=datetime.fromisoformat(course["starts"]).replace(tzinfo=TZ).astimezone(timezone.utc)
    reference=f"{ctx['site']}/{d['id']}/{course['starts']}"
    uid=sha256(reference.encode()).hexdigest()[:32]
    brand=home.get("brand",{})
    location=brand.get("name","ShapeMyGym")+" "+brand.get("label",ctx["site"])
    lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//ShapeMyGym//Kurse v1//DE",
           "BEGIN:VEVENT","UID:"+uid+"@shapemygym.invalid",
           "DTSTAMP:"+now().replace("-","").replace(":",""),
           "DTSTART:"+starts.strftime("%Y%m%dT%H%M%SZ"),"SUMMARY:"+_text(course["title"]),
           "LOCATION:"+_text(location),"CLASS:PRIVATE","END:VEVENT","END:VCALENDAR"]
    return dict(content="\r\n".join(map(_fold,lines))+"\r\n")
