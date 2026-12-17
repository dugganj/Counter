# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import subprocess
import sys
import unittest
from unittest import mock

import TestUtils as tu

tu.addAppToPath()

import main as mn
import Splash as sp
import Utils as ut

# Far outside every screen, so these tests show nothing.
OFF_SCREEN = (-20000, -20000)
WAIT_SECONDS = 5
HEAVY_MODULES = ["pandas", "webview", "openpyxl", "xlsxwriter"]


def splash():
    strings = ut.loadStrings()
    ret = sp.Splash(strings["app"]["name"], strings["messages"]["starting"], OFF_SCREEN)
    return ret


class TestSplashWindow(unittest.TestCase):
    def assertClosed(self, item):
        item.thread.join(WAIT_SECONDS)
        self.assertFalse(item.thread.is_alive())
        self.assertIsNone(item.window)

    def testShowsAndCloses(self):
        item = splash()
        item.show()
        self.assertIsNotNone(item.window)
        self.assertIsNotNone(item.icon)
        item.close()
        item.close()
        self.assertClosed(item)

    def testClosedBeforeItsWindowExists(self):
        item = splash()
        item.close()
        item.show()
        self.assertClosed(item)

    def testAClickPutsItAway(self):
        item = splash()
        item.show()
        sp.user32.PostMessageW(item.window, sp.WM_LBUTTONDOWN, 0, 0)
        self.assertClosed(item)

    def testAFailureNeverStopsCounter(self):
        item = splash()
        with mock.patch.object(sp, "screenScale", side_effect=OSError("dummy")), self.assertLogs(level="ERROR"):
            item.show()
            item.thread.join(WAIT_SECONDS)
        item.close()
        with mock.patch.object(sp.ut, "loadStrings", side_effect=OSError("dummy")), self.assertLogs(level="ERROR"):
            sp.show()


class TestStarting(unittest.TestCase):
    def testItLoadsNothingHeavy(self):
        code = f"import sys; sys.path.insert(0, {str(tu.APP_DIR)!r}); import Splash; print([x for x in {HEAVY_MODULES} if x in sys.modules])"
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), "[]")

    def testShownBeforeTheHeavyImports(self):
        source = (tu.APP_DIR / "main.py").read_text(encoding="utf-8")
        shown = source.index("    sp.show()")
        for line in ["import webview\n", "import DataFiles as df\n", "import Columns as cl\n"]:
            self.assertLess(shown, source.index(line))

    def testClosedBeforeAnyStartUpMessage(self):
        calls = []
        record = lambda name, value=None: lambda *args: (calls.append(name), value)[1]
        with mock.patch.object(mn.sp, "close", record("close")), \
                mock.patch.object(mn.ut, "setUpLogging"), \
                mock.patch.object(mn.si.SingleInstance, "claim", return_value=True), \
                mock.patch.object(mn.wv, "installedVersions", return_value=[]), \
                mock.patch.object(mn.wv, "ensure", record("message", False)):
            mn.main()
        self.assertEqual(calls[:2], ["close", "message"])

    def testClosedWhenAnotherCounterIsRunning(self):
        calls = []
        with mock.patch.object(mn.sp, "close", lambda: calls.append("close")), \
                mock.patch.object(mn.ut, "setUpLogging"), \
                mock.patch.object(mn.si.SingleInstance, "claim", return_value=False), \
                mock.patch.object(mn.si.SingleInstance, "showFirst", lambda x: calls.append("showFirst")), \
                mock.patch.object(mn.si.SingleInstance, "claimWithin", return_value=False):
            mn.main()
        self.assertEqual(calls[:2], ["close", "showFirst"])

    def testClosedBeforeTheErrorMessage(self):
        calls = []
        with mock.patch.object(mn.sp, "close", lambda: calls.append("close")), \
                mock.patch.object(mn.ctypes.windll.user32, "MessageBoxW", lambda *args: calls.append("message")):
            mn.showFatal(ValueError("dummy"))
        self.assertEqual(calls, ["close", "message"])


if __name__ == "__main__":
    unittest.main()
