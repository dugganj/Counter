# SPDX-FileCopyrightText: 2026 Tetra Soft
# SPDX-License-Identifier: Apache-2.0
import json
import unittest
from unittest import mock
from pathlib import Path

import TestUtils as tu

tu.addAppToPath()

import Engine as en
import KeyMap as km
import main as mn
import Settings as st
import Sharing as sh
import Utils as ut
import ApiHelpers as ah
from ApiHelpers import newApi

STEP_ONE_KEYS = {"normal": "KeyA", "freeHead": "KeyS", "abnormalHead": "KeyD", "dmr": "KeyF", "proximal": "KeyT", "distal": "KeyG", "tailDefect": "KeyV", "midpiece": "KeyE", "tailCoil": "KeyR"}
FRENCH = {"KeyQ": "a", "KeyA": "q", "KeyW": "z", "KeyZ": "w"}


def keysOf(profile, action):
    ret = km.bindingsOf(profile["keyMap"], action)
    return ret


def writeProfile(dataDir, name, data):
    folder = dataDir / st.PROFILES_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_text(json.dumps(data), encoding="utf-8")
    return path


def validProfile(name):
    ret = {"format": 1, "name": name, "hand": "left", "target": 50, "keyMap": {"counting": {"normal": [{"code": "KeyQ"}]}}}
    return ret


def labelsOf(view, action):
    found = list(filter(lambda x: x["id"] == action, view["actions"]))[0]
    ret = list(map(lambda x: x["label"], found["keys"]))
    return ret


class TestExampleProfiles(unittest.TestCase):
    def setUp(self):
        self.store = st.ProfileStore(tu.newDataDir())

    def testThreeExamplesInOrder(self):
        self.assertEqual(list(map(lambda x: (x["id"], x["name"], x["example"]), self.store.all())), [("leftHand", "Left hand", True), ("rightHand", "Right hand", True), ("twoHanded", "Two-handed", True)])
        self.assertEqual(list(map(lambda x: x["hand"], self.store.all())), ["left", "right", "both"])
        self.assertEqual(list(map(lambda x: x["target"], self.store.all())), [en.DEFAULT_TARGET] * 3)

    def testLeftHandHasTheKeysOfStepsOneAndTwo(self):
        profile = self.store.get("leftHand")
        for category, code in STEP_ONE_KEYS.items():
            self.assertEqual(keysOf(profile, category), [{"code": code}], category)
        commands = {
            "undo": [{"code": "KeyZ", "ctrl": "either"}],
            "redo": [{"code": "KeyZ", "ctrl": "either", "shift": "either"}],
            "finish": [{"code": "Space", "ctrl": "either"}],
            "save": [{"code": "KeyS", "ctrl": "either"}],
            "pause": [{"code": "Escape"}],
            "clear": [{"code": "Backspace", "ctrl": "either", "shift": "either"}],
            "switchProfile": [{"code": "KeyP", "ctrl": "either"}],
            "zoomReset": [{"code": "Digit0", "ctrl": "either"}, {"code": "Numpad0", "ctrl": "either"}],
            # Step 9 gives Help F1, the Windows standard (S9.4).
            "help": [{"code": "F1"}],
        }
        for command, keys in commands.items():
            self.assertEqual(keysOf(profile, command), keys, command)

    def testRightHand(self):
        profile = self.store.get("rightHand")
        counting = {"normal": "KeyJ", "freeHead": "KeyK", "abnormalHead": "KeyL", "dmr": "Semicolon", "distal": "KeyH", "proximal": "KeyY", "midpiece": "KeyI", "tailCoil": "KeyU", "tailDefect": "KeyM"}
        for category, code in counting.items():
            self.assertEqual(keysOf(profile, category), [{"code": code}], category)
        self.assertEqual(keysOf(profile, "undo"), [{"code": "Backspace"}])
        self.assertEqual(keysOf(profile, "finish"), [{"code": "Enter"}])
        self.assertEqual(keysOf(profile, "save"), [{"code": "KeyS", "ctrl": "right"}])
        self.assertEqual(keysOf(profile, "pause"), [{"code": "Space", "ctrl": "right"}])
        for command in ["redo", "clear", "switchProfile", "zoomReset"]:
            self.assertEqual(keysOf(profile, command), [], command)
        # Step 9 gives Help F1 in every example profile (S9.4).
        self.assertEqual(keysOf(profile, "help"), [{"code": "F1"}])

    def testTwoHanded(self):
        profile = self.store.get("twoHanded")
        for category, code in STEP_ONE_KEYS.items():
            self.assertEqual(keysOf(profile, category), [{"code": code}], category)
        self.assertEqual(keysOf(profile, "undo"), [{"code": "Backspace"}])
        self.assertEqual(keysOf(profile, "finish"), [{"code": "Enter"}])
        self.assertEqual(keysOf(profile, "pause"), [{"code": "Escape"}])
        for command in ["redo", "save", "clear", "switchProfile", "zoomReset"]:
            self.assertEqual(keysOf(profile, command), [], command)
        self.assertEqual(keysOf(profile, "help"), [{"code": "F1"}])

    def testExamplesCantBeChanged(self):
        for profileId in ["leftHand", "rightHand", "twoHanded"]:
            with self.assertRaisesRegex(ValueError, "example"):
                self.store.update(profileId, target=5)
            with self.assertRaisesRegex(ValueError, "example"):
                self.store.rename(profileId, "Mine")
            with self.assertRaisesRegex(ValueError, "example"):
                self.store.delete(profileId)
        self.assertEqual(list(self.store.folder.iterdir()), [])


class TestUserProfiles(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()
        self.store = st.ProfileStore(self.dataDir)

    def testCopyMakesAFile(self):
        profile = self.store.copy("rightHand", "My right")
        self.assertEqual(profile["id"], "profile-1")
        path = self.dataDir / "profiles" / "My right.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual((data["format"], data["id"], data["name"], data["hand"], data["target"]), (st.PROFILE_FORMAT, "profile-1", "My right", "right", 100))
        self.assertEqual(data["keyMap"]["commands"]["save"], [{"code": "KeyS", "ctrl": "right"}])
        again = st.ProfileStore(self.dataDir)
        self.assertEqual(again.get("profile-1")["name"], "My right")
        self.assertEqual(again.get("profile-1")["keyMap"], self.store.get("rightHand")["keyMap"])

    def testCopyOfACopy(self):
        self.store.copy("leftHand", "First")
        second = self.store.copy("profile-1", "Second")
        self.assertEqual(second["id"], "profile-2")
        self.assertEqual(list(map(lambda x: x["name"], self.store.all())), ["Left hand", "Right hand", "Two-handed", "First", "Second"])

    def testNamesAreCleaned(self):
        profile = self.store.copy("leftHand", "  My​   keys\t")
        self.assertEqual(profile["name"], "My keys")

    def testNamesMustBeUniqueAndNotEmpty(self):
        self.store.copy("leftHand", "Mine")
        for name, kind in [("", "nameEmpty"), ("   ", "nameEmpty"), ("mine", "nameTaken"), ("LEFT  HAND", "nameTaken"), ("Two-handed", "nameTaken")]:
            with self.assertRaises(st.NameProblem) as caught:
                self.store.copy("leftHand", name)
            self.assertEqual(caught.exception.kind, kind, name)

    def testRename(self):
        self.store.copy("leftHand", "Mine")
        self.store.copy("leftHand", "Other")
        self.assertEqual(self.store.rename("profile-1", " Mine  now ")["name"], "Mine now")
        self.assertEqual(self.store.rename("profile-1", "mine NOW")["name"], "mine NOW")
        with self.assertRaises(st.NameProblem):
            self.store.rename("profile-1", "other")
        self.assertEqual(st.ProfileStore(self.dataDir).get("profile-1")["name"], "mine NOW")
        self.assertEqual(sorted(map(lambda x: x.name, self.store.folder.iterdir())), ["Other.json", "mine NOW.json"])

    def testDelete(self):
        self.store.copy("leftHand", "Mine")
        self.store.delete("profile-1")
        self.assertFalse(self.store.has("profile-1"))
        self.assertEqual(list((self.dataDir / "profiles").iterdir()), [])

    def testEditsAreSavedSafely(self):
        self.store.copy("leftHand", "Mine")
        keyMap, removed = km.assignKey(self.store.get("profile-1")["keyMap"], "normal", {"code": "Numpad1"}, "replace")
        self.store.update("profile-1", keyMap=keyMap, hand="both", target=250)
        again = st.ProfileStore(self.dataDir).get("profile-1")
        self.assertEqual((keysOf(again, "normal"), again["hand"], again["target"]), ([{"code": "Numpad1"}], "both", 250))
        self.assertEqual(list(map(lambda x: x.name, (self.dataDir / "profiles").iterdir())), ["Mine.json"])

    def testUnknownFieldsAreKept(self):
        data = {**validProfile("Later"), "calculatedColumns": [{"name": "Sum"}], "metadata": {"fields": []}}
        writeProfile(self.dataDir, "profile-1.json", data)
        store = st.ProfileStore(self.dataDir)
        store.rename("profile-1", "Later still")
        saved = json.loads((self.dataDir / "profiles" / "Later still.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["calculatedColumns"], [{"name": "Sum"}])
        self.assertEqual(saved["metadata"], {"fields": []})
        self.assertEqual(saved["name"], "Later still")


class TestUnreadableProfiles(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()

    def loadWith(self, name, data):
        path = writeProfile(self.dataDir, name, data)
        before = path.read_bytes()
        store = st.ProfileStore(self.dataDir)
        ret = (store, path, before)
        return ret

    def testBrokenJsonIsReportedAndLeftAlone(self):
        store, path, before = self.loadWith("profile-1.json", '{"format": 1, "name": "Bro')
        self.assertEqual(len(store.problems), 1)
        self.assertEqual(store.problems[0]["kind"], "profileUnreadable")
        self.assertEqual(store.problems[0]["file"], str(path))
        self.assertFalse(store.has("profile-1"))
        made = store.copy("leftHand", "New")
        self.assertEqual(made["id"], "profile-2")
        self.assertEqual(path.read_bytes(), before)

    def testBadContentIsReported(self):
        cases = [
            ("profile-1.json", {**validProfile("Twice"), "keyMap": {"counting": {"normal": [{"code": "KeyQ"}], "dmr": [{"code": "KeyQ"}]}}}, "already used"),
            ("profile-2.json", {**validProfile("Alt Tab"), "keyMap": {"commands": {"undo": [{"code": "Tab", "alt": "either"}]}}}, "can't be used"),
            ("profile-3.json", {**validProfile("Future"), "format": 99}, "newer"),
            ("profile-4.json", {**validProfile("No hand"), "hand": "middle"}, "hand"),
            ("profile-5.json", {**validProfile("Bad target"), "target": 0}, "target"),
            ("profile-6.json", validProfile("left hand"), "already called"),
            ("leftHand.json", validProfile("Copy of the example"), "example"),
            ("profile-7.json", [1, 2], "object"),
        ]
        for name, data, detail in cases:
            writeProfile(self.dataDir, name, data)
        store = st.ProfileStore(self.dataDir)
        found = dict(map(lambda x: (x["file"].split("\\")[-1], x["detail"]), store.problems))
        for name, data, detail in cases:
            self.assertIn(detail, found[name], name)
        self.assertEqual(list(map(lambda x: x["id"], store.all())), ["leftHand", "rightHand", "twoHanded"])

    def testReportedAtStartUp(self):
        writeProfile(self.dataDir, "profile-1.json", "not json")
        api = newApi(self.dataDir)
        notices = api.init()["notices"]
        self.assertEqual(list(map(lambda x: x["kind"], notices)), ["profileUnreadable"])


def fileNames(store):
    ret = sorted(map(lambda x: x.name, store.folder.iterdir()))
    return ret


class TestProfileFileNames(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()
        self.store = st.ProfileStore(self.dataDir)

    def testFileStem(self):
        cases = [
            ("Walk Lab", "Walk Lab"),
            ("Lab 2: left", "Lab 2_ left"),
            ('a/b\c?d*e"f<g>h|i', "a_b_c_d_e_f_g_h_i"),
            ("CON", "CON_"),
            ("nul.left", "nul_.left"),
            ("Com1", "Com1_"),
            ("Console", "Console"),
            ("Dots...", "Dots"),
            ("...", "_"),
            ("x" * 150, "x" * 100),
        ]
        for name, stem in cases:
            self.assertEqual(st.fileStem(name), stem, name)

    def testRenameMovesTheFile(self):
        self.store.copy("leftHand", "Walk Lab")
        self.store.rename("profile-1", "Walk Lab 2")
        self.assertEqual(fileNames(self.store), ["Walk Lab 2.json"])
        again = st.ProfileStore(self.dataDir)
        self.assertEqual(again.get("profile-1")["name"], "Walk Lab 2")

    def testNamesThatMakeTheSameFileName(self):
        self.store.copy("leftHand", "Lab: one")
        self.store.copy("leftHand", "Lab? one")
        self.store.copy("leftHand", "Lab* one")
        self.assertEqual(fileNames(self.store), ["Lab_ one (2).json", "Lab_ one (3).json", "Lab_ one.json"])
        again = st.ProfileStore(self.dataDir)
        self.assertEqual(list(map(lambda x: x["name"], again.all()))[3:], ["Lab* one", "Lab: one", "Lab? one"])
        self.assertEqual(fileNames(again), ["Lab_ one (2).json", "Lab_ one (3).json", "Lab_ one.json"])
        self.assertEqual(again.problems, [])

    def testAnUnreadableFileIsNeverOverwritten(self):
        path = writeProfile(self.dataDir, "Mine.json", "not json")
        store = st.ProfileStore(self.dataDir)
        store.copy("leftHand", "Mine")
        self.assertEqual(path.read_text(encoding="utf-8"), "not json")
        self.assertEqual(fileNames(store), ["Mine (2).json", "Mine.json"])

    def testStepThreeFilesAreRenamedAndKeepTheirId(self):
        writeProfile(self.dataDir, "profile-4.json", validProfile("Old lab"))
        st.saveSettings(self.dataDir, {**st.DEFAULT_SETTINGS, "profile": "profile-4"})
        api = newApi(self.dataDir)
        self.assertEqual(api.init()["profileState"]["activeId"], "profile-4")
        self.assertEqual(fileNames(api._profiles), ["Old lab.json"])
        saved = json.loads((api._profiles.folder / "Old lab.json").read_text(encoding="utf-8"))
        self.assertEqual((saved["id"], saved["format"]), ("profile-4", st.PROFILE_FORMAT))
        self.assertEqual(api._profiles.copy("leftHand", "Next")["id"], "profile-5")

    def testTheSameIdTwiceIsReported(self):
        writeProfile(self.dataDir, "A.json", {**validProfile("A"), "id": "profile-1"})
        writeProfile(self.dataDir, "B.json", {**validProfile("B"), "id": "profile-1"})
        store = st.ProfileStore(self.dataDir)
        self.assertEqual(len(store.problems), 1)
        self.assertIn("same id", store.problems[0]["detail"])
        self.assertEqual(fileNames(store), ["A.json", "B.json"])

    def testDeleteRemovesTheNamedFile(self):
        self.store.copy("leftHand", "Keep")
        self.store.copy("leftHand", "Gone")
        self.store.delete("profile-2")
        self.assertEqual(fileNames(self.store), ["Keep.json"])


def stepFourProfile(name, counting, calculated):
    ret = {
        "format": 2,
        "id": "profile-1",
        "name": name,
        "hand": "left",
        "target": 50,
        "columns": {"counting": counting, "calculated": calculated, "target": "sum"},
        "keyMap": {"counting": {"col1": [{"code": "KeyQ"}], "col2": [{"code": "KeyW"}]}},
    }
    return ret


class TestNamesCounterNowKeeps(unittest.TestCase):
    # Issue #10: a step 4 profile with a column called SessionID or RecordID couldn't be read from step 5 on.
    def setUp(self):
        self.dataDir = tu.newDataDir()
        counting = [{"id": "col1", "name": "RecordID"}, {"id": "col2", "name": "Vacuole"}, {"id": "col3", "name": "RecordID (profile)"}]
        calculated = [{"id": "sum", "name": "sessionid", "type": "sum", "inputs": "all"}]
        self.path = writeProfile(self.dataDir, "Old lab.json", stepFourProfile("Old lab", counting, calculated))

    def testTheProfileIsReadAndTheColumnsRenamed(self):
        store = st.ProfileStore(self.dataDir)
        profile = store.get("profile-1")
        names = list(map(lambda x: x["name"], [*profile["columns"]["counting"], *profile["columns"]["calculated"]]))
        self.assertEqual(names, ["RecordID (profile 2)", "Vacuole", "RecordID (profile)", "sessionid (profile)"])
        self.assertEqual(km.bindingsOf(profile["keyMap"], "col1"), [{"code": "KeyQ"}])
        self.assertEqual(profile["columns"]["target"], "sum")

    def testTheUserIsTold(self):
        store = st.ProfileStore(self.dataDir)
        self.assertEqual(store.problems, [
            {"kind": "columnRenamed", "profile": "Old lab", "old": "RecordID", "new": "RecordID (profile 2)"},
            {"kind": "columnRenamed", "profile": "Old lab", "old": "sessionid", "new": "sessionid (profile)"},
        ])

    def testTheWindowShowsIt(self):
        notices = newApi(self.dataDir).init()["notices"]
        self.assertIn({"kind": "columnRenamed", "profile": "Old lab", "old": "RecordID", "new": "RecordID (profile 2)"}, notices)

    def testTheRenameIsSavedSoItIsToldOnce(self):
        st.ProfileStore(self.dataDir)
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(saved["format"], st.PROFILE_FORMAT)
        again = st.ProfileStore(self.dataDir)
        self.assertEqual(again.problems, [])
        self.assertEqual(again.get("profile-1")["columns"]["counting"][0]["name"], "RecordID (profile 2)")

    def testANewProfileStillCantUseTheNames(self):
        counting = [{"id": "col1", "name": "RecordID"}]
        data = {**stepFourProfile("New lab", counting, []), "format": 3}
        data["columns"]["target"] = None
        writeProfile(self.dataDir, "New lab.json", {**data, "id": "profile-2"})
        store = st.ProfileStore(self.dataDir)
        unreadable = list(filter(lambda x: x["kind"] == "profileUnreadable", store.problems))
        self.assertEqual(list(map(lambda x: Path(x["file"]).name, unreadable)), ["New lab.json"])


STEP_FOUR_DATA = "Timestamp,AnimalID,Run #,Normal,RecordID,Total,Target\r\n2026-01-01 10:00:00,A1,1,3,4,7,100\r\n"


class TestAStepFourFileFollowsTheRename(unittest.TestCase):
    # Issue #21: a step 4 data file's RecordID column held counts. It follows the profile's rename (#10) instead of being read as Counter's IDs.
    def setUp(self):
        self.dataDir = tu.newDataDir()
        counting = [{"id": "col1", "name": "Normal"}, {"id": "col2", "name": "RecordID"}]
        calculated = [{"id": "sum", "name": "Total", "type": "sum", "inputs": "all"}]
        self.profilePath = writeProfile(self.dataDir, "Old lab.json", stepFourProfile("Old lab", counting, calculated))
        self.csvPath = self.dataDir / "old.csv"
        self.csvPath.write_text(STEP_FOUR_DATA, encoding="utf-8-sig", newline="")

    def openWithOldLab(self):
        api = newApi(self.dataDir)
        self.addCleanup(api._journal.close)
        self.addCleanup(api._cancelTimer)
        api.switchProfile("profile-1")
        api._askOpenPath = lambda: str(self.csvPath)
        state = api.openFile(True)
        if state.get("metaMissing"):
            state = api.continueOpen()
        ret = (api, state)
        return ret

    def testTheCountsStayCounts(self):
        api, state = self.openWithOldLab()
        self.assertTrue(state["opened"])
        record = api._session.records.iloc[0]
        self.assertEqual(record["RecordID (profile)"], 4)
        self.assertNotEqual(record["RecordID"], "4")
        self.assertIn({"old": "RecordID", "new": "RecordID (profile)"}, state["columnsNotice"]["renamed"])

    def testTheProfileRemembersTheRename(self):
        st.ProfileStore(self.dataDir)
        saved = json.loads(self.profilePath.read_text(encoding="utf-8"))
        self.assertEqual(saved["format"], st.PROFILE_FORMAT)
        self.assertEqual(saved["renamedFrom"], {"col2": "RecordID"})
        st.ProfileStore(self.dataDir)
        api, state = self.openWithOldLab()
        self.assertEqual(api._session.records.iloc[0]["RecordID (profile)"], 4)

    def testAFormatFiveProfileIsStillRead(self):
        counting = [{"id": "col1", "name": "Normal"}, {"id": "col2", "name": "Vacuole"}]
        data = {**stepFourProfile("Step seven lab", counting, []), "format": 5, "id": "profile-2"}
        data["columns"]["target"] = None
        writeProfile(self.dataDir, "Step seven lab.json", data)
        store = st.ProfileStore(self.dataDir)
        self.assertEqual(list(filter(lambda x: x.get("profile") == "Step seven lab" or "Step seven" in str(x.get("file", "")), store.problems)), [])
        self.assertEqual(store.get("profile-2")["renamedFrom"], {})

    def testAFileWithMetadataIsLeftAlone(self):
        api, state = self.openWithOldLab()
        api.newFile()
        reopened = newApi(self.dataDir)
        self.addCleanup(reopened._journal.close)
        reopened.switchProfile("profile-1")
        state = ah.openIn(reopened, self.csvPath)
        self.assertNotIn("renamed", state["columnsNotice"] or {})


class TestFilesCounterCantRead(unittest.TestCase):
    # Issue #28: a profile or issued section Counter can't read must not lose its ID or name to a new one, nor be written over by an import.
    def setUp(self):
        self.dataDir = tu.newDataDir()
        counting = [{"id": "col1", "name": "Normal"}]
        data = {**stepFourProfile("Mine", counting, []), "format": 99, "id": "profile-1"}
        writeProfile(self.dataDir, "Mine.json", data)

    def testANewProfileDoesntTakeItsId(self):
        store = st.ProfileStore(self.dataDir)
        self.assertNotEqual(store.nextId(), "profile-1")

    def testNorItsName(self):
        store = st.ProfileStore(self.dataDir)
        with self.assertRaises(st.NameProblem):
            store.cleanName("mine")

    def testAnImportDoesntWriteOverAnUnreadableIssuedSection(self):
        folder = self.dataDir / st.PROFILES_FOLDER / "issued"
        folder.mkdir(parents=True, exist_ok=True)
        issuedPath = folder / "abc-123.json"
        issuedPath.write_text(json.dumps({"format": 99, "id": "abc-123", "section": "counting", "version": 2}), encoding="utf-8")
        before = issuedPath.read_bytes()
        store = st.ProfileStore(self.dataDir)
        data = {"sections": {"counting": {"issued": {"id": "abc-123", "version": 1, "source": "Central Lab QC"}, "content": []}}}
        with self.assertRaises(sh.ImportProblem) as caught:
            sh.sectionsToImport(store, data, ["counting"])
        self.assertEqual(caught.exception.kind, "issuedUnreadable")
        self.assertEqual(issuedPath.read_bytes(), before)


class TestARenameThatCantBeSaved(unittest.TestCase):
    # Issue #29: a failed save during a rename left two files with one ID.
    def setUp(self):
        self.dataDir = tu.newDataDir()
        counting = [{"id": "col1", "name": "Normal"}, {"id": "col2", "name": "Vacuole"}]
        data = {**stepFourProfile("Lab", counting, []), "format": 5, "id": "profile-1"}
        data["columns"]["target"] = None
        writeProfile(self.dataDir, "Lab.json", data)
        self.store = st.ProfileStore(self.dataDir)
        self.folder = self.dataDir / st.PROFILES_FOLDER

    def files(self):
        ret = sorted(map(lambda x: x.name, self.folder.glob("*.json")))
        return ret

    def testAFailedSaveLeavesTheOldFileAlone(self):
        with mock.patch.object(st.ut, "saveJson", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(OSError):
                self.store.rename("profile-1", "Lab B")
        self.assertEqual(self.files(), ["Lab.json"])
        self.assertEqual(self.store.get("profile-1")["name"], "Lab")
        self.store.update("profile-1", target=60)
        self.assertEqual(self.files(), ["Lab.json"])

    def testTheOldFileThatCantBeRemovedIsRolledBack(self):
        realUnlink = Path.unlink

        def unlink(path, *args, **kwargs):
            if path.name == "Lab.json":
                raise PermissionError(13, "Access is denied")
            return realUnlink(path, *args, **kwargs)

        with mock.patch.object(Path, "unlink", unlink):
            with self.assertRaises(OSError):
                self.store.rename("profile-1", "Lab B")
        self.assertEqual(self.files(), ["Lab.json"])
        self.assertEqual(self.store.get("profile-1")["name"], "Lab")


class TestTheRememberedProfileStays(unittest.TestCase):
    # Issue #37: a profile that can't be loaded today (not synced yet, newer format) stays the remembered choice.
    def setUp(self):
        self.dataDir = tu.newDataDir()
        counting = [{"id": "col1", "name": "Normal"}, {"id": "col2", "name": "Vacuole"}]
        writeProfile(self.dataDir, "Mine.json", {**stepFourProfile("Mine", counting, []), "format": 99, "id": "profile-1"})
        st.saveSettings(self.dataDir, {**st.loadSettings(self.dataDir, "x")[0], "profile": "profile-1"})

    def saved(self):
        ret = json.loads((self.dataDir / st.SETTINGS_NAME).read_text(encoding="utf-8"))["profile"]
        return ret

    def testAnotherSettingDoesntReplaceIt(self):
        api = newApi(self.dataDir)
        self.assertEqual(api._settings["profile"], st.DEFAULT_PROFILE)
        api.setSound(False)
        self.assertEqual(self.saved(), "profile-1")

    def testChoosingAProfileDoes(self):
        api = newApi(self.dataDir)
        other = api.copyProfile("leftHand", "Other")["profileState"]["editId"]
        api.switchProfile(other)
        self.assertEqual(self.saved(), other)


class TestTheTargetBox(unittest.TestCase):
    # Issue #3 (D8.2): the main window's Target box changes the profile's saved target.
    def setUp(self):
        self.dataDir = tu.newDataDir()

    def testItIsSavedInTheProfile(self):
        api = newApi(self.dataDir)
        mine = api.copyProfile("leftHand", "Mine")["profileState"]["editId"]
        api.switchProfile(mine)
        state = api.setTarget("250")
        self.assertEqual(state["target"], 250)
        self.assertNotIn("targetKept", state)
        self.assertEqual(st.ProfileStore(self.dataDir).get(mine)["target"], 250)

    def testAnExampleKeepsItForTheRunAndSaysSo(self):
        api = newApi(self.dataDir)
        state = api.setTarget("250")
        self.assertEqual(state["target"], 250)
        self.assertEqual(state["targetKept"], {"profile": "Left hand", "reason": "example"})
        self.assertEqual(st.ProfileStore(self.dataDir).get("leftHand")["target"], 100)


class TestColumnWidths(unittest.TestCase):
    # Issue #13 (D8.2): column widths are kept between runs, per profile and column, in the settings.
    def setUp(self):
        self.dataDir = tu.newDataDir()

    def testAWidthIsKeptAndSentToThePage(self):
        api = newApi(self.dataDir)
        state = api.setColumnWidth("normal", 120)
        self.assertEqual(state["columnWidths"], {"normal": 120})
        again = newApi(self.dataDir)
        self.assertEqual(again._state()["columnWidths"], {"normal": 120})

    def testEachProfileKeepsItsOwn(self):
        api = newApi(self.dataDir)
        api.setColumnWidth("normal", 120)
        mine = api.copyProfile("leftHand", "Mine")["profileState"]["editId"]
        api.switchProfile(mine)
        self.assertEqual(api._state()["columnWidths"], {})

    def testFittingForgetsTheWidth(self):
        api = newApi(self.dataDir)
        api.setColumnWidth("normal", 120)
        self.assertEqual(api.setColumnWidth("normal", None)["columnWidths"], {})

    def testOnlySensibleWidths(self):
        api = newApi(self.dataDir)
        self.assertIn("error", api.setColumnWidth("normal", -5))
        self.assertIn("error", api.setColumnWidth("normal", "wide"))


class TestSettings(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()

    def testDefaultsWhenThereIsNoFile(self):
        settings, problem = st.loadSettings(self.dataDir, "stamp")
        # From step 10 the settings also keep the Save dialog's folder (format 3).
        self.assertEqual(settings, {"profile": "leftHand", "soundOn": True, "zoom": 1.0, "operator": "", "carried": {}, "widths": {}, "saveFolder": None})
        self.assertIsNone(problem)

    def testStepNineSettingsAreRead(self):
        (self.dataDir / "settings.json").write_text(json.dumps({"format": 2, "profile": "twoHanded", "soundOn": False, "zoom": 1.3, "operator": "Dummy Operator", "carried": {}, "widths": {}}), encoding="utf-8")
        settings, problem = st.loadSettings(self.dataDir, "stamp")
        self.assertIsNone(problem)
        self.assertEqual(settings["profile"], "twoHanded")
        self.assertIsNone(settings["saveFolder"])

    def testSavedAndRestored(self):
        st.saveSettings(self.dataDir, {"profile": "twoHanded", "soundOn": False, "zoom": 1.3, "operator": "Dummy Operator"})
        saved = json.loads((self.dataDir / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(saved, {"format": 3, "profile": "twoHanded", "soundOn": False, "zoom": 1.3, "operator": "Dummy Operator"})
        settings, problem = st.loadSettings(self.dataDir, "stamp")
        self.assertEqual(settings, {"profile": "twoHanded", "soundOn": False, "zoom": 1.3, "operator": "Dummy Operator", "carried": {}, "widths": {}, "saveFolder": None})
        self.assertIsNone(problem)

    def testUnreadableFileIsReportedAndSetAside(self):
        for text in ["{not json", '{"format": 1, "soundOn": "yes"}', '{"format": 1, "zoom": "big"}', "[]", '{"profile": "leftHand"}']:
            path = self.dataDir / "settings.json"
            path.write_text(text, encoding="utf-8")
            settings, problem = st.loadSettings(self.dataDir, "20261101-120000")
            self.assertEqual(settings, st.DEFAULT_SETTINGS, text)
            self.assertEqual(problem["kind"], "settingsUnreadable")
            aside = self.dataDir / "settings-unreadable-20261101-120000.json"
            self.assertEqual(problem["file"], str(aside))
            self.assertEqual(aside.read_text(encoding="utf-8"), text)
            self.assertFalse(path.exists())
            aside.unlink()

    def testMessageSaysWhyTheFileWasNotUsed(self):
        cases = [
            ('{"sound": true, "lastProfile": "left-hand"}', "wasn't written by Counter 3 or later"),
            ('{"format": "one"}', "its format number, 'one', isn't one Counter knows"),
            ('{"format": 0}', "its format number, 0, isn't one Counter knows"),
        ]
        for text, detail in cases:
            (self.dataDir / "settings.json").write_text(text, encoding="utf-8")
            settings, problem = st.loadSettings(self.dataDir, "20261101-120000")
            self.assertIn(detail, problem["detail"], text)
            self.assertNotIn("None", problem["detail"], text)
            (self.dataDir / "settings-unreadable-20261101-120000.json").unlink()

    def testANewerFileIsLeftUntouched(self):
        # Issue #43 (D8.9): a settings file from a newer Counter is refused and left as it is, not set aside.
        path = self.dataDir / "settings.json"
        text = '{"format": 99, "profile": "leftHand", "somethingNew": true}'
        path.write_text(text, encoding="utf-8")
        settings, problem = st.loadSettings(self.dataDir, "20261101-120000")
        self.assertEqual(settings, st.DEFAULT_SETTINGS)
        self.assertEqual(problem["kind"], "settingsNewer")
        self.assertEqual(path.read_text(encoding="utf-8"), text)
        self.assertEqual(list(self.dataDir.glob("settings-unreadable-*")), [])

    def testCounterDoesntWriteOverANewerFile(self):
        path = self.dataDir / "settings.json"
        text = '{"format": 99, "profile": "leftHand", "somethingNew": true}'
        path.write_text(text, encoding="utf-8")
        api = newApi(self.dataDir)
        self.assertIn("settingsNewer", list(map(lambda x: x["kind"], api.init()["notices"])))
        api.setSound(False)
        self.assertFalse(api._soundOn)
        self.assertEqual(path.read_text(encoding="utf-8"), text)

    def testFileWithByteOrderMarkIsRead(self):
        (self.dataDir / "settings.json").write_text('{"format": 1, "soundOn": false}', encoding="utf-8-sig")
        settings, problem = st.loadSettings(self.dataDir, "stamp")
        self.assertFalse(settings["soundOn"])
        self.assertIsNone(problem)

    def testSaveJsonLeavesNoTemporaryFile(self):
        ut.saveJson(self.dataDir / "x.json", {"a": [1, 2]})
        self.assertEqual(list(map(lambda x: x.name, self.dataDir.iterdir())), ["x.json"])


class TestProfilesThroughTheApp(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()
        self.api = newApi(self.dataDir)
        self.addCleanup(self.api._journal.close)

    def restart(self, **options):
        self.api._journal.close()
        self.api = mn.Api(dataDir=self.dataDir, **options)
        self.api._window = None

    def testFirstStartUsesLeftHand(self):
        state = self.api.init()["profileState"]
        self.assertEqual((state["activeId"], state["active"]["name"]), ("leftHand", "Left hand"))
        self.assertEqual(state["active"]["pressMap"]["KeyA:---"], "normal")

    def testSwitchingWithAnEmptyRecord(self):
        state = self.api.switchProfile("rightHand")
        self.assertTrue(state["switched"])
        self.assertEqual(state["profileState"]["activeId"], "rightHand")
        self.assertEqual(state["profileState"]["active"]["pressMap"]["KeyJ:---"], "normal")
        self.assertEqual(state["rareKeys"], [])
        self.restart()
        self.assertEqual(self.api.init()["profileState"]["activeId"], "rightHand")

    def testSwitchingIsBlockedMidRecord(self):
        self.api.count("normal")
        state = self.api.switchProfile("rightHand")
        self.assertFalse(state["switched"])
        self.assertTrue(state["switchBlocked"])
        self.assertEqual(state["profileState"]["activeId"], "leftHand")
        self.api.finishRecord()
        self.assertTrue(self.api.switchProfile("rightHand")["switched"])

    def testSwitchingTakesTheProfilesTarget(self):
        self.api.copyProfile("leftHand", "Fifty")
        self.api.setProfileTarget("profile-1", "50")
        state = self.api.switchProfile("profile-1")
        self.assertEqual((state["target"], state["current"]["target"]), (50, 50))
        self.assertEqual(self.api._journal.entries()[-2], {"op": "target", "time": self.api._journal.entries()[-2]["time"], "value": 50, "scope": "all"})
        state = self.api.switchProfile("leftHand")
        self.assertEqual(state["target"], 100)

    def testSwitchingToAProfileWithRareKeysWarns(self):
        self.api.copyProfile("leftHand", "Iso")
        self.api.assignKey("profile-1", "normal", {"code": "IntlBackslash"}, "add")
        self.api.setLayout({"IntlBackslash": "<"})
        self.assertEqual(self.api.switchProfile("profile-1")["rareKeys"], ["<"])

    def testTargetBoxChangesTheProfile(self):
        # Step 3's interim rule kept the Target box to the session; from step 8 it changes the profile's saved target (#3, D8.2).
        self.api.copyProfile("leftHand", "Mine")
        self.api.switchProfile("profile-1")
        self.api.setTarget("30")
        self.assertEqual(self.api._session.target, 30)
        self.assertEqual(self.api._profiles.get("profile-1")["target"], 30)
        self.restart()
        self.assertEqual(self.api._session.target, 30)

    def testProfileTargetInTheEditor(self):
        self.api.copyProfile("leftHand", "Mine")
        self.api.switchProfile("profile-1")
        self.assertFalse(self.api.setProfileTarget("profile-1", "zero")["profileTargetValid"])
        self.api.count("normal")
        state = self.api.setProfileTarget("profile-1", "40")
        self.assertTrue(state["profileTargetValid"])
        self.assertEqual((state["target"], state["current"]["target"]), (40, 100))
        self.api.finishRecord()
        self.assertEqual(self.api._session.current["Target"], 40)
        self.api.copyProfile("leftHand", "Other")
        self.api.setProfileTarget("profile-2", "7")
        self.assertEqual(self.api._session.target, 40)

    def testCopyRenameDeleteThroughTheApi(self):
        state = self.api.copyProfile("leftHand", "Mine")
        self.assertEqual(state["copied"], "Mine")
        self.assertEqual(state["profileState"]["editId"], "profile-1")
        self.assertEqual(self.api.copyProfile("leftHand", "MINE")["nameProblem"], "nameTaken")
        self.assertEqual(self.api.renameProfile("profile-1", "  ")["nameProblem"], "nameEmpty")
        self.assertEqual(self.api.renameProfile("profile-1", "Ours")["renamed"], "Ours")
        self.api.switchProfile("profile-1")
        self.assertTrue(self.api.deleteProfile("profile-1")["deleteBlocked"])
        self.api.switchProfile("leftHand")
        state = self.api.deleteProfile("profile-1")
        self.assertEqual(state["deleted"], "Ours")
        self.assertEqual(state["profileState"]["editId"], "leftHand")
        self.assertIn("example", self.api.renameProfile("leftHand", "X")["error"]["detail"])

    def testAssignThroughTheApi(self):
        self.api.copyProfile("leftHand", "Mine")
        check = self.api.checkKey("profile-1", "normal", {"code": "KeyS"}, "replace")["check"]
        self.assertEqual(list(map(lambda x: x["name"], check["conflicts"])), ["Free Head"])
        state = self.api.assignKey("profile-1", "normal", {"code": "KeyS"}, "replace")
        self.assertEqual(state["assigned"], {"label": "S", "name": "Normal", "removedFrom": ["Free Head"]})
        edited = state["profileState"]["edited"]
        self.assertEqual(labelsOf(edited, "normal"), ["S"])
        self.assertEqual(labelsOf(edited, "freeHead"), [])
        self.assertEqual(state["profileState"]["active"]["pressMap"]["KeyS:---"], "freeHead")
        self.api.switchProfile("profile-1")
        self.assertEqual(self.api.init()["profileState"]["active"]["pressMap"]["KeyS:---"], "normal")
        state = self.api.removeKey("profile-1", "normal", 0)
        self.assertEqual(labelsOf(state["profileState"]["active"], "normal"), [])
        self.assertIn("error", self.api.assignKey("leftHand", "normal", {"code": "KeyQ"}, "replace"))
        self.assertIn("error", self.api.assignKey("profile-1", "normal", {"code": "Tab", "alt": "either"}, "replace"))

    def testLabelsFollowTheLayout(self):
        state = self.api.setLayout(FRENCH)["profileState"]
        self.assertEqual(labelsOf(state["active"], "normal"), ["Q"])
        self.assertEqual(labelsOf(state["active"], "undo"), ["Ctrl+W"])
        self.assertEqual(state["keyLabels"]["KeyQ"], "A")
        state = self.api.setLayout({})["profileState"]
        self.assertEqual(labelsOf(state["active"], "normal"), ["A"])

    def testSoundAndZoomAreRemembered(self):
        self.restart()
        self.assertTrue(self.api.init()["soundOn"])
        self.api.setSound(False)
        self.api.setZoom(1.4)
        self.restart()
        init = self.api.init()
        self.assertEqual((init["soundOn"], init["zoom"]), (False, 1.4))

    def testTestsCanForceSoundOff(self):
        self.restart(soundOn=False)
        self.assertFalse(self.api.init()["soundOn"])
        self.assertFalse((self.dataDir / "settings.json").exists())

    def testMissingProfileFallsBackToLeftHand(self):
        self.api.copyProfile("leftHand", "Gone")
        self.api.switchProfile("profile-1")
        (self.dataDir / "profiles" / "Gone.json").unlink()
        self.restart()
        init = self.api.init()
        self.assertEqual(init["profileState"]["activeId"], "leftHand")
        self.assertEqual(init["notices"], [{"kind": "profileMissing", "profile": "profile-1", "using": "Left hand"}])

    def testUnreadableSettingsAtStartUp(self):
        (self.dataDir / "settings.json").write_text("{oops", encoding="utf-8")
        self.restart()
        init = self.api.init()
        self.assertEqual(list(map(lambda x: x["kind"], init["notices"])), ["settingsUnreadable"])
        self.assertEqual((init["profileState"]["activeId"], init["zoom"]), ("leftHand", 1.0))

    def testEveryResultIsJson(self):
        self.api.copyProfile("leftHand", "Mine")
        for state in [self.api.init(), self.api.setLayout(FRENCH), self.api.checkKey("profile-1", "undo", {"code": "KeyQ", "ctrl": "left"}, "add"), self.api.helpPage()]:
            json.dumps(state, default=lambda x: x.item())


if __name__ == "__main__":
    unittest.main()
