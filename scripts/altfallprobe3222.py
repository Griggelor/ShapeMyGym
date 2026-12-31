"""Misst den Abruf von Altfällen mit lokalen Wegwerfdaten beider Studios."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.server import Service
from tests.altfaelle3222 import seed


def main():
    with TemporaryDirectory() as t:
        s=Service(Path(t)/'studio.sqlite3')
        a,b=seed(s,500)
        session=s.request('','login',dict(login='admin'))['session']
        def req(op,site='Nord',**kw):
            return s.request(session,'vertrag.legacy'+op,dict(kw,_site=site))
        data={}
        for site,size in [('Nord',500),('Sued',1)]:
            found=[]
            for page in range(1,(size+14)//15+1):
                answer=req('List',site,page=page)
                assert answer['counts']==dict(open=size,due=size,done=0,all=size)
                found.extend(i['contract'] for i in answer['items'])
            assert len(found)==len(set(found))==size
            times=[]
            for i in range(7):
                start=perf_counter()
                packet=json.dumps(req('List',site),ensure_ascii=False).encode()
                times.append(round(1000*(perf_counter()-start),2))
            data[site]=dict(cases=size,pages=answer['pages'],ms=times,medianMs=sorted(times)[3],pageBytes=len(packet))
        print(json.dumps(data))


if __name__=="__main__":
    main()
