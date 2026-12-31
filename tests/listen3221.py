"""Reproduzierbare lokale Übungsfälle mit mehreren Seiten pro Ansicht."""
from contextlib import closing
from app import db, operations
from app.common import today, now


def seed(service, site="Nord", count=60):
    owner=1 if site=="Nord" else 11
    with closing(db.connect(service.path)) as conn:
        conn.execute("BEGIN")
        for i in range(count):
            day=f"2019-{i%12+1:02d}-01"
            iid=conn.execute("""INSERT INTO fin_invoices(site,member_id,contract_id,period,
                initial,due,amount,paid,created,review) VALUES(?,?,?,?,0,?,100,?,?,?)""",
                (site,owner,owner,f"{2010+i//12}-{i%12+1:02d}-01",day,100 if i%2 else 0,
                 now(),"Prüfung" if i%7==0 else "")).lastrowid
            aid=conn.execute("""INSERT INTO fin_attempts(invoice_id,method,amount,status,
                created,updated,fee,request_id) VALUES(?,'transfer',100,?,?,?,?,?)""",
                (iid,"paid" if i%2 else "failed",now(),now(),i%3,"test:buchung-"+str(iid))).lastrowid
            conn.execute("INSERT INTO fin_ledger(invoice_id,code,amount,created) VALUES(?,'Folgebeitrag',100,?)",
                         (iid,now()))
            if i%2:
                conn.execute("INSERT INTO fin_ledger(invoice_id,code,amount,attempt_id,created) VALUES(?,'Zahlung',-100,?,?)",
                             (iid,aid,now()))
            conn.execute("""INSERT INTO fin_mail(invoice_id,kind,version,amount,created,planned,status)
              VALUES(?,'Mahnung',1,100,?,?,'entwurf')""",(iid,now(),today()))
        conn.commit()


def mail(service):
    tokens={name:service.request("","login",dict(login=name))["session"] for name in ("admin","mitglied")}
    def req(op,**d):
        member=op.startswith("member.")
        if member:d["version"]=1
        return service.request(tokens["mitglied" if member else "admin"],op,dict(d,_site="Nord"))
    mid=req("member.message",topic="other",subject="Alte Nachricht",body="Rückfrage",request_id="alte-mail-3221")["id"]
    task=req("ops.triage",id=mid,category="other",member_id=1,confirmed=True,request_id="alte-zuweisung")["task_id"]
    target=dict(id=mid,task_id=task)
    req("ops.draft",**target,body="Ältere Antwort",revision=0,request_id="alter-entwurf")
    req("ops.draft",**target,reviewed=True,revision=1,request_id="alte-pruefung")
    req("ops.postReply",**target,confirmed=True,revision=2,request_id="alte-freigabe")
    with closing(db.connect(service.path)) as conn:
        conn.execute("BEGIN")
        for i in range(56):
            k=operations._new_id(conn)
            operations._save(conn,"Nord","mail",k,dict(id=k,sender="test1@example.invalid",
                subject="Neue Nachricht "+str(i),received=today()+"T09:00",appMember=1,member_id=1,
                state="new",body="Test",task_id=None,category="other",note=""))
            operations._save(conn,"Nord","appInbox.1",f"{k:020d}",k)
        conn.commit()
    for token in tokens.values():service.request(token,"logout",{})
    return mid
