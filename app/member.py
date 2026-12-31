"""Mitgliedersicht v1. Fachvorgänge bleiben in der Transaktion der Verwaltung."""
import re
import json
from datetime import timedelta

from . import access, finance, operations as op, studio
from .common import audit, berlin, bound, eligible, ensure, one, rows, today

TOPICS = {"device":"Gerät", "course":"Kurs", "payment":"Beitrag",
          "complaint":"Beschwerde", "other":"Nachfrage"}
LIMIT = 30


def _courses(db, site, member):
    current = berlin().strftime("%Y-%m-%dT%H:%M")
    # Keine Namen von Mittrainierenden. Die Position zählt auch die festen Plätze.
    courses = rows(db, """SELECT c.id,c.title,c.starts,c.coach,c.capacity,
           COUNT(b.id) AS booked, MIN(CASE WHEN b.member_id=? THEN b.id END) AS own
           FROM courses c LEFT JOIN bookings b ON b.course_id=c.id AND b.site=c.site
           WHERE c.site=? AND c.starts>? GROUP BY c.id ORDER BY c.starts,c.id""",
           (member,site,current))
    for course in courses:
        cid=course["id"]
        booking=course.pop("own")
        position=one(db,"SELECT COUNT(*) AS n FROM bookings WHERE site=? AND course_id=? AND id<=?",
                     (site,cid,booking))["n"] if booking else 0
        course.update(revision=op._get(db,site,"courseVersion",cid) or 0,
                      position=position,waiting=max(0,position-course["capacity"]))
    return courses


def _passes(db, site, member):
    items=[]
    for contract in rows(db,"SELECT * FROM contracts WHERE site=? AND member_id=? ORDER BY id DESC",(site,member)):
        c=contract
        partner=c["kind"] in access.PARTNERS
        if not eligible(c,today()):
            reason="Heute nicht aktiv"
        elif c["visits"]==0:
            reason="Besuche aufgebraucht"
        elif not partner and not finance.is_paid(db,c["id"]):
            reason="Erstzahlung offen"
        else:
            reason=""
        items.append(dict(id=c["id"],title=c["tariff_name"],network=c["kind"] if partner else "",
                          start=c["start"],end=c["end"],visits=c["visits"],
                          hours=[c["open_from"],c["open_to"]],reason=reason))
    return sorted(items,key=lambda item:(bool(item["reason"]),bool(item["network"])))


def _own_mail(db,ctx,d):
    mid=op._identifier(d.get("id"))
    member=ctx["member_id"]
    site=ctx["site"]
    mail=op._get(db,site,"mail",mid)
    ensure(mail and mail["id"]==mid and mail.get("appMember")==member==mail["member_id"]
           and op._get(db,site,"appInbox."+str(member),f"{mid:020d}")==mid,
           "Vorgang in diesem Postfach nicht verfügbar.",code="ACCESS_DENIED",status=403)
    return mail


def _public_mail(mail,details=False):
    """Bestehende v1-Felder erhalten. Niemals interne Objekte direkt ausgeben."""
    def reply(r):
        return dict(body=r["body"],at=r["at"])
    item={k:mail[k] for k in ("id","subject","received","state","body")}
    if mail.get("photo") is True:item["photo"]=True
    history=mail.get("history",[])
    current=mail.get("published")
    if current or history:
        # Die App zählt öffentliche Antworten, unabhängig von internen Entwurfsfassungen.
        latest=current or history[-1]["reply"]
        item.update(reply=reply(latest),revision=len(history)+int(bool(current)),
                    unread=not bool(latest.get("opened")),waiting=not current,
                    lastAt=current["at"] if current else history[-1]["at"])
    if details:
        item["history"]=[dict(reply=reply(h["reply"]),body=h["body"],at=h["at"]) for h in history]
    return item


def _mailbox(db,site,member,before,unread_only=False):
    # Die Indexzuordnung UND beide Kontofelder prüfen. Nur öffentliche Antworten zählen.
    prefix=op._key(site,"appInbox."+str(member),"")
    end=prefix+f"{before:020d}" if before else prefix[:-1]+"/"
    mail_prefix=op._key(site,"mail","")
    cursor=db.execute("""SELECT x.key,x.value,m.value FROM meta x
        JOIN meta m ON m.key=?||x.value WHERE x.key>=? AND x.key<? ORDER BY x.key DESC""",
        (mail_prefix,prefix,end))
    result=[]
    extra=False
    unread=0
    for key,ref,raw in cursor:
        # Für eine Folgeseite genügen LIMIT+1 passende Datensätze.
        if extra and (before or unread_only):break
        mail=json.loads(raw)
        mid=mail["id"]
        if (type(mid) is not int or ref!=str(mid) or key!=prefix+f"{mid:020d}"
                or mail.get("appMember")!=member or mail["member_id"]!=member):
            continue
        published=mail.get("published")
        new=bool(published and not published.get("opened"))
        unread+=int(new)
        if unread_only and not new:continue
        if len(result)<LIMIT:result.append(_public_mail(mail))
        else:extra=True
    answer=dict(items=result,next=result[-1]["id"] if extra else None)
    if not before and not unread_only and unread>sum(bool(r.get("unread")) for r in result):
        answer["unreadTotal"]=unread
    return answer


def _home(db, ctx, profile):
    site,mid=ctx["site"],profile["id"]
    last=one(db,"SELECT body,created FROM plans WHERE member_id=? AND site=? ORDER BY id DESC LIMIT 1",(mid,site))
    start=(berlin().date()-timedelta(days=6)).isoformat()
    recent=rows(db,f"""SELECT day,COUNT(*) AS visits FROM access_events WHERE site=? AND member_id=?
        AND day>=? AND day<=? AND {access.VISIT_SQL}
        GROUP BY day ORDER BY day""",(site,mid,start,today()))
    from . import branding
    from .settings322 import DEFAULT_LABELS
    identity=branding.view(db,site)
    # Mit unverändertem Standardauftritt bleibt das v1-Dokument unverändert.
    public={"brand":identity} if identity["revision"] or identity["label"]!=DEFAULT_LABELS[site] else {}
    return dict(**public,version=1,site=site,at=berlin().isoformat(timespec="minutes"),
                firstName=profile["name"].split()[0],passes=_passes(db,site,mid),visits=recent,
                plan=last,courses=_courses(db,site,mid),mailbox=_mailbox(db,site,mid,None))


def check_booking(current, revision, intent):
    """Eine Änderung der Platzart erfordert eine neue Entscheidung des Mitglieds."""
    ensure(intent in ("book","wait","cancel"),"Buchungsart prüfen.")
    ensure(current,"Dieser Termin ist nicht mehr verfügbar.")
    expected="cancel" if current["position"] else "wait" if current["booked"]>=current["capacity"] else "book"
    ensure(type(revision) is int and revision==current["revision"] and expected==intent,
           "Die Platzvergabe hat sich geändert. Kursplan aktualisieren und Auswahl erneut prüfen.")


def _booking(db,ctx,d):
    op._fields(d,"id","revision","intent")
    cid=op._identifier(d.get("id"))
    return studio.apply_booking(db,ctx,cid,ctx["member_id"],d.get("revision"),d.get("intent"))


def _message(db,ctx,profile,d):
    op._fields(d,"topic","subject","body","photo")
    topic=d.get("topic")
    ensure(type(topic) is str and topic in TOPICS,"Bitte ein Thema wählen.")
    subject=op._text(d.get("subject"),100)
    body=op._text(d.get("body"),2000,multiline=True)
    mid=op._new_id(db)
    member=ctx["member_id"]
    mail=dict(id=mid,sender=profile["email"],subject=TOPICS[topic]+" · "+subject,body=body,
              received=op._stamp(),receivedFold=berlin().fold,state="new",appMember=member,
              member_id=member,task_id=None,note="",category=topic if topic in op.CATEGORIES else "other")
    if "photo" in d:
        from . import message_photo
        ensure(topic in ("device","complaint","other"),"Fotos sind für Hinweise zu Zutritt, Geräten oder Räumen vorgesehen.")
        message_photo.attach(db,ctx,mail,d["photo"])
    op._save(db,ctx["site"],"mail",mid,mail)
    op._save(db,ctx["site"],"appInbox."+str(member),f"{mid:020d}",mid)
    return {"id":mid}


def _publish(db,ctx,mail,d):
    op._fields(d,"id","task_id","revision","confirmed")
    ensure(mail.get("appMember") and mail["appMember"]==mail["member_id"],
           "Nur Anfragen aus dem Mitgliederkonto können dort beantwortet werden.")
    ensure(mail["state"]=="assigned" and not mail.get("published"),
           "Bearbeitung beendet oder Antwort bereits freigegeben.")
    bound(db,ctx,"members",mail["member_id"])
    draft=op._get(db,ctx["site"],"draft",mail["id"])
    ensure(draft and draft["reviewed"] and draft["revision"]>op._last_release(mail)
           and type(d.get("revision")) is int and
           d["revision"]==draft["revision"] and d.get("confirmed") is True,
           "Den aktuellen Entwurf intern prüfen und diese Fassung ausdrücklich freigeben.")
    ensure(op._service_version(db,ctx,mail)==draft.get("serviceVersion"),
           "Der technische Stand hat sich geändert. Bitte die Antwort vor der Freigabe erneut prüfen.")
    mail["published"]=dict(body=draft["body"],at=op._stamp(),revision=draft["revision"],actor=ctx["user"])
    op._save(db,ctx["site"],"mail",mail["id"],mail)
    return dict(id=mail["id"],revision=draft["revision"])


def _respond(db,ctx,mail,action,d):
    public=mail.get("published")
    revision=len(mail.get("history",[]))+1
    ensure(public and type(d.get("revision")) is int and d["revision"]==revision,
           "Die Antwort hat sich geändert. Bitte den Verlauf neu öffnen.")
    if action=="member.read":
        op._fields(d,"id","revision")
        if public.get("opened"):
            return dict(id=mail["id"],revision=revision,alreadyRead=True)
        public.update(opened=op._stamp(),openedFold=berlin().fold)
    else:
        op._fields(d,"id","revision","body")
        ensure(mail["state"]=="assigned" and public.get("opened"),
               "Nur auf geöffnete Antworten in laufenden Vorgängen kannst du zurückschreiben.")
        body=op._text(d.get("body"),2000,multiline=True)
        # Die Aufgabe kann zwischenzeitlich unabhängig abgehakt worden sein.
        changed=db.execute("""UPDATE tasks SET status='Offen' WHERE site=? AND id=? AND member_id=?""",
                           (ctx["site"],mail["task_id"],ctx["member_id"]))
        ensure(changed.rowcount==1,"Das Studio muss zuerst die Zuordnung der Aufgabe prüfen.")
        mail.setdefault("history",[]).append(dict(reply=mail.pop("published"),body=body,
                                                 at=op._stamp(),fold=berlin().fold))
    op._save(db,ctx["site"],"mail",mail["id"],mail)
    return dict(id=mail["id"],revision=revision)


def handle(db,ctx,action,data):
    site=ctx["site"]
    d=data.copy()
    team_booking=action in ("studio.book","studio.unbook")
    if team_booking:
        ensure(ctx["role"] in studio.STAFF,"Nur für das zuständige Team.",code="ACCESS_DENIED",status=403)
        cancel=action=="studio.unbook"
        required={"id","member_id","revision","intent","request_id"}
        if cancel:required.add("booking_id")
        ensure(set(d)==required and d["intent"] in (("cancel",) if cancel else ("book","wait")),
               "Bitte den Kursplan aktualisieren und die Teilnahme erneut auswählen.")
        cid=op._identifier(d["id"])
        mid=op._identifier(d["member_id"])
    elif action=="ops.postReply":
        ensure(ctx["role"] in op.MAIL,"Nur für das zuständige Team.",code="ACCESS_DENIED",status=403)
        target=op._draft_target(db,ctx,d)
    else:
        ensure(ctx["role"]=="member" and ctx.get("member_id"),"Nur mit einem Mitgliedskonto verfügbar.",
               code="ACCESS_DENIED",status=403)
        ensure(type(d.get("version")) is int and d.pop("version")==1,"Version der Mitgliederschnittstelle prüfen.")
        profile=bound(db,ctx,"members",ctx["member_id"])
        if action=="member.home":
            op._fields(d)
            return _home(db,ctx,profile)
        if action=="member.inbox":
            if "id" in d:
                op._fields(d,"id","photo")
                item=_own_mail(db,ctx,d)
                answer=dict(items=[_public_mail(item,details=True)],next=None)
                if "photo" in d:
                    from . import message_photo
                    ensure(d["photo"] is True,"Foto zum ausgewählten Hinweis anfordern.")
                    answer["image"]=message_photo.image(db,ctx,item)
                return answer
            op._fields(d,"before","unreadOnly")
            ensure(type(d.get("unreadOnly",False)) is bool,"Postfachfilter prüfen.")
            before=op._identifier(d["before"]) if "before" in d else None
            return _mailbox(db,site,ctx["member_id"],before,d.get("unreadOnly",False))
        if action in ("member.read","member.followup"):
            target=_own_mail(db,ctx,d)
        else:
            ensure(action in ("member.booking","member.message"),"Unbekannter Mitgliedervorgang.",code="OP_UNKNOWN")
    rid=d.pop("request_id",None)
    ensure(db.in_transaction and type(rid) is str and re.fullmatch(r"[a-zA-Z0-9._:-]{8,100}",rid),
           "Vorgangskennung prüfen.")
    key=op._digest([ctx["user"],ctx.get("member_id"),rid])
    signature=op._digest([action,d])
    previous=op._get(db,site,"appReceipt",key)
    if previous:
        ensure(signature==previous["signature"],"Vorgangskennung bereits anders verwendet.")
        return dict(previous["answer"],duplicate=True)
    if team_booking:
        result=studio.apply_booking(db,ctx,cid,mid,d["revision"],d["intent"],
                                    selection_id=d.get("booking_id"),team=True)
        result.update(ok=True,member_id=mid)
    elif action=="ops.postReply":
        result=_publish(db,ctx,target,d)
    elif action in ("member.read","member.followup"):
        result=_respond(db,ctx,target,action,d)
    elif action=="member.booking":
        result=_booking(db,ctx,d)
    else:
        result=_message(db,ctx,profile,d)
    answer=dict(result,version=1)
    op._save(db,site,"appReceipt",key,dict(signature=signature,answer=answer))
    audit(db,ctx,action,"Eintrag "+str(answer["id"]))
    return answer
