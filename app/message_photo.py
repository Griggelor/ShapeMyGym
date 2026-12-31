"""Optionale Bildbeilage eines Mitgliedshinweises. Keine fremden Dateiformate öffnen."""
import base64
import binascii
from struct import pack
import zlib

from . import operations as op
from .common import audit, ensure
from .facility import get as get_profile
from .storage3223 import (PHOTO_MEMBER_LIMIT as MAX_PER_MEMBER, PHOTO_SITE_LIMIT as MAX_PER_SITE,
                          PHOTO as FAMILY, photo_limits)


def _pixels(data):
    ensure(type(data) is dict and set(data) == {"width", "height", "rgb"},
           "Nur die drei Bildfelder übergeben.")
    w, h, encoded = data["width"], data["height"], data["rgb"]
    ensure(type(w) is int and type(h) is int and
           1 <= min(w,h) <= 240 and max(w,h) <= 320,
           "Das Hinweisbild muss auf 320 × 240 oder 240 × 320 Pixel verkleinert sein.")
    # Ein RGB-Pixel entspricht genau vier Base64-Zeichen, ohne Füllzeichen.
    ensure(type(encoded) is str and encoded.isascii() and len(encoded)==w*h*4,
           "Die Größe der Bilddaten passt nicht zur Auflösung.")
    try:
        pixels = base64.b64decode(encoded, altchars=b"-_", validate=True)
    except (ValueError, binascii.Error):
        pixels = b""
    ensure(len(pixels)==w*h*3 and encoded in (base64.urlsafe_b64encode(pixels).decode("ascii"),
                                             base64.b64encode(pixels).decode("ascii")),
           "Ungültige Bilddaten. Bitte das Bild neu auswählen.")
    return w, h, pixels


def _png(w,h,pixels):
    """Erzeugt eine neue RGB-Datei nur mit Bildkopf, Pixeldaten und Abschluss."""
    def chunk(tag, data):
        return pack(">I",len(data))+tag+data+pack(">I",zlib.crc32(tag+data))
    row=w*3
    scanlines=b"".join(b"\x00"+pixels[i:i+row] for i in range(0,len(pixels),row))
    header=pack(">IIBBBBB",w,h,8,2,0,0,0)
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",header)
            +chunk(b"IDAT",zlib.compress(scanlines,3))+chunk(b"IEND",b""))


def _family(member):
    return FAMILY+"."+str(member)


def _count(db,site,family):
    prefix=op._key(site,family,"")
    return db.execute("SELECT COUNT(*) FROM meta WHERE key>=? AND key<?",
                      (prefix,prefix[:-1]+"/")).fetchone()[0]


def attach(db,ctx,mail,photo):
    _pixels(photo)
    site, member=ctx["site"],ctx["member_id"]
    limits = photo_limits(get_profile(db,site)["profile"])
    ensure(_count(db,site,FAMILY)<limits["site"] and
           _count(db,site,_family(member))<limits["member"],
           "Der Bildspeicher für dieses Testkonto oder Studio ist voll. "
           "Ohne Bild einreichen oder das Studio um Freigabe von Speicher bitten.")
    op._save(db,site,_family(member),mail["id"],photo)
    mail["photo"]=True


def target(db,ctx,d):
    mid=op._identifier(d.get("id"))
    mail=op._get(db,ctx["site"],"mail",mid)
    ensure(ctx["role"] in op.MAIL and mail and mail["id"]==mid and
           mail.get("appMember") and mail["appMember"]==mail["member_id"] and
           (mail["state"]=="new" or op._mail_access(db,ctx,mail)),
           "Foto für dieses Postfach nicht verfügbar.",code="ACCESS_DENIED",status=403)
    return mail


def image(db,ctx,mail):
    # Nur nach Prüfung des eigenen Postfachs oder der aktuellen Zuständigkeit.
    ensure(mail.get("photo") is True,"Dieses Foto ist nicht mehr verfügbar. Bitte den Eingang aktualisieren.")
    photo=op._get(db,ctx["site"],_family(mail["appMember"]),mail["id"])
    content=_png(*_pixels(photo))
    action="member.photo" if ctx["role"]=="member" else "ops.photo"
    audit(db,ctx,action,"Eintrag "+str(mail["id"]))
    return "data:image/png;base64,"+base64.b64encode(content).decode("ascii")


def remove(db,ctx,mail,d):
    op._fields(d,"id","confirmed")
    ensure(d.get("confirmed") is True,"Entfernen des Fotos ausdrücklich bestätigen.")
    ensure(mail.get("photo") is True,"Dieses Foto wurde bereits entfernt.")
    site,mid=ctx["site"],mail["id"]
    key=op._key(site,_family(mail["appMember"]),mid)
    db.execute("DELETE FROM meta WHERE key=?",(key,))
    del mail["photo"]
    op._save(db,site,"mail",mid,mail)
    return dict(id=mid,removed=True)
