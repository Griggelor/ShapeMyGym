"""Zehn frische lokale Dienste, jeweils zwei gleichzeitig, ohne bestehende Bestände."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import dauernachweis330 as proof, dauerstand344 as status


def diagnostics(data):
    """Nur feste Phasen und Messwerte des Einsekundenlaufs, keine Konsolentexte."""
    try:
        rows=[json.loads(line) for line in data.splitlines()]
        last=rows[-1]
        keys=("samples","errors","missedSamples","maxGapMs","maxClockDriftMs","setupMs","shutdownMs")
        stats={k:last[k] for k in keys if type(last.get(k)) is int}
        if last.get("phase") in ("start","setup","measurement","finish","stop","cleanup","source","timing","done","cancelled"):
            stats["phase"]=last["phase"]
        if type(last.get("cleanStop")) is bool:
            stats["cleanStop"]=last["cleanStop"]
        failures=last.get("failures")
        if isinstance(failures,dict):
            stats["failures"]={k:failures[k] for k in ("process","service","Nord","Sued")
                               if type(failures.get(k)) is int}
        samples=[row for row in rows if row.get("event")=="sample"]
        for label,row in zip(("firstLatencyMs","secondLatencyMs"),samples):
            if type(row.get("latencyMs")) is int:
                stats[label]=row["latencyMs"]
        if len(samples)==2 and "firstLatencyMs" in stats and type(samples[1].get("gapMs")) is int:
            # Zwischen den Messungen liegen auch Protokollausgabe und Wartezeit.
            stats["betweenMs"]=samples[1]["gapMs"]-stats["firstLatencyMs"]
        return stats
    except (ValueError,TypeError,IndexError,AttributeError):
        return {}


def sample(_):
    cmd=[sys.executable,"-B",str(ROOT/"scripts/dauerprobe329.py"),"--seconds","1"]
    result=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
    data=result.stdout
    if result.returncode:
        raise ValueError(f"Dienstlauf fehlgeschlagen {diagnostics(data)}")
    report=proof.verify(BytesIO(data),short=True)
    if report["samples"]!=2 or report["continuous72h"]:
        raise ValueError("Kein gültiger Kurzlauf.")
    partial=b"".join(data.splitlines(keepends=True)[:-1])
    try:
        proof.verify(BytesIO(partial),short=True)
    except ValueError:
        pass
    else:
        raise ValueError("Kurzlauf ohne Abschluss angenommen.")
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"teil.jsonl"
        path.write_bytes(partial)
        if status.inspect(path)[1]["continuous72h"]:
            raise ValueError("Teilprotokoll als Dauerlauf gezählt.")
    return report["maxGapMs"]


def main():
    with ThreadPoolExecutor(max_workers=2) as pool:
        gaps=list(pool.map(sample,range(10)))
    print(json.dumps(dict(dienste=len(gaps),parallel=2,messungen=2*len(gaps),
                          abgewieseneTeilprotokolle=len(gaps),maxGapMs=max(gaps),continuous72h=False)))


if __name__=="__main__":
    main()
