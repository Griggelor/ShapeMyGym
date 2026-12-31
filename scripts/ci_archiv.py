"""Startprobe aus dem Git-Archiv. Lokale Dateien außerhalb von HEAD bleiben außen vor."""
from pathlib import Path
import json
import os
import platform
import subprocess
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "LICENSE.md", "DRITTKOMPONENTEN.md", "README.md", "studio.py",
    "mobile/Vorschau/index.html", "scripts/check_portable.py", "scripts/architekturprobe.py",
    "site/index.html", "site/site.css", "site/site.js", "site/studio.webp",
)


# Die beiden Prozesse sehen nur die entpackte Teilmenge und den eigenen Testbestand.
# Weder der Checkout noch ein vorinstalliertes Projekt darf fehlende Quellen ergänzen.
BOOKING = """
import sys, json, http.client
from contextlib import closing
from pathlib import Path
from threading import Thread

root = Path.cwd().resolve()
sys.path.insert(0, str(root))
from app import db
from app.server import build
from app.common import SITES

assert db.ROOT == root
data = root / 'studio.sqlite3'
repeated = sys.argv[1] == 'again'
assert data.exists() == repeated
if not repeated:
    db.setup(data)
    with closing(db.connect(data)) as conn, conn:
        for i, site in enumerate(SITES):
            conn.execute("INSERT INTO users(login,role,site,member_id,demo) VALUES(?,'member',?,?,1)",
                         ('probe'+str(i), site, 10*i+1))

with build(data) as server:
    def call(op, session='', **values):
        with closing(http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=12)) as client:
            client.request('POST','/api/v1',json.dumps(dict(op=op, **values)).encode(),
                           {'Origin':'http://'+server.addr,'Content-Type':'application/json',
                            'X-Start':server.secret,'X-Session':session})
            response = client.getresponse()
            assert response.status == 200, (op,response.status)
            return json.loads(response.read())

    worker = Thread(target=server.serve_forever,args=(.05,),daemon=True)
    worker.start()
    try:
        assert not any(name.startswith('sim/') for name in server.assets)
        admin = call('login',login='admin')['session']
        for i, site in enumerate(SITES):
            ledger = call('finanz.summary',admin,_site=site,site=site,month='2026-03')
            assert ledger['site'] == site and ledger['month'] == '2026-03' and ledger['digest']
            session = call('login',login='probe'+str(i))['session']
            course, = call('member.home',session,_site=site,version=1)['courses']
            assert course['booked'] == int(repeated)
            answer = call('member.booking',session,_site=site,version=1,id=course['id'],
                          revision=0,intent='book',request_id='isoliert-330-'+site)
            assert answer.get('duplicate',False) is repeated and answer['revision'] == 1
            course, = call('member.home',session,_site=site,version=1)['courses']
            assert course['booked'] == 1 and course['revision'] == 1
    finally:
        server.shutdown()
        worker.join()
assert not any(name.startswith(('app.sim_', 'app.simulator','app.lab','app.twin')) for name in sys.modules)
"""


def check_subset(source, folder, env):
    manifest = json.loads(source.read("docs/MODULVERZEICHNIS3223.json"))
    names = {path for path, meta in manifest["files"].items()
             if path.startswith("app/") and meta["owner"] in ("Backend", "Testpartner")}
    for area in ("manager", "member"):
        names.update("web/" + item for item in manifest["registry"][area]["files"])
    # Die eigene Zeitzonendatei wird bereits beim Import geladen. Sie ist
    # eine Laufzeitressource und erscheint nicht in der Liste der Quellmodule.
    names.update(("app/Berlin.tzif", "app/vendor/LICENSE.tzdata.txt", "LICENSE.md", "DRITTKOMPONENTEN.md",
                  "restore.py", "scripts/monatsabgleich315.py", "scripts/teamprofil316.py",
                  "tests/test_architektur322.py", "tests/test_finanz319.py"))
    for name in sorted(names):
        path = (folder/name).resolve()
        if (not path.is_relative_to(folder.resolve()) or name.startswith(("web/sim/", "app/sim_"))
                or name in {"app/simulator.py","app/lab.py","app/manager_node.py","app/twin.py"}):
            raise ValueError("Unerwartete Datei im Verwaltungspaket.")
        source.extract(name,folder)
    for mode in ("first", "again"):
        subprocess.run([sys.executable, "-B", "-I", "-S", "-X", "utf8", "-c", BOOKING, mode],
                       cwd=folder, env=env, check=True, timeout=90)
    subprocess.run([sys.executable,"-B","-S","-X","utf8","-m","unittest","-v",
                    "tests.test_architektur322.Grenzen.test_server_only",
                    "tests.test_finanz319.Finanzen319.test_server_local_manual_and_reversal_across_restart"],
                   cwd=folder,env=env,check=True,timeout=120)
    print(f"Verwaltung ohne Spielwelt · {len(names)} Dateien · zwei Buchungen und Neustart bestätigt.",flush=True)


def main():
    print(f"{platform.system()} {platform.machine()}, Python {platform.python_version()}", flush=True)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("SHAPEMYGYM_", "PYTHONPATH", "PYTHONHOME", "PYTHONOPTIMIZE"))}
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
    with tempfile.TemporaryDirectory(prefix="smg-") as tmp:
        target = Path(tmp) / "Studio Süd"
        archive = Path(tmp) / "source.zip"
        subprocess.run(["git", "archive", "--format=zip", "-o", str(archive), "HEAD"],
                       cwd=ROOT, check=True)
        with zipfile.ZipFile(archive) as source:
            names = source.namelist()
            if source.testzip() is not None or len(names) != len(set(names)):
                raise ValueError("Fehlerhaftes Quellarchiv.")
            if any(not source.read(name).strip() for name in REQUIRED):
                raise ValueError("Leere Pflichtdatei im Quellarchiv.")
            check_subset(source, Path(tmp)/"Verwaltung Süd", env)
            source.extractall(target)
        print(f"{len(names)} Archiveinträge geprüft. Start aus der entpackten Kopie.", flush=True)
        for args in (["scripts/check_portable.py"], ["scripts/architekturprobe.py"],
                     ["scripts/verbundprobe329.py"], ["scripts/journalprobe330.py"],
                     ["-m", "unittest", "-v", "tests.test_architektur322", "tests.test_standorte323",
                      "tests.test_archivfenster320", "tests.test_attach_provider.LoopbackResponse"]):
            subprocess.run([sys.executable, "-B", "-X", "utf8", *args], cwd=target,
                           env=env, check=True, timeout=240)


if __name__ == "__main__":
    main()
