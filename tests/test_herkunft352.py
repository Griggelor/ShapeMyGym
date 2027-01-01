"""Herkunft unabhängig von Versionsverwaltung und Entwicklerwerkzeugen vergleichen."""
import json
import unittest
from tests.ersatz import substitute

from scripts import herkunft352 as origin
from tests.test_paketvergleich332 import archive


class Provenance(unittest.TestCase):
    def setUp(self):
        rev=b"1"*40
        self.files={"Quelle.bundle": b"# v2 git bundle\n"+rev+b" refs/heads/main\n"+rev+b" HEAD\n",
                    "LICENSE.md":b"license","DRITTKOMPONENTEN.md":b"components","Handbuch.html":b"book",
                    "mobile/Android-Pilot324.json":json.dumps(dict(name="A.apk",sha256=origin.sha(b"apk"))).encode()}
        runtime={"runtime/"+str(i):b"python" for i in range(40)}
        self.files.update(runtime)
        self.enterContext(substitute(origin.package,"RUNTIME",origin.sha(origin.manifest(
            {k:origin.sha(v) for k,v in runtime.items()}))))
        self.enterContext(substitute(origin.package,"LICENSE",origin.sha(b"license")))

    def test_separate_record(self):
        with substitute(origin.package,"git",lambda *args:self.fail("Git-Aufruf")):
            for apk in (False,True):
                if apk:
                    self.files["mobile/A.apk"]=b"apk"
                data=archive(self.files)
                report=origin.describe(data)
                self.assertEqual(report["android"],"Offline-Testsignatur" if apk else "Nicht enthalten")
                origin.compare(data,report)
                for k,v in dict(stabil=True,baucommit="0"*40,laufzeiten={},archiv_sha256="",quellen=False).items():
                    with self.assertRaises(ValueError):
                        origin.compare(data,dict(report,**{k:v}))

    def test_rebuilt_internal_manifest(self):
        expected=origin.describe(archive(self.files))
        for key in ("runtime/1","mobile/A.apk","Handbuch.html","Quelle.bundle","LICENSE.md"):
            with self.assertRaises(ValueError):
                origin.compare(archive({**self.files,key:b"abweichend"}),expected)
