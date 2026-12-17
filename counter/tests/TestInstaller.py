# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import ctypes
import os
import shutil
import subprocess
import tempfile
import time
import unittest
import winreg
from pathlib import Path

import TestUtils as tu

tu.addAppToPath()

import main as mn
import Utils as ut

# S10.26: the install test. Opt-in, like the window tests, because it builds the installer (a few minutes) and installs into test folders.
# It uses the installer's test variant (TestInstall), with its own AppId and name, so it never touches a real Counter's Installed apps entry, shortcuts or %APPDATA%\Counter.
INSTALL_TESTS_VAR = "COUNTER_INSTALL_TESTS"
TEST_APP_ID = "{2E8F3B61-7C1D-4E0A-9B5F-3A6D2C9E8F14}"
REAL_APP_ID = "{6C403DAF-DDED-42EC-B29B-A9C36C56C4F2}"
TEST_APP_NAME = "Counter Install Test"
UNINSTALL_ROOT = "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall"
OLDER_VERSION = "0.9.0"
BUILD_SECONDS = 900
INSTALL_SECONDS = 300
UNINSTALL_SECONDS = 120
POLL_SECONDS = 0.5
SILENT = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"]
SYNCHRONIZE = 0x00100000
ISCC_PLACES = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles", "")) / "Inno Setup 6" / "ISCC.exe",
]
DIST_DIR = tu.REPO_DIR / "dist"
BUILD_DIR = tu.REPO_DIR / "build"
SCRIPT = tu.APP_DIR / "installer" / "Counter.iss"
INSTALLERS = {}


def installTestsEnabled():
    ret = os.environ.get(INSTALL_TESTS_VAR) == "1"
    return ret


def counterRunning():
    handle = ctypes.windll.kernel32.OpenMutexW(SYNCHRONIZE, False, mn.RUNNING_MUTEX)
    if handle:
        ctypes.windll.kernel32.CloseHandle(handle)
    ret = bool(handle)
    return ret


def isccPath():
    found = list(filter(lambda x: x.exists(), ISCC_PLACES))
    ret = found[0] if found else None
    return ret


def uninstallKeys():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_ROOT) as key:
        count = winreg.QueryInfoKey(key)[0]
        ret = sorted(map(lambda x: winreg.EnumKey(key, x), range(count)))
    return ret


def uninstallValues(appId):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, f"{UNINSTALL_ROOT}\\{appId}_is1") as key:
            count = winreg.QueryInfoKey(key)[1]
            ret = dict(map(lambda x: winreg.EnumValue(key, x)[:2], range(count)))
    except FileNotFoundError:
        ret = None
    return ret


def snapshot(folder):
    # Names, sizes and times of every file: read only, so the check itself never changes the user's files.
    folder = Path(folder)
    if not folder.exists():
        return {}
    files = filter(lambda x: x.is_file(), folder.rglob("*"))
    ret = dict(map(lambda x: (str(x.relative_to(folder)), (x.stat().st_size, x.stat().st_mtime_ns)), files))
    return ret


def realShortcuts():
    places = [Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs", Path(os.environ["USERPROFILE"]) / "Desktop"]
    ret = dict(map(lambda x: (str(x), shortcutsIn(x)), filter(lambda x: x.exists(), places)))
    return ret


def shortcutsIn(folder):
    ret = sorted(map(lambda x: x.name, filter(lambda x: x.name.startswith("Counter"), folder.glob("*.lnk"))))
    return ret


def fileVersion(path):
    import pefile
    pe = pefile.PE(str(path), fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
    info = pe.VS_FIXEDFILEINFO[0]
    ret = f"{info.FileVersionMS >> 16}.{info.FileVersionMS & 0xFFFF}.{info.FileVersionLS >> 16}"
    pe.close()
    return ret


def compileInstaller(version, outputDir):
    args = [str(isccPath()), "/Q", "/DTestInstall", f"/DAppVersion={version}", f"/DAppDir={DIST_DIR / 'Counter'}", f"/DOutputDir={outputDir}", f"/DLicencePage={BUILD_DIR / 'LicencePage.txt'}", str(SCRIPT)]
    subprocess.run(args, check=True, timeout=BUILD_SECONDS, capture_output=True)
    ret = Path(outputDir) / f"Counter-Setup-{version}.exe"
    return ret


def runInstaller(installer, folder, *extra):
    # Setup stops if it can't create its log, so the log goes in a folder that exists: the test's installers folder.
    log = INSTALLERS["folder"] / f"setup-{time.monotonic_ns()}.log"
    result = subprocess.run([str(installer), *SILENT, f"/DIR={folder}", f"/LOG={log}", *extra], timeout=INSTALL_SECONDS)
    ret = result.returncode
    return ret


def waitUntil(check, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(POLL_SECONDS)
    return False


def removeFolder(folder):
    # The uninstaller's copy of itself can hold the folder for a moment after it ends.
    waitUntil(lambda: shutil.rmtree(folder, ignore_errors=True) or not Path(folder).exists(), UNINSTALL_SECONDS)


def setUpModule():
    if not installTestsEnabled():
        return
    if counterRunning():
        raise unittest.SkipTest("Counter is running; close it to run the install test")
    if isccPath() is None:
        raise unittest.SkipTest("Inno Setup 6 isn't installed; Build.bat says how to install it")
    INSTALLERS["userFiles"] = snapshot(Path(os.environ["APPDATA"]) / "Counter")
    INSTALLERS["realEntry"] = uninstallValues(REAL_APP_ID)
    INSTALLERS["shortcuts"] = realShortcuts()
    result = subprocess.run(["cmd.exe", "/d", "/c", str(tu.REPO_DIR / "Build.bat")], cwd=tu.REPO_DIR, timeout=BUILD_SECONDS, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Build.bat failed:\n{result.stdout[-3000:]}\n{result.stderr[-3000:]}")
    outputDir = Path(tempfile.mkdtemp(prefix="CounterInstallers-"))
    INSTALLERS["folder"] = outputDir
    INSTALLERS["current"] = compileInstaller(mn.VERSION, outputDir)
    INSTALLERS["older"] = compileInstaller(OLDER_VERSION, outputDir)


def tearDownModule():
    if "folder" in INSTALLERS:
        shutil.rmtree(INSTALLERS["folder"], ignore_errors=True)


@unittest.skipUnless(installTestsEnabled(), f"builds and installs; set {INSTALL_TESTS_VAR}=1 or use RunTests.bat install")
class TestInstaller(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="CounterInstallTest-"))
        self.addCleanup(removeFolder, self.root)
        self.addCleanup(self.uninstallLeftovers)

    def uninstallLeftovers(self):
        values = uninstallValues(TEST_APP_ID)
        if values is not None:
            subprocess.run([values["UninstallString"].strip('"'), *SILENT], timeout=UNINSTALL_SECONDS)
            waitUntil(lambda: uninstallValues(TEST_APP_ID) is None, UNINSTALL_SECONDS)

    def assertUserFilesUntouched(self):
        self.assertEqual(snapshot(Path(os.environ["APPDATA"]) / "Counter"), INSTALLERS["userFiles"])
        self.assertEqual(uninstallValues(REAL_APP_ID), INSTALLERS["realEntry"])
        self.assertEqual(realShortcuts(), INSTALLERS["shortcuts"])

    def assertProgramFiles(self, folder):
        for name in ["Counter.exe", "_internal", "Install.html", "Pinning.html", "licenses/README.txt", "licenses/Counter.txt", "licenses/Counter-NOTICE.txt", "_internal/Strings.json", "_internal/ui/index.html", "_internal/docs/UserGuide.md"]:
            self.assertTrue((folder / name).exists(), name)
        # #54: no Microsoft WebView2 installer, and no Microsoft terms for one.
        self.assertEqual(list(folder.rglob("MicrosoftEdgeWebview2Setup*")), [])
        self.assertFalse((folder / "licenses" / "WebView2.txt").exists())
        self.assertEqual(fileVersion(folder / "Counter.exe"), mn.VERSION)

    def testOnThisComputer(self):
        folder = self.root / "Programs" / "Counter"
        self.assertEqual(runInstaller(INSTALLERS["current"], folder, "/TASKS="), 0)
        self.assertProgramFiles(folder)
        self.assertTrue((folder / f"{TEST_APP_NAME}.lnk").exists())
        self.assertFalse((folder / ut.USB_MARKER).exists())
        self.assertTrue((folder / "unins000.exe").exists())
        entry = uninstallValues(TEST_APP_ID)
        self.assertEqual(entry["DisplayName"], TEST_APP_NAME)
        self.assertEqual(entry["DisplayVersion"], mn.VERSION)
        self.assertEqual(entry["Publisher"], "SAV Innovations, Inc.")
        self.assertEqual(Path(entry["InstallLocation"]), folder)
        self.assertUserFilesUntouched()

        # Updating: over the old version, in the same folder. Files of the old version's program don't linger.
        stale = folder / "_internal" / "left-by-an-older-version.pyd"
        stale.write_bytes(b"dummy")
        self.assertEqual(runInstaller(INSTALLERS["current"], folder, "/TASKS="), 0)
        self.assertFalse(stale.exists())
        self.assertProgramFiles(folder)

        # An older version over a newer one warns first; with no one to answer, a silent install stops.
        self.assertNotEqual(runInstaller(INSTALLERS["older"], folder), 0)
        self.assertEqual(fileVersion(folder / "Counter.exe"), mn.VERSION)
        self.assertEqual(uninstallValues(TEST_APP_ID)["DisplayVersion"], mn.VERSION)

        # Uninstalling removes the program only. The uninstaller hands over to a copy of itself, so the test waits for it.
        subprocess.run([str(folder / "unins000.exe"), *SILENT], timeout=UNINSTALL_SECONDS)
        self.assertTrue(waitUntil(lambda: uninstallValues(TEST_APP_ID) is None and not (folder / "Counter.exe").exists(), UNINSTALL_SECONDS))
        self.assertFalse((folder / "_internal").exists())
        self.assertUserFilesUntouched()

    def testOnAUsbDrive(self):
        folder = self.root / "drive" / "Counter"
        keysBefore = uninstallKeys()
        self.assertEqual(runInstaller(INSTALLERS["current"], folder, "/INSTALLTO=usb"), 0)
        self.assertProgramFiles(folder)
        self.assertTrue((folder / ut.USB_MARKER).exists())
        self.assertFalse((folder / "unins000.exe").exists())
        self.assertEqual(list(folder.glob("*.lnk")), [])
        self.assertEqual(uninstallKeys(), keysBefore)
        self.assertIsNone(uninstallValues(TEST_APP_ID))
        self.assertUserFilesUntouched()

        # The user's files on the drive, as Counter would have written them.
        data = folder / ut.USB_DATA_FOLDER
        (data / "profiles").mkdir(parents=True)
        (data / "settings.json").write_text('{"format": 3, "operator": "Dummy Operator"}', encoding="utf-8")
        (data / "profiles" / "Dummy-Lab.json").write_text('{"format": 6, "name": "Dummy Lab"}', encoding="utf-8")
        (data / "journal.jsonl").write_text('{"op": "count", "column": "normal"}\n', encoding="utf-8")
        before = snapshot(data)

        # Updating: the newer installer, the same folder on the drive.
        self.assertEqual(runInstaller(INSTALLERS["current"], folder, "/INSTALLTO=usb"), 0)
        self.assertEqual(snapshot(data), before)
        self.assertTrue((folder / ut.USB_MARKER).exists())
        self.assertProgramFiles(folder)
        self.assertEqual(uninstallKeys(), keysBefore)

        # Removing: deleting the folder is all there is.
        shutil.rmtree(folder)
        self.assertEqual(uninstallKeys(), keysBefore)
        self.assertUserFilesUntouched()


if __name__ == "__main__":
    unittest.main()
