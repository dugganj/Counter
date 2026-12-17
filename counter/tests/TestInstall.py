# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import contextlib
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import ApiHelpers as ah
import TestUtils as tu

tu.addAppToPath()

import Journal as jn
import main as mn
import Settings as st
import SingleInstance as si
import Utils as ut
import WebView2 as wv

STRINGS = ut.loadStrings()
NOT_A_DRIVE = "Q:"


def treeOf(folder):
    ret = sorted(map(lambda x: str(x.relative_to(folder)), Path(folder).rglob("*")))
    return ret


@contextlib.contextmanager
def runAs(kind, programDir, appData):
    # S10.25: an installed, a USB or a source run, simulated: a frozen Counter.exe in programDir, a test %APPDATA%, and no COUNTER_DATA_DIR, so Counter chooses its own folders.
    programDir = Path(programDir)
    programDir.mkdir(parents=True, exist_ok=True)
    if kind == "usb":
        (programDir / ut.USB_MARKER).write_text("dummy marker", encoding="utf-8")
    environment = dict(os.environ)
    environment.pop(ut.DATA_DIR_VAR, None)
    environment["APPDATA"] = str(appData)
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.dict(os.environ, environment, clear=True))
        if kind != "source":
            stack.enter_context(mock.patch.object(sys, "frozen", True, create=True))
            stack.enter_context(mock.patch.object(sys, "executable", str(programDir / "Counter.exe")))
        yield


class InstallCase(unittest.TestCase):
    def setUp(self):
        self.root = tu.newDataDir()
        self.programDir = self.root / "drive" / "Counter"
        self.appData = self.root / "appdata"
        self.appData.mkdir()
        self.startFolder = self.root / "start"
        self.startFolder.mkdir()
        here = Path.cwd()
        os.chdir(self.startFolder)
        self.addCleanup(os.chdir, here)


class TestInstallKind(InstallCase):
    def testSource(self):
        with runAs("source", self.programDir, self.appData):
            self.assertEqual(ut.installKind(), "source")
            self.assertEqual(ut.programDir(), ut.APP_DIR)

    def testInstalled(self):
        with runAs("installed", self.programDir, self.appData):
            self.assertEqual(ut.installKind(), "installed")
            self.assertEqual(ut.programDir(), self.programDir.resolve())

    def testUsbByItsMarker(self):
        with runAs("usb", self.programDir, self.appData):
            self.assertEqual(ut.installKind(), "usb")
            (self.programDir / ut.USB_MARKER).unlink()
            self.assertEqual(ut.installKind(), "installed")


class TestWhereFilesAreKept(InstallCase):
    def testInstalledKeepsEverythingPerUserInAppData(self):
        with runAs("installed", self.programDir, self.appData):
            self.assertEqual(ut.dataDir(), self.appData / "Counter")
            self.assertEqual(ut.configDir(), self.appData / "Counter")
            self.assertEqual(ut.logPath(), self.appData / "Counter" / ut.LOG_NAME)
            self.assertIsNone(ut.webViewDir())
        self.assertEqual(treeOf(self.startFolder), [])
        self.assertEqual(treeOf(self.programDir), [])

    def testUsbKeepsEverythingInCounterData(self):
        with runAs("usb", self.programDir, self.appData):
            data = self.programDir.resolve() / "CounterData"
            self.assertEqual(ut.dataDir(), data)
            self.assertEqual(ut.configDir(), data)
            self.assertEqual(ut.logPath(), data / ut.LOG_NAME)
            self.assertEqual(ut.webViewDir(), data / "WebView2")
        self.assertEqual(treeOf(self.appData), [])
        self.assertEqual(treeOf(self.startFolder), [])

    def testSourceKeepsTheSettingsInTheStartFolder(self):
        with runAs("source", self.programDir, self.appData):
            self.assertEqual(ut.dataDir(), self.appData / "Counter")
            self.assertEqual(ut.configDir(), self.startFolder)
            self.assertIsNone(ut.webViewDir())

    def testEachKindOfRunCanStart(self):
        # Installed and USB runs keep data and settings in one folder; Counter must not take its own claim on it for another copy.
        for kind in ["installed", "usb", "source"]:
            with runAs(kind, self.programDir / kind, self.appData / kind):
                instance = si.SingleInstance([ut.dataDir(), ut.configDir()])
                self.assertTrue(instance.claim(), kind)
                instance.release()

    def testTheTestOverrideStillWins(self):
        with runAs("usb", self.programDir, self.appData):
            with mock.patch.dict(os.environ, {ut.DATA_DIR_VAR: str(self.root / "override")}):
                self.assertEqual(ut.dataDir(), self.root / "override")
                self.assertEqual(ut.configDir(), self.root / "override")


class TestUsbRunWritesOnlyToItsDrive(InstallCase):
    def testARunFromStartToClose(self):
        files = self.programDir / "Counter files"
        with runAs("usb", self.programDir, self.appData):
            with mock.patch.object(ut, "firstSaveFolder", return_value=files):
                api = mn.Api(soundOn=False, idleSeconds=60, retrySeconds=60)
                api._window = ah.FakeWindow()
                api.recover()
                api.count("normal")
                api.setZoom(1.2)
                files.mkdir()
                ah.saveAsTo(api, files / "dummy.xlsx")
                api.count("dmr")
                api.finishRecord()
                self.assertTrue(api._onClosing())
                api._cancelTimer()
                api._journal.close()
        self.assertEqual(treeOf(self.appData), [])
        self.assertEqual(treeOf(self.startFolder), [])
        written = treeOf(self.programDir)
        self.assertIn(str(Path("CounterData") / "journal.jsonl"), written)
        self.assertIn(str(Path("CounterData") / "settings.json"), written)
        self.assertIn(str(Path("Counter files") / "dummy.xlsx"), written)
        self.assertEqual(sorted(set(map(lambda x: Path(x).parts[0], written))), sorted(["Counter files", "CounterData", ut.USB_MARKER]))

    def testInstalledRunKeepsItsFilesInAppData(self):
        with runAs("installed", self.programDir, self.appData):
            api = mn.Api(soundOn=False, idleSeconds=60, retrySeconds=60)
            api._window = ah.FakeWindow()
            api.count("normal")
            api.setZoom(1.2)
            api._cancelTimer()
            api._journal.close()
        self.assertEqual(treeOf(self.startFolder), [])
        self.assertEqual(treeOf(self.programDir), [])
        self.assertIn(str(Path("Counter") / "journal.jsonl"), treeOf(self.appData))
        self.assertIn(str(Path("Counter") / "settings.json"), treeOf(self.appData))


class TestDriveLetters(InstallCase):
    def testOnDrive(self):
        self.assertEqual(ut.onDrive("E:\\Counter files\\dummy.xlsx", "F:"), Path("F:\\Counter files\\dummy.xlsx"))

    def testAFolderOnTheDriveIsKeptWithoutItsLetter(self):
        with runAs("usb", self.programDir, self.appData):
            drive = ut.programDir().drive
            self.assertEqual(ut.storedPath(Path(f"{drive}\\Counter files")), "\\Counter files")
            self.assertEqual(ut.resolvedPath("\\Counter files"), Path(f"{drive}\\Counter files"))
            self.assertEqual(ut.storedPath(Path(f"{NOT_A_DRIVE}\\Elsewhere")), f"{NOT_A_DRIVE}\\Elsewhere")

    def testInstalledKeepsWholePaths(self):
        with runAs("installed", self.programDir, self.appData):
            drive = ut.programDir().drive
            self.assertEqual(ut.storedPath(Path(f"{drive}\\Counter files")), f"{drive}\\Counter files")

    def testTheJournalsFileIsFoundOnTheNewLetter(self):
        here = self.root / "dummy.csv"
        ah.emptyCsv(here)
        old = str(ut.onDrive(here, NOT_A_DRIVE))
        entries = [{"op": "checkpoint", "file": old}, {"op": "count", "column": "normal"}, {"op": "open", "file": old}, {"op": "new", "file": None}]
        moved = jn.onDrive(entries, here.drive)
        self.assertEqual(moved[0]["file"], str(here))
        self.assertEqual(moved[2]["file"], str(here))
        self.assertEqual(moved[1], entries[1])
        self.assertIsNone(moved[3]["file"])

    def testAFileThatIsStillThereIsLeftAlone(self):
        here = self.root / "dummy.csv"
        ah.emptyCsv(here)
        entries = [{"op": "checkpoint", "file": str(here)}]
        self.assertEqual(jn.onDrive(entries, NOT_A_DRIVE), entries)

    def testAFileOnNeitherLetterIsLeftForRecoveryToReport(self):
        entries = [{"op": "checkpoint", "file": f"{NOT_A_DRIVE}\\gone\\dummy.csv"}]
        self.assertEqual(jn.onDrive(entries, "C:"), entries)

    def testRecoveryAfterTheLetterChanged(self):
        with runAs("usb", self.programDir, self.appData):
            first = mn.Api(soundOn=False, idleSeconds=60, retrySeconds=60)
            first._window = ah.FakeWindow()
            csvPath = ah.emptyCsv(self.programDir / "dummy.csv")
            ah.openIn(first, csvPath)
            first.count("normal")
            first.count("normal")
            first._cancelTimer()
            first._journal.close()
            entries = first._journal.entries()
            # The journal written as if the drive had another letter then.
            lines = map(lambda x: {**x, "file": str(ut.onDrive(x["file"], NOT_A_DRIVE))} if x.get("file") else x, entries)
            first._journal.replaceAll(list(lines))
            second = mn.Api(soundOn=False, idleSeconds=60, retrySeconds=60)
            second._window = ah.FakeWindow()
            notice = second.recover()
            second._cancelTimer()
            second._journal.close()
        self.assertEqual(notice["kind"], "recovered")
        # From step 11: the same file, whichever spelling. GitHub's machines have a short (8.3) temp folder, C:\Users\RUNNER~1, which resolve() spells out.
        self.assertTrue(Path(second._session.filePath).samefile(csvPath))
        self.assertEqual(second._state()["current"]["counts"]["normal"], 2)


class TestSaveFolder(InstallCase):
    def dialogApi(self):
        api = mn.Api(soundOn=False, idleSeconds=60, retrySeconds=60)
        api._window = ah.FakeWindow()
        self.asked = []
        api._window.create_file_dialog = self.fakeDialog
        self.answer = None
        return api

    def fakeDialog(self, dialogType, directory="", save_filename="", file_types=()):
        self.asked.append(directory)
        ret = self.answer
        return ret

    def testInstalledStartsInDocuments(self):
        documents = self.root / "Documents"
        with runAs("installed", self.programDir, self.appData):
            with mock.patch.object(ut, "documentsDir", return_value=documents):
                api = self.dialogApi()
                api._chooseSavePath("xlsx")
                self.assertEqual(self.asked, [str(documents)])
                api._journal.close()

    def testThenWhereTheLastOneSaved(self):
        chosen = self.root / "Lab results"
        chosen.mkdir()
        with runAs("installed", self.programDir, self.appData):
            api = self.dialogApi()
            self.answer = (str(chosen / "dummy.xlsx"),)
            api._chooseSavePath("xlsx")
            api._chooseSavePath("xlsx")
            self.assertEqual(self.asked[1], str(chosen))
            settings, problem = st.loadSettings(ut.configDir(), "stamp")
            self.assertEqual(settings["saveFolder"], str(chosen))
            api._journal.close()

    def testAFolderThatIsGoneFallsBackToTheFirst(self):
        documents = self.root / "Documents"
        with runAs("installed", self.programDir, self.appData):
            st.saveSettings(ut.configDir(), {**st.DEFAULT_SETTINGS, "saveFolder": str(self.root / "gone")})
            with mock.patch.object(ut, "documentsDir", return_value=documents):
                api = self.dialogApi()
                api._chooseSavePath("xlsx")
                self.assertEqual(self.asked, [str(documents)])
                api._journal.close()

    def testUsbStartsInCounterFilesOnTheDrive(self):
        with runAs("usb", self.programDir, self.appData):
            with mock.patch.object(Path, "mkdir") as made:
                folder = ut.firstSaveFolder()
            self.assertEqual(folder, Path(ut.programDir().anchor) / "Counter files")
            made.assert_called_once_with(exist_ok=True)

    def testUsbRemembersTheFolderWithoutItsLetter(self):
        chosen = self.programDir / "Lab results"
        chosen.mkdir(parents=True)
        with runAs("usb", self.programDir, self.appData):
            api = self.dialogApi()
            self.answer = (str(chosen / "dummy.xlsx"),)
            api._chooseSavePath("xlsx")
            settings, problem = st.loadSettings(ut.configDir(), "stamp")
            api._journal.close()
        self.assertFalse(settings["saveFolder"][1:2] == ":")
        self.assertEqual(ut.onDrive(settings["saveFolder"], chosen.drive), chosen)

    def testSourceLeavesItToWindowsAtFirst(self):
        with runAs("source", self.programDir, self.appData):
            api = self.dialogApi()
            api._chooseSavePath("xlsx")
            self.assertEqual(self.asked, [""])
            api._journal.close()


class TestAppUserModelId(InstallCase):
    def testOneIdForTheInstalledShortcutsAndWindow(self):
        with runAs("installed", self.programDir, self.appData):
            self.assertEqual(mn.appUserModelId(), mn.INSTALLED_APP_USER_MODEL_ID)
        with runAs("source", self.programDir, self.appData):
            self.assertEqual(mn.appUserModelId(), mn.APP_USER_MODEL_ID)
        with runAs("usb", self.programDir, self.appData):
            self.assertIsNone(mn.appUserModelId())

    def testTheInstallerUsesTheSameId(self):
        script = (tu.APP_DIR / "installer" / "Counter.iss").read_text(encoding="utf-8")
        self.assertIn(f'#define AppUserModelId "{mn.INSTALLED_APP_USER_MODEL_ID}"', script)
        self.assertEqual(script.count('AppUserModelID: "{#AppUserModelId}"'), 3)
        self.assertIn(f'#define RunningMutex "{mn.RUNNING_MUTEX}"', script)

    def testTheFolderPageAlwaysShows(self):
        # With Counter already installed, Inno Setup's default would hide the folder page, which the USB choice needs.
        script = (tu.APP_DIR / "installer" / "Counter.iss").read_text(encoding="utf-8")
        self.assertIn("DisableDirPage=no", script.splitlines())

    def testTheUninstallerKnowsWhichJournalEntriesAreUnsavedChanges(self):
        script = (tu.APP_DIR / "installer" / "Counter.iss").read_text(encoding="utf-8")
        changes = list(filter(lambda x: x not in jn.QUIET_OPS, jn.CHANGE_OPS))
        self.assertIn(f"CHANGE_OPS = '{','.join(changes)}';", script)


class TestWebView2(unittest.TestCase):
    # S10.4, and #54 from 10.0.2: when WebView2 is missing, Counter explains, offers Microsoft's WebView2 page, and checks again on Retry.
    def setUp(self):
        self.shown = []
        self.answers = []
        self.versions = [[]]
        self.opened = []
        self.browserWorks = True
        patches = [
            mock.patch.object(wv, "showMessage", side_effect=self.showMessage),
            mock.patch.object(wv, "installedVersions", side_effect=self.installedVersions),
            mock.patch.object(wv.os, "startfile", side_effect=self.startfile),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def showMessage(self, text, title, flags):
        self.shown.append((text, title, flags))
        ret = self.answers.pop(0) if self.answers else 1
        return ret

    def installedVersions(self):
        ret = self.versions.pop(0) if len(self.versions) > 1 else self.versions[0]
        return ret

    def startfile(self, target):
        if not self.browserWorks:
            raise OSError(2, "No application is associated with the specified file")
        self.opened.append(target)

    def texts(self):
        ret = list(map(lambda x: x[0], self.shown))
        return ret

    def testVersions(self):
        self.assertTrue(wv.isInstalled(["156.0.4314.58"]))
        self.assertTrue(wv.isInstalled(["0.0.0.0", "86.0.622.0"]))
        self.assertFalse(wv.isInstalled([]))
        self.assertFalse(wv.isInstalled(["0.0.0.0"]))
        self.assertFalse(wv.isInstalled(["85.9.0.0", "not a version"]))

    def testPresentStartsWithoutAWord(self):
        self.versions = [["156.0.4314.58"]]
        self.assertTrue(wv.ensure(STRINGS))
        self.assertEqual(self.shown, [])
        self.assertEqual(self.opened, [])

    def testMissingExplainsAndOffersMicrosoftsPage(self):
        self.versions = [[], ["156.0.4314.58"]]
        self.answers = [wv.IDYES, wv.IDRETRY]
        self.assertTrue(wv.ensure(STRINGS))
        text, title, flags = self.shown[0]
        self.assertEqual(title, STRINGS["messages"]["webView2Title"])
        self.assertIn("WebView2 is a free part of Windows, made by Microsoft", text)
        self.assertIn("Evergreen Bootstrapper", text)
        self.assertIn("doesn't need an administrator", text)
        self.assertEqual(flags & wv.MB_YESNO, wv.MB_YESNO)
        self.assertEqual(self.opened, [wv.DOWNLOAD_PAGE])
        self.assertTrue(wv.DOWNLOAD_PAGE.startswith("https://developer.microsoft.com/"))
        self.assertEqual(self.texts()[1], STRINGS["messages"]["webView2Waiting"])
        self.assertEqual(len(self.shown), 2)

    def testRetryBeforeItsInstalledAsksAgain(self):
        self.versions = [[], [], ["156.0.4314.58"]]
        self.answers = [wv.IDYES, wv.IDRETRY, wv.IDRETRY]
        self.assertTrue(wv.ensure(STRINGS))
        self.assertEqual(self.texts().count(STRINGS["messages"]["webView2Waiting"]), 2)
        self.assertIn("Standalone Installer", STRINGS["messages"]["webView2Waiting"])

    def testCancelWhileWaitingStopsCounter(self):
        self.answers = [wv.IDYES, 2]
        self.assertFalse(wv.ensure(STRINGS))
        self.assertEqual(self.texts()[-1], STRINGS["messages"]["webView2Declined"])

    def testDeclinedSaysCounterWontStart(self):
        self.answers = [7]
        self.assertFalse(wv.ensure(STRINGS))
        self.assertEqual(self.opened, [])
        self.assertEqual(self.texts()[-1], STRINGS["messages"]["webView2Declined"])

    def testABrowserThatWontOpenGivesTheAddress(self):
        self.browserWorks = False
        self.answers = [wv.IDYES]
        self.assertFalse(wv.ensure(STRINGS))
        self.assertIn(wv.DOWNLOAD_PAGE, self.texts()[-1])

    def testCounterCarriesNoMicrosoftInstaller(self):
        self.assertFalse(hasattr(wv, "INSTALLER_NAME"))
        self.assertFalse(hasattr(wv, "runInstaller"))

    def testCounterStopsBeforeItsWindowWhenMissing(self):
        self.answers = [7]
        with mock.patch.object(mn.si.SingleInstance, "claim", return_value=True), \
                mock.patch.object(mn, "createWindow") as created, \
                mock.patch.object(mn, "startWebView") as started, \
                mock.patch.object(mn.ut, "setUpLogging"):
            mn.main()
        created.assert_not_called()
        started.assert_not_called()
        self.assertEqual(self.texts()[0], STRINGS["messages"]["webView2Offer"])

    def testTheInstallerChecksTheSameKeysAndOffersTheSamePage(self):
        script = (tu.APP_DIR / "installer" / "Counter.iss").read_text(encoding="utf-8")
        for key in wv.CLIENT_KEYS:
            self.assertIn(key, script)
        self.assertIn(f'#define WebView2Page "{wv.DOWNLOAD_PAGE}"', script)
        self.assertNotIn("MicrosoftEdgeWebview2Setup.exe", script)


if __name__ == "__main__":
    unittest.main()
