"""Abgleich des eigenen Testbaus, unabhängig von einer Git-Installation."""
from io import BytesIO
from pathlib import Path
import stat
import unittest
import zipfile

from scripts import paketvergleich332 as check
from tests.ersatz import substitute


def archive(files, *, mode=None, prefix=check.PREFIX, manifest=None):
    target = BytesIO()
    if manifest is None:
        manifest = check.manifest({n:check.sha(b) for n,b in files.items()})
    with zipfile.ZipFile(target,"w") as out:
        for name,value in {**files,check.MANIFEST:manifest}.items():
            info = zipfile.ZipInfo(prefix+name)
            perm = 0o755 if name.endswith((".sh",".exe","/python3.13")) else 0o644
            info.external_attr = (mode or stat.S_IFREG | perm)<<16
            out.writestr(info,value)
    return target.getvalue()


class Package(unittest.TestCase):
    def setUp(self):
        self.payload = {"start.sh":b"test","hilfe.txt":b"info","runtime/python.exe":b"probe"}

    def read(self,**kwargs):
        with zipfile.ZipFile(BytesIO(archive(self.payload,**kwargs))) as mock:
            return check.inventory(mock)

    def test_inventory(self):
        digests = {name:check.sha(data) for name,data in self.payload.items()}
        self.assertEqual(self.read(),digests)
        self.assertEqual(check.manifest(digests),check.manifest(dict(reversed(list(digests.items())))))
        for patch in (dict(prefix=""),dict(prefix="Studio/"),dict(mode=stat.S_IFLNK|0o644),
                      dict(mode=stat.S_IFREG|0o777),dict(manifest=b""),dict(manifest=b"unvollstaendig\n")):
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                self.read(**patch)

    def test_component_match(self):
        actual = self.read()
        actual.update({"Handbuch.html":"handbuch","Quelle.bundle":"quelle"})
        source = {k:v for k,v in actual.items() if k in ("start.sh","hilfe.txt")}
        runtime = {"runtime/python.exe":actual["runtime/python.exe"]}
        apk = dict(name="Test.apk",sha256="apk")
        def compare(content,app=None):
            check.compare(content,source,runtime,"handbuch","quelle",app)
        compare(actual)
        self.assertRaises(ValueError,compare,actual,apk)
        actual["mobile/Test.apk"] = "apk"
        compare(actual,apk)
        self.assertRaises(ValueError,compare,actual)
        for key in actual:
            without = dict(actual)
            del without[key]
            self.assertRaises(ValueError,compare,without,apk)
            self.assertRaises(ValueError,compare,{**actual,key:"abweichend"},apk)

    def test_stand_and_command_line_endings(self):
        license_file = (Path(__file__).resolve().parents[1]/"LICENSE.md").read_bytes()
        files = {"LICENSE.md":license_file,"mobile/Android-Pilot324.json":b"{}","start.cmd":b"1\n2\r\n"}
        def mock(path,*args):
            self.assertEqual(args[:2],("archive","--format=zip"))
            return archive(files,prefix="")
        with substitute(check,"git",mock):
            for value in ("HEAD","a"*40,"9"*64):
                self.assertEqual(check.source(None,value)[0]["start.cmd"],check.sha(b"1\r\n2\r\n"))
            for value in ("", "main", "a"*41):
                self.assertRaises(ValueError,check.source,None,value)
            files["LICENSE.md"]=b"anderer Text"
            self.assertRaises(ValueError,check.source,None,"HEAD")
