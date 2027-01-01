"""Rein lesender Abgleich vor zwei Übergaben. Nur eigene kurzlebige Testdaten."""
from contextlib import closing
from pathlib import Path
import json
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import restore
from app import db
from app.common import sim_time, SITES
from app.server import Service
from scripts.rechnerwechsel329 import CLOCK, apply_orders, journal, require

# Schlüssel immer zusammen mit dem Standort und der Art des Belegs behandeln.
AREAS={
    "Mitglied":"SELECT site,id,name,email,birth FROM members",
    "Vertrag":"SELECT site,id,member_id,tariff_id,price,start,end,status FROM contracts",
    "Zutritt":"SELECT site,id,member_id,contract_id,day,decision,pending FROM access_events",
    "Zahlung":"""SELECT i.site,a.id,a.invoice_id,a.request_id,a.amount,a.fee,a.status
                    FROM fin_attempts a JOIN fin_invoices i ON i.id=a.invoice_id""",
    "Monat":"""SELECT i.site,l.id,l.invoice_id,i.period,l.created,l.code,l.amount
                  FROM fin_ledger l JOIN fin_invoices i ON i.id=l.invoice_id""",
}


def view(path):
    records={}
    with closing(db.connect(path)) as conn:
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        for area,sql in AREAS.items():
            for site,uid,*values in conn.execute(sql):
                key=site,area,uid
                require(site in SITES and key not in records,"Nicht eindeutig zugeordnet.")
                records[key]=tuple(values)
        require(not conn.execute("PRAGMA foreign_key_check").fetchone(),"Fehlender Bezug.")
    return records


def compare(left,right):
    issues={}
    for key in left.keys()|right.keys():
        if key not in left:
            issues[key]="fehlt links"
        elif key not in right:
            issues[key]="fehlt rechts"
        elif left[key]!=right[key]:
            issues[key]="abweichend"
    return issues


def exercise():
    with tempfile.TemporaryDirectory(prefix="smg-wechsel-") as directory, sim_time(CLOCK):
        root=Path(directory)
        source=root/"studio.sqlite3"
        db.setup(source,demo=True)
        with closing(db.connect(source)) as conn,conn:
            for i,site in enumerate(SITES):
                conn.execute("INSERT INTO users(login,role,site,member_id,demo) VALUES(?,'member',?,?,1)",
                             ("probe"+str(i),site,10*i+1))
        receipts=apply_orders(source,False)
        service=Service(source)
        admin=service.request("","login",dict(login="admin"))["session"]
        for i,site in enumerate(SITES):
            code=service.request(admin,"access.issue",dict(_site=site,contract_id=10*i+1))["token"]
            visit=service.request(admin,"access.scan",dict(_site=site,token=code,scenario="normal",clock="12:30"))
            require(visit["decision"]=="granted" and not visit["pending"],"Übungseintritt fehlt.")
        reference=view(source)
        original=journal(source)
        keys={(site,area):min(k for k in reference if k[:2]==(site,area))
              for site in SITES for area in AREAS}
        count=0
        for direction in ("Hin","Zurueck"):
            snapshot=restore.create_backup(source)
            target=root/direction/source.name
            target.parent.mkdir()
            copy=restore._folder(target)/snapshot.name
            copy.write_bytes(snapshot.read_bytes())
            restore.inspect_backup(target,copy)
            require(restore.restore_backup(target,copy) is None,"Besetztes Übungsziel.")
            present=view(target)
            # Je Bereich und Standort im Vergleich eine fehlende, nicht zugeordnete und
            # widersprechende Gegenposition gleichzeitig anlegen. Keine Datenbank ändern.
            for prefix,key in keys.items():
                changed=dict(present)
                missing=prefix+(-1,)
                extra=prefix+(-2,)
                old=dict(reference)
                old[missing]=reference[key]
                changed[extra]=reference[key]
                changed[key]=(*reference[key][:-1],None if reference[key][-1] is not None else "abweichend")
                found=compare(old,changed)
                require(found=={key:"abweichend",missing:"fehlt rechts",extra:"fehlt links"},
                        "Gegenbelege unvollständig erfasst.")
                count+=len(found)
            require(not compare(reference,present) and journal(source)==journal(target)==original,
                    "Übergabe gesperrt.")
            require(apply_orders(target,True)==receipts and view(target)==reference and journal(target)==original,
                    "Beleg nach Wiederholung verändert.")
            source=target
        return dict(standorte=list(SITES),bereiche=list(AREAS),uebergaben=2,positionen=len(reference),
                    erkannteKonflikte=count,buchungen=2,testzahlungenCent=8980,externeQuelle=False)


if __name__=="__main__":
    if len(sys.argv)!=1:
        sys.exit("Nur interne Wegwerfdaten zulässig.")
    print(json.dumps(exercise()))
