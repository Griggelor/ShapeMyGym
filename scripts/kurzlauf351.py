"""Zehn frische lokale Dienste, jeweils zwei gleichzeitig, ohne bestehende Bestände."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import dauerprobe329 as probe, dauernachweis330 as proof, dauerstand344 as status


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


STEPS=("/health/live","/health/ready","server.status","remote.report","remote.board")


def measured_child():
    """Im Kurzlauf je Aufruf nur Dauer und feste Bezeichnung ausgeben."""
    from unittest.mock import patch
    phases=[]
    class TimedProbe(probe.Probe):
        active=None

        def sample(self,elapsed):
            self.active={}
            try:
                return super().sample(elapsed)
            finally:
                phases.append(self.active)
                self.active=None

        def request(self,op,site=probe.SITES[0],**fields):
            start=perf_counter()
            try:
                return super().request(op,site,**fields)
            finally:
                if self.active is not None and op in STEPS:
                    key=op if op.startswith("/") else site+"."+op
                    self.active[key]=int((perf_counter()-start)*1000)

    with patch.object(probe,"Probe",TimedProbe):
        code=probe.run(1)
    print(json.dumps(phases),file=sys.stderr)
    return code


def timings(raw):
    allowed=set(STEPS[:2])|{site+"."+op for op in STEPS[2:] for site in probe.SITES}
    try:
        rows=json.loads(raw)
        if isinstance(rows,list) and len(rows)<=2 and all(isinstance(r,dict) for r in rows):
            return [{k:v for k,v in row.items() if k in allowed and type(v) is int and v>=0} for row in rows]
    except (ValueError,TypeError):
        pass
    return []


def sample(_):
    cmd=[sys.executable,"-B",str(Path(__file__).resolve()),"--messung"]
    result=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
    data=result.stdout
    phases=timings(getattr(result,"stderr",b""))
    if result.returncode:
        raise ValueError(f"Dienstlauf fehlgeschlagen {diagnostics(data)} Phasen in ms {phases}")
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
    if len(phases)!=2 or any(len(row)!=8 for row in phases):
        raise ValueError("Unvollständige Phasenmessung.")
    return report["maxGapMs"],phases


def main():
    with ThreadPoolExecutor(max_workers=2) as pool:
        runs=list(pool.map(sample,range(10)))
    gaps=[g for g,_ in runs]
    rows=[row for _,phases in runs for row in phases]
    peak={key:max(row[key] for row in rows) for key in rows[0]}
    print(json.dumps(dict(dienste=len(gaps),parallel=2,messungen=2*len(gaps),
                          abgewieseneTeilprotokolle=len(gaps),maxGapMs=max(gaps),maximaMs=peak,continuous72h=False)))


if __name__=="__main__":
    if sys.argv[1:]==["--messung"]:
        sys.exit(measured_child())
    main()
