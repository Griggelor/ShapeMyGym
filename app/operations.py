"""Standortgebundener Betrieb. Alle Schreibvorgänge laufen in der Manager-Transaktion.

Ein Datensatz pro Objekt im vorhandenen, gesicherten meta-Speicher. Versionspräfixe
trennen Betrieb, Journal und Belege. Keine Abhängigkeit von einer Spielumgebung.
"""
from datetime import datetime, timedelta
from email import policy
from email.parser import Parser
from email.errors import MessageError
import hashlib
import json
import re

from . import occupancy, storage3223
from .common import (AppError, SITES, TZ, addmonths, audit, berlin, bound, clean, ensure,
                     iso, now, one, rows, today)

ROLES = ("admin", "service", "tech")
MAIL = ("admin", "service")
EDIT = ("admin", "tech")
CATEGORIES = {"cancel":"Kündigung", "pause":"Pause", "payment":"Zahlung", "device":"Gerät",
              "complaint":"Beschwerde", "other":"Anliegen"}
STATUSES = ("ok", "dirty", "broken", "offline")
LIMIT = 50
ROOT = storage3223.OPS


def _dump(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(data):
    return hashlib.sha256(_dump(data).encode("utf-8")).hexdigest()


def _key(site, family, key):
    return ROOT + site + "." + family + "." + str(key)


def _get(db, site, family, key):
    row = one(db, "SELECT value FROM meta WHERE key=?", (_key(site, family, key),))
    return json.loads(row["value"]) if row else None


def _save(db, site, family, key, value):
    db.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)",
               (_key(site, family, key), _dump(value)))


def _all(db, site, family):
    prefix = _key(site, family, "")
    # ASCII-Schlüssel mit abschließendem Punkt. Der zusammengesetzte Bereich
    # erlaubt Indexzugriff auch bei umfangreichen Quittungs- und Mailbeständen.
    for row in db.execute("SELECT value FROM meta WHERE key>=? AND key<? ORDER BY key",
                          (prefix, prefix[:-1]+"/")):
        yield json.loads(row[0])


def _new_id(db):
    last = _get(db, "all", "seq", "id") or 0
    _save(db, "all", "seq", "id", last+1)
    return last+1


def _fields(d, *names):
    ensure(d.keys() <= set(names), "Unbekanntes Feld. Eingaben und Programmversion prüfen.")


def _identifier(value):
    ensure(type(value) is int and 0 < value < 10**18, "Eintrag erneut auswählen.")
    return value


def _text(value, maximum, *, multiline=False, optional=False):
    s = clean(value, maximum, required=not optional)
    s = s.replace("\r\n","\n").replace("\r","\n")
    ensure(not any((ord(c)<32 and not (multiline and c in "\n\t")) or
                   127<=ord(c)<=159 or 0xd800<=ord(c)<=0xdfff for c in s),
           "Bitte den Text ohne Steuerzeichen einfügen.")
    return s


def _note(d, required=False):
    return _text(d.get("note", ""), 600, optional=not required, multiline=True)


def _code(value, *, optional=False):
    ensure(type(value) is str and ((optional and value == "") or
                                 re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", value)),
           "Gerätekennung mit 1 bis 48 Buchstaben, Ziffern, Bindestrich oder Unterstrich angeben.")
    return value


def _stamp():
    return berlin().strftime("%Y-%m-%dT%H:%M")


def _task(db, ctx, title, due, member=None):
    return db.execute("""INSERT INTO tasks(site,title,member_id,due,created)
                       VALUES(?,?,?,?,?)""", (ctx["site"],title,member,due,now())).lastrowid


def _finish_task(db, ctx, tid):
    if tid:
        row = one(db, "SELECT * FROM tasks WHERE site=? AND id=?", (ctx["site"],tid))
        ensure(row, "Zugeordnete Aufgabe fehlt. Bitte Zuordnung prüfen.")
        db.execute("UPDATE tasks SET status='Erledigt' WHERE site=? AND id=?", (ctx["site"],tid))


def _parse_mail(d):
    if "eml" not in d:
        _fields(d, "sender", "subject", "body", "message_id")
        return (d.get("sender"), d.get("subject"), d.get("body"), d.get("message_id",""))
    _fields(d, "eml")
    raw = _text(d["eml"], 40000, multiline=True).lstrip("\ufeff")
    # Nur Plaintext. Keine URL-Aufrufe, keine Verarbeitung von Anhängen oder HTML.
    try:
        msg = Parser(policy=policy.default).parsestr(raw)
        ensure(len(msg.get_all("from", []))==len(msg.get_all("subject", []))==1
               and len(msg.get_all("message-id", []))<=1,
               "Eindeutigen Absender und Betreff der E-Mail prüfen.")
        header = msg["from"]
        ensure(not header.defects and len(header.addresses)==1,
               "E-Mail benötigt genau eine gültige Absenderadresse.")
        part = msg.get_body(preferencelist=("plain",))
        ensure(part is not None and not part.is_attachment() and not part.defects,
               "E-Mail mit lesbarem Textteil auswählen. HTML und Anhänge werden nicht übernommen.")
        # Browser-Import liefert bereits einen Unicode-String. Ohne separate
        # Transferkodierung kann dessen Text direkt übernommen werden.
        transfer = str(part.get("Content-Transfer-Encoding","")).lower().strip()
        ensure(transfer in ("","7bit","8bit","binary","base64","quoted-printable"),
               "Die Transferkodierung der E-Mail wird nicht unterstützt.")
        if transfer in ("base64","quoted-printable"):
            body = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8","strict")
        else:
            body = part.get_payload()
        ensure(not part.defects, "Der Textteil der E-Mail ist beschädigt.")
        return header.addresses[0].addr_spec, str(msg["Subject"]), body, str(msg.get("Message-ID",""))
    except AppError:
        raise
    except (ValueError,TypeError,AttributeError,LookupError,RecursionError,MessageError,OverflowError):
        raise AppError("E-Mail konnte nicht gelesen werden. Absender, Textteil und Zeichensatz prüfen.") from None


def _suggest(subject, body):
    s = (subject+" "+body).casefold()
    for category, terms in (
        ("cancel", ("kündig","kuendig","vertragsende")),
        ("pause", ("paus","ruhend","stillleg")),
        ("device", ("gerät","defekt","laufband","ergometer")),
        ("payment", ("rechnung","beitrag","abbuch","zahlung","lastschrift")),
        ("complaint", ("beschwer","unzufrieden","schmutz","lärm","unsauber"))):
        if any(term in s for term in terms):
            return category
    return "other"


def _mail(db, ctx, d):
    site = ctx["site"]
    sender, subject, body, message_id = _parse_mail(d)
    sender = _text(sender,254).casefold()
    ensure(re.fullmatch(r"[^<>,;@\s]+@[^<>,;@\s]+\.[^<>,;@\s]+",sender),
           "Bitte eine einzelne Absenderadresse mit Domain angeben.")
    subject = _text(subject,180)
    body = _text(body,6000,multiline=True)
    message_id = _text(message_id,240,optional=True)
    content = _digest([sender,subject,body])
    identity = _digest(["header",message_id]) if message_id else _digest(["content",content])
    seen = _get(db, site, "identity", identity)
    if seen:
        ensure(seen["content"]==content, "Message-ID bereits mit anderem Inhalt eingelesen. Bitte Eingang prüfen.")
        return {"id":seen["id"], "duplicate":True}
    mid = _new_id(db)
    mail = dict(id=mid,sender=sender,subject=subject,body=body,received=_stamp(),receivedFold=berlin().fold,state="new",
                category=_suggest(subject,body),member_id=None,task_id=None,note="")
    _save(db,site,"mail",mid,mail)
    _save(db,site,"identity",identity,dict(content=content,id=mid))
    return {"id":mid}


def _mail_access(db,ctx,mail):
    """Die aktuelle Zuständigkeit wird auch nach dem Öffnen des Formulars erneut geprüft."""
    task = one(db,"SELECT owner,member_id FROM tasks WHERE site=? AND id=?",
               (ctx["site"],mail["task_id"]))
    return bool(task and task["member_id"]==mail["member_id"] and
                (not task["owner"] or task["owner"]==ctx["user"] or ctx["role"]=="admin"))


def _draft_target(db,ctx,d):
    mid = _identifier(d.get("id"))
    task = _identifier(d.get("task_id"))
    mail = _get(db,ctx["site"],"mail",mid)
    ensure(mail and mail["task_id"]==task and mail["state"] in ("assigned","closed"),
           "Nachricht und zugehörige Aufgabe im Posteingang erneut auswählen.")
    ensure(_mail_access(db,ctx,mail),"Bitte die Zuständigkeit der Aufgabe prüfen.",
           code="ACCESS_DENIED",status=403)
    return mail


def _last_release(mail):
    """Zuletzt durch eine Folgemeldung abgeschlossene Entwurfsrunde."""
    return mail["history"][-1]["reply"]["revision"] if mail.get("history") else 0


def _service_state(db,ctx,mail,*,timeline=False):
    """Einen Postvorgang ausschließlich anhand der bestätigten Prüfaufgabe verfolgen."""
    site,mid=ctx["site"],mail["id"]
    link=_get(db,site,"serviceLink",mid)
    if not link:
        return None
    hold=link["hold"]
    state=dict(revision=link["revision"],phase="detached",hold=hold,code=link["code"])
    if timeline:
        state["history"]=[_get(db,site,"serviceLog",f"{mid}.{n}") for n in
                          range(link["revision"],max(0,link["revision"]-8),-1)]
    fingerprint=[link["revision"]]
    if hold:
        code=link["code"]
        device=_get(db,site,"asset",code)
        ensure(device and device["id"]==link["asset"],"Zugeordnetes Gerät in der Geräteakte prüfen.")
        current=device["task_id"]==hold
        job=_get(db,site,"repair",code) if current else None
        if not job:
            job=_get(db,site,"servicePhase",hold)
        if job:
            ensure(job["code"]==code and job["task_id"]==hold,"Auftragszuordnung prüfen.")
        state.update(current=current,phase=job["state"] if job else ("blocked" if current else "unknown"),
                     at=job["at"] if job else link["at"],anotherHold=bool(not current and device["task_id"]))
        if job and ctx["role"] in EDIT and job.get("id"):
            state["repairId"]=job["id"]
        fingerprint.extend((device["revision"],current,job and job.get("id"),job and job.get("revision"),
                            state["phase"]))
    state["version"]=_digest(fingerprint)
    return state


def _service_version(db,ctx,mail):
    return (_service_state(db,ctx,mail) or {}).get("version")


def _service_link(db,ctx,mail,d):
    site,mid=ctx["site"],mail["id"]
    ensure(mail["state"]=="assigned" and mail["category"]=="device",
           "Ein offenes Geräteanliegen auswählen.")
    ensure(d.get("confirmed") is True,"Zuordnung ausdrücklich bestätigen.")
    ensure(type(d.get("followups")) is int and d["followups"]==len(mail.get("history",[])),
           "Neue Rückmeldung eingegangen. Bitte den Verlauf erneut prüfen.")
    current=_service_state(db,ctx,mail)
    ensure(d.get("serviceVersion")==(current or {}).get("version"),
           "Der Gerätebezug wurde geändert. Bitte den Posteingang neu laden.")
    action=d.get("action")
    common=("id","task_id","action","code","deviceRevision","hold","confirmed","followups","serviceVersion","note")
    _fields(d,*common,*(("status",) if action=="report" else ()))
    note=_note(d,True)
    code=_code(d.get("code"))
    device=_get(db,site,"asset",code)
    ensure(device and device["revision"]==_identifier(d.get("deviceRevision")),
           "Die Meldung ist nicht mehr aktuell. Geräteansicht neu laden.")
    if action=="detach":
        ensure(current and current["code"]==code and current["hold"]==_identifier(d.get("hold")),
               "Nur die bestehende Zuordnung kann aufgelöst werden.")
        hold=None
    else:
        ensure(not current or not current["hold"],"Die bestehende Verbindung zuerst getrennt prüfen.")
        if action=="report":
            ensure(device["status"]=="ok" and not device["task_id"] and "hold" not in d,
                   "Die bestehende Sperre prüfen und ausdrücklich verknüpfen.")
            ensure(d.get("status") in ("broken","offline","dirty"),"Eine Störung wählen.")
            # Die technische Meldung enthält keine Nachrichteninhalte oder Personenreferenzen.
            _device(db,ctx,dict(code=code,status=d["status"],note="Störung im Studio festgestellt."),False)
            device=_get(db,site,"asset",code)
        else:
            ensure(action=="attach" and device["status"]!="ok" and device["task_id"]==_identifier(d.get("hold")),
                   "Die aktuelle Prüfaufgabe auswählen.")
        hold=device["task_id"]
        ensure(hold and one(db,"SELECT id FROM tasks WHERE site=? AND id=?",(site,hold)),
               "Die technische Prüfaufgabe fehlt.")
    revision=(current or {}).get("revision",0)+1
    entry=dict(id=mid,revision=revision,action=action,code=code,asset=device["id"],hold=hold,
               actor=ctx["user"],at=_stamp(),fold=berlin().fold,note=note)
    _save(db,site,"serviceLink",mid,entry)
    _save(db,site,"serviceLog",f"{mid}.{revision}",dict(entry,hold=hold or current["hold"]))
    return dict(id=mid,revision=revision,hold=hold)


def _service_update(db,ctx,hold,code,job=None):
    """Letzten Werkstattstand auch nach Ende des Geräteauftrags separat verfügbar halten."""
    state=dict(code=code,task_id=hold,state="released",at=_stamp())
    if job:
        state.update(id=job["id"],revision=job["revision"],state=job["state"],at=job["at"])
    _save(db,ctx["site"],"servicePhase",hold,state)


def _draft(db,ctx,mail,d):
    """Interner Text, unveränderbare Versionen, kein Versandauftrag."""
    ensure(mail["state"]=="assigned" and not mail.get("published"),
           "Abgeschlossene Nachrichten und freigegebene Antworten sind schreibgeschützt.")
    site,mid = ctx["site"],mail["id"]
    old = _get(db,site,"draft",mid)
    revision = old["revision"] if old else 0
    active = old if revision>_last_release(mail) else None
    ensure(type(d.get("revision")) is int and d["revision"]==revision,
           "Der Entwurf hat eine neue Version. Text sichern und den Posteingang neu laden.")
    stamp=None
    if "reviewed" in d:
        _fields(d,"id","task_id","revision","reviewed","serviceVersion")
        stamp=_service_version(db,ctx,mail)
        ensure(stamp==d.get("serviceVersion"),"Die Störung hat sich geändert. Aktuellen Stand vor der Prüfung laden.")
        ensure(active and (not active["reviewed"] or active.get("serviceVersion")!=stamp) and d["reviewed"] is True,
               "Erst einen Entwurf speichern und diese Version ausdrücklich prüfen.")
        body = old["body"]
        reviewed = True
    else:
        _fields(d,"id","task_id","revision","body")
        body = _text(d.get("body"),6000,multiline=True)
        ensure(not active or active["body"]!=body,"Der Text ist bereits gespeichert.")
        reviewed = False
    entry = dict(revision=revision+1,body=body,actor=ctx["user"],at=_stamp(),reviewed=reviewed)
    if reviewed and stamp:
        entry["serviceVersion"]=stamp
    _save(db,site,"draftlog",f"{mid}.{revision+1}",entry)
    _save(db,site,"draft",mid,entry)
    return dict(id=mid,revision=revision+1,reviewed=reviewed)


def _drafts(db,ctx,d):
    _fields(d,"id","task_id","before")
    mail = _draft_target(db,ctx,d)
    site,mid = ctx["site"],mail["id"]
    newest = _get(db,site,"draft",mid)
    start = newest["revision"] if newest else 0
    if "before" in d:
        start = min(start,_identifier(d["before"])-1)
    stop = max(0,start-10)
    items = [_get(db,site,"draftlog",f"{mid}.{n}") for n in range(start,stop,-1)]
    ensure(all(items),"Der Versionsverlauf ist unvollständig. Datenbestand prüfen.")
    return dict(id=mid,site=site,records=items,before=stop+1 if stop else None)


def _close_version(mail,draft):
    return _digest([mail["id"],mail["task_id"],mail["state"],len(mail.get("history",[])),
                    (draft or {}).get("revision",0),(mail.get("published") or {}).get("revision",0)])


def _process_mail(db,ctx,d,close):
    site = ctx["site"]
    mid = _identifier(d.get("id"))
    mail = _get(db,site,"mail",mid)
    ensure(mail, "Nachricht nicht verfügbar. Bitte den Eingang aktualisieren.")
    if close:
        _fields(d,"id","note","followups","serviceVersion","closeVersion")
        ensure(type(d.get("followups",0)) is int and d.get("followups",0)==len(mail.get("history",[])),
               "Es gibt eine neue Folgemeldung. Posteingang neu laden und Verlauf prüfen.")
        ensure(mail["state"]=="assigned","Zuerst prüfen und eine Aufgabe anlegen. Erledigte Nachrichten sind abgeschlossen.")
        ensure(_mail_access(db,ctx,mail),
               "Die Aufgabe ist einem anderen Teammitglied zugewiesen.")
        ensure(_service_version(db,ctx,mail)==d.get("serviceVersion"),
               "Die Störung hat sich geändert. Bitte vor dem Abschluss erneut prüfen.")
        # Version 3.21 kennt die zusätzliche Marke noch nicht.
        if "closeVersion" in d:
            ensure(d["closeVersion"]==_close_version(mail,_get(db,site,"draft",mid)),
                   "Der Entwurf oder die Freigabe hat sich geändert. Posteingang neu laden und erneut prüfen.",
                   status=409,code="DB_CONFLICT")
        mail.update(state="closed",closed=_stamp(),closedFold=berlin().fold,resolution=_note(d,True),closed_by=ctx["user"])
        _finish_task(db,ctx,mail["task_id"])
    else:
        _fields(d,"id","category","member_id","note","due","confirmed","code")
        ensure(mail["state"]=="new", "Nachricht wurde bereits bearbeitet.")
        category = d.get("category")
        ensure(type(category) is str and category in CATEGORIES, "Bitte eine Kategorie auswählen.")
        member = d.get("member_id")
        if mail.get("appMember"):
            ensure(member==mail["appMember"],"Die Anfrage gehört zum ursprünglichen Mitgliedskonto.")
        ensure(type(d.get("confirmed",False)) is bool, "Bestätigung der Zuordnung prüfen.")
        if member is not None:
            bound(db,ctx,"members",_identifier(member))
            ensure(d.get("confirmed") is True,"Bitte Identität und Mitgliedszuordnung ausdrücklich bestätigen.")
        note = _note(d)
        due = iso(d.get("due",today())).isoformat()
        # Die Aufgabenliste ist auch für andere Rollen sichtbar. Kein Mailtext,
        # Absender oder Betreff. Die Mitgliedsnummer wird nur explizit bestätigt.
        code = _code(d.get("code",""),optional=True)
        if code:
            ensure(category=="device" and _get(db,site,"asset",code),
                   "Bei einem Geräteanliegen ein Gerät dieses Standorts wählen.")
            mail["code"] = code
        target = CATEGORIES[category] + ((" "+code) if code else "")
        task_id = _task(db,ctx,f"Posteingang #{mid} · {target} prüfen",due,member)
        mail.update(state="assigned",task_id=task_id,member_id=member,note=note,
                    assigned_by=ctx["user"],assigned=_stamp(),assignedFold=berlin().fold,category=category)
    _save(db,site,"mail",mid,mail)
    return {"id":mid,"task_id":mail["task_id"]}


def _repair_record(db,ctx,job,step,device,note):
    """Ein unveränderlicher Eintrag pro Übergang, mit fortlaufender Auftragsversion."""
    job.update(revision=job["revision"]+1,note=note,at=_stamp(),fold=berlin().fold,
               actor=ctx["user"],deviceRevision=device["revision"])
    _service_update(db,ctx,job["task_id"],job["code"],job)
    rec = dict(job,id=_new_id(db),repairId=job["id"],entry="repair",step=step)
    _save(db,ctx["site"],"assetlog",rec["id"],rec)
    if job["state"] in ("accepted","cancelled"):
        db.execute("DELETE FROM meta WHERE key=?",(_key(ctx["site"],"repair",job["code"]),))
    else:
        _save(db,ctx["site"],"repair",job["code"],job)
    return dict(id=job["id"],state=job["state"],revision=job["revision"],
                deviceRevision=device["revision"],recordId=rec["id"])


def _repair(db,ctx,d):
    site = ctx["site"]
    code = _code(d.get("code"))
    device = _get(db,site,"asset",code)
    ensure(device and device["status"]!="ok" and device["task_id"],
           "Für einen Reparaturauftrag muss eine Gerätesperre vorliegen.")
    ensure(_identifier(d.get("deviceRevision"))==device["revision"],
           "Der Gerätezustand wurde aktualisiert. Bitte die neue Meldung prüfen.")
    job = _get(db,site,"repair",code)
    note = _note(d,True)
    step = d.get("step")
    keys = ("step","code","note","deviceRevision")
    if step=="assign":
        _fields(d,*keys,"task_id","assetRevision","contractor","due")
        ensure(not job,"Zu diesem Gerät gibt es bereits einen offenen Auftrag.")
        ensure(_identifier(d.get("task_id"))==device["task_id"],
               "Die Sperre hat sich geändert. Prüfaufgabe erneut öffnen.")
        asset = _profile(db,site,code)
        ensure(type(d.get("assetRevision")) is int and d["assetRevision"]==asset["revision"],
               "Die Geräteakte hat sich geändert. Auftrag neu öffnen.")
        due = iso(d.get("due")).isoformat()
        ensure(due>=today(),"Als Reparaturfrist heute oder einen späteren Tag angeben.")
        contractor = _text(d.get("contractor"),100)
        job = dict(id=_new_id(db),code=code,task_id=device["task_id"],revision=0,
                   contractor=contractor,due=due,serial=asset["serial"],assetRevision=asset["revision"],
                   state="assigned",scope=note,proof="",assignedAt=_stamp())
    else:
        ensure(job and _identifier(d.get("id"))==job["id"] and job["task_id"]==device["task_id"]
               and _identifier(d.get("revision"))==job["revision"],
               "Auftrag nicht mehr aktuell. Geräteansicht neu laden.")
        keys += ("id","revision")
        if step=="report":
            _fields(d,*keys,"proof")
            ensure(job["state"] in ("assigned","rework"),"Die Rückmeldung liegt bereits vor.")
            proof = _text(d.get("proof"),100)
            # Eine verlorene Empfangsbestätigung wird über die Auftragskennung
            # beantwortet. Derselbe Beleg darf keine weitere Arbeit quittieren.
            ref = _digest([job["contractor"].casefold(),proof.casefold()])
            ensure(not _get(db,site,"repairproof",ref),
                   "Dieser Nachweis wurde für den Dienstleister bereits erfasst. Referenz prüfen.")
            _save(db,site,"repairproof",ref,job["id"])
            job.update(state="reported",proof=proof)
        elif step=="rework":
            _fields(d,*keys)
            ensure(job["state"]=="reported","Zuerst die Rückmeldung dokumentieren.")
            job["state"] = "rework"
        elif step=="accept":
            _fields(d,*keys,"inspected")
            ensure(job["state"]=="reported" and job["proof"],
                   "Abnahme erst nach aktueller Rückmeldung mit Nachweis möglich.")
            ensure(d.get("inspected") is True,"Prüfung und Freigabe ausdrücklich bestätigen.")
            job["state"] = "accepted"
            # Die Sperre wird in derselben Transaktion über den normalen
            # Freigabeweg beendet. Interne Auftragsdetails bleiben in der Akte.
            receipt = _repair_record(db,ctx,job,step,device,note)
            result = _device(db,ctx,dict(code=code,revision=d["deviceRevision"],inspected=True,
                                         note=f"Abnahme zu Reparaturauftrag #{job['id']}"),True)
            return dict(receipt,deviceRevision=result["revision"])
        elif step=="cancel":
            _fields(d,*keys,"confirmed")
            ensure(d.get("confirmed") is True,"Stornierung ausdrücklich bestätigen.")
            job["state"] = "cancelled"
        else:
            raise AppError("Bearbeitungsschritt für den Reparaturauftrag auswählen.")
    # Ein abgebrochener Auftrag und ein gesetztes Aufgabenhäkchen sind keine
    # technische Freigabe. Die zugehörige Prüfaufgabe bleibt bis zur Abnahme.
    db.execute("UPDATE tasks SET status='Offen' WHERE site=? AND id=?",(site,device["task_id"]))
    return _repair_record(db,ctx,job,step,device,note)


def _device(db,ctx,d,release):
    site = ctx["site"]
    code = _code(d.get("code"))
    device = _get(db,site,"asset",code)
    if release:
        _fields(d,"code","note","revision","inspected")
        ensure(device and device["status"]!="ok","Dieses Gerät hat keine offene Sperre.")
        ensure(not _get(db,site,"repair",code),"Offenen Reparaturauftrag zuerst prüfen und abnehmen.")
        ensure(_identifier(d.get("revision"))==device["revision"],
               "Seit der Auswahl liegt eine Änderung vor. Das Gerät bitte erneut prüfen.")
        ensure(type(d.get("inspected",False)) is bool and
               (device["reported"]=="ok" or d.get("inspected") is True),
               "Das Gerät meldet noch eine Störung. Vor Ort prüfen und Korrektur bestätigen.")
        note = _note(d,True)
        phase=_get(db,site,"servicePhase",device["task_id"])
        if not phase or phase["state"]!="accepted":
            _service_update(db,ctx,device["task_id"],code)
        _finish_task(db,ctx,device["task_id"])
        device.update(status="ok",reported="ok",task_id=None)
    else:
        _fields(d,"code","name","status","note")
        status = d.get("status")
        ensure(status in STATUSES,"Bitte einen bekannten Gerätezustand melden.")
        note = _note(d)
        if not device:
            ensure(sum(1 for _ in _all(db,site,"asset"))<500, "Inventargrenze von 500 Geräten erreicht.")
            device = dict(id=_new_id(db),code=code,name=_text(d.get("name"),80),
                          revision=0,status="ok",task_id=None,events=[])
        if "name" in d:
            ensure(_text(d["name"],80)==device["name"],
                   "Kennung und Gerätename stimmen nicht überein. Inventar prüfen.")
        device["reported"] = status
        if status!="ok":
            # Neue Messungen werden übernommen. Die erste Sperre bleibt bis
            # zur ausdrücklichen Prüfung als eigener Arbeitsvorgang bestehen.
            device["status"] = status
            if device["task_id"] is None:
                device["task_id"] = _task(db,ctx,"Gerät "+device["name"]+" ("+code+") prüfen",today())
            else:
                db.execute("UPDATE tasks SET status='Offen' WHERE site=? AND id=?",
                           (site,device["task_id"]))
    device.update(note=note,updated=_stamp(),revision=device["revision"]+1)
    event = dict(at=device["updated"],fold=berlin().fold,actor=ctx["user"],status=device["status"],
                 reported=device["reported"],note=note,revision=device["revision"],
                 kind="release" if release else "signal",inspected=d.get("inspected",False))
    device["events"] = [event]+device["events"][:7]
    _save(db,site,"journal",f"{device['id']}.{device['revision']}",event)
    _save(db,site,"asset",code,device)
    if not release and device["reported"]!="ok":
        job = _get(db,site,"repair",code)
        if job and job["state"]=="reported":
            job["state"] = "rework"
            _repair_record(db,ctx,job,"fault",device,"Neue Störungsmeldung nach Rückmeldung. Erneute Prüfung nötig.")
    return dict(id=device["id"],revision=device["revision"],status=device["status"])


def _profile(db,site,code):
    """Die Akte versioniert Stammdaten unabhängig von laufenden Zustandsmeldungen."""
    return _get(db,site,"profile",code) or dict(revision=0,serial="",responsible="",contractor="",note="")


def _asset(db,ctx,d):
    _fields(d,"code","revision","serial","responsible","contractor","note","reason")
    site = ctx["site"]
    code = _code(d.get("code"))
    ensure(_get(db,site,"asset",code),"Gerät fehlt im Inventar. Bitte erneut auswählen.")
    previous = _profile(db,site,code)
    ensure(type(d.get("revision")) is int and previous["revision"]==d["revision"],
           "Die Akte wurde zwischenzeitlich geändert. Gerät erneut öffnen.")
    serial = _text(d.get("serial"),80)
    if serial!=previous["serial"]:
        ensure(not _get(db,site,"repair",code),
               "Vor einem Seriennummernwechsel den offenen Reparaturauftrag klären.")
    responsible = _text(d.get("responsible"),80)
    contractor = _text(d.get("contractor",""),100,optional=True)
    change = bool(previous["serial"] and serial!=previous["serial"])
    reason = _text(d.get("reason",""),200,optional=not change)
    fields = dict(serial=serial,responsible=responsible,contractor=contractor,note=_note(d))
    ensure(any(previous[k]!=v for k,v in fields.items()),"Die Angaben sind bereits gespeichert.")
    for other in _all(db,site,"profile"):
        ensure(other["code"]==code or other["serial"].casefold()!=serial.casefold(),
               "Die Seriennummer ist am Standort bereits in Verwendung.")
    rec = dict(id=_new_id(db),code=code,revision=previous["revision"]+1,at=_stamp(),
               actor=ctx["user"],reason=reason,previousSerial=previous["serial"] if change else "",
               **fields)
    _save(db,site,"profile",code,rec)
    _save(db,site,"assetlog",rec["id"],dict(rec,entry="asset"))
    return dict(id=rec["id"],revision=rec["revision"])


def _dossier(db,ctx,d):
    """Rückwärts blättern mit stabiler Obergrenze auch bei gleichzeitigem Neueingang."""
    _fields(d,"code","before")
    site = ctx["site"]
    code = _code(d.get("code"))
    device = _get(db,site,"asset",code)
    ensure(device,"Gerät fehlt im Inventar. Bitte erneut auswählen.")
    before = _identifier(d["before"]) if "before" in d else 10**18
    records = []
    for family,entry in (("assetlog","asset"),("completion","report"),("stopped","stop")):
        for item in _all(db,site,family):
            if item["code"]==code and item["id"]<before:
                item.setdefault("entry",entry)
                records.append(item)
    records.sort(key=lambda r:r["id"],reverse=True)
    return dict(site=site,code=code,name=device["name"],profile=_profile(db,site,code),
                records=records[:20],before=records[19]["id"] if len(records)>20 else None)


def _assignment(d,default=""):
    lead = d.get("leadDays",0)
    ensure(type(lead) is int and 0<=lead<=365,"Vorlauf von 0 bis 365 Tagen wählen.")
    responsible = _text(d.get("responsible",default),80,optional=True)
    return dict(responsible=responsible,leadDays=lead)


def _assign(db,ctx,d):
    _fields(d,"id","revision","responsible","leadDays")
    site = ctx["site"]
    pid = _identifier(d.get("id"))
    plan = _get(db,site,"plan",pid)
    ensure(plan and plan["due"] and _identifier(d.get("revision"))==plan["revision"],
           "Termin wurde inzwischen bearbeitet. Kalender aktualisieren.")
    ensure("leadDays" in d and "responsible" in d,"Zuständigkeit und Vorlauf angeben.")
    changes = _assignment(d)
    ensure(changes["responsible"],"Eine zuständige Person oder Gruppe angeben.")
    ensure(any(plan.get(k,0 if k=="leadDays" else "")!=v for k,v in changes.items()),
           "Die Zuständigkeit und der Vorlauf sind bereits gespeichert.")
    rec = dict(id=_new_id(db),at=_stamp(),actor=ctx["user"],plan_id=pid,code=plan["code"],
               title=plan["title"],entry="assign",revision=plan["revision"]+1,
               oldResponsible=plan.get("responsible",""),oldLeadDays=plan.get("leadDays",0),
               **changes)
    _save(db,site,"assetlog",rec["id"],rec)
    plan.update(**changes,revision=rec["revision"])
    _save(db,site,"plan",pid,plan)
    return dict(id=pid,revision=plan["revision"])


def _plan(db,ctx,d):
    _fields(d,"code","title","kind","due","months","responsible","leadDays")
    site = ctx["site"]
    code = _code(d.get("code",""),optional=True)
    ensure(not code or _get(db,site,"asset",code),"Gerät fehlt im Inventar. Bitte erneut auswählen.")
    title = _text(d.get("title"),120)
    kind = d.get("kind")
    ensure(kind in ("inspection","maintenance"), "Prüfung oder Wartung auswählen.")
    months = d.get("months")
    ensure(type(months) is int and 0<=months<=120,"Rhythmus von 0 bis 120 Monaten angeben.")
    due = iso(d.get("due")).isoformat()
    for old in _all(db,site,"plan"):
        ensure(not (old["code"]==code and old["kind"]==kind and old["due"]==due
                    and old["title"].casefold()==title.casefold()),
               "Für diesen Tag besteht bereits der gleiche Termin.")
    settings = _assignment(d,_profile(db,site,code)["responsible"] if code else "")
    pid = _new_id(db)
    plan = dict(id=pid,code=code,title=title,kind=kind,due=due,months=months,
                anchor=due,latest="",revision=1,**settings)
    _save(db,site,"plan",pid,plan)
    return dict(id=pid,revision=1)


def _next(plan, threshold):
    """Erster Serientermin NACH threshold. Der 31. bleibt auch nach Februar Anker."""
    n = plan["months"]
    if not n:
        return ""
    anchor = iso(plan["anchor"])
    distance = (threshold.year-anchor.year)*12+threshold.month-anchor.month
    steps = max(1,distance//n)
    option = addmonths(anchor,n*steps)
    if option<=threshold:
        option = addmonths(anchor,n*(steps+1))
    return option.isoformat() if option.year<=2150 else ""


def _report(db,ctx,plan,d,rec):
    """Ein alter Vermerk ist kein Nachweis einer bestandenen Prüfung."""
    code = plan["code"]
    asset = _profile(db,ctx["site"],code)
    detailed = bool({"performedBy","costCent","result","assetRevision"} & d.keys())
    if "assetRevision" in d:
        ensure(type(d["assetRevision"]) is int and asset["revision"]==d["assetRevision"],
               "Die Geräteakte hat sich geändert. Bericht und Seriennummer erneut prüfen.")
    if detailed and asset["revision"]:
        ensure("assetRevision" in d,"Die Version der Geräteakte muss bestätigt werden.")
    cost = d.get("costCent")
    ensure(cost is None or type(cost) is int and 0<=cost<=9_999_999,
           "Kosten in ganzen Cent von 0 bis 9.999.999 angeben oder leer lassen.")
    result = d.get("result")
    ensure(not detailed or result in ("passed","advisory","failed"),
           "Prüfergebnis oder Wartungsergebnis auswählen.")
    rec.update(result=result if detailed else "recorded",costCent=cost,
               performedBy=_text(d.get("performedBy"),100) if detailed else "",
               assetRevision=asset["revision"],serial=asset["serial"],contractor=asset["contractor"],
               responsible=plan.get("responsible",""),leadDays=plan.get("leadDays",0),at=_stamp(),atFold=berlin().fold)
    if result=="failed":
        if code:
            # Das Sperrverfahren führt höchstens eine offene Aufgabe je Gerät.
            _device(db,ctx,dict(code=code,status="broken",note=f"Negativer Befund · Bericht #{rec['id']}"),False)
            rec["task_id"] = _get(db,ctx["site"],"asset",code)["task_id"]
        else:
            rec["task_id"] = _task(db,ctx,f"Mangel im Studio klären · Bericht #{rec['id']}",today())


def _complete(db,ctx,d,stop=False):
    if stop:
        _fields(d,"id","revision","note")
    else:
        _fields(d,"id","revision","note","result","performedBy","costCent","assetRevision")
    site = ctx["site"]
    pid = _identifier(d.get("id"))
    plan = _get(db,site,"plan",pid)
    ensure(plan and plan["due"] and _identifier(d.get("revision"))==plan["revision"],
           "Termin wurde inzwischen bearbeitet. Kalender aktualisieren.")
    current = today()
    ensure(stop or current>plan["latest"],"Dieser Plan wurde heute bereits abgeschlossen.")
    next_date = "" if stop else _next(plan,max(iso(current),iso(plan["due"])))
    detail = _note(d,True)
    rec = dict(id=_new_id(db),plan_id=pid,date=current,actor=ctx["user"],note=detail,next=next_date,
               **{k:plan[k] for k in ("kind","code","title","due","revision")})
    if not stop:
        _report(db,ctx,plan,d,rec)
    _save(db,site,"stopped" if stop else "completion",rec["id"],rec)
    if stop:
        plan["stopped"] = current
    else:
        plan["latest"] = current
    plan.update(revision=plan["revision"]+1,due=next_date)
    _save(db,site,"plan",pid,plan)
    return dict(id=pid,revision=plan["revision"],next=next_date,recordId=rec["id"])


def _incoming(db,ctx,month,offset,include,mode,focus):
    # Die vollständigen Nachrichten werden nur für die aktuelle Seite aufbewahrt.
    site = ctx["site"]
    incoming = open_total = total = 0
    ranking = []
    order = {"new":0,"assigned":1,"closed":2}
    for item in _all(db,site,"mail"):
        incoming += int(item["received"][:7]==month)
        open_total += int(item["state"]!="closed")
        total+=1
        if not include or (mode!="all" and item["state"]!=mode):continue
        pending=item.get("history") and not item.get("published") and item["state"]=="assigned"
        ranking.append((0 if pending else order[item["state"]],-item["id"]))
    selected = []
    if include:
        ranking.sort()
        if focus:
            index=next((i for i,(_,mid) in enumerate(ranking) if mid==-focus),None)
            if index is not None:offset=(index//LIMIT)*LIMIT
        if offset>=len(ranking):offset=(max(len(ranking)-1,0)//LIMIT)*LIMIT
        for _, mid in ranking[offset:offset+LIMIT]:
            item = _get(db,site,"mail",-mid)
            item["matches"] = [] if item.get("appMember") else rows(db,"""SELECT id,name FROM members WHERE site=? AND email=?
                                         ORDER BY id LIMIT 25""",(site,item["sender"]))
            if item["task_id"]:
                item["canDraft"] = _mail_access(db,ctx,item)
                if item["canDraft"]:
                    if ctx["role"] == "admin" and item.get("requestType") == "deletion":
                        from . import privacy
                        item["deletionReview"] = privacy.management_review(db, ctx, item)
                    item["draft"] = _get(db,site,"draft",item["id"])
                    item["closeVersion"]=_close_version(item,item["draft"])
                    if item["category"]=="device":
                        service=_service_state(db,ctx,item,timeline=True)
                        if service:
                            item["service"]=service
                            if item["draft"] and item["draft"]["reviewed"] and not item.get("published"):
                                item["needsReview"]=item["draft"].get("serviceVersion")!=service["version"]
                    if item.get("history"):
                        item["draftBase"] = _last_release(item)
                        if item["draft"] and item["draft"]["revision"]<=item["draftBase"]:
                            item["draft"] = None
                else:
                    # Nach einer Übergabe bleibt nur der ursprüngliche Eingang lesbar.
                    item.pop("history",None)
                    item.pop("published",None)
                    item.pop("photo",None)
            selected.append(item)
    return selected,total,incoming,open_total,len(ranking) if include else total,offset


def _kpi_access(db,site,first,end):
    from .access import VISIT_SQL
    hits, denied, visitors, hours, unclear = 0, 0, set(), [0]*24, 0
    for row in db.execute(f"""SELECT member_id, decision, created, pending, {VISIT_SQL} AS visited
                              FROM access_events WHERE site=? AND day>=? AND day<?""",(site,first,end)):
        denied += int(row["decision"]=="denied")
        unclear += int(bool(row["pending"]))
        if not row["visited"]:
            continue
        hits += 1
        if row["member_id"] is not None:
            visitors.add(row["member_id"])
        stamp = datetime.fromisoformat(row["created"])
        hours[stamp.astimezone(TZ).hour] += 1
    return dict(entries=hits,denied=denied,visitors=len(visitors),hours=hours,pending=unclear)


def _calendar(db,ctx,first,end,plans,history,stopped,repairs):
    site = ctx["site"]
    can_mail = ctx["role"] in MAIL
    entries = []
    def add(date,title,kind,rid,code="",time=""):
        entries.append(dict(date=date,title=title,kind=kind,id=rid,code=code,time=time))
    places = booked = classes = 0
    courses = rows(db,"""SELECT c.id,c.title,c.starts,c.capacity,COUNT(b.id) AS booked
                          FROM courses c LEFT JOIN bookings b ON c.id=b.course_id AND c.site=b.site
                          WHERE c.site=? AND c.starts>=? AND c.starts<? GROUP BY c.id""",
                   (site,first,end))
    for c in courses:
        places += c["capacity"]
        booked += c["booked"]
        classes += 1
        if can_mail:
            add(c["starts"][:10],c["title"],"course",c["id"],time=c["starts"][11:16])
    if can_mail:
        for task in db.execute("""SELECT id,title,due FROM tasks
                                  WHERE site=? AND status='Offen' AND due>=? AND due<?""",
                               (site,first,end)):
            add(task["due"],task["title"],"task",task["id"])
    for p in plans:
        due = p["due"]
        if first<=due<end:
            add(due,p["title"],p["kind"],p["id"],p["code"])
        elif due<first and p["months"]:
            # Eine Vorschau ist kein ausgestellter oder abschließbarer Auftrag.
            forecast = _next(p,iso(first)-timedelta(days=1))
            if first<=forecast<end:
                add(forecast,p["title"],"forecast",p["id"],p["code"])
    for r in history:
        add(r["date"],r["title"],"done",r["id"],r["code"])
    for r in stopped:
        add(r["date"],r["title"],"stopped",r["id"],r["code"])
    for r in repairs.values():
        if first<=r["due"]<end:
            title = {"assigned":"Rückmeldung ausstehend","rework":"Nacharbeit offen","reported":"Abnahme offen"}
            add(r["due"],f"Auftrag #{r['id']} · {title[r['state']]}","repair",r["id"],r["code"])
    entries.sort(key=lambda x:(x["date"],x["time"],x["kind"],x["id"]))
    return entries,dict(classes=classes,places=places,booked=booked,
                        fillRate=(booked*100+places//2)//places if places else None)


def _view(db,ctx,d):
    _fields(d,"month","offset","includeMail","mailFilter","mailFocus")
    site = ctx["site"]
    month = d.get("month",today()[:7])
    ensure(type(month) is str and len(month)==7,"Monat als JJJJ-MM auswählen.")
    start_date = iso(month+"-01")
    offset = d.get("offset",0)
    include = d.get("includeMail",True)
    mode=d.get("mailFilter","all")
    focus=d.get("mailFocus",0)
    if "mailFilter" in d or "mailFocus" in d:
        ensure(ctx["role"] in MAIL,"Kein Zugriff auf die Post.",code="ACCESS_DENIED",status=403)
        ensure(include is True and mode in ("all","new","assigned","closed")
               and type(focus) is int and 0<=focus<2**53,"Postauswahl prüfen.")
    ensure(type(offset) is int and 0<=offset<=10**9 and type(include) is bool,
           "Liste aktualisieren und Seitenauswahl prüfen.")
    first,end = start_date.isoformat(),addmonths(start_date,1).isoformat()
    can = dict(mail=ctx["role"] in MAIL,device=True,edit=ctx["role"] in EDIT,report=True)
    devices = sorted(_all(db,site,"asset"),key=lambda x:(x["status"]=="ok",x["name"],x["code"]))
    plans = sorted((p for p in _all(db,site,"plan") if p["due"]),key=lambda x:(x["due"],x["id"]))
    history = sorted((p for p in _all(db,site,"completion") if first<=p["date"]<end),
                     key=lambda x:(x["date"],x["id"]),reverse=True)
    stopped = sorted((p for p in _all(db,site,"stopped") if first<=p["date"]<end),
                     key=lambda x:(x["date"],x["id"]),reverse=True)
    repairs = {}
    if can["edit"]:
        repairs = {r["code"]:r for r in _all(db,site,"repair")}
        profiles = {r["code"]:r for r in _all(db,site,"profile")}
        for device in devices:
            device["profile"] = profiles.get(device["code"])
            if device["code"] in repairs:
                device["repair"] = repairs[device["code"]]
    else:
        for rec in history:
            for key in ("performedBy","costCent","serial","contractor","responsible","assetRevision"):
                rec.pop(key,None)
    current = berlin().date()
    for plan in plans:
        lead = plan.setdefault("leadDays",0)
        if can["edit"]:
            plan.setdefault("responsible","")
        else:
            plan.pop("responsible",None)
        remaining = (iso(plan["due"])-current).days
        plan["remainingDays"] = remaining
        plan["priority"] = ("late" if remaining<0 else "today" if remaining==0 else
                            "soon" if remaining<=lead else "later")
    mail,count,incoming,open_total,matches,offset = (_incoming(db,ctx,month,offset,include,mode,focus)
        if can["mail"] else ([],0,None,None,0,0))
    extra=dict(mailMatches=matches,mailFilter=mode) if "mailFilter" in d else {}
    calendar, classes = _calendar(db,ctx,first,end,plans,history,stopped,repairs)
    kpi = dict(**classes,**_kpi_access(db,site,first,end),mails=incoming,openMail=open_total,
               blocked=sum(x["status"]!="ok" for x in devices),
               overdue=sum(p["due"]<today() for p in plans),due=sum(first<=p["due"]<end for p in plans),
               completed=len(history),
               occupancy=occupancy.summarize(lambda date:_get(db,site,"meter",date),start_date,end))
    return dict(site=site,today=today(),month=month,mail=mail,mailTotal=count,offset=offset,**extra,
                limit=LIMIT,devices=devices,plans=plans,calendar=calendar,history=history,
                stopped=stopped,kpi=kpi,can=can)


def handle(db,ctx,action,d):
    """Alle Eingänge über denselben autorisierten Managerweg und dessen Transaktion."""
    site,role = ctx["site"],ctx["role"]
    ensure(site in SITES and role in ROLES and (action != "deletionDecision" or role == "admin")
           and (action not in ("mail","triage","close","draft","drafts","serviceLink","photo","removePhoto") or role in MAIL)
           and (action not in ("release","plan","complete","stopPlan","occupancy","asset","assign","dossier","repair") or role in EDIT),
           "Für diese Funktion fehlt die Berechtigung.",code="ACCESS_DENIED",status=403)
    ensure(type(d) is dict)
    if action=="photo":
        from . import message_photo
        _fields(d,"id")
        mail=message_photo.target(db,ctx,d)
        return dict(id=mail["id"],image=message_photo.image(db,ctx,mail))
    if action=="view":
        return _view(db,ctx,d)
    if action=="dossier":
        return _dossier(db,ctx,d)
    if action=="drafts":
        return _drafts(db,ctx,d)
    if action=="devices":
        _fields(d)
        return {"devices":[{k:p[k] for k in ("code","name","status","reported","revision")}
                           for p in _all(db,site,"asset")]}
    ensure(action in ("deletionDecision","mail","triage","close","draft","serviceLink","removePhoto","signal","release","plan","complete","stopPlan","occupancy","asset","assign","repair"),
           "Betriebsfunktion nicht verfügbar.",code="OP_UNKNOWN")
    ensure(db.in_transaction,"Speicherauftrag erfordert eine Transaktion.")
    fields = d.copy()
    rid = fields.pop("request_id",None)
    ensure(type(rid) is str and re.fullmatch(r"[a-zA-Z0-9._:-]{8,100}",rid),
           "Vorgangskennung prüfen und erneut versuchen.")
    key = _digest(rid)
    if action=="removePhoto":
        from . import message_photo
        mail=message_photo.target(db,ctx,fields)
        signature = _digest([action,fields,ctx["user"]])
    elif action in ("draft","serviceLink","deletionDecision"):
        mail = _draft_target(db,ctx,fields)
        signature = _digest([action,fields,ctx["user"]])
    elif action=="repair":
        signature = _digest([action,fields,ctx["user"]])
    else:
        signature = _digest([action,fields])
    seen = _get(db,site,"receipt",key)
    if seen:
        ensure(seen["signature"]==signature,"Diese Vorgangskennung wurde bereits mit anderen Angaben verwendet.")
        return dict(seen["answer"],duplicate=True)
    if action=="removePhoto":
        answer = message_photo.remove(db,ctx,mail,fields)
    elif action=="deletionDecision":
        from . import privacy
        answer = privacy.decide(db,ctx,mail,fields)
    elif action=="mail":
        answer = _mail(db,ctx,fields)
    elif action=="draft":
        answer = _draft(db,ctx,mail,fields)
    elif action=="serviceLink":
        answer = _service_link(db,ctx,mail,fields)
    elif action in ("triage","close"):
        answer = _process_mail(db,ctx,fields,action=="close")
    elif action in ("signal","release"):
        answer = _device(db,ctx,fields,action=="release")
    elif action=="repair":
        answer = _repair(db,ctx,fields)
    elif action=="occupancy":
        _fields(fields,"samples")
        buckets = occupancy.batches(fields.get("samples"))
        changed = 0
        for date, batch in buckets.items():
            previous = _get(db,site,"meter",date) or []
            merged = occupancy.merge(previous,batch)
            if previous != merged:
                _save(db,site,"meter",date,merged)
                changed += 1
        answer = dict(id=_new_id(db),changedDays=changed,duplicate=not changed)
    elif action=="plan":
        answer = _plan(db,ctx,fields)
    elif action=="asset":
        answer = _asset(db,ctx,fields)
    elif action=="assign":
        answer = _assign(db,ctx,fields)
    else:
        answer = _complete(db,ctx,fields,stop=action=="stopPlan")
    answer.setdefault("duplicate",False)
    _save(db,site,"receipt",key,dict(signature=signature,answer=answer))
    if not answer["duplicate"]:
        audit(db,ctx,"ops."+action,"Vorgang "+str(answer["id"]))
    return answer
