"""Vertragsfälle einer eigenen, vertrauenswürdigen Referenz mit dem neuen Manager prüfen."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.server import Service
from app.common import sim_time, AppError, SITES
import restore
from scripts.paketvergleich332 import require

# Ausschließlich im angegebenen Altprojekt ausführen. Die dortige Version legt
# einen synthetischen Bestand in einem neuen Ordner an.
SEED = """
from app.server import Service
from app.common import sim_time
from app import db
from tests.altfaelle3222 import add
import sys
from pathlib import Path
from contextlib import closing
with sim_time('2026-03-29T00:15'):
    s=Service(Path(sys.argv[1]))
    with closing(db.connect(s.path)) as conn:
        conn.execute('BEGIN')
        for site in ('Nord','Sued'):
            for i in range(1,19):
                add(conn,site,i)
        conn.commit()
"""


def original(path):
    with closing(sqlite3.connect(path)) as c:
        return list(c.execute("SELECT site,id,request_id,pause_from,pause_to FROM contracts ORDER BY id"))


def verify(source):
    require((source/"tests/altfaelle3222.py").is_file(),"Vollständige Referenzfassung angeben.")
    with tempfile.TemporaryDirectory() as temp, sim_time('2026-03-29T00:15'):
        path=Path(temp)/'studio.sqlite3'
        subprocess.run([sys.executable,'-E','-s','-B','-c',SEED,str(path)],check=True,cwd=source,
                       timeout=120,stdin=subprocess.DEVNULL)
        before=original(path)
        service=Service(path)
        token=service.request('','login',dict(login='admin'))['session']
        for site in SITES:
            known=[cid for s,cid,k,*_ in before if site==s and k and k.startswith("Altbestand-")]
            require(len(known)==18,"Unvollständige Vorgeschichte.")
            cid=known[0]

            def req(suffix,**data):
                return service.request(token,"vertrag.legacy"+suffix,dict(_site=site,**data))

            def listing():
                a=req("List")
                b=req("List",page=2,snapshot=a["snapshot"])
                return [x["contract"] for x in a["items"]+b["items"]]

            def detail():
                return req("Detail",contract=cid)

            def save(action):
                v=detail()
                payload=dict(contract=cid,revision=v["revision"],request_id="altfall-probe-"+site+action,action=action)
                if action=='close':
                    e=v["evidence"]
                    payload.update(confirmed=True,document=e['document'],invoice=e['invoice'])
                else:
                    payload.update(owner='admin',due='2026-03-30')
                return req("Save",**payload)

            require(listing()==known,"Fälle nach Migration prüfen.")
            snapshot=req("List")["snapshot"]
            save("assign")
            save("close")
            try:
                req("List",page=2,snapshot=snapshot)
            except AppError as exc:
                require(exc.status==409,"Falscher Fehler beim Seitenwechsel.")
            else:
                raise ValueError("Veraltete Seite wurde angenommen.")
            history=detail()["history"]
            snap=restore.create_backup(path)
            save("reopen")
            restore.restore_backup(path,snap)
            service=Service(path)
            token=service.request('','login',dict(login='admin'))['session']
            require(detail()["history"]==history and detail()["done"],"Klärnachweis fehlt.")
            require(listing()==known[1:],"Weitere Altfälle nach Rückspiel prüfen.")
        require(before==original(path),"Aufträge oder Pausen wurden verändert.")
        return dict(standorte=list(SITES),faelle=36,konflikte=2,rueckspiele=2)


if __name__=="__main__":
    if len(sys.argv)<2:
        sys.exit("Mindestens eine eigene, vertrauenswürdige Quellkopie als Referenz angeben.")
    for name in sys.argv[1:]:
        print(json.dumps(verify(Path(name).resolve())),flush=True)
