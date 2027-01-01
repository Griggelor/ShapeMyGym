"""DAT-02 · Wegwerfversuch. Keine Übernahme von Pfaden, Nutzerbeständen oder Löschaufträgen."""
from contextlib import closing
from pathlib import Path
import json
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import restore
from app import db, message_photo, operations as op
from app.common import AppError, SITES, sim_time
from app.server import Service
from scripts.rechnerwechsel329 import CLOCK, apply_orders, digest, journal, require
from tests.test_message_photo314 import frame


def exercise():
    """Begrenzt auf neue, unzugeordnete Einzelmeldungen ohne Aufgabe und Antwort."""
    with tempfile.TemporaryDirectory(prefix="smg-sperre-") as directory, sim_time(CLOCK):
        root=Path(directory)
        source=root/"studio.sqlite3"
        db.setup(source,demo=True)
        people=[(site,i*10+j+1,("probe" if j==0 else "kontrolle")+str(i))
                for i,site in enumerate(SITES) for j in range(2)]
        with closing(db.connect(source)) as conn, conn:
            conn.executemany("INSERT INTO users(site,member_id,login,role,demo) VALUES(?,?,?,'member',1)",people)
        receipts=apply_orders(source,False)

        def login(service,name):
            return service.request("","login",dict(login=name))["session"]

        def send(service,person):
            site,owner,name=person
            return service.request(login(service,name),"member.message",dict(
                _site=site,version=1,request_id="postfach-354-einmal",topic="device",
                subject="Übung",body="Prüfmeldung "+str(owner),photo=frame(4+2*(owner%2),4)))

        before=Service(source)
        answers=[send(before,person) for person in people]
        require(len(set(x["id"] for x in answers))==4,"Meldungen nicht getrennt.")
        snapshot=restore.create_backup(source)
        initial=journal(snapshot)
        targets=[dict(site=site,member=owner,id=answer["id"])
                 for (site,owner,name),answer in zip(people,answers) if name.startswith("probe")]
        # In dieser Probe liegt die Freigabe ausschließlich in einem separaten Wegwerfverzeichnis.
        # Die Sollgeneration und ihre Zuordnung kommen aus dem nicht zurückgesetzten Testaufbau.
        external=root/"separat"
        external.mkdir()
        record=dict(generation=2,stand=initial,bestaetigt=True,eintraege=targets)
        manifest=external/"entscheidungen.json"
        manifest.write_text(json.dumps(record),encoding="utf-8")
        expected=digest(manifest.read_bytes())

        def clean(path, *, interrupt=False):
            with closing(db.connect(path)) as conn,conn:
                conn.execute("BEGIN IMMEDIATE")
                for event in targets:
                    site,owner,mid=event["site"],event["member"],event["id"]
                    inbox="appInbox."+str(owner)
                    ref=f"{mid:020d}"
                    mail=op._get(conn,site,"mail",mid)
                    require(mail and mail["id"]==mid and mail["member_id"]==mail["appMember"]==owner
                            and mail["photo"] is True and mail["state"]=="new" and not mail["task_id"]
                            and not any(k in mail for k in ("history","published","requestType"))
                            and not op._get(conn,site,"draft",mid) and op._get(conn,site,inbox,ref)==mid,
                            "Bereich oder Zuordnung weicht ab.")
                    for family,key in ((message_photo._family(owner),mid),(inbox,ref),("mail",mid)):
                        changed=conn.execute("DELETE FROM meta WHERE key=?",(op._key(site,family,key),))
                        require(changed.rowcount==1,"Unvollständige Testmeldung.")
                    if interrupt:
                        raise InterruptedError

        clean(source)
        after=journal(source)
        require(initial!=after,"Keine Änderung am Übungsbestand.")
        # Erst nach dem Abgleich darf die Probe eine Anwendung auf dem Rückspiel starten.
        target=root/"quarantaene"/source.name
        target.parent.mkdir()
        copy=restore._folder(target)/snapshot.name
        copy.write_bytes(snapshot.read_bytes())
        restore.inspect_backup(target,copy)
        require(restore.restore_backup(target,copy) is None and journal(target)==initial,"Falscher Ausgangsstand.")

        def accept(raw):
            if not raw or digest(raw)!=expected:
                return False
            plan=json.loads(raw)
            if plan!=record or plan["bestaetigt"] is not True:
                return False
            if journal(target)==after:
                return True
            if journal(target)!=plan["stand"]:
                return False
            clean(target)
            return journal(target)==after

        for wrong in (None, b"", json.dumps(dict(record,generation=1)).encode(),
                      json.dumps(dict(record,eintraege=targets[:1])).encode(),
                      json.dumps(dict(record,bestaetigt=False)).encode()):
            require(not accept(wrong) and journal(target)==initial,"Fehlender Abgleich muss sperren.")
        try:
            clean(target,interrupt=True)
        except InterruptedError:
            require(journal(target)==initial,"Teiländerung nach Abbruch.")
        else:
            raise ValueError("Unterbrechung der Probe nicht beobachtet.")
        for _ in range(2):
            require(accept(manifest.read_bytes()),"Abgleich nicht abgeschlossen.")
        require(journal(snapshot)==initial and journal(copy)==initial,"Sicherungen verändert.")
        require(apply_orders(target,True)==receipts,"Andere Buchungen oder Belege.")
        service=Service(target)
        admin=login(service,"admin")
        for person,answer in zip(people,answers):
            site,owner,name=person
            member=login(service,name)
            mid=answer["id"]
            require(send(service,person)==dict(answer,duplicate=True),"Wiederholung nicht erkannt.")
            items=service.request(member,"member.inbox",dict(_site=site,version=1))["items"]
            removed=name.startswith("probe")
            require((mid in [x["id"] for x in items])!=removed,"Falscher Posteingang.")
            for token,kind,fields in ((member,"member.inbox",dict(version=1,photo=True)),(admin,"ops.photo",{})):
                try:
                    photo=service.request(token,kind,dict(_site=site,id=mid,**fields))["image"]
                except AppError as error:
                    require(removed and error.status==403,"Unerwartete Ablehnung.")
                else:
                    require(not removed and photo.startswith("data:image/png"),"Foto falsch zugeordnet.")
        require(journal(target)==after,"Änderung nach Wiederanlauf.")
        return dict(standorte=list(SITES),gesperrteVersuche=5,abbruchZurueckgerollt=True,abgleiche=2,entfernteHinweise=2,
                    erhalteneHinweise=2,belegeUnveraendert=True,produktfreigabe=False)


if __name__=="__main__":
    if len(sys.argv)!=1:
        sys.exit("Nur interne Wegwerfdaten zulässig.")
    print(json.dumps(exercise()))
