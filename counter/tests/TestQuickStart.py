# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import json
import logging
import subprocess
import sys
import unittest
from pathlib import Path

import TestUtils as tu
from TestWindow import windowTestsEnabled

tu.addAppToPath()

import Settings as st
import Utils as ut

DRIVER = Path(__file__).resolve().parent / "QuickStartWindow.py"
RUN_SECONDS = 120


def startCounter(scenario, dataDir):
    # Each start is its own process, so it is a real start of Counter: the page loads, init runs, and the Quick start decides whether to open.
    outPath = Path(dataDir) / f"obs-{scenario}.json"
    logging.info(f"TestQuickStart: opening a Counter window for the {scenario} start. Sounds are off, and it closes itself.")
    subprocess.run([sys.executable, str(DRIVER), scenario, str(dataDir), str(outPath)], cwd=str(DRIVER.parent), check=True, timeout=RUN_SECONDS)
    ret = json.loads(outPath.read_text(encoding="utf-8"))
    return ret


def setUpModule():
    if windowTestsEnabled():
        ut.setUpLogging()


@unittest.skipUnless(windowTestsEnabled(), f"opens windows; set {tu.WINDOW_TESTS_VAR}=1 to run")
class TestQuickStartAtStart(unittest.TestCase):
    # S9.14: the Quick start at the first start, unticking its box, not opening at the next start, and waiting behind a recovery message.
    @classmethod
    def setUpClass(cls):
        cls.dataDir = tu.newDataDir()
        cls.first = startCounter("first", cls.dataDir)
        cls.saved = st.loadUserSettings(cls.dataDir, "x")[0]
        cls.next = startCounter("next", cls.dataDir)
        cls.recovery = startCounter("recovery", tu.newDataDir())

    def testItOpensAtTheFirstStart(self):
        self.assertNotIn("error", self.first)
        self.assertTrue(self.first["shown"])
        state = self.first["state"]
        self.assertEqual((state["current"], state["firstEntry"], state["title"]), ("quickStart", "quickStart", "Quick start"))
        self.assertTrue(state["checked"])
        self.assertTrue(state["checkShown"])
        self.assertIn("paused", state["mode"])
        self.assertEqual(self.first["countedWhileOpen"], 0)

    def testItFitsOnOneScreen(self):
        # S9.9 at the default window size and zoom.
        self.assertTrue(self.first["state"]["fits"])

    def testUntickingIsKept(self):
        self.assertFalse(self.first["noteAfterUntick"])
        self.assertEqual(self.saved, {"quickStartAtStart": False})
        self.assertTrue(self.first["closed"][0])
        self.assertIn("counting", self.first["closed"][1])

    def testNotAtTheNextStartButStillInTheContents(self):
        self.assertNotIn("error", self.next)
        self.assertFalse(self.next["shownAtStart"])
        self.assertTrue(self.next["shown"])
        self.assertEqual(self.next["fromContents"]["current"], "quickStart")
        self.assertFalse(self.next["fromContents"]["checked"])
        self.assertTrue(self.next["fromContents"]["checkShown"])
        self.assertTrue(self.next["tickedAgain"])
        self.assertTrue(st.loadUserSettings(self.dataDir, "x")[0]["quickStartAtStart"])

    def testItWaitsBehindARecoveryMessage(self):
        self.assertNotIn("error", self.recovery)
        self.assertEqual(self.recovery["messageFirst"], [True, "notice.recovered", True])
        self.assertEqual(self.recovery["shownAfter"], [True, True])


if __name__ == "__main__":
    unittest.main()
