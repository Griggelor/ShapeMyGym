"""Ausschließlich für isolierte Testbestände. Der damalige technische Nachweis fehlt."""
from contextlib import closing
from app import db, studio


def add(conn,site,index,tariff=2):
    ctx = dict(user='admin',role='admin',site=site,member_id=None)
    mid = studio.create_member(conn,site,dict(name=f'Übungsmitglied {index}',birth='1990-04-04',
                                           email=f'probe{index}@example.invalid'))
    d = dict(member_id=mid,tariff_id=tariff+(10 if site=='Sued' else 0),
             confirm='yes',request_id=f'Altbestand-{site}-{index}')
    cid = studio.open_contract(conn,ctx,d)['id']
    conn.execute("DELETE FROM meta WHERE key=?",('vertrag.v1.abschluss.'+str(cid),))
    return cid,d


def seed(service,number=16):
    with closing(db.connect(service.path)) as conn:
        conn.execute("BEGIN")
        conn.execute("INSERT INTO users(login,role,site,demo) VALUES('leitung2','admin','Nord',1)")
        a=[add(conn,'Nord',i) for i in range(number)]
        b=add(conn,'Sued',number)
        conn.commit()
        return a,b
