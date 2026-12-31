"""Veraltete Abschlussdialoge dürfen eine Zwischenbearbeitung nicht verdecken."""
import unittest
from app.common import AppError
from tests import test_member38


class Closing(unittest.TestCase):
    def setUp(self):
        self.m=test_member38.Members()
        self.addCleanup(self.m.doCleanups)
        self.m.setUp()
        self.mid=self.m.send()["id"]
        self.target=self.m.triage(self.mid)

    def version(self):
        return self.m.ops()["mail"][0]["closeVersion"]

    def close(self,version):
        return self.m.ops("close",id=self.mid,note="Abschluss",closeVersion=version,request_id="abschluss-322-test")

    def test_edit(self):
        v=self.version()
        self.m.reviewed(self.target)
        with self.assertRaises(AppError) as err:self.close(v)
        self.assertEqual(err.exception.status,409)
        self.assertEqual(self.m.ops()["mail"][0]["state"],"assigned")
        new=self.version()
        self.close(new)
        self.assertTrue(self.close(new)["duplicate"])

    def test_publication(self):
        self.m.reviewed(self.target)
        v=self.version()
        self.m.post(self.target)
        with self.assertRaises(AppError):self.close(v)
        self.assertNotIn("closeVersion",str(self.m.app()))
        self.close(self.version())
