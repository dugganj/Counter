# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import functools
import json
import unittest
from unittest import mock

import ApiHelpers as ah
import TestUtils as tu

tu.addAppToPath()

import Journal as jn
import Metadata as md
import Utils as ut


REAL_FSYNC = jn.os.fsync
DISK_FULL = OSError(28, "No space left on device")
# A USB drive taken out: every write to it fails. os.fsync is shared by the journal and the saves, so both fail, as they do when the file is on the drive too.
DRIVE_GONE = OSError(19, "The device is not ready")


def fsyncSpy(api, flushed, fd):
    REAL_FSYNC(fd)
    text = api._journal.path.read_text(encoding="utf-8")
    if text:
        flushed.append(json.loads(text.splitlines()[-1])["op"])


class JournalCase(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()
        self.csvPath = ah.emptyCsv(self.dataDir / "dummy.csv")

    def crash(self, api):
        api._cancelTimer()
        api._journal.close()

    def restart(self, **options):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60, **options)
        notice = api.recover()
        self.addCleanup(self.crash, api)
        ret = (api, notice)
        return ret


class TestJournalWrites(JournalCase):
    def testEveryChangeIsFlushedBeforeTheCallReturns(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.crash, api)
        flushed = []
        with mock.patch.object(jn.os, "fsync", side_effect=functools.partial(fsyncSpy, api, flushed)):
            ah.openIn(api, self.csvPath)
            calls = [
                ("count", lambda: api.count("normal")),
                ("undo", api.undo),
                ("redo", api.redo),
                ("clear", api.clearCounts),
                ("field", lambda: api.setFieldValue("animalId", "Dummy-02")),
                ("session", lambda: api.setOperator("Dummy Operator")),
                ("target", lambda: api.setTarget("7")),
                ("finish", lambda: (api.count("dmr"), api.finishRecord())),
                ("new", api.newFile),
            ]
            for op, run in calls:
                before = len(flushed)
                run()
                self.assertIn(op, flushed[before:], op)
        self.assertEqual(flushed[0], "open")

    def testJournalLines(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.crash, api)
        ah.openIn(api, self.csvPath)
        api.setFieldValue("animalId", " Dummy  03​ ")
        api.count("normal")
        api.setTarget("12")
        entries = api._journal.entries()
        self.assertEqual(list(map(lambda x: x["op"], entries)), ["checkpoint", "field", "count", "target"])
        self.assertEqual(entries[1]["value"], "Dummy 03")
        self.assertEqual(api._session.current["AnimalID"], "Dummy 03")
        self.assertEqual(entries[2]["column"], "normal")
        self.assertEqual((entries[3]["value"], entries[3]["scope"]), (12, "all"))
        self.assertTrue(all(map(lambda x: x["time"], entries)))

    def testCheckpointAfterSave(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.crash, api)
        ah.openIn(api, self.csvPath)
        api.count("normal")
        api.save()
        self.assertTrue(api._journal.isEmpty())
        api.count("normal")
        self.assertEqual(ah.journalOps(api), ["checkpoint", "count"])

    def testClearedAfterEachSuccessfulSave(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.crash, api)
        ah.openIn(api, self.csvPath)
        api.count("normal")
        self.assertFalse(api._journal.isEmpty())
        api.finishRecord()
        self.assertTrue(api._journal.isEmpty())
        api.count("normal")
        api.save()
        self.assertTrue(api._journal.isEmpty())

    def testKeptWhenSaveFails(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.crash, api)
        ah.openIn(api, self.csvPath)
        api.count("normal")
        with self.csvPath.open("rb"):
            state = api.finishRecord()
        self.assertEqual(state["saveError"]["kind"], "locked")
        self.assertEqual(ah.journalOps(api), ["checkpoint", "count", "finish"])

    def testAFailedWriteLeavesNothingBehindAndIsWrittenLater(self):
        # Until step 9 a failed write refused the change. From step 10 (S10.20) the change is kept in memory, and written with the next write that works.
        journal = jn.Journal(self.dataDir / "failing.jsonl")
        self.addCleanup(journal.close)
        journal.append({"op": "new"})
        with mock.patch.object(jn.os, "fsync", side_effect=DISK_FULL):
            journal.append({"op": "count", "column": "dmr"})
        self.assertTrue(journal.lost)
        self.assertEqual(journal.path.read_text(encoding="utf-8"), '{"op": "new"}\n')
        journal.append({"op": "count", "column": "normal"})
        self.assertFalse(journal.lost)
        self.assertEqual(journal.fileEntries(), [{"op": "new"}, {"op": "count", "column": "dmr"}, {"op": "count", "column": "normal"}])

    def testJournalIsInTheDataFolderNotNextToTheCsv(self):
        api = ah.newApi(self.dataDir / "app", idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.crash, api)
        ah.openIn(api, self.csvPath)
        api.count("normal")
        self.assertEqual(api._journal.path, self.dataDir / "app" / jn.JOURNAL_NAME)
        self.assertEqual(sorted(map(lambda x: x.name, self.dataDir.iterdir())), ["app", "dummy.counter.json", "dummy.csv"])


class TestJournalCantBeWritten(JournalCase):
    # S10.20: the journal's drive goes away. Counting goes on, the banner says the counts are only in memory, and nothing already saved is lost.
    def openedApi(self):
        api = ah.newApi(self.dataDir / "app", idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.crash, api)
        ah.openIn(api, self.csvPath)
        api.count("normal")
        api.finishRecord()
        return api

    def testCountingGoesOnAndTheBannerSaysSo(self):
        api = self.openedApi()
        with mock.patch.object(jn.os, "fsync", side_effect=DRIVE_GONE):
            state = api.count("dmr")
            self.assertNotIn("error", state)
            self.assertEqual(state["current"]["counts"]["dmr"], 1)
            self.assertEqual(state["saveError"]["kind"], "journal")
            self.assertEqual(state["saveError"]["folder"], str(self.dataDir / "app"))
            state = api.finishRecord()
            # The file can't be saved either, but the journal's message comes first: the counts are not in the journal.
            self.assertEqual(state["saveError"]["kind"], "journal")
            self.assertEqual(len(state["records"]), 2)
        self.assertEqual(ah.rowsIn(self.csvPath), 1)

    def testWhatWasSavedStaysSaved(self):
        api = self.openedApi()
        with mock.patch.object(jn.os, "fsync", side_effect=DRIVE_GONE):
            api.count("dmr")
            api.finishRecord()
        self.assertEqual(ah.rowsIn(self.csvPath), 1)
        self.assertEqual(ah.metaOf(self.csvPath)["format"], md.META_FORMAT)

    def testEverythingIsWrittenWhenTheDriveIsBack(self):
        api = self.openedApi()
        with mock.patch.object(jn.os, "fsync", side_effect=DRIVE_GONE):
            api.count("dmr")
            api.count("dmr")
        api._timerFired()
        self.assertFalse(api._journal.lost)
        self.assertIsNone(api._saveError)
        self.assertTrue(api._journal.isEmpty())
        # The record in progress is saved as the file's last row.
        self.assertEqual(ah.rowsIn(self.csvPath), 2)
        self.assertIn('"saveError": null', api._window.scripts[-1])

    def testUntitledCountsReachTheJournalWhenItCanBeWritten(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        with mock.patch.object(jn.os, "fsync", side_effect=DRIVE_GONE):
            api.count("normal")
            api.count("dmr")
            self.assertIsNotNone(api._timer)
        api.count("normal")
        self.crash(api)
        restarted, notice = self.restart()
        self.assertEqual(notice["kind"], "recovered")
        counts = restarted._state()["current"]["counts"]
        self.assertEqual((counts["normal"], counts["dmr"]), (2, 1))

    def testClosingWarnsThatTheCountsWouldBeLost(self):
        api = self.openedApi()
        with mock.patch.object(jn.os, "fsync", side_effect=DRIVE_GONE):
            api.count("dmr")
            self.assertFalse(api._onClosing())
            ah.waitUntil(lambda: any(map(lambda x: "confirmClose" in x, api._window.scripts)))
            self.assertIn('counterApp.confirmClose("journalLost")', api._window.scripts)
            state = api.closeWindow("retryJournal")
            self.assertEqual(state["closeKind"], "journalLost")
            self.assertFalse(api._window.destroyed)
        self.assertTrue(api.closeWindow("retryJournal"))
        self.assertTrue(api._window.destroyed)
        self.assertFalse(api._journal.lost)

    def testClosingAndLosingTheCounts(self):
        api = self.openedApi()
        with mock.patch.object(jn.os, "fsync", side_effect=DRIVE_GONE):
            api.count("dmr")
            self.assertTrue(api.closeWindow("loseCounts"))
        self.assertTrue(api._window.destroyed)
        self.assertEqual(ah.rowsIn(self.csvPath), 1)

    def testNothingIsWrittenAnywhereElse(self):
        api = self.openedApi()
        before = sorted(map(lambda x: x.name, self.dataDir.iterdir()))
        with mock.patch.object(jn.os, "fsync", side_effect=DRIVE_GONE):
            api.count("dmr")
            api._timerFired()
        self.assertEqual(sorted(map(lambda x: x.name, self.dataDir.iterdir())), before)


class TestRecovery(JournalCase):
    def countSomething(self, api):
        ah.openIn(api, self.csvPath)
        api.setFieldValue("animalId", "Dummy-04")
        api.count("normal")
        api.count("normal")
        api.finishRecord()
        api.count("dmr")
        api.count("tailCoil")
        api.undo()
        api.setTarget("150")
        api.count("normal")

    def testCrashIsReplayedAtStartUp(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.countSomething(api)
        expected = api._session.savedFrame()
        current = dict(api._session.current)
        self.assertEqual(ah.rowsIn(self.csvPath), 1)
        self.crash(api)

        restarted, notice = self.restart()
        self.assertEqual(notice["kind"], "recovered")
        self.assertTrue(notice["saved"])
        self.assertEqual(notice["fileName"], "dummy.csv")
        self.assertEqual(notice["changes"], {"count": 3, "undo": 1, "target": 1})
        self.assertEqual(restarted._session.current, current)
        self.assertEqual(restarted._session.target, 150)
        self.assertEqual(restarted._session.undoStack, ["dmr", "normal"])
        self.assertTrue(restarted._journal.isEmpty())
        saved = ah.df.readCsv(self.csvPath, ah.cl.defaultLayout())
        self.assertEqual(list(saved["Timestamp"]), list(expected["Timestamp"]))
        self.assertEqual(list(saved["DMR"]), [0, 1])
        self.assertEqual(list(saved["Target"]), [100, 150])

    def testRecoveryWhileFileLocked(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.countSomething(api)
        self.crash(api)
        with self.csvPath.open("rb"):
            restarted, notice = self.restart()
        self.assertFalse(notice["saved"])
        self.assertEqual(restarted._state()["saveError"]["kind"], "locked")
        self.assertFalse(restarted._journal.isEmpty())
        restarted.count("normal")
        self.assertTrue(restarted.save()["saved"])
        self.assertEqual(ah.rowsIn(self.csvPath), 2)

    def testRecoveryWithoutAFile(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        api.count("normal")
        api.count("freeHead")
        self.crash(api)
        restarted, notice = self.restart()
        self.assertEqual(notice["kind"], "recovered")
        self.assertIsNone(notice["fileName"])
        self.assertFalse(notice["saved"])
        self.assertEqual(restarted._session.current["Total"], "2")
        self.assertTrue(restarted._session.dirty)
        self.assertEqual(ah.journalOps(restarted), ["checkpoint", "count", "count"])

    def testClosingWhileLockedKeepsJournalForNextStart(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        ah.openIn(api, self.csvPath)
        api.count("distal")
        with self.csvPath.open("rb"):
            self.assertFalse(api._onClosing())
            self.assertTrue(api.closeWindow("closeAnyway"))
        self.assertTrue(api._window.destroyed)
        self.assertEqual(ah.journalOps(api), ["checkpoint", "count", "endSession"])
        restarted, notice = self.restart()
        self.assertTrue(notice["saved"])
        self.assertEqual(ah.rowsIn(self.csvPath), 1)

    def testFailedRecoveryKeepsJournalAside(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.countSomething(api)
        self.crash(api)
        self.csvPath.unlink()
        restarted, notice = self.restart()
        self.assertEqual(notice["kind"], "recoveryFailed")
        aside = list(self.dataDir.glob("journal-unrecovered-*.jsonl"))
        self.assertEqual(len(aside), 1)
        self.assertEqual(notice["file"], str(aside[0]))
        self.assertTrue(restarted._journal.isEmpty())
        self.assertEqual(restarted._session.current["Total"], "0")

    def testIncompleteLastLineIsIgnored(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        ah.openIn(api, self.csvPath)
        api.count("normal")
        self.crash(api)
        with api._journal.path.open("a", encoding="utf-8") as handle:
            handle.write('{"op": "count", "ti')
        with self.assertLogs(level="ERROR"):
            restarted, notice = self.restart()
        self.assertEqual(notice["changes"], {"count": 1})

    def testAnIncompleteLineIsNeverFollowedByNewEntries(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        ah.openIn(api, self.csvPath)
        api.count("normal")
        api.count("normal")
        self.crash(api)
        with api._journal.path.open("a", encoding="utf-8") as handle:
            handle.write('{"op": "count", "ti')
        with self.csvPath.open("rb"):
            with self.assertLogs(level="ERROR"):
                second, notice = self.restart()
            self.assertFalse(notice["saved"])
            second.count("dmr")
            self.assertFalse(second._onClosing())
            self.assertTrue(second.closeWindow("closeAnyway"))
        third, notice = self.restart()
        self.assertEqual(notice["kind"], "recovered")
        self.assertTrue(notice["saved"])
        self.assertEqual(notice["changes"], {"count": 3})
        self.assertEqual(third._session.current["Total"], "3")

    def testNothingToRecover(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        ah.openIn(api, self.csvPath)
        self.crash(api)
        restarted, notice = self.restart()
        self.assertIsNone(notice)
        self.assertTrue(restarted._journal.isEmpty())

    def testNormalCloseLeavesNothing(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        ah.openIn(api, self.csvPath)
        api.count("normal")
        self.assertTrue(api._onClosing())
        self.assertTrue(api._journal.isEmpty())
        restarted, notice = self.restart()
        self.assertIsNone(notice)


if __name__ == "__main__":
    unittest.main()
