"""Vergleicht den Managerzustand und Aufgabenabruf mit 20.002 Aufgaben in einer Wegwerfdatenbank."""
import json
import pathlib
import sys
import tempfile
import time
from contextlib import closing

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from app.server import Service
from app.db import connect
from app.common import today
from app.operations import _save


def measure(label,service,token,op,options):
    def request():
        answer=service.request(token,op,options.copy())
        data=json.dumps(answer,ensure_ascii=False,allow_nan=False).encode("utf-8")
        return answer,len(data)
    expected,_=request()
    timings=[]
    for _ in range(7):
        start=time.perf_counter()
        answer,size=request()
        timings.append(1000*(time.perf_counter()-start))
        assert answer["tasks"]==expected["tasks"]
    print(json.dumps(dict(view=label,site=options["_site"],rows=len(answer["tasks"]),
                          median_ms=round(sorted(timings)[3],2),max_ms=round(max(timings),2),bytes=size)),flush=True)
    return answer


def run():
    with tempfile.TemporaryDirectory() as name:
        path=pathlib.Path(name)/'messung.sqlite3'
        service=Service(path)
        key=service.request('','login',dict(login='admin'))['session']
        with closing(connect(path)) as db:
            db.execute('BEGIN')
            for site in ('Nord','Sued'):
                db.executemany("INSERT INTO tasks(site,title,due,status,owner,created) VALUES(?,?,?,?,?,?)",
                    ((site,'Kontrollfall '+str(n),today(),'Erledigt' if n<9000 else 'Offen','admin','2026-03-01') for n in range(10000)))
            for tid,site in db.execute("SELECT id,site FROM tasks WHERE id%3=0"):
                _save(db,site,'task319',tid,dict(id=tid,n=3,urgent=tid%2==0))
            db.commit()
        for site in ('Nord','Sued'):
            opts=dict(_site=site)
            full=measure('legacy',service,key,'state',opts)
            assert len(full["tasks"])==10001
            if "--legacy" in sys.argv:
                continue
            opened=[t for t in full["tasks"] if t["status"]=="Offen"]
            preview=measure('summary',service,key,'state',dict(opts,taskView="summary"))
            assert preview["tasks"]==opened[:5] and preview["taskSummary321"]["open"]==1001
            closed=[t for t in full['tasks'] if t['status']!='Offen']
            combined=opened+closed
            query="KONTROLLFALL 999"
            for label,filters,expected in [
                ('open',dict(filter='open'),opened),
                ('closed',dict(filter='closed'),closed),
                ('all',{},combined),
                ('search',dict(query=query),[t for t in combined if query.casefold() in t['title'].casefold()]),
                ('last',dict(page=9999),combined),
            ]:
                answer=measure(label,service,key,'studio.task_page',dict(opts,**filters))
                page_size=answer['pageSize']
                index=(len(expected)-1)//page_size if label=='last' else 0
                assert answer['count']==len(expected) and answer['page']==index
                assert answer['tasks']==expected[index*page_size:(index+1)*page_size]


if __name__=="__main__":
    run()
