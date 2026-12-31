"""Private Datei- und Prozessprobe ohne PostgreSQL. Ausschließlich vier synthetische Belege."""
from contextlib import ExitStack, nullcontext
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

from app.common import AppError
from scripts import pgbeleg334 as proof
from scripts import pgwechsel330 as switch
from tests.ersatz import environment, substitute


ROOT = Path(__file__).resolve().parents[1]
TRIAL = proof.Trial("123456789",switch.pg.Lab("1"*32,1),"2027-01-02T18:00",bytes(range(32)))
STAMP = "2026-12-31T12:00:00Z"
ROWS = (("Nord",1,1,"probe1","kurswechsel-0","book",1,1,STAMP),
        ("Sued",1,2,"probe2","kurswechsel-0","book",1,1,STAMP),
        ("Nord",1,2,"probe2","kurswechsel-1","wait",2,1,STAMP),
        ("Sued",1,1,"probe1","kurswechsel-1","wait",2,1,STAMP))


def sample(stage):
    return proof._reference(TRIAL,stage,"0/FF" if stage==1 else "0/100",ROWS[:2*stage])


def process_sample(stage):
    """Der Testprozess verwendet den echten Schreibweg mit vorgegebenen Datenbankantworten."""
    data = sample(stage)
    db = SimpleNamespace(execute=lambda sql:SimpleNamespace(fetchone=lambda:(data.mark,)))
    with substitute(switch.pg,"_transaction",lambda:nullcontext(db)), \
         substitute(switch,"_locked",lambda conn,lab:data.state), \
         substitute(switch,"_snapshot",lambda lab:sample(1).state), \
         substitute(proof.gap,"_confirm",lambda lab,n:data.confirmed[-2:]):
        proof._book(Path.cwd(),TRIAL,stage)


class Proof(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.first,self.final = sample(1),sample(2)
        self.path = self.folder/"stand-2.json"
        self.enterContext(substitute(switch,"_tool",self.forbid))
        self.enterContext(substitute(switch.pg,"_transaction",self.forbid))

    def forbid(self,*args,**kwargs):
        self.fail("Kein Datenbankzugriff in der portablen Prüfung")

    def save(self,stage,data):
        proof._save(self.folder,TRIAL,stage,data.mark,data.confirmed,data.state)

    def test_fresh_reader_after_each_writer_exits_abruptly(self):
        script = ("import sys; sys.path.insert(0,sys.argv[1]); "
                  "from tests.test_pgbeleg334 import process_sample; process_sample(int(sys.argv[2]))")
        for stage in (1,2):
            result = subprocess.run([sys.executable,"-B","-X","utf8","-c",script,str(ROOT),str(stage)],
                                    cwd=self.folder,stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
            self.assertEqual((result.returncode,result.stdout,result.stderr),(73+stage,b"",b""))
            if stage==1:
                with self.assertRaises(RuntimeError):
                    proof._child(self.folder,TRIAL,"lesen")
        proof._child(self.folder,TRIAL,"lesen")
        self.assertEqual(proof._pair(self.folder,TRIAL),(self.first,self.final))
        self.assertNotIn(TRIAL.secret.hex().encode(),self.path.read_bytes())
        if os.name=="posix":
            self.assertFalse(self.path.stat().st_mode & 0o077)
        self.path.unlink()
        with self.assertRaises(RuntimeError):
            proof._child(self.folder,TRIAL,"lesen")

    def test_partial_publication_keeps_first_and_leaves_no_temporary_file(self):
        self.save(1,self.first)
        def fail(*args):
            self.assertFalse(self.path.exists())
            raise OSError("Schreibabbruch")
        with substitute(os,"link",fail),self.assertRaises(proof.server_backup.BackupError):
            self.save(2,self.final)
        self.assertEqual([p.name for p in self.folder.iterdir()],["stand-1.json"])
        self.assertEqual(proof._read(self.folder,TRIAL,1),self.first)
        with self.assertRaises(RuntimeError):
            proof._pair(self.folder,TRIAL)
        self.save(2,self.final)
        with self.assertRaises(proof.server_backup.BackupError):
            self.save(2,replace(self.final,mark="0/101"))
        self.assertEqual(proof._pair(self.folder,TRIAL),(self.first,self.final))

    def test_reference_is_bound_to_trial_and_all_values(self):
        self.save(2,self.final)
        for patch in (dict(identity="987654321"),dict(lab=switch.pg.Lab("2"*32,1)),
                      dict(secret=b"x"*32),dict(starts="2027-01-02T19:00")):
            with self.subTest(field=next(iter(patch))),self.assertRaises(RuntimeError):
                proof._read(self.folder,replace(TRIAL,**patch),2)
        with self.assertRaises(RuntimeError):
            replace(TRIAL,lab=switch.pg.Lab(TRIAL.lab.key,2))
        raw = self.path.read_bytes()
        value = json.loads(raw)
        value["data"]["wal"] = "0/101"
        for damaged in (b"",raw[:-2],raw+b" ",proof._encode(value),raw.replace(b'"generation":1',b'"generation":2'),
                        raw.replace(b"kurswechsel-1",b"kurswechsel-2"),b"x"*8193):
            with self.subTest(size=len(damaged)),self.assertRaises(RuntimeError):
                self.path.write_bytes(damaged)
                proof._read(self.folder,TRIAL,2)

    def test_missing_duplicate_mismatched_and_reordered_receipts(self):
        for rows in (ROWS[:-1],ROWS+ROWS[:1],ROWS[1:]+ROWS[:1],ROWS[:3]+ROWS[:1]):
            with self.assertRaises((RuntimeError,AppError)):
                proof._reference(TRIAL,2,"0/100",rows)
        for index,value in enumerate(("Sued",2,2,"probe2","kurswechsel-9","wait",2,2,"unbekannt")):
            first = ROWS[0][:index]+(value,)+ROWS[0][index+1:]
            with self.subTest(field=index),self.assertRaises((RuntimeError,AppError)):
                proof._reference(TRIAL,2,"0/100",(first,*ROWS[1:]))
        for bad in (replace(self.final,confirmed=self.final.confirmed[::-1]),
                    replace(self.final,state=replace(self.final.state,classes=replace(
                        self.final.state.classes,places=())))):
            with self.assertRaises(RuntimeError):
                self.save(2,bad)
        self.assertFalse(self.path.exists())

    def test_both_files_must_match_and_wal_must_advance(self):
        for bad in ("0/0","1","0/01","0/g","0/100000000",None):
            with self.assertRaises(RuntimeError):
                proof._position(bad)
        self.save(1,self.first)
        rows = (ROWS[0][:-1]+("2026-12-31T12:01:00Z",),*ROWS[1:])
        for bad in (replace(self.final,mark="0/FF"),replace(self.final,mark="0/1"),
                    proof._reference(TRIAL,2,"0/100",rows)):
            self.save(2,bad)
            with self.assertRaises(RuntimeError):
                proof._pair(self.folder,TRIAL)
            self.path.unlink()

    def test_refusal_requires_crash_gap_and_unmodified_read_only_copy(self):
        for fault in ("live","wrong","current","changed","no_gap","writable",None):
            events = []
            def crashed(source):
                if fault=="live":
                    raise RuntimeError("Quelle aktiv")
                events.append("offline")
            def read(target,lab):
                if fault=="current" or (fault=="changed" and "readonly" in events):
                    return self.final.state
                return self.first.state
            def readonly(target,lab):
                if fault=="writable":
                    raise RuntimeError("Schreibschutz fehlt")
                events.append("readonly")
            with self.subTest(fault=fault),ExitStack() as stack:
                stack.enter_context(substitute(proof.failure,"_crashed",crashed))
                stack.enter_context(substitute(proof.gap,"_read_only",readonly))
                for name,fn in (("_owned",lambda path:None),
                                ("_identity",lambda *a:"other" if fault=="wrong" else TRIAL.identity),
                                ("_replay",lambda path:(True,"not paused",False)),
                                ("_distance",lambda *a:0 if fault=="no_gap" else 7),
                                ("_read_only",read)):
                    stack.enter_context(substitute(switch,name,fn))
                args = "source","target",TRIAL,self.first,self.final
                if fault:
                    with self.assertRaises(RuntimeError):
                        proof._refuse(*args)
                else:
                    self.assertEqual(proof._refuse(*args),7)
                    self.assertEqual(events,["offline","readonly","offline"])

    def test_recovered_copy_must_match_before_replays(self):
        for fault in ("source","copy","duplicate",None):
            calls = []
            def snapshot(lab):
                if fault=="source" or (fault=="duplicate" and calls):
                    return self.first.state
                return self.final.state
            def submit(account,revision,*,repeat):
                calls.append((account.site,account.mid,revision,repeat))
            with self.subTest(fault=fault),ExitStack() as stack:
                for name,fn in (("_snapshot",snapshot),("_replay",lambda path:(True,"not paused",True)),
                                ("_distance",lambda *a:0),("_identity",lambda *a:TRIAL.identity),
                                ("_read_only",lambda *a:self.first.state if fault=="copy" else self.final.state),
                                ("_submit_course",submit),("_positions",lambda *a:None)):
                    stack.enter_context(substitute(switch,name,fn))
                if fault:
                    with self.assertRaises(RuntimeError):
                        proof._recovered("target",TRIAL,self.final)
                else:
                    proof._recovered("target",TRIAL,self.final)
                if fault in ("source","copy"):
                    self.assertFalse(calls)
                else:
                    self.assertEqual(calls,[("Nord",1,0,True),("Nord",2,1,True),
                                            ("Sued",2,0,True),("Sued",1,1,True)])

    def test_no_existing_laboratory(self):
        with environment({"SMG_PG_LAB":str(self.folder)}),self.assertRaises(RuntimeError):
            proof.run()
        self.assertFalse(list(self.folder.iterdir()))

    def test_interruption_only_after_confirming_own_stopped_copy(self):
        source,target = self.folder/"source",self.folder/"standby"
        source.mkdir(mode=0o700)
        (source/"pgwechsel330.start").write_bytes(b"start")
        for fault in ("copy","root","identity","stamp",None):
            events = []
            def offline(node,standby,identity,stamp):
                self.assertEqual((node,standby,identity,stamp),(target,True,TRIAL.identity,b"copy"))
                if fault=="copy":
                    raise RuntimeError("Kopie aktiv")
                events.append("copy")
            def stop(program,*args):
                self.assertEqual((program,args[1],args[3],args[-1]),("pg_ctl",source/"data","immediate","stop"))
                events.append("stop")
            with self.subTest(fault=fault),ExitStack() as stack:
                stack.enter_context(substitute(proof.gap,"_offline",offline))
                stack.enter_context(substitute(proof.failure,"_crashed",lambda p:events.append("down")))
                stack.enter_context(substitute(switch.pg,"_labor",lambda:target if fault=="root" else source))
                stack.enter_context(substitute(switch,"_owned",lambda p:events.append("owner")))
                stack.enter_context(substitute(switch,"_identity",lambda *a:"other" if fault=="identity" else TRIAL.identity))
                stack.enter_context(substitute(switch,"_tool",stop))
                args = source,target,TRIAL.identity,b"old" if fault=="stamp" else b"start",b"copy"
                if fault:
                    with self.assertRaises(RuntimeError):
                        proof._interrupt(*args)
                    self.assertNotIn("stop",events)
                else:
                    proof._interrupt(*args)
                    self.assertEqual(events,["copy","owner","stop","down"])

    def test_recovery_requires_original_server_directory_and_identity(self):
        source,target = self.folder/"source",self.folder/"standby"
        source.mkdir(mode=0o700)
        data = source/"data"
        data.mkdir(mode=0o700)
        stamp = b"12345\n"+os.fsencode(data)+b"\n1234567\n"
        marker = source/"pgwechsel330.start"
        marker.write_bytes(stamp)
        def control(program,*args):
            self.assertEqual((program,args),("pg_controldata",(data,)))
            return b"Database system identifier: "+(b"9" if fault=="identity" else TRIAL.identity.encode())
        with substitute(switch,"_owned",lambda p:None),substitute(switch,"_tool",control), \
                substitute(proof.failure,"_crashed",lambda p:None), \
                substitute(switch,"_identity",lambda *a:TRIAL.identity):
            for fault in ("identity","directory","stamp","role"):
                signal = data/"standby.signal"
                if fault=="role":
                    signal.touch()
                path = target if fault=="directory" else source
                with self.subTest(fault=fault),environment({"SMG_PG_LAB":str(path)}),self.assertRaises(RuntimeError):
                    proof._restart(source,target,TRIAL.identity,b"old" if fault=="stamp" else stamp)
                self.assertEqual(marker.read_bytes(),stamp)
