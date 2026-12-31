"""Private, kurzlebige Testidentität und echte HTTPS-Aufrufe auf dem eigenen Rechner."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.teamprofil316 import create


def main():
    with tempfile.TemporaryDirectory() as work:
        profiles=Path(work).resolve()/"Profile"
        create(profiles,number=1,days=1)
        server=profiles/"Server"
        cert,key=server/"station.crt",server/"station.key"
        env={k:v for k,v in os.environ.items() if not k.startswith("SHAPEMYGYM_")}
        env.update(SHAPEMYGYM_APP_CERT=str(cert),SHAPEMYGYM_APP_KEY=str(key))
        script=ROOT/"scripts"/"pilotprobe311.py"
        run=subprocess.run([sys.executable,"-B","-X","utf8",script,"--trust",server/"ca.crt"],
                           cwd=ROOT,env=env,capture_output=True,timeout=140)
        if run.returncode:
            raise RuntimeError("Die lokale HTTPS-Probe für die Mitglieder-App ist fehlgeschlagen.")
        result=json.loads(run.stdout)
        if not (result.get("passed") and result["tls"] and result["revocations"]==4 and result["restarted"]
                and result["exportedProfiles"]==4 and result["portalIndependent"] and result["repeatedOnce"]):
            raise RuntimeError("Die HTTPS-Probe ist unvollständig.")
        print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__":
    main()
