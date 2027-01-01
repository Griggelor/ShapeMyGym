"""Frisch entpackte Testausgabe mit der eigenen portablen Laufzeit auf dem Zielgerät prüfen."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PHASES = ("Start", "Fachabfrage parallel", "Abschaltung", "Nachprüfung", "Aufräumen")


class Rejected(ValueError):
    pass


def require(ok, phase):
    if not ok:
        raise Rejected(phase)


def readings(raw, files):
    lines = raw.decode("utf-8").splitlines()
    require(lines and lines[0] == f"OK  SHA-256 für {files} Dateien", "Inhaltsprüfung")
    times = {key: [] for key in PHASES}
    for i in range(50):
        chunk = lines[1+9*i:10+9*i]
        prefix = f"Durchlauf {i+1}"
        require(len(chunk)==9 and chunk[0]==f"{prefix} von 50", prefix)
        require(chunk[2:4] == ["OK  Lokaler HTTP-Server, Startseite und eingebundene Dateien",
                               "OK  Demo-Anmeldung, Studio, Finanzen, Zutritt, KI und Abmeldung"],
                prefix+" · Demo")
        for index, name in zip((1,4,5,6,7), PHASES):
            m = re.fullmatch("OK  "+name+r" in ([0-9]{1,3})\.([0-9]{3}) s", chunk[index])
            require(m, prefix+" · "+name)
            ms = int(m[1])*1000 + int(m[2])
            require(name != "Abschaltung" or ms <= 8000, prefix+" · Frist")
            times[name].append(ms)
        require(chunk[-1]=="OK  Server beendet und temporäre Daten entfernt", prefix+" · Abschluss")
    require(len(lines)==451, "Zusätzliche Protokollzeilen")
    return {name:dict(maxMs=max(values),p95Ms=sorted(values)[47]) for name,values in times.items()}


def duration(folder, exe, log, source):
    results = []
    for script in ("dauerstand344", "dauernachweis330"):
        result = subprocess.run([str(exe),"-B","-X","utf8",str(folder/"scripts"/(script+".py")),str(log)],
                                cwd=folder,capture_output=True,timeout=90)
        require(result.returncode == 0, "72 Stunden · "+script)
        results.append(json.loads(result.stdout))
    status, proof = results
    require(status["status"]=="VERIFIED" and proof["source"]==source, "Dienststand")
    for key in ("continuous72h","elapsedMs","backups","samples","maxGapMs"):
        require(status[key]==proof[key], "Abweichende Dauerprüfungen")
    require(proof["continuous72h"] is True and proof["backups"] is True and
            proof["samples"]==8641 and proof["elapsedMs"]>=259200000 and
            proof["maxGapMs"]<=60000, "Dauerbetrieb mit Sicherungen")
    return {key:proof[key] for key in ("samples","maxGapMs","elapsedMs","backups")}


def check(log=None):
    require(sys.platform in ("win32","linux") and sys.maxsize>2**32, "Plattform")
    exe = ROOT/("runtime/python.exe" if sys.platform=="win32" else "runtime-linux/python3.13")
    require(sys.flags.isolated and Path(sys.executable).resolve()==exe.resolve(), "Paketlaufzeit erforderlich")
    from scripts import check_portable, dauerprobe329
    from contextlib import redirect_stdout
    from io import StringIO
    manifest = ROOT/"SHA256SUMS.txt"
    require(manifest.is_file(), "Paketmanifest fehlt")
    snapshot = manifest.read_bytes()
    source = dauerprobe329.fingerprint()
    # Beide Modi prüfen den vollständigen Bestand. Bei einer Abweichung keine
    # Pfade oder Dateinamen aus dem tatsächlichen Prüflauf in den Bericht geben.
    def verify():
        with redirect_stdout(StringIO()):
            check_portable.verify_files(vollstaendig=True)
        require(manifest.read_bytes()==snapshot and dauerprobe329.fingerprint()==source, "Paketwechsel")
    verify()
    result = dict(manifest=hashlib.sha256(snapshot).hexdigest(),dienst=source,
                  system=sys.platform, startart="Paketlaufzeit",
                  windowsBuild=sys.getwindowsversion().build if sys.platform=="win32" else None)
    if log is not None:
        result["dauer"] = duration(ROOT, exe, log.resolve(), source)
    else:
        run = subprocess.run([str(exe),"-B","-X","utf8",str(ROOT/"scripts/check_portable.py"),
                              "--parallel","--vollstaendig","--durchlaeufe","50"],
                             capture_output=True,timeout=1800,cwd=ROOT)
        if run.returncode:
            count = len(re.findall(rb"^Durchlauf [0-9]+ von 50",run.stdout,re.M))
            current = run.stdout.splitlines()[-1].decode("utf-8","replace") if run.stdout else ""
            stage = next((name for name in PHASES if current.startswith("FEHLER "+name+" nach ")), "Prüfung")
            raise Rejected(f"Selbsttest · Durchlauf {count} · {stage}")
        result.update(durchlaeufe=50,phasen=readings(run.stdout,len(snapshot.splitlines())))
    verify()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--dauer",type=Path,help="Statt Startserie einen abgeschlossenen 72-Stunden-Lauf prüfen")
    args = parser.parse_args()
    report = dict(freigabe=False)
    try:
        report.update(check(args.dauer),bestanden=True)
    except Exception as error:
        # Keine lokalen Pfade oder Inhalte aus den untergeordneten Prozessen übernehmen.
        report.update(bestanden=False,phase=str(error) if type(error) is Rejected else type(error).__name__)
    print(json.dumps(report,sort_keys=True))
    return 0 if report["bestanden"] else 1


if __name__=="__main__":
    sys.exit(main())
