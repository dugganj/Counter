# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import functools
import threading
import unittest

import ApiHelpers as ah
import TestUtils as tu

tu.addAppToPath()

import main as mn
import SingleInstance as si

WAIT_SECONDS = 5


class TestOneCopyOnly(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()
        self.folders = [self.dataDir / "data", self.dataDir / "config"]

    def claim(self, folders):
        instance = si.SingleInstance(folders)
        self.addCleanup(instance.release)
        ret = instance.claim()
        return (instance, ret)

    def testTheFirstCopyRuns(self):
        instance, claimed = self.claim(self.folders)
        self.assertTrue(claimed)

    def testASecondCopyOnTheSameFoldersDoesNot(self):
        self.claim(self.folders)
        second, claimed = self.claim(self.folders)
        self.assertFalse(claimed)

    def testOneFolderForDataAndSettings(self):
        # An installed or USB Counter (step 10) keeps both in one folder. It runs, and a second copy on it doesn't.
        folder = self.dataDir / "Counter"
        first, claimed = self.claim([folder, folder])
        self.assertTrue(claimed)
        second, claimed = self.claim([folder, folder])
        self.assertFalse(claimed)

    def testSharingEitherFolderIsEnough(self):
        self.claim(self.folders)
        second, claimed = self.claim([self.dataDir / "other", self.folders[1]])
        self.assertFalse(claimed)

    def testOtherFoldersAreAnotherCounter(self):
        self.claim(self.folders)
        second, claimed = self.claim([self.dataDir / "other", self.dataDir / "otherConfig"])
        self.assertTrue(claimed)

    def testReleasedWhenTheFirstCopyEnds(self):
        first, claimed = self.claim(self.folders)
        first.release()
        second, claimed = self.claim(self.folders)
        self.assertTrue(claimed)

    def testTheSecondCopyBringsTheFirstForward(self):
        first, claimed = self.claim(self.folders)
        shown = threading.Event()
        first.watch(shown.set)
        second, claimed = self.claim(self.folders)
        second.showFirst()
        self.assertTrue(shown.wait(WAIT_SECONDS))


class TestStartingJustAfterAClose(unittest.TestCase):
    # #52: a Counter that is closing lets go of its claim straight away, and a copy started meanwhile waits for it.
    def setUp(self):
        self.folders = [tu.newDataDir() / "Counter"] * 2

    def newInstance(self):
        instance = si.SingleInstance(self.folders)
        self.addCleanup(instance.release)
        return instance

    def testAFailedClaimKeepsNoHandle(self):
        first = self.newInstance()
        self.assertTrue(first.claim())
        second = self.newInstance()
        self.assertFalse(second.claim())
        self.assertEqual(second.mutexes, [])
        first.release()
        self.assertTrue(second.claim())

    def testTheNewCopyWaitsForTheClosingOne(self):
        first = self.newInstance()
        self.assertTrue(first.claim())
        timer = threading.Timer(1.0, first.release)
        timer.start()
        self.addCleanup(timer.cancel)
        second = self.newInstance()
        self.assertTrue(second.claimWithin(WAIT_SECONDS))

    def testARunningCopyStillStopsTheNewOne(self):
        first = self.newInstance()
        self.assertTrue(first.claim())
        second = self.newInstance()
        self.assertFalse(second.claimWithin(0.5))
        self.assertEqual(second.mutexes, [])

    def testAReleasedCopyNoLongerAnswers(self):
        first = self.newInstance()
        self.assertTrue(first.claim())
        shown = threading.Event()
        first.watch(shown.set)
        first.release()
        self.assertTrue(first.stopped.is_set())
        second = self.newInstance()
        second.showFirst()
        self.assertFalse(shown.wait(1.0))


class TestClosingReleasesTheClaim(unittest.TestCase):
    # #52: the claim goes when the close is approved, before the window and WebView2 shut down.
    def setUp(self):
        self.dataDir = tu.newDataDir()
        self.instance = si.SingleInstance([self.dataDir])
        self.addCleanup(self.instance.release)
        self.assertTrue(self.instance.claim())

    def newApi(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        api._onCloseApproved = functools.partial(mn.releaseClaims, self.instance, None)
        return api

    def testAClosedCounterLetsANewOneStart(self):
        api = self.newApi()
        self.assertTrue(api._onClosing())
        self.assertEqual(self.instance.mutexes, [])
        self.assertTrue(si.SingleInstance([self.dataDir]).claim())

    def testNotWhileTheCloseIsStillAsked(self):
        api = self.newApi()
        api.count("normal")
        self.assertFalse(api._onClosing())
        self.assertNotEqual(self.instance.mutexes, [])
        self.assertTrue(api.closeWindow("dontSave"))
        self.assertEqual(self.instance.mutexes, [])


if __name__ == "__main__":
    unittest.main()
