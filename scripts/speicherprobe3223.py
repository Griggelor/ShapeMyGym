"""Lokale Belegungsprobe mit zwei Wegwerfstandorten, synthetischen Texten und Farbfeldern."""
from contextlib import closing
from pathlib import Path
from time import perf_counter
import base64
import json
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import db, message_photo, operations
from app.common import AppError, SITES, now
from app.server import Service


def run():
    report={}
    with tempfile.TemporaryDirectory() as work:
        service=Service(Path(work)/"studio.sqlite3")
        token=service.request("","login",dict(login="admin"))["session"]

        def read(site):
            return service.request(token,"studio.profileCatalog",dict(_site=site))["storage"]["breakdown"]

        def areas(site):
            return {r['key']:r for r in read(site)['groups']}

        for site in SITES:
            others={k:read(k) for k in SITES if k!=site}
            start=areas(site)
            totals=dict(documents=0,photos=0,mail=0)
            photo=dict(width=320,height=240,rgb=base64.b64encode(bytes((50,130,220))*76800).decode())
            with closing(db.connect(service.path)) as conn:
                conn.execute("BEGIN")
                members=[r[0] for r in conn.execute(
                    "SELECT id FROM members WHERE site=? ORDER BY id LIMIT 4",(site,))]
                for n in range(2000):
                    mid=members[n%4]
                    text=f'Übungsdokument {n} · '+('A'*1000)
                    conn.execute("INSERT INTO docs(site,kind,member_id,body,created) VALUES(?,?,?,?,?)",
                                 (site,'Übung',mid,text,now()))
                    totals["documents"]+=len(text.encode())
                    key=operations._new_id(conn)
                    mail=dict(id=key,appMember=mid,member_id=mid,state='new',subject='Testpost',
                              body='Übungsinhalt '+('B'*500),received=now())
                    if n<24:
                        message_photo.attach(conn,dict(site=site,member_id=mid),mail,photo)
                        totals["photos"]+=len(operations._dump(photo).encode())
                    operations._save(conn,site,'mail',key,mail)
                    totals["mail"]+=len(operations._dump(mail).encode())
                try:
                    message_photo.attach(conn,dict(site=site,member_id=members[0]),dict(id=0),photo)
                except AppError as exc:
                    assert 'voll' in str(exc)
                else:
                    raise AssertionError("Standortgrenze nicht eingehalten")
                conn.commit()
            data=areas(site)
            for k,value in totals.items():
                assert data[k]['bytes']-start[k]['bytes']==value
                assert data[k]['count']-start[k]['count']==(24 if k=='photos' else 2000)
            assert all(read(k)==previous for k,previous in others.items())
            runs=[]
            for _ in range(7):
                t=perf_counter()
                raw=json.dumps(read(site),ensure_ascii=False).encode()
                runs.append(round((perf_counter()-t)*1000,2))
            assert not any(word in raw for word in (b'AAAAAA',b'BBBBBB',photo['rgb'][:40].encode()))
            report[site]=dict(documents=2000,mail=2000,photos=24,quota25Rejected=True,
                              bytesAdded=totals,replyBytes=len(raw),ms=runs,medianMs=sorted(runs)[3])
    return report


if __name__=="__main__":
    print(json.dumps(run(),ensure_ascii=False,indent=2))
