"""Lebenszyklus der temporären Chrome-Profile, auch bei verspäteten Schreibzugriffen."""
import errno
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch

import headless


class BrowserProfile(unittest.TestCase):
    def test_late_write_removed_and_test_error_preserved(self):
        remove = shutil.rmtree
        calls = []

        def late_write(folder):
            calls.append(folder)
            if len(calls) == 1:
                (Path(folder) / "Default").mkdir()
                raise OSError(errno.ENOTEMPTY, "Profil wird noch geschrieben")
            remove(folder)

        with patch.object(headless.shutil, "rmtree", late_write):
            with self.assertRaisesRegex(RuntimeError, "Testfehler"):
                with headless.browser_profile() as folder:
                    raise RuntimeError("Testfehler")
        self.assertEqual(calls, [folder, folder])
        self.assertFalse(Path(folder).exists())

    def test_permanent_or_unrelated_errors_remain_visible(self):
        for error, expected in ((errno.ENOTEMPTY, 8), (errno.EACCES, 1)):
            with self.subTest(error=error), patch.object(headless.time, "sleep"):
                with patch.object(headless.shutil, "rmtree", side_effect=OSError(error, "Fehler")) as remove:
                    with self.assertRaises(OSError) as exc:
                        with headless.browser_profile() as folder:
                            self.addCleanup(Path(folder).rmdir)
                    self.assertEqual(exc.exception.errno, error)
                    self.assertEqual(remove.call_count, expected)
