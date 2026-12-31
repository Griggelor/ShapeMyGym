"""Misst nur leitung.board bei 20.002 Aufgaben in einer Wegwerfdatenbank. Sieben Wiederholungen."""
import sys,pathlib,tempfile,time,json
from contextlib import closing
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from app.server import Service
from app.db import connect
from app.common import today
from app.operations import _save
with tempfile.TemporaryDirectory() as name:
 path=pathlib.Path(name)/'messung.sqlite3'
 service=Service(path)
 key=service.request('','login',dict(login='admin'))['session']
 with closing(connect(path)) as db:
    db.execute('BEGIN')
    for s in ('Nord','Sued'):
        db.executemany("INSERT INTO tasks(site,title,due,status,owner,created) VALUES(?,?,?,?,?,?)",((s,'Kontrollfall '+str(n),today(),'Erledigt' if n<9000 else 'Offen','admin','2026-03-01') for n in range(10000)))
    for tid,site in db.execute("SELECT id,site FROM tasks WHERE id%3=0"):
        _save(db,site,'task319',tid,dict(id=tid,n=3,urgent=tid%2==0))
    db.commit()
 for filt,expected in [("closed",18000),("open",2002),("urgent",333)]:
    def test():return service.request(key,'leitung.board',dict(_site="Nord",filter=filt))
    answer=test()
    assert answer["count"]==expected and len(answer["tasks"])==12
    ts=[]
    for n in range(7):
        a=time.perf_counter();assert test()['tasks']==answer['tasks'];ts.append(1000*(time.perf_counter()-a))
    print(json.dumps(dict(filter=filt,count=answer['count'],first=[x['id'] for x in answer['tasks']],median=round(sorted(ts)[3],2),max=round(max(ts),2),bytes=len(json.dumps(answer).encode()))),flush=True)
