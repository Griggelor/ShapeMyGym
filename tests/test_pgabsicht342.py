"""Private Auftragsdateien, echte Steuerungsabbrüche und vorgegebene PostgreSQL-Antworten."""
from contextlib import contextmanager, nullcontext
from dataclasses import replace
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

from scripts import pgabsicht342 as journal, pgbeleg334 as proof, pgwechsel330 as switch
from tests.ersatz import substitute
from tests.test_pgbeleg334 import ROOT, TRIAL, sample


def _db(mark):
    return SimpleNamespace(execute=lambda sql:SimpleNamespace(fetchone=lambda:(mark,)))


def _interrupt():
    """Die Testverbindung erlaubt das Commit erst nach beiden Aufträgen mit lesbarer Absicht."""
    folder = Path.cwd()
    seen = []
    first = sample(1)
    db = _db(first.mark)

    @contextmanager
    def transaction(hook):
        yield db
        if seen!=["Nord","Sued"] or (folder/"stand-2.json").exists():
            raise AssertionError("Falscher Zeitpunkt für das Commit.")
        hook()

    def submit(account,conn,body):
        journal._read_intent(folder,TRIAL,2,first)
        if conn is not db or (account,body)!=journal._orders(TRIAL,2)[len(seen)]:
            raise AssertionError("Ungeplanter Auftrag.")
        seen.append(account.site)
        return dict(id=1,intent="wait",revision=2,version=1)

    with journal.lock_database(folder/"steuerung"), \
         substitute(switch.pg,"_transaction",transaction), \
         substitute(switch,"_locked",lambda conn,lab:first.state), \
         substitute(switch.courses.Account,"_submit",submit):
        journal._submit(folder,journal._load(folder),2)


class Journal(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.intent = self.folder/"absicht-2.json"
        self.last = self.folder/"stand-2.json"
        self.first,self.final = sample(1),sample(2)
        self.enterContext(substitute(switch.pg,"_transaction",self.forbid))
        self.enterContext(substitute(switch,"_tool",self.forbid))
        self.enterContext(substitute(switch.courses.Account,"_submit",self.forbid))
        self.publish("lauf.json",journal._registration(TRIAL))
        self.publish("absicht-1.json",journal._intent(TRIAL,1,"0/1"))
        proof._save(self.folder,TRIAL,1,self.first.mark,self.first.confirmed,self.first.state)

    def publish(self,name,data):
        proof.server_backup._publish(self.folder/name,data)

    def forbid(self,*args,**kwargs):
        self.fail("Kein Datenbankzugriff oder erneuter Auftrag erlaubt.")

    def restart(self,script,code):
        command = "import sys; sys.path.insert(0,sys.argv[1])\n"+script
        result = subprocess.run([sys.executable,"-B","-X","utf8","-c",command,str(ROOT)],
                                cwd=self.folder,stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
        self.assertEqual((result.returncode,result.stdout,result.stderr),(code,b"",b""))

    def finish(self,state,mark="0/100"):
        with substitute(switch.pg,"_transaction",lambda:nullcontext(_db(mark))), \
             substitute(switch,"_locked",lambda conn,lab:state):
            return journal._finish(self.folder,TRIAL,2)

    def pending(self):
        self.publish(self.intent.name,journal._intent(TRIAL,2,self.first.mark))

    def test_controller_dies_after_commit_new_interpreter_refuses_then_recovers(self):
        self.restart("from tests.test_pgabsicht342 import _interrupt; _interrupt()",76)
        self.assertFalse(self.last.exists())
        self.restart("""from pathlib import Path
from scripts import pgabsicht342 as j
folder = Path.cwd()
with j.lock_database(folder/"steuerung"):
    trial = j._load(folder)
    try:
        j._closed(folder,trial)
    except j.Pending:
        pass
    else:
        raise AssertionError("Ungeklärte Übernahme erlaubt.")
""",0)
        self.assertEqual(self.finish(self.final.state),self.final)
        self.assertEqual(journal._finish(self.folder,TRIAL,2),self.final)
        self.assertEqual(journal._closed(self.folder,TRIAL),self.final)
        for path in self.folder.iterdir():
            if path.name!="lauf.json":
                self.assertNotIn(TRIAL.secret.hex().encode(),path.read_bytes())
            if os.name=="posix":
                self.assertFalse(path.stat().st_mode & 0o077)

    def test_unpublished_intent_blocks_both_orders(self):
        def fail(*args):
            raise OSError("Datei nicht veröffentlicht.")
        with substitute(switch.pg,"_transaction",lambda hook:nullcontext(_db(self.first.mark))), \
             substitute(switch,"_locked",lambda conn,lab:self.first.state), \
             substitute(os,"link",fail),self.assertRaises(proof.server_backup.BackupError):
            journal._submit(self.folder,TRIAL,2)
        self.assertFalse(self.intent.exists())
        self.assertEqual(journal._closed(self.folder,TRIAL,1),self.first)

    def test_missing_corrupt_or_unrelated_journal_is_not_a_valid_pending_case(self):
        self.pending()
        self.assertEqual(journal._load(self.folder),TRIAL)
        for name in ("lauf.json","absicht-1.json","stand-1.json","absicht-2.json"):
            path = self.folder/name
            original = path.read_bytes()
            for data in (None,original[:-1]):
                with self.subTest(name=name,missing=data is None):
                    path.unlink()
                    if data is not None:
                        self.publish(name,data)
                    with self.assertRaises(RuntimeError) as caught:
                        journal._finish(self.folder,journal._load(self.folder),2)
                    self.assertNotIsInstance(caught.exception,journal.Pending)
                    if path.exists():
                        path.unlink()
                    self.publish(name,original)
        for trial,mark in ((replace(TRIAL,identity="456"),"0/FF"),(TRIAL,"0/FE")):
            self.intent.write_bytes(journal._intent(trial,2,mark))
            with self.assertRaisesRegex(RuntimeError,"Auftragsabsicht"):
                journal._closed(self.folder,TRIAL)

    def test_no_retry_or_reconstruction_from_partial_or_stale_source(self):
        self.pending()
        with self.assertRaisesRegex(RuntimeError,"zuerst klären"):
            journal._submit(self.folder,TRIAL,2)
        state = self.final.state
        rows = state.classes.receipts
        changed = (rows[0][:-1]+("2026-12-31T12:00:01Z",),)+rows[1:]
        for records in (rows[:-1],changed):
            partial = replace(state,classes=replace(state.classes,receipts=records))
            with self.assertRaises(RuntimeError):
                self.finish(partial)
        with self.assertRaises(RuntimeError):
            self.finish(self.first.state)
        with self.assertRaises(RuntimeError):
            self.finish(state,self.first.mark)
        self.assertFalse(self.last.exists())
        with self.assertRaises(journal.Pending):
            journal._closed(self.folder,TRIAL)

    def test_failed_publication_remains_pending_invalid_closure_is_not_overwritten(self):
        self.pending()
        def fail(*args):
            raise OSError("Abschluss unterbrochen.")
        with substitute(os,"link",fail),self.assertRaises(proof.server_backup.BackupError):
            self.finish(self.final.state)
        with self.assertRaises(journal.Pending):
            journal._closed(self.folder,TRIAL)
        self.publish(self.last.name,b"{")
        with self.assertRaisesRegex(RuntimeError,"Belegreferenz"):
            journal._finish(self.folder,TRIAL,2)
        self.assertEqual(self.last.read_bytes(),b"{")

    def test_reader_refuses_only_the_untouched_previous_copy(self):
        self.pending()
        checked = []
        for obj,name,fn in ((journal.failure,"_crashed",lambda node:None),
                            (switch,"_owned",lambda node:None),
                            (switch,"_identity",lambda node,standby:TRIAL.identity),
                            (switch,"_replay",lambda node:(True,"not paused",False)),
                            (switch,"_distance",lambda node,mark:0),
                            (journal.gap,"_read_only",lambda node,lab:checked.append(lab))):
            self.enterContext(substitute(obj,name,fn))
        for state in (self.first.state,self.final.state):
            with substitute(switch,"_read_only",lambda node,lab:state):
                if state==self.first.state:
                    journal._refuse(self.folder,TRIAL,"source","target")
                else:
                    with self.assertRaises(RuntimeError):
                        journal._refuse(self.folder,TRIAL,"source","target")
        self.assertEqual(checked,[TRIAL.lab])
