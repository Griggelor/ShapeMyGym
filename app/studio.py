"""Verträge, Tarifversionen, Kommunikation und Tagesgeschäft."""
import re,csv,io,hashlib
from datetime import timedelta,datetime
from app import finance,access,ai,facility,branding,vertrag319
from app.db import pw_hash, checkpw
from app.common import (AppError,one,rows,bound,amount,ensure,berlin,today,now,iso,
                        eligible,addmonths,clean,audit,SITES)

STAFF=('admin','service')
KINDS={'monthly':(12,-1),'flex':(1,-1),'u18':(12,-1),'day':(1,1),'ten':(6,10),'week':(0,-1),'epassi':(0,-1),'wellpass':(0,-1)}
TERMS="Lokaler Testvertrag 1.0 · Kein echter Vertrag. Änderungen gelten nur in diesem Testbestand. Es findet keine Abbuchung statt."

def state(db,ctx,*,task_view=None,finance_view=None):
    ensure(task_view in (None,"summary"),"Unbekannte Ansicht der Aufgabenliste.")
    site,role,mid=ctx['site'],ctx['role'],ctx.get('member_id')
    if role in ('admin','finance') and not ctx.get('server315'):finance.daily(db,ctx)
    m=role=='member'
    scoped=(site,mid) if m else (site,)
    def site_rows(table,order='id DESC',limit=0):
        filt=" AND "+("id" if table=="members" else "member_id")+"=?" if m else ""
        return rows(db,f"SELECT * FROM {table} WHERE site=?{filt} ORDER BY {order}"+(" LIMIT "+str(limit) if limit else ""),scoped)
    all_sites=role=="admin" and one(db,"SELECT 1 FROM users WHERE login=? AND site='*'",(ctx["user"],))
    out={"ctx":ctx,"mode":one(db,"SELECT value FROM meta WHERE key='mode'")['value'],
         "today":today(),"clock":berlin().strftime("%H:%M"),"terms":TERMS,"sites":list(SITES) if all_sites else [site],
         "members":[],"tariffs":[],"contracts":[],"docs":[],"tasks":[],"notes":[],"users":[],"log":[],"plans":[],"courses":[],"leads":[],"coupons":[]}
    out['brand']=branding.view(db,site)
    out['siteLabels']=facility.labels(db,out['sites'])
    if role=='admin':
        from .settings322 import editor
        out['facility']=dict(facility.get(db,site),**editor())
    if role!='tech':
        out["members"]=site_rows("members","name COLLATE NOCASE")
        if role=="finance":
            out["members"]=[{k:v for k,v in x.items() if k in ['id','name','site','email']} for x in out["members"]]
        out["contracts"]=site_rows("contracts")
        if role in STAFF:
            member_revisions={}
            for record in out["members"]:
                member_revisions[record["id"]]=record["revision319"]=vertrag319.revision(record)
            for record in out["contracts"]:
                record["revision319"]=vertrag319.revision([record,member_revisions.get(record["member_id"])])
        people={p['contract_id']:p for p in rows(db,"SELECT p.* FROM participants p JOIN contracts c ON c.id=p.contract_id WHERE c.site=?"+(" AND c.member_id=?" if m else ""),scoped)}
        paid=finance.paid_in_view(db,site,mid if m else None,out['contracts'])
        for c in out['contracts']:
            c.update(people.get(c['id'],{}))
            c['valid']=eligible(c,today()) and c['visits']!=0
            c['paid']=c['id'] in paid
        out['tariffs']=rows(db,"SELECT * FROM tariffs WHERE site=?"+(" AND enabled=1" if m else "")+" ORDER BY id",(site,))
    if m or role in STAFF:
        from . import operations
        out["docs"]=site_rows("docs")
        out["plans"]=site_rows("plans")
        out["courses"]=rows(db,"SELECT * FROM courses WHERE site=? ORDER BY starts",(site,))
        by_course={}
        for cid,member_id,bid in db.execute("SELECT course_id,member_id,id FROM bookings WHERE site=? ORDER BY id",(site,)):
            by_course.setdefault(cid,[]).append(dict(member_id=member_id,booking_id=bid))
        for c in out['courses']:
            bs=by_course.get(c["id"],[])
            c["booked"]=len(bs)
            c["revision"]=operations._get(db,site,"courseVersion",c["id"]) or 0
            if m:
                c["position"]=next((i+1 for i,b in enumerate(bs) if b['member_id']==mid),0)
            else:c['bookings']=bs
    if role in STAFF:
        for t in ('leads','notes','coupons'):out[t]=site_rows(t)
    if role in (*STAFF,'finance'):
        if task_view=="summary":
            from . import aufgaben321
            out.update(aufgaben321.preview(db,site,out['today']))
        else:
            from . import leitung319
            out['tasks']=leitung319._details(db,site,site_rows('tasks','due,id'))
    if role=='admin':
        out['users']=rows(db,"SELECT login,role,site,member_id,enabled,version,demo FROM users WHERE site=? OR site='*' ORDER BY login",(site,))
        out['log']=site_rows('audit',limit=100)
    if role in ai.ROLES and not ctx.get("server315"):ai.tick(db,ctx)
    for k,module,roles in [('finance',finance,('admin','finance','member')),('access',access,('admin','service','finance','member','tech')),('ai',ai,ai.ROLES)]:
        if k=="finance" and finance_view is not None and role in finance.STAFF:
            from . import finanzlisten3221
            out[k]=finanzlisten3221.view(db,ctx,finance_view)
        else:
            out[k]=module.view(db,ctx) if role in roles else {}
    return out

def invalid(code,field,message,line=None):
    """Only field labels and rule descriptions belong in customer messages."""
    prefix=f"Zeile {line} · " if line is not None else ""
    raise AppError(prefix+message,code=code,field=field,line=line) from None

def text_field(d,field,label,limit=100,required=True,code="INPUT_TEXT",line=None):
    raw=d.get(field,"")
    if not isinstance(raw,str) or re.search(r"[\x00-\x1f\x7f\ud800-\udfff\ufffd]",raw):
        invalid(code,field,f"{label} bitte als einzeiligen Text ohne Steuerzeichen eingeben.",line)
    value=raw.strip()
    if required and not value:
        invalid(code,field,f"Bitte das Feld „{label}“ ausfüllen.",line)
    if len(value)>limit:
        invalid(code,field,f"Bitte „{label}“ auf höchstens {limit} Zeichen kürzen.",line)
    return value

def date_field(value,field,label,code="INPUT_DATE",line=None):
    try:
        return iso(value)
    except ValueError:
        hint=("Bitte in der Datei das Format JJJJ-MM-TT verwenden, zum Beispiel 2001-09-23."
              if line is not None else "Bitte im Kalender auswählen oder im Format JJJJ-MM-TT angeben.")
        invalid(code,field,f"Für „{label}“ ist ein gültiges Datum zwischen 1900 und 2150 erforderlich. "+hint,line)

def money_field(value,field,label):
    try:
        return amount(value)
    except ValueError:
        invalid("INPUT_AMOUNT",field,f"Bitte „{label}“ als Betrag zwischen 0,00 und 99.999,99 € "
                "mit höchstens zwei Nachkommastellen eingeben. Die Schnittstelle erwartet ganze Cent.")

def selection(d,field,label):
    value=d.get(field)
    if type(value) not in (str,int) or not re.fullmatch(r"[1-9][0-9]{0,17}",str(value)):
        invalid("RECORD_ID",field,f"Bitte „{label}“ aus der aktuellen Liste auswählen.")
    return int(value)

def memberdata(d,line=None):
    name=text_field(d,"name","Name",code="MEMBER_NAME",line=line)
    email=text_field(d,"email","E-Mail",180,code="MEMBER_EMAIL",line=line).lower()
    local,_,domain=email.partition("@")
    labels=domain.split(".")
    if (len(email)>180 or len(local)>64 or not re.fullmatch(r"[\w.!#$%&'*+/=?^_{}|~\x60-]+",local)
            or local.startswith(".") or local.endswith(".") or ".." in local or len(labels)<2
            or any(not p or len(p)>63 or p[0]=="-" or p[-1]=="-" or not p.replace("-","").isalnum()
                   for p in labels)):
        invalid("MEMBER_EMAIL","email","Bitte eine vollständige E-Mail-Adresse eingeben, "
                "zum Beispiel name@example.invalid.",line)
    birth=d.get("birth","")
    if birth!="" and date_field(birth,"birth","Geburtstag","MEMBER_BIRTH",line)>berlin().date():
        invalid("MEMBER_BIRTH_FUTURE","birth","Das Geburtsdatum darf nicht in der Zukunft liegen. "
                "Bitte Tag, Monat und Jahr prüfen.",line)
    guardian=text_field(d,"guardian","Vertreter" if line else "Gesetzlicher Vertreter",
                        required=False,code="MEMBER_GUARDIAN",line=line)
    return name,email,birth,guardian

def create_member(db,site,d,*,from_import=False):
    vals=memberdata(d)
    if not from_import:
        vertrag319.check_identity(db,site,*vals[:3])
    return db.execute("INSERT INTO members(site,name,email,birth,guardian,created) VALUES(?,?,?,?,?,?)",(site,*vals,now())).lastrowid

def doc(db,ctx,c,kind,body):
    db.execute("INSERT INTO docs(site,member_id,contract_id,kind,created,body) VALUES(?,?,?,?,?,?)",
        (ctx['site'],c['member_id'],c['id'],kind,now(),body))

def open_contract(db,ctx,d,previous=None):
    site=ctx['site']
    m=bound(db,ctx,'members',selection(d,"member_id","Mitglied"))
    tid=selection(d,"tariff_id","Tarif")
    key=clean(d.get('request_id',''),96)
    old=one(db,"SELECT * FROM contracts WHERE request_id=?",(key,))
    signature=vertrag319.purchase_signature(ctx,d,previous)
    if old:
        ensure((old['site'],old['member_id'],old['tariff_id'])==(site,m['id'],tid) and
               vertrag319.purchase_matches(db,old['id'],signature),
               "Abschlussreferenz belegt. Bitte den vorhandenen Vertrag prüfen.",code="DB_CONFLICT",status=409)
        first=one(db,"SELECT id FROM fin_invoices WHERE contract_id=? AND initial=1",(old['id'],))
        return {"id":old['id'],"invoice_id":first['id'] if first else None,"repeat":True}
    t=one(db,"SELECT * FROM tariffs WHERE site=? AND id=? AND enabled=1",(site,tid))
    ensure(t,"Dieser Tarif ist nicht verfügbar. Bitte die Liste aktualisieren und einen aktiven Tarif auswählen.",field="tariff_id")
    ensure(d.get("confirm")=="yes","Bitte die Testbedingungen lesen und bestätigen.",field="confirm")
    if previous:
        ensure(t['kind'] in finance.SUB,"Bitte einen aktiven Abotarif als Ziel wählen.",field="tariff_id")
        end=contract_op(db,ctx,{**d,"action":"cancel"})['end']
        d={**d,"start":str(iso(end)+timedelta(days=1))}
    start=date_field(d.get('start',today()),"start","Vertragsbeginn")
    if not berlin().date()<=start<=addmonths(berlin().date(),12):
        invalid("CONTRACT_START","start","Bitte einen Vertragsbeginn ab heute bis höchstens zwölf Monate im Voraus wählen.")
    kind=t['kind']
    if kind=='u18':
        ensure(m['birth'] and m['guardian'],"Für U18 müssen Geburtsdatum und gesetzliche Vertretung in der Mitgliederakte stehen. Bitte beim Studio ergänzen lassen.")
        ensure(d.get('guardian')=="yes","Bitte die Zustimmung der gesetzlichen Vertretung bestätigen.",field="guardian")
        ensure(addmonths(iso(m['birth']),16*12)<=start<addmonths(iso(m['birth']),18*12),"Beim Vertragsbeginn muss das Mitglied 16 oder 17 Jahre alt sein. Bitte Tarif und Beginn prüfen.",field="tariff_id")
    elif m['birth'] and addmonths(iso(m['birth']),216)>start:
        ensure(False,"Für Minderjährige ist der U18-Tarif erforderlich. Er gilt ab 16 Jahren.",field="tariff_id")
    if kind in ('monthly','u18','flex','wellpass','epassi'):
        group=('monthly','u18','flex') if kind in ('monthly','u18','flex') else (kind,)*3
        ensure(not one(db,"SELECT id FROM contracts WHERE member_id=? AND kind in (?,?,?) AND status!='revoked' AND (end='' OR end>=?)",(m['id'],*group,start.isoformat())),"Überschneidung mit einem vorhandenen Vertrag. Bestehenden Vertrag zuerst beenden.")
    end=""
    if kind in ('ten','day'):end=str(addmonths(start,t['months'])-timedelta(days=1))
    if kind=='week':end=str(start+timedelta(days=6))
    code=text_field(d,"coupon","Gutschein",32,False).upper()
    reduction=0
    if code:
        coupon=one(db,"SELECT * FROM coupons WHERE site=? AND code=? AND used=0 AND expires>=?",(site,code,today()))
        ensure(kind in ('day','week','ten'),"Gutscheine gelten für Tages-, Wochen- und 10er-Karten. Bitte das Gutscheinfeld leeren oder eine Karte wählen.",field="coupon")
        ensure(coupon,"Dieser Gutschein ist nicht einlösbar. Bitte Code, Standort und Gültigkeit prüfen.",field="coupon")
        ensure(coupon['cents']<=t['price']+t['fee'],"Der Gutscheinwert übersteigt den Kartenpreis. Bitte eine andere Karte wählen oder den Gutscheincode entfernen.",field="coupon")
        reduction=coupon['cents']
        db.execute("UPDATE coupons SET used=1 WHERE id=?",(coupon['id'],))
    rid=db.execute("""INSERT INTO contracts(site,member_id,tariff_id,tariff_name,kind,price,fee,start,end,visits,open_from,open_to,created,original_price,discount,terms,request_id)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(site,m['id'],t['id'],t['name'],kind,max(t['price']-reduction,0),max(0,t['fee']-max(0,reduction-t['price'])),str(start),end,t['visits'],t['open_from'],t['open_to'],now(),t['price'],reduction,TERMS,key)).lastrowid
    c=bound(db,ctx,"contracts",rid)
    holder=text_field(d,"holder","Vertragspartner",required=False) or (m["guardian"] if kind=="u18" else m["name"])
    payer=text_field(d,"payer","Zahlende Person",required=False) or holder
    db.execute("INSERT INTO participants VALUES(?,?,?)",(rid,holder,payer))
    iid=finance.issue_initial(db,ctx,c)
    body=(f"{m['name']} · {t['name']} · Standort {site}\nBeginn {start} · Ende {end or 'unbefristet'} · Zutritt {t['open_from']}–{t['open_to']} Uhr\n"
          f"Vertragspartner {holder} · Zahlende Person {payer}\n"
          f"Beitrag {c['price']/100:.2f} EUR {'je Monat' if kind in ('monthly','flex','u18') else ''} · Start {c['fee']/100:.2f} EUR · Rabatt {reduction/100:.2f} EUR\n"
          f"Mindestlaufzeit {t['months'] if kind in ('monthly','flex','u18') else 0} Monate · Vertreter {m['guardian'] or 'entfällt'}\n{TERMS}")
    doc(db,ctx,c,"Abschluss",body)
    if kind=='u18':
        db.execute("INSERT INTO tasks(site,title,member_id,due,created) VALUES(?,?,?,?,?)",(site,"Volljährigkeit und Anschlusstarif prüfen",m['id'],str(addmonths(iso(m['birth']),216)-timedelta(days=30)),now()))
    vertrag319.record_purchase(db,rid,signature)
    audit(db,ctx,'Vertrag erstellt',f"V-{rid}")
    return {"id":rid,"invoice_id":iid}

def change_plan(db,ctx,c,d):
    """Die Vorschau und die Buchung verwenden dieselben Regeln."""
    new=dict(c)
    action=d['action']
    ensure(c["status"]!="consumed","Die Tageskarte dokumentiert eine Nachberechnung. Bitte den Beleg in der Finanzverwaltung prüfen.")
    ensure(c["status"]!="revoked","Bereits widerrufen.")
    day=berlin().date()
    if action=='revoke':
        ensure(d.get('confirm')=='yes',"Widerruf bestätigen.")
        new.update(status='revoked',end=today())
        title="Widerruf";body="Der Testvertrag wurde widerrufen. Bezahlte Beträge zur Erstattung prüfen."
    elif action=='pause':
        ensure(ctx['role'] in STAFF,"Eine Pause muss vom Team bestätigt werden.")
        a=date_field(d.get("from"),"from","Pausenbeginn")
        b=date_field(d.get("to"),"to","Pausenende")
        if c["kind"] not in ('flex','monthly','u18'):
            invalid("PAUSE_TARIFF","id","Eine Pause ist nur bei einem Abo möglich. Bitte den Vertrag prüfen.")
        if a<max(iso(c["start"]),day):
            invalid("PAUSE_START","from","Bitte den Pausenbeginn ab heute und frühestens zum Vertragsbeginn wählen.")
        if a>b or (c["end"] and d["to"]>c["end"]):
            invalid("PAUSE_END","to","Das Pausenende muss zwischen Pausenbeginn und Vertragsende liegen.")
        ensure(not c['pause_to'] or c['pause_to']<str(day),"Es besteht bereits eine laufende oder geplante Pause.")
        new.update(pause_from=str(a),pause_to=str(b))
        title="Pause";body=f"Bestätigte Pause vom {a} bis {b}. Bereits gebuchte Beiträge werden separat geprüft."
    elif action=='cancel':
        ensure(c["status"]=="active","Kündigung wurde bereits erfasst.")
        t=one(db,"SELECT months FROM tariffs WHERE id=?",(c['tariff_id'],))
        earliest=max(day,addmonths(iso(c["start"]),t["months"])-timedelta(days=1),addmonths(day,1)-timedelta(days=1)) if c['kind'] in ('monthly','flex','u18') else max(day,iso(c['start']))
        end=date_field(d['end'],"end","Vertragsende") if d.get('end',"")!="" else earliest
        if end<earliest and not (d.get('special')=='yes' and ctx['role'] in STAFF and end>=max(day,iso(c['start']))):
            invalid("CONTRACT_END","end","Das Enddatum liegt vor dem frühesten Kündigungstermin. "
                    "Bitte das Feld freilassen, um den frühesten Termin zu übernehmen.")
        ensure(not c["end"] or str(end)<=c['end'],"Vertrag endet bereits früher.")
        ensure(not c['pause_to'] or c['pause_to']<=str(end),
               "Die Pause reicht über den letzten Vertragstag hinaus. Bitte zuerst die Pause korrigieren oder einen späteren Termin wählen.",field="end")
        new.update(status='cancelled',end=str(end))
        title="Kündigung";body=f"Kündigung erfasst. Der letzte nutzbare Tag ist der {end}."
    else: invalid("CONTRACT_ACTION","action","Bitte Pausierung, Kündigung oder Widerruf auswählen.")
    return new,title,body

def commit_change(db,ctx,new,title,body,*,extends=False):
    old=bound(db,ctx,"contracts",new["id"])
    if new["pause_from"]!=old["pause_from"]:
        vertrag319.preserve_previous_pause(db,old)
    db.execute("""UPDATE contracts SET status=?,end=?,pause_from=?,pause_to=? WHERE site=? AND id=?""",
               (new['status'],new['end'],new['pause_from'],new['pause_to'],ctx['site'],new['id']))
    if new["status"]=="revoked":finance.revoke(db,ctx,new)
    elif not extends:finance.reschedule(db,ctx,new)
    doc(db,ctx,new,title,body);audit(db,ctx,title,f"V-{new['id']}")
    return {"message":body,"end":new["end"]}

def contract_op(db,ctx,d):
    c=bound(db,ctx,"contracts",d["id"])
    plan=change_plan(db,ctx,c,d)
    if d["action"]=="cancel":
        ensure(d.get("confirm")=="yes","Bitte die Kündigung bestätigen.",field="confirm")
    return commit_change(db,ctx,*plan)

def member_rows(raw):
    reader=csv.reader(io.StringIO(raw,newline=""),delimiter=";",strict=True)
    header=["Name","E-Mail","Geburtstag","Vertreter"]
    line=1
    try:
        first=next(reader,None)
        if first and any("\ufffd" in cell or "\x00" in cell for cell in first):
            invalid("CSV_ENCODING","csv","Bitte die Datei aus der Quelle erneut als UTF-8-CSV exportieren.",line)
        if first!=header:
            invalid("CSV_HEADER","csv","Bitte die Kopfzeile „Name;E-Mail;Geburtstag;Vertreter“ "
                    "aus der Beispieldatei übernehmen und Semikolon als Trennzeichen wählen.",line)
        count=0
        while True:
            # Physical line of the record, including blank lines and quoted fields.
            line=reader.line_num+1
            cells=next(reader,None)
            if cells is None:
                break
            if not cells:
                continue
            count+=1
            if count>2000:
                invalid("CSV_ROW_LIMIT","csv","Bitte die Datei in Importe mit höchstens "
                        "2.000 Datensätzen aufteilen.",line)
            if len(cells)!=len(header):
                invalid("CSV_COLUMNS","csv","Vier Spalten mit Semikolon trennen. Auch leere Felder "
                        "für Geburtstag und Vertreter stehen lassen.",line)
            rec=dict(zip(("name","email","birth","guardian"),cells))
            for label,(field,value) in zip(header,rec.items()):
                if "\ufffd" in value or "\x00" in value:
                    invalid("CSV_ENCODING",field,f"Das Feld „{label}“ enthält unlesbare Zeichen. "
                            "Bitte aus der Quelle erneut als UTF-8-CSV exportieren.",line)
            yield line,rec
    except csv.Error:
        invalid("CSV_FORMAT","csv","Bitte Anführungszeichen und Feldlängen prüfen. "
                "Felder mit Semikolon in gerade doppelte Anführungszeichen setzen.",line)
    if not count:
        invalid("CSV_EMPTY","csv","Unterhalb der Kopfzeile fehlt ein Datensatz. Bitte mindestens ein Mitglied eintragen.")

def import_members(db,ctx,d):
    raw=d.get('csv','')
    if not isinstance(raw,str) or not raw.removeprefix("\ufeff").strip():
        invalid("CSV_EMPTY","csv","Bitte eine ausgefüllte CSV-Datei in UTF-8 auswählen.")
    raw=raw.removeprefix("\ufeff")
    try:
        encoded=raw.encode("utf-8")
    except UnicodeEncodeError:
        invalid("CSV_ENCODING","csv","Bitte die Datei erneut als CSV in UTF-8 speichern.")
    if len(encoded)>700000:
        invalid("CSV_SIZE","csv","Die Datei ist größer als 700 KB. Bitte in kleinere Dateien aufteilen.")
    sha=hashlib.sha256(encoded).hexdigest()
    if one(db,'SELECT 1 FROM imports WHERE site=? AND checksum=?',(ctx['site'],sha)):
        invalid("CSV_DUPLICATE","csv","Diese Datei wurde an diesem Standort bereits eingelesen. "
                "Bitte zuerst die Mitgliederliste prüfen.")
    staged=[];dupes=0
    identity=vertrag319.identity
    existing={identity(**x) for x in rows(db,'SELECT name,email,birth FROM members WHERE site=?',(ctx['site'],))}
    for line,rec in member_rows(raw):
        vals=memberdata(rec,line)
        key=identity(*vals[:3])
        if key in existing:dupes+=1; continue
        existing.add(key);staged.append(rec)
    if d.get("commit"):
        if d["commit"]!=sha:
            invalid("CSV_CHANGED","csv","Die Datei stimmt nicht mit der Vorschau überein. "
                    "Bitte erneut auswählen und die Vorschau prüfen.")
        if not staged:
            invalid("CSV_NO_NEW","csv","Alle Mitglieder sind schon vorhanden. Es wurde nichts übernommen.")
        for rec in staged:create_member(db,ctx['site'],rec,from_import=True)
        db.execute("INSERT INTO imports(site,checksum,created,amount) VALUES(?,?,?,?)",(ctx['site'],sha,now(),len(staged)))
        audit(db,ctx,"Import",str(len(staged)))
    return {"count":len(staged),"duplicates":dupes,"checksum":sha}

def day_revision(db,site):
    from . import operations
    return operations._get(db,site,"dayTariff","revision") or dict(number=0,changed="")


def _day_changed(db,site):
    from . import operations
    previous=day_revision(db,site)
    # Bei zurückgestellter Spieluhr darf die letzte Sperrgrenze nicht zurückwandern.
    operations._save(db,site,"dayTariff","revision",
                     dict(number=previous["number"]+1,changed=max(now(),previous["changed"])))


def tariff_values(d):
    kind=d.get("kind")
    if not isinstance(kind,str) or kind not in KINDS:
        invalid("TARIFF_KIND","kind","Bitte eine Tarifvorlage aus der Liste auswählen.")
    start,end=d.get("open_from"),d.get("open_to")
    for field,label,value in [("open_from","Zutritt ab",start),("open_to","Zutritt bis",end)]:
        if field=="open_to" and value=="24:00":
            continue
        if not isinstance(value,str) or not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]",value):
            invalid("TARIFF_TIME",field,f"Bitte „{label}“ im Format HH:MM eingeben, zum Beispiel 06:30. "
                    "24:00 ist nur als Ende zulässig.")
    if start>=end:
        invalid("TARIFF_WINDOW","open_to","Das Ende der Zutrittszeit muss nach dem Beginn liegen. "
                "Für ganztägigen Zutritt 00:00 bis 24:00 wählen.")
    if kind=="u18" and (start<"06:00" or end>"22:00"):
        invalid("TARIFF_U18","open_from" if start<"06:00" else "open_to",
                "Beim U18-Tarif muss die gesamte Zutrittszeit zwischen 06:00 und 22:00 Uhr liegen.")
    price=money_field(d.get("price"),"price","Preis")
    fee=money_field(d.get("fee"),"fee","Startgebühr")
    if kind in ("epassi","wellpass"):
        if price+fee:
            invalid("TARIFF_PARTNER","price" if price else "fee",
                    "Bei Partnerverträgen bitte Preis und Startgebühr jeweils auf 0,00 € setzen.")
    elif not price:
        invalid("TARIFF_PRICE","price","Der Tarifpreis muss mindestens 0,01 € betragen.")
    return text_field(d,"name","Bezeichnung",56),kind,price,fee,*KINDS[kind],start,end

def course_values(d):
    raw=d.get("starts")
    try:
        start=datetime.fromisoformat(raw)
    except (TypeError,ValueError):
        start=None
    if (not start or start.tzinfo is not None or start.second or start.microsecond
            or raw not in (start.isoformat(timespec="minutes"),start.isoformat(timespec="seconds"))):
        invalid("COURSE_START","starts","Bitte Datum und Uhrzeit des Beginns in Berliner Ortszeit "
                "auswählen. Bei einer Übertragung über die Schnittstelle zum Beispiel 2030-07-12T18:30 verwenden.")
    current=berlin()
    if start<=current.replace(tzinfo=None):
        invalid("COURSE_PAST","starts","Der Beginn muss in der Zukunft liegen. Bitte einen späteren Termin wählen.")
    # Stored local times have no UTC offset. Reject skipped or ambiguous wall times.
    if start.replace(tzinfo=current.tzinfo,fold=0).utcoffset()!=start.replace(tzinfo=current.tzinfo,fold=1).utcoffset():
        invalid("COURSE_DST","starts","Diese Uhrzeit entfällt oder kommt durch die Zeitumstellung doppelt vor. "
                "Bitte eine andere Uhrzeit wählen.")
    places=d.get("capacity")
    if (type(places) not in (str,int) or not re.fullmatch(r"[0-9]{1,3}",str(places))
            or not 1<=int(places)<=500):
        invalid("COURSE_CAPACITY","capacity","Bitte die Anzahl der Plätze als ganze Zahl von 1 bis 500 eingeben.")
    return (text_field(d,"title","Titel"),text_field(d,"coach","Trainer/in"),
            start.isoformat(timespec="minutes"),int(places),text_field(d,"kind","Format"))

def apply_booking(db,ctx,cid,mid,revision,intent,*,selection_id=None,team=False):
    """Ein gemeinsamer Schreibweg für App, Team und isolierte Spielzüge."""
    from . import member,operations
    site=ctx["site"]
    ensure(db.in_transaction and ctx["role"] in (*STAFF,"member"),"Kursauswahl prüfen.")
    bound(db,ctx,"members",mid)
    current=one(db,"""SELECT c.capacity,COUNT(b.id) AS booked,own.id AS booking_id,
                   COUNT(CASE WHEN b.id<=own.id THEN 1 END) AS position
                   FROM courses c
                   LEFT JOIN bookings own ON own.site=c.site AND own.course_id=c.id AND own.member_id=?
                   LEFT JOIN bookings b ON b.site=c.site AND b.course_id=c.id
                   WHERE c.site=? AND c.id=? AND c.starts>? GROUP BY c.id""",
                (mid,site,cid,berlin().strftime("%Y-%m-%dT%H:%M")))
    ensure(current,"Termin nicht verfügbar. Bitte den Kursplan aktualisieren und einen zukünftigen Termin wählen.")
    current["revision"]=operations._get(db,site,"courseVersion",cid) or 0
    # Auch bei Wiederverwendung einer SQLite-Zeilennummer unterscheidet die
    # Kursrevision eine Neuanmeldung von der ursprünglich gewählten Teilnahme.
    bid=current["booking_id"]
    if team and intent=="cancel":
        ensure((selection_id is None or type(selection_id) is int) and selection_id==bid
               and type(revision) is int and revision==current["revision"],
               "Die Anmeldung hat sich geändert. Kursplan aktualisieren und Auswahl erneut prüfen.")
        if bid is None:
            return dict(id=cid,intent=intent,revision=revision,unchanged=True)
    member.check_booking(current,revision,intent)
    if intent=="cancel":
        removed=db.execute("DELETE FROM bookings WHERE id=? AND site=? AND course_id=? AND member_id=?",
                           (bid,site,cid,mid))
        ensure(removed.rowcount==1,"Anmeldung geändert. Bitte den Kursplan aktualisieren.")
    else:
        db.execute("INSERT INTO bookings(site,member_id,course_id,created) VALUES(?,?,?,?)",(site,mid,cid,now()))
    operations._save(db,site,"courseVersion",cid,revision+1)
    return dict(id=cid,intent=intent,revision=revision+1)


def handle(db,ctx,op,d):
    site=ctx['site'];role=ctx['role'];staff=role in STAFF
    if op=='task_page':
        from . import aufgaben321
        return aufgaben321.page(db,ctx,d)
    if op in ('brandRead','brandPreview','brandSet'):
        return branding.handle(db,ctx,op,d)
    if op in ('profileRead','profileCatalog','profilePreview','profileSet'):
        return facility.handle(db,ctx,op,d)
    if op=='password':
        old=one(db,"SELECT * FROM users WHERE login=?",(ctx["user"],))
        ensure(not old["demo"] and checkpw(d.get("old"),old["password_hash"]),"Bisheriges Kennwort prüfen. Demokonten sind fest vorgegeben.")
        db.execute("UPDATE users SET password_hash=?,version=version+1 WHERE login=?",(pw_hash(d['password']),ctx['user']))
    elif op=='user' and role=='admin':
        login=text_field(d,"login","Anmeldename",48)
        if not re.fullmatch('[a-zA-Z0-9._-]{3,48}',login):
            invalid("USER_LOGIN","login","Bitte 3 bis 48 Zeichen verwenden. Erlaubt sind A bis Z, a bis z, "
                    "Ziffern, Punkt, Bindestrich und Unterstrich.")
        login=login.lower()
        r=d.get("role")
        if r not in ('admin','service','finance','tech','member'):
            invalid("USER_ROLE","role","Bitte die gewünschte Rolle aus der Liste auswählen.")
        mid=bound(db,ctx,"members",selection(d,"member_id","Mitglied"))["id"] if r=='member' else None
        db.execute("INSERT INTO users(login,role,site,member_id,password_hash) VALUES(?,?,?,?,?)",(login,r,'*' if r=='admin' else site,mid,pw_hash(d["password"])))
    elif op=='toggle_user' and role=='admin':
        ensure(ctx["user"]!=d["login"],"Eigenes Konto kann hier nicht deaktiviert werden.")
        target=one(db,"SELECT * FROM users WHERE login=? AND site IN (?,'*')",(d["login"],site))
        ensure(target and not target['demo'],"Demokonten sind fest vorgegeben.")
        db.execute("UPDATE users SET enabled=1-enabled,version=version+1 WHERE login=?",(d['login'],))
    elif op=='member' and staff:
        if d.get('id','')!='':
            return vertrag319.handle(db,ctx,"vertrag.apply",{**d,"action":"edit"})
        mid=create_member(db,site,d)
        audit(db,ctx,"Stammdaten",f"M-{mid}")
        return {"id":mid}
    elif op=='tariff' and role=='admin':
        db.execute("INSERT INTO tariffs(site,name,kind,price,fee,months,visits,open_from,open_to) VALUES(?,?,?,?,?,?,?,?,?)",
                   (site,*tariff_values(d)))
        if d["kind"]=="day":
            _day_changed(db,site)
    elif op=='toggle_tariff' and role=='admin':
        t=bound(db,ctx,'tariffs',d['id']);db.execute("UPDATE tariffs SET enabled=1-enabled WHERE id=?",(t['id'],))
        if t["kind"]=="day":
            _day_changed(db,site)
    elif op=='contract' and (staff or role=='member'):
        return open_contract(db,ctx,d)
    elif op=='change' and (staff or role=='member'):
        return contract_op(db,ctx,d)
    elif op=='switch' and staff:
        prev=bound(db,ctx,'contracts',d['id'])
        ensure(prev['kind'] in ('flex','monthly','u18'),"Nur laufende Abos wechseln.")
        return open_contract(db,ctx,{**d,"member_id":prev['member_id']},previous=prev)
    elif op=='task' and role in (*STAFF,'finance','member'):
        mid=ctx['member_id'] if role=='member' else (bound(db,ctx,'members',d['member_id'])['id'] if d.get('member_id') else None)
        due=date_field(d.get('due') or today(),"due","Fälligkeit")
        db.execute("INSERT INTO tasks(site,title,member_id,due,created) VALUES(?,?,?,?,?)",
                   (site,text_field(d,"title","Anliegen",200),mid,str(due),now()))
    elif op in ('task_claim','task_toggle') and role in (*STAFF,'finance'):
        from . import leitung319
        leitung319.local_edit(db,ctx,bound(db,ctx,'tasks',d['id']),op,d)
    elif op in ('note','plan') and staff:
        m=bound(db,ctx,'members',d['member_id'])
        body=clean(d["body"],2000)
        if op=='plan':db.execute("INSERT INTO plans(site,member_id,body,created) VALUES(?,?,?,?)",(site,m['id'],body,now()))
        else:db.execute("INSERT INTO notes(site,member_id,body,created,actor,kind) VALUES(?,?,?,?,?,?)",(site,m['id'],body,now(),ctx['user'],'Notiz'))
    elif op=='course' and staff:
        db.execute("INSERT INTO courses(site,title,coach,starts,capacity,kind) VALUES(?,?,?,?,?,?)",
                   (site,*course_values(d)))
    elif op in ("book","unbook") and (staff or role=='member'):
        from . import member
        if staff:
            for field,label in (("id","Kurs"),("member_id","Mitglied")):
                if field in d:
                    selection(d,field,label)
        ensure(staff and {"id","member_id","intent","request_id","revision"}<=d.keys()
               and (op=="book" or "booking_id" in d),
               "Bitte die Seite neu laden, den Kursplan aktualisieren und die Teilnahme erneut auswählen.")
        return member.handle(db,ctx,"studio."+op,d)
    elif op=='lead' and staff:
        name,email,*_=memberdata(d)
        day=date_field(d.get("day"),"day","Termin")
        db.execute("INSERT INTO leads(site,name,email,day,consent,status) VALUES(?,?,?,?,?,?)",(site,name,email,str(day),int(d.get("consent")=="yes"),"Angefragt"))
    elif op=='convert' and staff:
        lead=bound(db,ctx,'leads',d['id'])
        ensure(lead['status']!='Mitglied',"Bereits übernommen.")
        create_member(db,site,{"name":lead['name'],"email":lead['email']})
        db.execute("UPDATE leads SET status='Mitglied' WHERE id=?",(lead['id'],))
    elif op=="coupon" and role=="admin":
        cents=money_field(d.get("cents"),"amount","Wert")
        if not cents:
            invalid("COUPON_VALUE","amount","Der Gutscheinwert muss mindestens 0,01 € betragen.")
        if date_field(d.get("expires"),"expires","Gültigkeitsende")<berlin().date():
            invalid("COUPON_EXPIRED","expires","Bitte den heutigen Tag oder einen späteren Tag als Gültigkeitsende wählen.")
        db.execute("INSERT INTO coupons(site,code,cents,expires) VALUES(?,?,?,?)",
                   (site,text_field(d,"code","Gutscheincode",32).upper(),cents,d['expires']))
    elif op=="import" and role=="admin":return import_members(db,ctx,d)
    else:raise AppError("Dieser Vorgang ist für das aktuelle Konto nicht freigegeben. Bitte die Studioleitung kontaktieren.",
                        code="ACCESS_DENIED",status=403)
    audit(db,ctx,op,"Lokal verarbeitet")
    return {"ok":True}
