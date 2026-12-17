# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import logging
import os
import queue
import stat
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import ApiHelpers as ah
import TestUtils as tu
from TestFileSafety import DIRTY_TEXT

tu.addAppToPath()

import Columns as cl
import DataFiles as df
import Metadata as md
import Utils as ut

SHORT = 0.2


class ApiCase(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()
        self.csvPath = ah.emptyCsv(self.dataDir / "dummy.csv")

    def makeApi(self, idleSeconds=60, retrySeconds=60):
        api = ah.newApi(self.dataDir / "app", idleSeconds=idleSeconds, retrySeconds=retrySeconds)
        self.addCleanup(api._journal.close)
        self.addCleanup(api._cancelTimer)
        return api

    def openedApi(self, **options):
        api = self.makeApi(**options)
        ah.openIn(api, self.csvPath)
        return api


class TestDataFolder(unittest.TestCase):
    def testTestsUseATemporaryDataFolder(self):
        self.assertEqual(ut.dataDir(), tu.TEST_DATA_DIR)
        self.assertNotEqual(ut.dataDir(), Path(os.environ["APPDATA"]) / ut.APP_DATA_FOLDER)

    def testDataFolderDefaultsToAppData(self):
        with mock.patch.dict(os.environ, {ut.DATA_DIR_VAR: "", "APPDATA": str(tu.newDataDir())}):
            self.assertEqual(ut.dataDir(), Path(os.environ["APPDATA"]) / "Counter")
            self.assertTrue(ut.dataDir().is_dir())

    def testSettingsFolderIsTheTestFolderWhenOverridden(self):
        self.assertEqual(ut.configDir(), tu.TEST_DATA_DIR)

    def testSettingsFolderDefaultsToTheStartFolder(self):
        start = tu.newDataDir()
        with mock.patch.dict(os.environ, {ut.DATA_DIR_VAR: ""}), mock.patch.object(Path, "cwd", return_value=start):
            self.assertEqual(ut.configDir(), start)

    def testSettingsAndProfilesGoToTheSettingsFolder(self):
        dataDir = tu.newDataDir()
        configDir = tu.newDataDir()
        api = ah.newApi(dataDir, configDir=configDir)
        self.addCleanup(api._journal.close)
        api.setSound(False)
        api.copyProfile("leftHand", "Dummy copy")
        self.assertEqual(sorted(map(lambda x: x.name, configDir.iterdir())), ["profiles", "settings.json"])
        self.assertEqual(list(map(lambda x: x.name, (configDir / "profiles").iterdir())), ["Dummy copy.json"])
        self.assertNotIn("settings.json", list(map(lambda x: x.name, dataDir.iterdir())))
        self.assertFalse((dataDir / "profiles").exists())
        self.assertEqual(api._journal.path, dataDir / "journal.jsonl")

    def testLogFileInDataFolder(self):
        root = logging.getLogger()
        handlers, level = list(root.handlers), root.level
        ut.setUpLogging(toFile=True)
        try:
            logging.error("dummy error for the log test")
        finally:
            for handler in list(root.handlers):
                root.removeHandler(handler)
                handler.close()
            for handler in handlers:
                root.addHandler(handler)
            root.setLevel(level)
        self.assertEqual(ut.logPath().parent, tu.TEST_DATA_DIR)
        self.assertIn("ERROR dummy error for the log test", ut.logPath().read_text(encoding="utf-8"))


class TestWhenSaved(ApiCase):
    def testFinishingARecordSaves(self):
        api = self.openedApi()
        api.count("normal")
        self.assertEqual(ah.rowsIn(self.csvPath), 0)
        api.finishRecord()
        self.assertEqual(ah.rowsIn(self.csvPath), 1)

    def testSavesAfterIdle(self):
        api = self.openedApi(idleSeconds=SHORT)
        for _ in range(5):
            api.count("normal")
            time.sleep(SHORT / 4)
        self.assertEqual(ah.rowsIn(self.csvPath), 0)
        ah.waitUntil(lambda: not api._session.dirty)
        self.assertEqual(int(df.readCsv(self.csvPath, cl.defaultLayout()).iloc[0]["Normal"]), 5)
        self.assertTrue(api._journal.isEmpty())
        self.assertIn("counterApp.update(", api._window.scripts[-1])

    def testSaveButton(self):
        api = self.openedApi()
        self.assertRegex(api._state()["savedAt"], r"^\d\d:\d\d:\d\d$")
        state = api.count("normal")
        self.assertTrue(state["dirty"])
        state = api.save()
        self.assertTrue(state["saved"])
        self.assertRegex(state["savedAt"], r"^\d\d:\d\d:\d\d$")
        self.assertFalse(state["dirty"])
        self.assertEqual(ah.rowsIn(self.csvPath), 1)
        self.assertRegex(api.newFile()["savedAt"], r"^\d\d:\d\d:\d\d$")

    def testNewAsksWhereAndCreatesTheFileAtOnce(self):
        api = self.makeApi(idleSeconds=SHORT)
        newPath = self.dataDir / "fresh.csv"
        api._chooseSavePath = lambda fileFormat: newPath
        state = api.newFile(False, "csv", False)
        self.assertEqual(api._session.filePath, str(newPath))
        self.assertEqual(state["fileName"], "fresh.csv")
        self.assertTrue(newPath.exists())
        self.assertTrue((self.dataDir / "fresh.counter.json").exists())
        self.assertEqual(ah.rowsIn(newPath), 0)
        api.count("normal")
        api.finishRecord()
        self.assertEqual(ah.rowsIn(newPath), 1)
        api.count("normal")
        ah.waitUntil(lambda: not api._session.dirty)
        self.assertEqual(ah.rowsIn(newPath), 2)

    def testCancellingTheSaveDialogCancelsNew(self):
        api = self.openedApi()
        api.count("normal")
        api._chooseSavePath = lambda fileFormat: None
        state = api.newFile(False, "csv", False)
        self.assertFalse(state["created"])
        self.assertEqual(api._session.filePath, str(self.csvPath))
        self.assertEqual(api._session.current["Normal"], 1)

    def testSwitchingFileSaves(self):
        api = self.openedApi()
        api.count("normal")
        api.newFile()
        self.assertEqual(ah.rowsIn(self.csvPath), 1)
        self.assertNotEqual(api._session.filePath, str(self.csvPath))
        ah.openIn(api, self.csvPath)
        api.count("normal")
        ah.openIn(api, self.csvPath)
        self.assertEqual(ah.rowsIn(self.csvPath), 2)

    def testClosingSaves(self):
        api = self.openedApi()
        api.count("normal")
        self.assertTrue(api._onClosing())
        self.assertEqual(ah.rowsIn(self.csvPath), 1)


class TestLockedFile(ApiCase):
    def testCountingCarriesOnAndRetrySucceeds(self):
        api = self.openedApi(retrySeconds=SHORT)
        api.count("normal")
        handle = self.csvPath.open("rb")
        try:
            state = api.save()
            self.assertFalse(state["saved"])
            self.assertEqual(state["saveError"]["kind"], "locked")
            for _ in range(3):
                state = api.count("dmr")
            self.assertNotIn("error", state)
            self.assertEqual(state["current"]["counted"], 4)
            self.assertEqual(state["saveError"]["kind"], "locked")
            time.sleep(SHORT * 2)
            self.assertIsNotNone(api._saveError)
        finally:
            handle.close()
        ah.waitUntil(lambda: api._saveError is None)
        self.assertEqual(int(df.readCsv(self.csvPath, cl.defaultLayout()).iloc[0]["Total"]), 4)
        self.assertTrue(api._journal.isEmpty())
        self.assertIn('"saveError": null', api._window.scripts[-1])

    def testRetryIsNotPostponedByCounting(self):
        api = self.openedApi(idleSeconds=60, retrySeconds=SHORT)
        api.count("normal")
        with self.csvPath.open("rb"):
            api.save()
        deadline = time.monotonic() + 1
        while api._saveError is not None and time.monotonic() < deadline:
            api.count("normal")
            time.sleep(SHORT / 4)
        self.assertIsNone(api._saveError)

    def testBannerClearsWithNoUnsavedChanges(self):
        # Issue #15: a failed Save with nothing unsaved left the banner up after the file was freed.
        api = self.openedApi(retrySeconds=SHORT)
        self.assertFalse(api._session.dirty)
        with self.csvPath.open("rb"):
            state = api.save()
            self.assertEqual(state["saveError"]["kind"], "locked")
        ah.waitUntil(lambda: api._saveError is None)
        self.assertIn('"saveError": null', api._window.scripts[-1])

    def testSwitchingFileIsBlocked(self):
        api = self.openedApi()
        api.count("normal")
        with self.csvPath.open("rb"):
            state = api.newFile()
        self.assertTrue(state["switchBlocked"])
        self.assertEqual(api._session.filePath, str(self.csvPath))
        self.assertEqual(api._session.current["Total"], "1")

    def testClosingWarns(self):
        api = self.openedApi()
        api.count("normal")
        with self.csvPath.open("rb"):
            self.assertFalse(api._onClosing())
            ah.waitUntil(lambda: any(map(lambda x: "confirmClose" in x, api._window.scripts)))
            self.assertIn('counterApp.confirmClose("notSaved")', api._window.scripts)
            state = api.closeWindow("retry")
            self.assertFalse(state["closed"])
            self.assertFalse(api._window.destroyed)
        self.assertTrue(api.closeWindow("retry"))
        self.assertTrue(api._window.destroyed)
        self.assertEqual(ah.rowsIn(self.csvPath), 1)

    def testUntitledDontSaveDiscards(self):
        api = self.makeApi()
        api.count("normal")
        self.assertFalse(api._onClosing())
        self.assertTrue(api.closeWindow("dontSave"))
        self.assertTrue(api._journal.isEmpty())


class TestMetadataNotSaved(ApiCase):
    def lockMeta(self):
        metaPath = self.csvPath.with_name("dummy.counter.json")
        metaPath.chmod(stat.S_IREAD)
        self.addCleanup(metaPath.chmod, stat.S_IREAD | stat.S_IWRITE)
        return metaPath

    def testTheBannerNamesTheMetadataFile(self):
        api = self.makeApi()
        ah.openIn(api, self.csvPath)
        api.count("normal")
        self.lockMeta()
        state = api.finishRecord()
        self.assertEqual(state["saveError"]["kind"], "meta")
        self.assertEqual(state["saveError"]["file"], "dummy.counter.json")

    def testRecoveryAfterTheCsvSavedButItsMetadataDidNot(self):
        api = self.makeApi()
        ah.openIn(api, self.csvPath)
        api.setOperator("Dummy Operator")
        api.count("normal")
        metaPath = self.lockMeta()
        api.finishRecord()
        self.assertEqual(ah.rowsIn(self.csvPath), 1)
        api._cancelTimer()
        api._journal.close()
        metaPath.chmod(stat.S_IREAD | stat.S_IWRITE)
        restarted = self.makeApi()
        self.assertIsNone(restarted.recover())
        self.assertTrue(restarted._journal.isEmpty())
        self.assertEqual(ah.rowsIn(self.csvPath), 1)
        operators = list(map(lambda x: x["operator"], restarted._session.meta["sessions"]))
        self.assertIn("Dummy Operator", operators)
        reopened = self.makeApi()
        state = ah.openIn(reopened, self.csvPath)
        self.assertIsNone(state.get("outsideChange"))
        self.assertIsNone(state.get("fileCheck"))

    def testAQuietRecoveryKeepsTheJournalIfItCantSave(self):
        api = self.makeApi()
        ah.openIn(api, self.csvPath)
        api.setOperator("Dummy Operator")
        api.count("normal")
        metaPath = self.lockMeta()
        api.finishRecord()
        api._cancelTimer()
        api._journal.close()
        restarted = self.makeApi()
        self.assertIsNone(restarted.recover())
        self.assertEqual(restarted._saveError["kind"], "meta")
        self.assertFalse(restarted._journal.isEmpty())


class TestSaveAsAndOtherFilesMetadata(ApiCase):
    def chooseInTurn(self, api, paths):
        remaining = list(paths)
        api._chooseSavePath = lambda fileFormat: remaining.pop(0)

    def testSaveAsAfterAFailedSaveKeepsTheOriginalsMetadata(self):
        api = self.makeApi()
        with self.csvPath.open("rb"):
            ah.openIn(api, self.csvPath)
        api.count("normal")
        api._askSavePath = lambda fileFormat: self.dataDir / "other.csv"
        self.assertTrue(api.saveAs("csv", False)["saved"])
        self.assertTrue(self.csvPath.with_name("dummy.counter.json").exists())
        self.assertTrue((self.dataDir / "other.counter.json").exists())

    def orphan(self):
        dataPath = ah.emptyCsv(self.dataDir / "data.csv")
        dataPath.rename(self.dataDir / "data-old.csv")
        metaPath = self.dataDir / "data.counter.json"
        ret = (metaPath, metaPath.read_bytes())
        return ret

    def testSavingOntoAnotherFilesMetadataAsksFirst(self):
        metaPath, before = self.orphan()
        api = self.makeApi()
        api.count("normal")
        api._window.confirmAnswers = [False]
        self.chooseInTurn(api, [self.dataDir / "data.csv", self.dataDir / "fresh.csv"])
        self.assertTrue(api.saveAs("csv", False)["saved"])
        self.assertEqual(len(api._window.confirmations), 1)
        self.assertIn("data.counter.json", api._window.confirmations[0][1])
        self.assertEqual(metaPath.read_bytes(), before)
        self.assertTrue((self.dataDir / "fresh.csv").exists())
        self.assertFalse((self.dataDir / "data.csv").exists())

    def testReplacingItWhenTheUserSaysSo(self):
        metaPath, before = self.orphan()
        api = self.makeApi()
        api.count("normal")
        api._window.confirmAnswers = [True]
        self.chooseInTurn(api, [self.dataDir / "data.csv"])
        self.assertTrue(api.saveAs("csv", False)["saved"])
        self.assertNotEqual(metaPath.read_bytes(), before)

    def testAPairThatExistsIsLeftToTheSaveDialog(self):
        api = self.makeApi()
        api.count("normal")
        self.chooseInTurn(api, [self.csvPath])
        self.assertTrue(api.saveAs("csv", False)["saved"])
        self.assertEqual(api._window.confirmations, [])


class TestADamagedFile(ApiCase):
    def damagedBook(self):
        api = self.makeApi()
        bookPath = self.dataDir / "book.xlsx"
        api._askSavePath = lambda fileFormat: bookPath
        api.saveAs("xlsx", False)
        api.count("normal")
        api.finishRecord()
        self.assertFalse(api._session.dirty)
        bookPath.write_bytes(b"not a workbook any more")
        ret = (api, bookPath)
        return ret

    def testClosingAsksInsteadOfClosing(self):
        api, bookPath = self.damagedBook()
        self.assertFalse(api._onClosing())
        self.assertFalse(api._window.destroyed)
        self.assertIn('confirmClose("damaged")', api._window.scripts[-1])
        self.assertEqual(bookPath.read_bytes(), b"not a workbook any more")

    def testSavingElsewhereFromTheCloseDialog(self):
        api, bookPath = self.damagedBook()
        api._onClosing()
        rescued = self.dataDir / "rescued.xlsx"
        api._askSavePath = lambda fileFormat: rescued
        self.assertTrue(api.closeWindow("save"))
        self.assertTrue(api._window.destroyed)
        self.assertTrue(rescued.exists())
        self.assertEqual(bookPath.read_bytes(), b"not a workbook any more")

    def testNewIsBlockedEveryTimeAndSaysWhy(self):
        api, bookPath = self.damagedBook()
        for _ in range(2):
            state = api.newFile()
            self.assertEqual(state["switchBlocked"], "damaged")
        self.assertEqual(api._session.filePath, str(bookPath))
        self.assertEqual(bookPath.read_bytes(), b"not a workbook any more")


class TestChangedOutsideCounter(ApiCase):
    # Issue #9: a save never writes over a change made to the file outside Counter.
    def changedOutside(self):
        api = self.makeApi(idleSeconds=SHORT)
        ah.openIn(api, self.csvPath)
        api.count("normal")
        api.finishRecord()
        api.count("dmr")
        data = self.csvPath.read_bytes()
        changed = data.replace(b",100\r\n", b",200\r\n", 1)
        self.assertNotEqual(changed, data)
        self.csvPath.write_bytes(changed)
        ret = (api, self.csvPath.read_bytes())
        return ret

    def testASaveDoesntWriteOverIt(self):
        api, outside = self.changedOutside()
        state = api.save()
        self.assertFalse(state["saved"])
        self.assertEqual(state["saveError"]["kind"], "outside")
        self.assertEqual(state["saveError"]["changes"], 1)
        self.assertEqual(self.csvPath.read_bytes(), outside)

    def testNorDoesTheIdleSave(self):
        api, outside = self.changedOutside()
        api.count("dmr")
        ah.waitUntil(lambda: api._saveError is not None)
        time.sleep(SHORT * 2)
        self.assertEqual(api._saveError["kind"], "outside")
        self.assertEqual(self.csvPath.read_bytes(), outside)

    def testSaveAsKeepsBoth(self):
        api, outside = self.changedOutside()
        api.save()
        other = self.dataDir / "mine.csv"
        api._askSavePath = lambda fileFormat: other
        state = api.resolveOutside("saveAs")
        self.assertTrue(state["saved"])
        self.assertEqual(self.csvPath.read_bytes(), outside)
        self.assertEqual(api._session.filePath, str(other))
        self.assertIsNone(api._saveError)

    def testReloadTakesTheFileAndDropsCountersChanges(self):
        api, outside = self.changedOutside()
        api.save()
        state = api.resolveOutside("reload")
        self.assertTrue(state["opened"])
        self.assertEqual(api._session.records.iloc[0]["Target"], 200)
        self.assertEqual(api._session.current["DMR"], 0)
        self.assertIsNone(api._saveError)

    def testOverwriteWritesCountersVersionAndRecordsIt(self):
        api, outside = self.changedOutside()
        api.save()
        state = api.resolveOutside("overwrite")
        self.assertIsNone(state["saveError"])
        self.assertNotEqual(self.csvPath.read_bytes(), outside)
        self.assertEqual(len(ah.metaOf(self.csvPath)["outsideChanges"]), 1)

    def testAChangeSeenWhenOpeningIsntAConflict(self):
        api, outside = self.changedOutside()
        api._cancelTimer()
        api._journal.clear()
        api._session.dirty = False
        reopened = self.makeApi()
        state = ah.openIn(reopened, self.csvPath)
        self.assertTrue(state["opened"])
        reopened.count("normal")
        self.assertTrue(reopened.save()["saved"])


class TestBigFiles(ApiCase):
    # Issue #32: saving and reading grew with the square of the file's size, and counting waits for a save.
    def filled(self, suffix, records):
        api = self.makeApi()
        path = self.dataDir / f"big-{records}{suffix}"
        ah.saveAsTo(api, path, suffix.strip("."))
        for _ in range(records):
            api._session.count("normal")
            api._session.finishRecord()
        api.save()
        ret = (api, path)
        return ret

    def testSavingTwoThousandCsvRecordsIsQuick(self):
        api, path = self.filled(".csv", 2000)
        api.count("normal")
        start = time.perf_counter()
        self.assertTrue(api.save()["saved"])
        self.assertLess(time.perf_counter() - start, 3.0)

    def testReadingAWorkbookGrowsInProportion(self):
        times = []
        for records in [200, 800]:
            api, path = self.filled(".xlsx", records)
            start = time.perf_counter()
            md.readTable(path, api._session.layout, None)
            times.append(time.perf_counter() - start)
        self.assertLess(times[1] / times[0], 8)


class TestStatesInOrder(ApiCase):
    # Issue #39: every state carries a number given out in order, so the page can ignore an older one that arrives late.
    def testEachStateIsNumberedInOrder(self):
        api = self.makeApi()
        first = api.count("normal")["seq"]
        second = api.count("normal")["seq"]
        third = api._state()["seq"]
        self.assertLess(first, second)
        self.assertLess(second, third)


class TestSavingIsShown(ApiCase):
    # #32, decided with the user: a save that takes a moment shows "Saving..." rather than looking frozen.
    def testTheWindowIsToldWhenASaveStartsAndEnds(self):
        api = self.openedApi()
        api.count("normal")
        api.finishRecord()
        ah.waitUntil(lambda: len(api._window.savingScripts) >= 2)
        scripts = sorted(api._window.savingScripts)
        self.assertRegex(scripts[0], r"^counterApp\.saving\(\d+, false\)$")
        self.assertRegex(scripts[1], r"^counterApp\.saving\(\d+, true\)$")


class TestDroppedFiles(ApiCase):
    # Issue #33 (D8.4): dropping a file onto the window opens it, like Open; anything else is ignored.
    def drop(self, api, *paths):
        files = list(map(lambda x: {"name": Path(x).name, "pywebviewFullPath": str(x)}, paths))
        api._onDrop({"dataTransfer": {"files": files}})

    def testADroppedCsvIsOpened(self):
        api = self.makeApi()
        self.drop(api, self.csvPath)
        ah.waitUntil(lambda: any(map(lambda x: x.startswith("counterApp.openDropped("), api._window.scripts)))
        state = api.openDropped(str(self.csvPath))
        if state.get("metaMissing"):
            state = api.continueOpen()
        self.assertTrue(state["opened"])
        self.assertEqual(api._session.filePath, str(self.csvPath))

    def testAnythingElseIsIgnored(self):
        api = self.makeApi()
        picture = self.dataDir / "slide.png"
        picture.write_bytes(b"not a picture")
        self.drop(api, picture)
        time.sleep(SHORT)
        self.assertFalse(any(map(lambda x: x.startswith("counterApp.openDropped("), api._window.scripts)))
        self.assertIn("error", api.openDropped(str(picture)))


class TestErrorsAreShown(ApiCase):
    def testUnexpectedErrorIsReturnedAndLogged(self):
        api = self.openedApi()
        with mock.patch.object(api._session, "count", side_effect=RuntimeError("dummy failure")):
            with self.assertLogs(level="ERROR") as logs:
                state = api.count("normal")
        self.assertEqual(state["error"], {"action": "count", "detail": "dummy failure"})
        self.assertIn("Traceback", "\n".join(logs.output))

    def testBackgroundErrorIsPushedToThePage(self):
        api = self.openedApi(idleSeconds=SHORT)
        with mock.patch.object(df, "saveCsv", side_effect=ValueError("dummy background failure")):
            with self.assertLogs(level="ERROR"):
                api.count("normal")
                ah.waitUntil(lambda: any(map(lambda x: "dummy background failure" in x, api._window.scripts)))

    def testFailedCheckIsABug(self):
        api = self.openedApi()
        before = self.csvPath.read_bytes()
        api.count("normal")
        with mock.patch.object(df, "checkWritten", side_effect=df.CheckFailed("dummy check failure")):
            with self.assertLogs(level="ERROR") as logs:
                state = api.save()
        self.assertEqual(state["saveError"]["kind"], "check")
        self.assertIn("dummy check failure", "\n".join(logs.output))
        self.assertEqual(self.csvPath.read_bytes(), before)
        self.assertFalse(api._journal.isEmpty())

    def testUnknownCategoryIsAnError(self):
        api = self.openedApi()
        with self.assertLogs(level="ERROR"):
            state = api.count("nonsense")
        self.assertEqual(state["error"]["action"], "count")

    def testPageErrorsAreLogged(self):
        api = self.makeApi()
        with self.assertLogs(level="ERROR") as logs:
            api.logError("dummy page error", "at dummy.js:1")
        self.assertIn("dummy page error", logs.output[0])

    def testOpenFailureIsReported(self):
        api = self.makeApi()
        state = ah.openIn(api, self.dataDir / "missing.csv")
        self.assertEqual(state["openFailed"]["fileName"], "missing.csv")


class TestFileCheck(ApiCase):
    def setUp(self):
        super().setUp()
        self.dirtyPath = self.dataDir / "dirty.csv"
        self.dirtyPath.write_text(DIRTY_TEXT, encoding="utf-8-sig", newline="")

    def testProblemsAreListedAndNothingChanges(self):
        api = self.makeApi()
        state = ah.openIn(api, self.dirtyPath)
        check = state["fileCheck"]
        self.assertFalse(state["opened"])
        self.assertIsNone(api._session.filePath)
        self.assertTrue(check["canClean"])
        self.assertIn({"row": 1, "column": "AnimalID", "kinds": ["trailingSpace"], "shown": "AnimalID·", "fixable": True, "dropsData": False, "cell": None}, check["problems"])
        self.assertEqual(sorted(map(lambda x: x["column"], check["drops"])), ["Normal"])
        self.assertNotIn("Notes", list(map(lambda x: x["column"], check["problems"])))
        api.cancelFileCheck()
        self.assertEqual(self.dirtyPath.read_text(encoding="utf-8-sig", newline=""), DIRTY_TEXT)
        self.assertTrue(api._journal.isEmpty())

    def testCleanUpAfterConfirming(self):
        api = self.makeApi()
        ah.openIn(api, self.dirtyPath)
        state = api.cleanUpFile()
        self.assertTrue(state["cleaned"])
        self.assertEqual(state["fileName"], "dirty.csv")
        self.assertEqual(len(state["records"]), 3)
        self.assertEqual(len(df.scanTable(df.readTable(self.dirtyPath), cl.defaultLayout())), 0)
        self.assertEqual(state["columnsNotice"]["greyed"], ["Notes"])
        self.assertEqual(df.readCsv(self.dirtyPath, cl.defaultLayout())["Notes"].tolist(), ["", "keep me", ""])

    def testCleanUpNeedsAPendingCheck(self):
        api = self.makeApi()
        with self.assertLogs(level="ERROR"):
            state = api.cleanUpFile()
        self.assertEqual(state["error"]["action"], "cleanUp")

    def testCleanUpOfLockedFile(self):
        api = self.makeApi()
        ah.openIn(api, self.dirtyPath)
        with self.dirtyPath.open("rb"):
            state = api.cleanUpFile()
        self.assertEqual(state["cleanUpFailed"]["kind"], "locked")
        self.assertEqual(self.dirtyPath.read_text(encoding="utf-8-sig", newline=""), DIRTY_TEXT)


class TestTargetChoice(ApiCase):
    def testNoFinishedRecordsAppliesAsBefore(self):
        api = self.openedApi()
        api.count("normal")
        api.count("normal")
        state = api.setTarget("2")
        self.assertNotIn("targetChoice", state)
        self.assertEqual(state["current"]["target"], 2)
        self.assertFalse(state["targetAlert"])

    def testFinishedRecordsAsk(self):
        api = self.openedApi()
        api.count("normal")
        api.finishRecord()
        api.count("normal")
        api.count("normal")
        state = api.setTarget("2")
        self.assertEqual(state["targetChoice"], {"target": 2})
        self.assertEqual(api._session.target, 100)
        state = api.setTarget(2, "new")
        self.assertEqual((state["target"], state["current"]["target"], state["targetAlert"]), (2, 100, False))
        state = api.setTarget("2")
        self.assertEqual(state["targetChoice"], {"target": 2})
        state = api.setTarget(2, "current")
        self.assertEqual((state["current"]["target"], state["targetAlert"]), (2, True))

    def testRaisingNeverAsks(self):
        api = self.openedApi()
        api.count("normal")
        api.finishRecord()
        state = api.setTarget("300")
        self.assertNotIn("targetChoice", state)
        self.assertEqual(state["current"]["target"], 300)


# A fake window with pywebview's threading on Windows: the closing handler runs on the window thread, and setting the title from another thread waits for the window thread.
class WindowThreadWindow(ah.FakeWindow):

    def __init__(self):
        self._jobs = queue.Queue()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._title = ""
        self._thread.start()
        super().__init__()

    def _run(self):
        while True:
            job, done = self._jobs.get()
            job()
            done.set()

    def onWindowThread(self, job):
        done = threading.Event()
        self._jobs.put((job, done))
        return done

    @property
    def title(self):
        return self._title

    @title.setter
    def title(self, value):
        if threading.current_thread() is getattr(self, "_thread", None):
            self._title = value
            return
        done = self.onWindowThread(lambda: setattr(self, "_title", value))
        done.wait()


class TestClosingDuringASave(ApiCase):
    def testClosingWhileTheLockIsHeldDoesNotDeadlock(self):
        api = self.makeApi()
        ah.openIn(api, self.csvPath)
        api.count("normal")
        api._window = WindowThreadWindow()
        held = threading.Event()

        def save():
            with api._lock:
                held.set()
                time.sleep(SHORT)
                api._updateTitle()

        holder = threading.Thread(target=save, daemon=True)
        holder.start()
        held.wait()
        closing = api._window.onWindowThread(api._onClosing)
        holder.join(5)
        self.assertFalse(holder.is_alive(), "the save waited for the window thread while the close handler waited for the lock")
        self.assertTrue(closing.wait(5))
        ah.waitUntil(lambda: api._window.destroyed)
        self.assertEqual(ah.rowsIn(self.csvPath), 1)

    def testEachStepOfClosingIsLogged(self):
        api = self.makeApi()
        ah.openIn(api, self.csvPath)
        api.count("normal")
        with self.csvPath.open("rb"):
            with self.assertLogs(level="INFO") as logs:
                self.assertFalse(api._onClosing())
                api.closeWindow("closeAnyway")
        text = "\n".join(logs.output)
        for step in ["close requested", "close: the save didn't work", "close: asking the user (notSaved)", "close: the user chose closeAnyway", "close: the journal is kept"]:
            self.assertIn(step, text)

    def testABusyCloseWithUnsavedCountsStillAsks(self):
        api = self.makeApi()
        api.count("normal")
        held = threading.Event()
        release = threading.Event()

        def busy():
            with api._lock:
                held.set()
                release.wait(5)

        holder = threading.Thread(target=busy, daemon=True)
        holder.start()
        held.wait()
        self.assertFalse(api._onClosing())
        self.assertFalse(api._onClosing())
        self.assertFalse(any(map(lambda x: "confirmClose" in x, api._window.scripts)))
        release.set()
        ah.waitUntil(lambda: any(map(lambda x: "confirmClose" in x, api._window.scripts)))
        self.assertFalse(api._window.destroyed)
        self.assertEqual(len(list(filter(lambda x: "confirmClose" in x, api._window.scripts))), 1)


if __name__ == "__main__":
    unittest.main()
