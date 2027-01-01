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


def server_timings(events):
    """Erst nach beiden Messungen auswerten. Nur vollständige Folgen zuordnen."""
    groups={}
    for event in reversed(events):
        if event["op"]=="remote.ack":
            groups.clear()  # Die Einrichtung meldet bereits je einen Fall.
        elif event["op"] in STEPS[2:]:
            groups.setdefault(event["ref"],[]).append(event)
    expected=list(STEPS[2:])*4
    if len(groups)!=len(expected):
        return []
    result=[{},{}]
    for index,(op,rows) in enumerate(zip(expected,groups.values())):
        codes=[r["code"] for r in rows]
        if (codes not in (["BEGIN","COMMIT","OK"],["BEGIN","COMMIT","SLOW","OK"])
                or any(r["op"]!=op or type(r.get("ms")) is not int or r["ms"]<0 for r in rows)
                or not rows[0]["ms"]<=rows[1]["ms"]<=rows[-1]["ms"]):
            return []
        site=probe.SITES[(index//3)%2]
        prefix=site+"."+op
        result[index//6][prefix+".commit"]=rows[1]["ms"]
        result[index//6][prefix+".ok"]=rows[-1]["ms"]
    return result


SETUP=("info","setup","Nord.remote.report","Nord.remote.ack","Sued.remote.report","Sued.remote.ack")
ERRORS=("timeout","transport","http","decode","response","check","other")


def setup_details(raw):
    try:
        data=json.loads(raw)
        rows=data.get("setup",{})
        clean={}
        for key in SETUP:
            row=rows.get(key,{})
            if type(row.get("ms")) is int and row["ms"]>=0:
                clean[key]={"ms":row["ms"]}
                if type(row.get("http")) is int and 100<=row["http"]<=599:
                    clean[key]["http"]=row["http"]
                if row.get("error") in ERRORS:
                    clean[key]["error"]=row["error"]
        return clean
    except (AttributeError,ValueError,TypeError):
        return {}


class SetupProbe(probe.Probe):
    """Im isolierten Kindprozess Antworten ohne Inhalt oder Header beobachten."""
    current=None
    measuring_setup=False

    def setup(self):
        self.steps={}
        self.measuring_setup=True
        original=probe.http.client.HTTPConnection
        owner=self
        class ObservedConnection(original):
            def getresponse(self):
                reply=super().getresponse()
                owner.current["http"]=reply.status
                return reply
        try:
            probe.http.client.HTTPConnection=ObservedConnection
            super().setup()
        except Exception:
            if self.current is not None:
                self.current.setdefault("error","check")
            raise
        finally:
            probe.http.client.HTTPConnection=original
            self.current=None
            self.measuring_setup=False

    def request(self,op,site=probe.SITES[0],**fields):
        key=op if op in ("info","setup") else site+"."+op
        if not self.measuring_setup or key not in SETUP:
            return super().request(op,site,**fields)
        self.current=self.steps[key]={}
        start=perf_counter()
        try:
            return super().request(op,site,**fields)
        except Exception as exc:
            self.current["error"]=("timeout" if isinstance(exc,TimeoutError) else
                "transport" if isinstance(exc,(OSError,probe.http.client.HTTPException)) else
                "decode" if isinstance(exc,(ValueError,UnicodeError)) else
                "http" if self.current.get("http",200)!=200 else
                "response" if isinstance(exc,RuntimeError) else "other")
            raise
        finally:
            self.current["ms"]=int((perf_counter()-start)*1000)


def measured_child(cancel=False):
    """Im Kurzlauf je Aufruf nur Dauer und feste Bezeichnung ausgeben."""
    phases=[]
    setup={}
    class TimedProbe(SetupProbe):
        def setup(self):
            try:
                super().setup()
            finally:
                setup.update(self.steps)

        active=None

        def sample(self,elapsed):
            self.active={}
            try:
                return super().sample(elapsed)
            finally:
                phases.append(self.active)
                self.active=None

        def finish(self):
            try:
                report=self.request("diagnostics",export=True)
                if report["available"] and not report["truncated"] and not report["skipped"]:
                    for phase,server in zip(phases,server_timings(report["events"])):
                        phase.update(server)
            finally:
                super().finish()

        def request(self,op,site=probe.SITES[0],**fields):
            start=perf_counter()
            try:
                return super().request(op,site,**fields)
            finally:
                if self.active is not None and op in STEPS:
                    key=op if op.startswith("/") else site+"."+op
                    self.active[key]=int((perf_counter()-start)*1000)

    def write(row):
        probe.emit(row)
        if cancel and row["event"]=="sample":
            raise KeyboardInterrupt

    # Eigener Messprozess, auch mit der kompakten Laufzeit ohne asyncio.
    original=probe.Probe
    try:
        probe.Probe=TimedProbe
        code=probe.run(1,write=write)
    finally:
        probe.Probe=original
    print(json.dumps(dict(setup=setup,phases=phases)),file=sys.stderr)
    return code


def timings(raw):
    allowed=set(STEPS[:2])|{site+"."+op+suffix for op in STEPS[2:]
                           for site in probe.SITES for suffix in ("",".commit",".ok")}
    try:
        rows=json.loads(raw)
        if isinstance(rows,dict):
            rows=rows.get("phases")
        if isinstance(rows,list) and len(rows)<=2 and all(isinstance(r,dict) for r in rows):
            return [{k:v for k,v in row.items() if k in allowed and type(v) is int and v>=0} for row in rows]
    except (ValueError,TypeError):
        pass
    return []


def sample(_):
    cmd=[sys.executable,"-B",str(Path(__file__).resolve()),"--messung"]
    result=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
    data=result.stdout
    raw=getattr(result,"stderr",b"")
    phases=timings(raw)
    setup=setup_details(raw)
    if result.returncode:
        raise ValueError(f"Dienstlauf fehlgeschlagen {diagnostics(data)} Einrichtung {setup} Phasen in ms {phases}")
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
    if len(phases)!=2 or any(len(row)!=20 for row in phases):
        raise ValueError(f"Unvollständige Phasenmessung {diagnostics(data)} Phasen in ms {phases}")
    if tuple(setup)!=SETUP or any(row.get("http")!=200 or "error" in row for row in setup.values()):
        raise ValueError(f"Unvollständige Einrichtungsmessung {setup}")
    return report["maxGapMs"],phases,setup


def check_cancelled():
    """Abbruch im laufenden Dienstversuch, nicht bloß eine gekürzte Datei."""
    cmd=[sys.executable,"-B",str(Path(__file__).resolve()),"--abbruch"]
    result=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
    data=result.stdout
    stats=diagnostics(data)
    if (result.returncode!=1 or stats.get("phase")!="cancelled" or stats.get("samples")!=1
            or stats.get("errors")!=0 or stats.get("cleanStop") is not True):
        raise ValueError(f"Unerwarteter Abbruchverlauf {stats} Einrichtung {setup_details(result.stderr)}")
    last=json.loads(data.splitlines()[-1])
    if any(last.get(key) is not False for key in ("completed","ok","continuous72h")):
        raise ValueError("Abbruch mit Erfolgskennzeichen.")
    for short in (True,False):
        try:
            proof.verify(BytesIO(data),short=short)
        except ValueError:
            continue
        raise ValueError("Abgebrochene Messung als Nachweis angenommen.")


def main():
    with ThreadPoolExecutor(max_workers=2) as pool:
        runs=[]
        for pair in range(5):
            runs.extend(pool.map(sample,(2*pair,2*pair+1)))
    check_cancelled()
    gaps=[g for g,_,_ in runs]
    setup_peak={key:max(setup[key]["ms"] for _,_,setup in runs) for key in SETUP}
    rows=[row for _,phases,_ in runs for row in phases]
    peak={key:max(row[key] for row in rows) for key in rows[0]}
    print(json.dumps(dict(dienste=len(gaps),parallel=2,einrichtungMaxMs=setup_peak,messungen=2*len(gaps),
                          abgewieseneAbbrueche=1,abgewieseneTeilprotokolle=len(gaps),maxGapMs=max(gaps),maximaMs=peak,continuous72h=False)))


if __name__=="__main__":
    if sys.argv[1:] in (["--messung"],["--abbruch"]):
        sys.exit(measured_child(cancel=sys.argv[1]=="--abbruch"))
    main()
