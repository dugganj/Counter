# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import functools
import json
import stat
import unittest
from unittest import mock

import ApiHelpers as ah
import TestUtils as tu

tu.addAppToPath()

import Columns as cl
import KeyMap as km
import Metadata as md
import Sections as sc
import Settings as st
import Sharing as sh
import Utils as ut

SOURCE = "Central Lab QC"
FRENCH = {"KeyQ": "a", "KeyA": "q", "KeyW": "z", "KeyZ": "w"}
GERMAN = {"KeyY": "z", "KeyZ": "y"}


def folderState(dataDir):
    folder = dataDir / st.PROFILES_FOLDER
    ret = dict(map(lambda x: (x.relative_to(folder).as_posix(), x.read_bytes()), filter(lambda x: x.is_file(), folder.rglob("*"))))
    return ret


def setIn(data, keys, value):
    target = data
    for key in keys[:-1]:
        target = target[key]
    target[keys[-1]] = value


def failOnSecondSave(saveJson, calls, target, data):
    calls.append(target)
    if len(calls) == 2:
        raise OSError("disk full")
    saveJson(target, data)


def renameFirst(data):
    data["content"][0]["name"] = "Normal cells"


def breakContent(data):
    data["content"] = "nonsense"


def dropDmr(data):
    data["content"] = list(filter(lambda x: x["id"] != "dmr", data["content"]))


class Laptop:
    def __init__(self, case):
        self.dataDir = tu.newDataDir()
        self.case = case
        self.api = self.start()

    def start(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.case.addCleanup(self.close, api)
        return api

    def close(self, api):
        api._cancelTimer()
        api._journal.close()

    def restart(self):
        self.close(self.api)
        self.api = self.start()
        return self.api

    def store(self):
        ret = self.api._profiles
        return ret

    def profile(self, profileId):
        ret = self.store().get(profileId)
        return ret

    def byName(self, name):
        ret = list(filter(lambda x: x["name"] == name, self.store().all()))[0]
        return ret

    def copy(self, name, sourceId="leftHand"):
        state = self.api.copyProfile(sourceId, name)
        ret = state["profileState"]["editId"]
        return ret

    def export(self, profileId, path, sections=None, issue=False, source=SOURCE):
        self.api._askExportPath = lambda fileName: path
        ret = self.api.exportProfile(profileId, sections or sc.SECTIONS, issue, source)
        return ret

    def choose(self, path):
        self.api._askImportPath = lambda: str(path)
        ret = self.api.chooseImport()
        return ret

    def importFile(self, path, destination, sections=None, confirmed=True):
        preview = self.choose(path)
        if "importPreview" not in preview or preview["importPreview"] is None:
            return preview
        chosen = sections or list(map(lambda x: x["section"], preview["importPreview"]["sections"]))
        ret = self.api.applyImport(chosen, destination, confirmed)
        return ret

    def intoNew(self, path, name, sections=None, baseId="leftHand", confirmed=True):
        ret = self.importFile(path, {"kind": "new", "name": name, "baseId": baseId}, sections, confirmed)
        return ret

    def into(self, path, profileId, sections=None, confirmed=True):
        ret = self.importFile(path, {"kind": "existing", "profileId": profileId}, sections, confirmed)
        return ret


class SharingCase(unittest.TestCase):
    def setUp(self):
        self.org = Laptop(self)
        self.tech = Laptop(self)
        self.folder = tu.newDataDir()
        self.bullId = self.org.copy("Bull QC")

    def path(self, name):
        ret = self.folder / name
        return ret

    def issue(self, name="issued.counterprofile.json", sections=None, profileId=None):
        path = self.path(name)
        state = self.org.export(profileId or self.bullId, path, sections or ["fields", "counting", "calculated"], issue=True)
        self.assertIn("exported", state, state.get("exportProblem"))
        return path

    def fileData(self, path):
        ret = json.loads(path.read_text(encoding="utf-8"))
        return ret

    def writeFile(self, name, data):
        path = self.path(name)
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def assertImported(self, state):
        self.assertIn("imported", state, state.get("importProblem") or state.get("confirmImport") or state.get("error"))
        return state["imported"]

    def assertRefused(self, laptop, path, destination, kind, sections=None):
        before = folderState(laptop.dataDir)
        profiles = list(map(lambda x: (x["id"], x["columns"], x["keyMap"], x["issued"]), laptop.store().all()))
        state = laptop.importFile(path, destination, sections)
        problem = state.get("importProblem")
        self.assertIsNotNone(problem, state.get("imported"))
        self.assertEqual(problem["kind"], kind, problem)
        self.assertEqual(folderState(laptop.dataDir), before)
        self.assertEqual(list(map(lambda x: (x["id"], x["columns"], x["keyMap"], x["issued"]), laptop.store().all())), profiles)
        return problem


class TestExporting(SharingCase):
    def testTheWholeProfileAndReadingItBack(self):
        path = self.path("Bull QC.counterprofile.json")
        state = self.org.export(self.bullId, path)
        self.assertEqual(state["exported"]["fileName"], "Bull QC.counterprofile.json")
        data = self.fileData(path)
        self.assertEqual((data["format"], data["kind"], data["app"], data["appVersion"], data["profile"], data["keysBy"]), (sh.FILE_FORMAT, sh.FILE_KIND, "Counter", ah.mn.VERSION, "Bull QC", "position"))
        self.assertRegex(data["written"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")
        self.assertEqual(list(data["sections"]), sc.SECTIONS)
        profile = self.org.profile(self.bullId)
        for section in sc.SECTIONS:
            self.assertEqual(data["sections"][section], {"issued": None, "content": sc.sectionContent(profile, section)}, section)
        read = sh.readFile(path)
        self.assertEqual(read["profile"], "Bull QC")
        self.assertEqual(list(read["sections"]), sc.SECTIONS)

    def testEachSectionAlone(self):
        profile = self.org.profile(self.bullId)
        for section in sc.SECTIONS:
            path = self.path(f"{section}.counterprofile.json")
            self.org.export(self.bullId, path, [section])
            data = self.fileData(path)
            self.assertNotIn("profile", data)
            self.assertEqual(list(data["sections"]), [section])
            self.assertEqual(data["sections"][section]["content"], sc.sectionContent(profile, section))

    def testTheFileNameFollowsTheProfileName(self):
        self.assertEqual(sh.exportFileName("Bull QC"), "Bull QC.counterprofile.json")
        self.assertEqual(sh.exportFileName("A/B"), "A_B.counterprofile.json")
        self.assertEqual(sh.withFileSuffix("C:/x/Bull QC").name, "Bull QC.counterprofile.json")
        self.assertEqual(sh.withFileSuffix("C:/x/Bull QC.json").name, "Bull QC.counterprofile.json")
        self.assertEqual(sh.withFileSuffix("C:/x/a.counterprofile.json").name, "a.counterprofile.json")

    def testExamplesCanBeExportedButNotIssued(self):
        path = self.path("left.counterprofile.json")
        state = self.org.export("leftHand", path)
        self.assertEqual(self.fileData(path)["profile"], "Left hand")
        state = self.org.export("leftHand", self.path("other.counterprofile.json"), issue=True)
        self.assertEqual(state["exportProblem"]["kind"], "issueExample")
        self.assertFalse(self.path("other.counterprofile.json").exists())

    def testIssuingNeedsASourceAndASection(self):
        self.assertEqual(self.org.export(self.bullId, self.path("a.json"), issue=True, source="  ")["exportProblem"]["kind"], "sourceEmpty")
        self.assertEqual(self.org.export(self.bullId, self.path("a.json"), sections=["nothing"])["exportProblem"]["kind"], "noSections")

    def testCancellingTheSaveDialogWritesNothing(self):
        state = self.org.export(self.bullId, None, issue=True)
        self.assertIsNone(state["exported"])
        self.assertEqual(self.org.profile(self.bullId)["releases"], {})


class TestImportingAReleaseBack(SharingCase):
    # Issue #38: an identical section must not become read-only without a word.
    def testImportingYourOwnReleaseIntoItsSourceChangesNothing(self):
        path = self.issue(sections=["counting"])
        state = self.org.into(path, self.bullId, ["counting"], confirmed=False)
        self.assertEqual(state["importProblem"]["kind"], "ownRelease")
        self.assertEqual(self.org.profile(self.bullId)["issued"], {})
        self.assertIn("columnAdded", self.org.api.addColumn(self.bullId, "Vacuole"))

    def testAnIdenticalSectionStillAsksBeforeBecomingReadOnly(self):
        path = self.issue(sections=["counting"])
        mine = self.tech.copy("Mine")
        state = self.tech.into(path, mine, ["counting"], confirmed=False)
        self.assertEqual(state["confirmImport"]["readOnly"], [{"section": "counting", "source": SOURCE}])
        self.assertEqual(self.tech.profile(mine)["issued"], {})


class TestColumnIds(SharingCase):
    # Issue #18: IDs like col1 could mean different columns in different profiles.
    def testNewColumnsGetIdsUniqueEverywhere(self):
        first = self.org.api.addColumn(self.bullId, "Vacuole")
        other = self.org.copy("Other")
        second = self.org.api.addColumn(other, "Vacuole")
        firstId = cl.countingIds(self.org.profile(self.bullId)["columns"])[-1]
        secondId = cl.countingIds(self.org.profile(other)["columns"])[-1]
        self.assertNotEqual(firstId, secondId)
        self.assertIsNone(cl.NEW_ID_PATTERN.fullmatch(firstId))
        self.assertIsNotNone(cl.ID_PATTERN.fullmatch(firstId))

    def oldStyleClash(self):
        # Two profiles each with a counting column col1, meaning different things, as step 7 made them.
        a = self.org.copy("Profile A")
        b = self.tech.copy("Profile B")
        for laptop, profileId, name in [(self.org, a, "Vacuole"), (self.tech, b, "Droplet")]:
            profile = laptop.profile(profileId)
            columns = {**profile["columns"], "counting": [*profile["columns"]["counting"], {"id": "col1", "name": name}]}
            laptop.api._profiles.update(profileId, columns=columns)
        path = self.path("a-counting.json")
        self.org.export(a, path, ["counting"])
        ret = (b, path)
        return ret

    def testAnOldIdWithAnotherNameAsks(self):
        b, path = self.oldStyleClash()
        state = self.tech.into(path, b, ["counting"], confirmed=False)
        self.assertEqual(state["sameColumnQuestion"]["columns"], [{"id": "col1", "file": "Vacuole", "profile": "Droplet"}])
        self.assertIn("Droplet", cl.countingNames(self.tech.profile(b)["columns"]))

    def testYesTakesItAsRenamed(self):
        b, path = self.oldStyleClash()
        preview = self.tech.choose(path)
        state = self.tech.api.applyImport(["counting"], {"kind": "existing", "profileId": b}, True, True)
        self.assertIn("imported", state, state)
        names = cl.countingNames(self.tech.profile(b)["columns"])
        self.assertIn("Vacuole", names)
        self.assertNotIn("Droplet", names)


class TestKeyPositions(SharingCase):
    def testKeysKeepTheirPlaceOnAnotherLayout(self):
        self.org.api.setLayout(FRENCH)
        self.org.api.assignKey(self.bullId, "normal", {"code": "KeyQ"}, "replace")
        path = self.path("keys.counterprofile.json")
        self.org.export(self.bullId, path, ["keyMap"])
        self.assertEqual(self.fileData(path)["sections"]["keyMap"]["content"]["counting"]["normal"], [{"code": "KeyQ"}])
        self.tech.api.setLayout(GERMAN)
        state = self.tech.intoNew(path, "Imported keys")
        self.assertImported(state)
        profile = self.tech.byName("Imported keys")
        self.assertEqual(km.bindingsOf(profile["keyMap"], "normal"), [{"code": "KeyQ"}])
        self.assertEqual(profile["keyMap"], self.org.profile(self.bullId)["keyMap"])


class TestIssuedVersions(SharingCase):
    def releases(self, path):
        ret = dict(map(lambda x: (x[0], x[1]["issued"]), self.fileData(path)["sections"].items()))
        return ret

    def testIdsStayAndOnlyChangedSectionsGoUp(self):
        first = self.releases(self.issue("v1.json"))
        self.assertEqual(list(map(lambda x: (x["version"], x["source"]), first.values())), [(1, SOURCE)] * 3)
        self.assertEqual(len(set(map(lambda x: x["id"], first.values()))), 3)
        again = self.releases(self.issue("again.json"))
        self.assertEqual(again, first)
        state = self.org.api.saveCalculated(self.bullId, None, {"name": "Heads", "type": "sum", "inputs": ["freeHead", "abnormalHead"]}, True)
        self.assertIn("calculatedSaved", state)
        second = self.releases(self.issue("v2.json"))
        self.assertEqual(second["calculated"], {**first["calculated"], "version": 2})
        self.assertEqual(second["fields"], first["fields"])
        self.assertEqual(second["counting"], first["counting"])

    def testTheReportSaysWhatChanged(self):
        self.issue("v1.json")
        self.org.api.addColumn(self.bullId, "Vacuole")
        state = self.org.export(self.bullId, self.path("v2.json"), ["fields", "counting"], issue=True)
        statuses = list(map(lambda x: (x["section"], x["status"], x["version"]), state["exported"]["sections"]))
        self.assertEqual(statuses, [("fields", "same", 1), ("counting", "changed", 2)])

    def testNoVersionIsIssuedTwice(self):
        # Issue #30: the release is recorded before the file is written.
        self.issue("v1.json")
        self.org.api.addColumn(self.bullId, "Vacuole")
        profilePath = self.org.api._profiles.pathOf(self.bullId)
        profilePath.chmod(stat.S_IREAD)
        try:
            state = self.org.export(self.bullId, self.path("v2-failed.json"), ["counting"], issue=True)
        finally:
            profilePath.chmod(stat.S_IREAD | stat.S_IWRITE)
        self.assertNotIn("exported", state)
        self.assertFalse(self.path("v2-failed.json").exists())
        self.assertEqual(self.releases(self.issue("v2.json", ["counting"]))["counting"]["version"], 2)

    def testAnExportFileThatCantBeWrittenStillUsesItsVersion(self):
        self.issue("v1.json")
        self.org.api.addColumn(self.bullId, "Vacuole")
        blocked = self.path("v2.json")
        blocked.mkdir()
        state = self.org.export(self.bullId, blocked, ["counting"], issue=True)
        self.assertEqual(state["exportFailed"]["fileName"], "v2.json")
        self.org.api.addColumn(self.bullId, "Droplet")
        self.assertEqual(self.releases(self.issue("v3.json", ["counting"]))["counting"]["version"], 3)

    def testTheExporterCanStillEdit(self):
        self.issue()
        self.assertEqual(self.org.profile(self.bullId)["issued"], {})
        state = self.org.api.addColumn(self.bullId, "Vacuole")
        self.assertIn("columnAdded", state)
        self.assertIn("Vacuole", cl.countingNames(self.org.profile(self.bullId)["columns"]))

    def testReleasesSurviveARestart(self):
        first = self.releases(self.issue("v1.json"))
        self.org.restart()
        self.assertEqual(self.releases(self.issue("again.json")), first)

    def testACopyStartsWithoutReleases(self):
        self.issue()
        copyId = self.org.copy("Bull QC 2", self.bullId)
        self.assertEqual(self.org.profile(copyId)["releases"], {})

    def testPassingAFileOnDoesNotForkIt(self):
        first = self.releases(self.issue("v1.json"))
        techId = self.tech.copy("Mine")
        self.assertImported(self.tech.into(self.issue("v1.json"), techId))
        path = self.path("passed.json")
        state = self.tech.export(techId, path, ["fields", "counting", "calculated"], issue=True, source="Somebody else")
        self.assertEqual(list(map(lambda x: x["status"], state["exported"]["sections"])), ["passedOn"] * 3)
        self.assertEqual(self.releases(path), first)
        plain = self.path("plain.json")
        self.tech.export(techId, plain, ["counting"], issue=False)
        self.assertEqual(self.releases(plain)["counting"], first["counting"])


class TestImporting(SharingCase):
    def testIntoANewProfile(self):
        self.org.api.addColumn(self.bullId, "Vacuole")
        path = self.path("whole.json")
        self.org.export(self.bullId, path)
        preview = self.tech.choose(path)["importPreview"]
        self.assertEqual((preview["profile"], preview["fileName"]), ("Bull QC", "whole.json"))
        self.assertEqual(list(map(lambda x: (x["section"], x["status"]), preview["sections"])), list(map(lambda x: (x, "plain"), sc.SECTIONS)))
        summary = self.assertImported(self.tech.api.applyImport(sc.SECTIONS, {"kind": "new", "name": "Bull QC", "baseId": "leftHand"}))
        self.assertTrue(summary["isNew"])
        imported = self.tech.byName("Bull QC")
        original = self.org.profile(self.bullId)
        for section in sc.SECTIONS:
            self.assertEqual(sc.sectionContent(imported, section), sc.sectionContent(original, section), section)
        self.assertEqual(self.tech.api._editId, imported["id"])
        self.tech.restart()
        self.assertEqual(self.tech.byName("Bull QC")["columns"], original["columns"])

    def testAPartialImportCopiesTheOtherSectionsFromTheBase(self):
        self.org.api.saveField(self.bullId, None, {"name": "Slide", "type": "text", "level": "record", "fill": "typed", "required": False})
        path = self.path("fields.json")
        self.org.export(self.bullId, path, ["fields"])
        self.assertImported(self.tech.intoNew(path, "From right", baseId="rightHand"))
        made = self.tech.byName("From right")
        right = self.tech.profile("rightHand")
        self.assertIn("Slide", list(map(lambda x: x["name"], made["columns"]["fields"])))
        self.assertEqual((made["hand"], made["keyMap"], made["columns"]["counting"]), (right["hand"], right["keyMap"], right["columns"]["counting"]))

    def testIntoAnExistingProfile(self):
        techId = self.tech.copy("Mine", "rightHand")
        self.org.api.setProfileHand(self.bullId, "both")
        self.org.api.setProfileTarget(self.bullId, "250")
        path = self.path("settings.json")
        self.org.export(self.bullId, path, ["settings"])
        self.assertImported(self.tech.into(path, techId))
        mine = self.tech.profile(techId)
        self.assertEqual((mine["hand"], mine["target"], mine["name"]), ("both", 250, "Mine"))
        self.assertEqual(mine["keyMap"], self.tech.profile("rightHand")["keyMap"])

    def testExamplesAreNotOffered(self):
        path = self.path("whole.json")
        self.org.export(self.bullId, path)
        self.assertRefused(self.tech, path, {"kind": "existing", "profileId": "leftHand"}, "notEditable")

    def testTheNewNameFollowsTheNameRules(self):
        path = self.path("whole.json")
        self.org.export(self.bullId, path)
        problem = self.assertRefused(self.tech, path, {"kind": "new", "name": "left HAND", "baseId": "leftHand"}, "profileName")
        self.assertEqual(problem["problem"], "nameTaken")
        problem = self.assertRefused(self.tech, path, {"kind": "new", "name": "  ", "baseId": "leftHand"}, "profileName")
        self.assertEqual(problem["problem"], "nameEmpty")


class TestRefusals(SharingCase):
    def setUp(self):
        super().setUp()
        self.techId = self.tech.copy("Mine")
        self.whole = self.path("whole.json")
        self.org.export(self.bullId, self.whole)
        self.mineBefore = self.tech.profile(self.techId)

    def edited(self, name, change):
        data = self.fileData(self.whole)
        change(data)
        ret = self.writeFile(name, data)
        return ret

    def changed(self, name, keys, value):
        data = self.fileData(self.whole)
        setIn(data, ["sections", *keys], value)
        ret = self.writeFile(name, data)
        return ret

    def existing(self):
        ret = {"kind": "existing", "profileId": self.techId}
        return ret

    def testNewerOrUnknownFormats(self):
        newer = self.edited("newer.json", lambda x: x.update(format=sh.FILE_FORMAT + 1))
        self.assertEqual(self.tech.choose(newer)["importProblem"]["kind"], "newerFormat")
        self.assertEqual(self.tech.choose(self.edited("zero.json", lambda x: x.update(format=0)))["importProblem"]["kind"], "unknownFormat")
        self.assertEqual(self.tech.choose(self.edited("other.json", lambda x: x.update(kind="Something")))["importProblem"]["kind"], "notProfileFile")
        broken = self.path("broken.json")
        broken.write_text("{not json", encoding="utf-8")
        self.assertEqual(self.tech.choose(broken)["importProblem"]["kind"], "unreadable")
        self.assertEqual(self.tech.choose(self.edited("unknown.json", lambda x: x["sections"].update(extra={"issued": None, "content": []})))["importProblem"]["kind"], "badFile")

    def testANameThatBreaksTheRules(self):
        clash = self.changed("clash.json", ["fields", "content", 0, "name"], "Normal")
        problem = self.assertRefused(self.tech, clash, self.existing(), "column")
        self.assertEqual((problem["problem"]["kind"], problem["name"]), ("nameTaken", "Normal"))
        managed = self.changed("managed.json", ["counting", "content", 0, "name"], "Timestamp")
        problem = self.assertRefused(self.tech, managed, self.existing(), "column")
        self.assertEqual(problem["problem"]["kind"], "nameManaged")

    def testABadKey(self):
        chord = self.changed("chord.json", ["keyMap", "content", "counting", "normal"], [{"code": "Tab", "alt": "either"}])
        problem = self.assertRefused(self.tech, chord, self.existing(), "keyNotAllowed")
        self.assertEqual((problem["action"], problem["why"]), ("Normal", "windowsChord"))
        twice = self.changed("twice.json", ["keyMap", "content", "counting", "dmr"], [{"code": "KeyA"}])
        problem = self.assertRefused(self.tech, twice, self.existing(), "keyTwice")
        self.assertEqual((problem["first"], problem["second"], problem["key"]), ("Normal", "DMR", "A"))
        notAKey = self.changed("notakey.json", ["keyMap", "content", "commands", "undo"], [{"code": "Key A"}])
        self.assertRefused(self.tech, notAKey, self.existing(), "badKey")

    def testABadDefinition(self):
        decimals = self.changed("decimals.json", ["calculated", "content", "columns", 1, "decimals"], 9)
        problem = self.assertRefused(self.tech, decimals, self.existing(), "column")
        self.assertEqual((problem["section"], problem["name"], problem["problem"]["kind"]), ("calculated", "Pct Normal", "badDecimals"))
        fieldType = self.changed("type.json", ["fields", "content", 0, "type"], "colour")
        problem = self.assertRefused(self.tech, fieldType, self.existing(), "column")
        self.assertEqual((problem["section"], problem["name"], problem["problem"]["kind"]), ("fields", "AnimalID", "badFieldType"))
        hand = self.changed("hand.json", ["settings", "content", "hand"], "middle")
        problem = self.assertRefused(self.tech, hand, self.existing(), "badSetting")
        self.assertEqual(problem["setting"], "hand")

    def testBrokenReferences(self):
        ratio = self.changed("ratio.json", ["calculated", "content", "columns", 1, "numerator"], "gone")
        problem = self.assertRefused(self.tech, ratio, self.existing(), "missingInput")
        self.assertEqual((problem["name"], problem["missing"]), ("Pct Normal", "gone"))
        target = self.changed("target.json", ["calculated", "content", "target"], "gone")
        self.assertRefused(self.tech, target, self.existing(), "missingTarget")
        key = self.changed("key.json", ["keyMap", "content", "counting", "gone"], [{"code": "KeyJ"}])
        self.assertRefused(self.tech, key, self.existing(), "missingKeyColumn")

    def testCalculatedColumnsWithoutTheirCountingColumn(self):
        self.org.api.addColumn(self.bullId, "Vacuole")
        vacuole = cl.countingIds(self.org.profile(self.bullId)["columns"])[-1]
        self.org.api.saveCalculated(self.bullId, None, {"name": "Pct Vacuole", "type": "ratio", "numerator": vacuole, "denominator": "total", "scale": "percent", "decimals": 2}, True)
        path = self.path("calc.json")
        self.org.export(self.bullId, path, ["calculated"])
        problem = self.assertRefused(self.tech, path, self.existing(), "missingInput")
        self.assertEqual((problem["name"], problem["missing"], problem["profile"]), ("Pct Vacuole", vacuole, "Mine"))

    def testAFailedWriteLeavesEveryFileAsItWas(self):
        path = self.issue("issued.json", sc.SECTIONS)
        otherId = self.tech.copy("Other")
        self.assertImported(self.tech.into(path, otherId, ["counting"]))
        self.org.api.addColumn(self.bullId, "Vacuole")
        newer = self.issue("v2.json", sc.SECTIONS)
        before = folderState(self.tech.dataDir)
        calls = []
        with mock.patch.object(ut, "saveJson", functools.partial(failOnSecondSave, ut.saveJson, calls)):
            state = self.tech.into(newer, self.techId)
        self.assertIn("error", state)
        self.assertGreaterEqual(len(calls), 2)
        self.assertEqual(folderState(self.tech.dataDir), before)
        self.assertEqual(self.tech.profile(self.techId)["columns"], self.mineBefore["columns"])
        self.assertTrue(sc.isReadOnly(self.tech.store().issuedPaths[self.tech.profile(otherId)["issued"]["counting"]]))
        self.tech.restart()
        self.assertEqual(self.tech.profile(self.techId)["columns"], self.mineBefore["columns"])


class TestWarningsAndReplacing(SharingCase):
    def setUp(self):
        super().setUp()
        self.techId = self.tech.copy("Mine")

    def testUnusualKeysAreListedBeforeImporting(self):
        self.org.api.assignKey(self.bullId, "normal", {"code": "IntlBackslash"}, "replace")
        self.org.api.assignKey(self.bullId, "dmr", {"code": "KeyF", "ctrl": "either", "alt": "either"}, "replace")
        path = self.path("keys.json")
        self.org.export(self.bullId, path, ["keyMap"])
        state = self.tech.intoNew(path, "Unusual", confirmed=False)
        warnings = list(map(lambda x: (x["action"], x["warning"]), state["confirmImport"]["warnings"]))
        self.assertEqual(warnings, [("Normal", "notOnAllKeyboards"), ("DMR", "altGr")])
        self.assertFalse(any(map(lambda x: x["name"] == "Unusual", self.tech.store().all())))
        self.assertImported(self.tech.api.applyImport(["keyMap"], {"kind": "new", "name": "Unusual", "baseId": "leftHand"}, True))
        self.assertEqual(km.bindingsOf(self.tech.byName("Unusual")["keyMap"], "normal"), [{"code": "IntlBackslash"}])

    def testReplacingTheUsersOwnSectionAsksFirst(self):
        self.tech.api.assignKey(self.techId, "normal", {"code": "KeyJ"}, "replace")
        path = self.path("keys.json")
        self.org.export(self.bullId, path, ["keyMap", "settings"])
        state = self.tech.into(path, self.techId, confirmed=False)
        self.assertEqual(state["confirmImport"]["replaced"], ["keyMap"])
        self.assertEqual(km.bindingsOf(self.tech.profile(self.techId)["keyMap"], "normal"), [{"code": "KeyJ"}])
        self.assertImported(self.tech.api.applyImport(["keyMap", "settings"], {"kind": "existing", "profileId": self.techId}, True))
        self.assertEqual(km.bindingsOf(self.tech.profile(self.techId)["keyMap"], "normal"), [{"code": "KeyA"}])

    def testTheSameContentIsNotAReplacement(self):
        path = self.path("same.json")
        self.org.export(self.bullId, path)
        state = self.tech.into(path, self.techId, confirmed=False)
        self.assertIn("imported", state)


class TestTheOpenFile(SharingCase):
    def setUp(self):
        super().setUp()
        self.techId = self.tech.copy("Mine")
        self.tech.api.switchProfile(self.techId)
        self.csvPath = self.tech.dataDir / "dummy.csv"
        self.tech.api.count("normal")
        ah.saveAsTo(self.tech.api, self.csvPath)
        self.tech.api.finishRecord()

    def renamedFile(self):
        self.org.api.renameColumn(self.bullId, "dmr", "DMR cells", True)
        path = self.path("counting.json")
        self.org.export(self.bullId, path, ["counting"])
        return path

    def testTheColumnChangesFollowTheEditorRules(self):
        path = self.renamedFile()
        state = self.tech.into(path, self.techId, confirmed=False)
        ask = state["confirmImport"]["openFile"]
        self.assertEqual((ask["fileName"], ask["renamed"], ask["rows"]), ("dummy.csv", [{"old": "DMR", "new": "DMR cells"}], 1))
        self.assertImported(self.tech.api.applyImport(["counting"], {"kind": "existing", "profileId": self.techId}, True))
        header = self.csvPath.read_text(encoding="utf-8-sig").splitlines()[0].split(",")
        self.assertIn("DMR cells", header)
        self.assertNotIn("DMR", header)
        changes = ah.metaOf(self.csvPath)["columnChanges"]
        self.assertIn({"change": "renamed", "column": "DMR cells", "old": "DMR", "new": "DMR cells"}, list(map(lambda x: dict(filter(lambda y: y[0] not in ("time", "session"), x.items())), changes)))

    def testRefusedWhileTheRecordHasCounts(self):
        path = self.renamedFile()
        self.tech.api.count("normal")
        problem = self.assertRefused(self.tech, path, {"kind": "existing", "profileId": self.techId}, "countsInRecord")
        self.assertEqual(problem["profile"], "Mine")
        self.assertEqual(self.tech.api._session.layout, self.tech.profile(self.techId)["columns"])

    def testANameTakenByAGreyedColumnIsRefused(self):
        self.tech.api.addColumn(self.techId, "Vacuole")
        vacuole = cl.countingIds(self.tech.profile(self.techId)["columns"])[-1]
        self.tech.api.removeColumn(self.techId, vacuole, True)
        self.org.api.saveField(self.bullId, None, {"name": "Vacuole", "type": "text", "level": "record", "fill": "typed", "required": False})
        path = self.path("fields.json")
        self.org.export(self.bullId, path, ["fields"])
        problem = self.assertRefused(self.tech, path, {"kind": "existing", "profileId": self.techId}, "column")
        self.assertEqual(problem["problem"]["kind"], "nameInFileKind")


class IssuedCase(SharingCase):
    def setUp(self):
        super().setUp()
        self.techId = self.tech.copy("Mine")
        self.otherId = self.tech.copy("Other")
        self.org.api.saveCalculated(self.bullId, None, {"name": "Heads", "type": "sum", "inputs": ["freeHead", "abnormalHead"]}, True)
        self.v1 = self.issue("v1.json", ["fields", "counting", "calculated"])
        self.assertImported(self.tech.into(self.v1, self.techId))
        self.assertImported(self.tech.into(self.v1, self.otherId, ["counting"]))

    def issuedId(self, section, profileId=None):
        ret = self.tech.profile(profileId or self.techId)["issued"][section]
        return ret


class TestIssuedSections(IssuedCase):
    def testTheEditorShowsTheSourceAndVersion(self):
        state = self.tech.api.editProfile(self.techId)
        issued = state["profileState"]["edited"]["issued"]
        self.assertEqual(sorted(issued), ["calculated", "counting", "fields"])
        self.assertEqual((issued["counting"]["source"], issued["counting"]["version"]), (SOURCE, 1))

    def testEveryKindOfChangeIsRefused(self):
        api = self.tech.api
        pid = self.techId
        before = folderState(self.tech.dataDir)
        attempts = [
            lambda: api.addColumn(pid, "Vacuole"),
            lambda: api.renameColumn(pid, "dmr", "DMR 2", True),
            lambda: api.removeColumn(pid, "tailCoil", True),
            lambda: api.moveColumn(pid, "dmr", 1),
            lambda: api.setColumnColor(pid, "dmr", "#FFFFFF"),
            lambda: api.saveCalculated(pid, None, {"name": "Free only", "type": "sum", "inputs": ["freeHead"]}, True),
            lambda: api.saveCalculated(pid, "pctNormal", {"name": "Pct", "type": "ratio", "numerator": "normal", "denominator": "total", "scale": "percent", "decimals": 1}, True),
            lambda: api.moveColumn(pid, "pctNormal", 1),
            lambda: api.removeColumn(pid, "pctNormal", True),
            lambda: api.setColumnColor(pid, "total", "#FFFFFF"),
            lambda: api.setTargetColumn(pid, "normal"),
            lambda: api.addPercentColumns(pid, "total"),
            lambda: api.saveField(pid, None, {"name": "Slide", "type": "text", "level": "record", "fill": "typed", "required": False}),
            lambda: api.saveField(pid, "animalId", {"type": "text", "level": "record", "fill": "carried", "required": True}),
            lambda: api.renameColumn(pid, "animalId", "Animal", True),
            lambda: api.removeColumn(pid, "runNumber", True),
            lambda: api.moveColumn(pid, "animalId", 1),
            lambda: api.setColumnColor(pid, "animalId", "#FFFFFF"),
        ]
        for index, attempt in enumerate(attempts):
            state = attempt()
            self.assertIn("error", state, index)
            self.assertEqual(folderState(self.tech.dataDir), before, index)

    def testKeysAndSettingsWhenIssued(self):
        path = self.issue("rest.json", ["keyMap", "settings"])
        self.assertImported(self.tech.into(path, self.techId))
        api = self.tech.api
        before = folderState(self.tech.dataDir)
        attempts = [
            lambda: api.assignKey(self.techId, "normal", {"code": "KeyJ"}, "replace"),
            lambda: api.removeKey(self.techId, "normal", 0),
            lambda: api.setProfileHand(self.techId, "right"),
            lambda: api.setProfileTarget(self.techId, "300"),
            lambda: api.setProfileFormat(self.techId, "csv", True),
        ]
        for index, attempt in enumerate(attempts):
            self.assertIn("error", attempt(), index)
            self.assertEqual(folderState(self.tech.dataDir), before, index)

    def testOwnSectionsStayEditable(self):
        self.assertIn("assigned", self.tech.api.assignKey(self.techId, "normal", {"code": "KeyJ"}, "replace"))
        self.assertNotIn("error", self.tech.api.setProfileHand(self.techId, "right"))
        self.assertEqual(self.tech.profile(self.techId)["hand"], "right")

    def testOneReadOnlyFilePerSectionSharedByItsProfiles(self):
        store = self.tech.store()
        self.assertEqual(self.issuedId("counting"), self.issuedId("counting", self.otherId))
        files = sorted(store.issuedFolder.iterdir())
        self.assertEqual(len(files), 3)
        self.assertTrue(all(map(sc.isReadOnly, files)))
        data = ut.readJson(store.issuedPaths[self.issuedId("counting")])
        self.assertEqual((data["section"], data["version"], data["source"]), ("counting", 1, SOURCE))
        own = ut.readJson(store.pathOf(self.techId))
        self.assertEqual(own["issued"], self.tech.profile(self.techId)["issued"])
        self.assertNotIn("counting", own["columns"])
        self.assertIn("keyMap", own)
        self.assertFalse(sc.isReadOnly(store.pathOf(self.techId)))

    def testTheProfilesLoadAgain(self):
        before = self.tech.profile(self.techId)
        self.tech.restart()
        after = self.tech.profile(self.techId)
        self.assertEqual((after["columns"], after["issued"]), (before["columns"], before["issued"]))
        self.assertEqual(self.tech.api._notices, [])

    def testDeletingTheLastUserRemovesTheFile(self):
        store = self.tech.store()
        countingPath = store.issuedPaths[self.issuedId("counting")]
        self.tech.api.deleteProfile(self.otherId)
        self.assertTrue(countingPath.exists())
        self.tech.api.deleteProfile(self.techId)
        self.assertEqual(list(store.issuedFolder.iterdir()), [])


class TestNewVersions(IssuedCase):
    def releaseV2(self):
        self.org.api.renameColumn(self.bullId, "dmr", "DMR cells", True)
        self.org.api.addColumn(self.bullId, "Vacuole")
        self.org.api.removeColumn(self.bullId, "tailCoil", True)
        ret = self.issue("v2.json", ["fields", "counting", "calculated"])
        return ret

    def testANewVersionUpdatesEveryProfileThatUsesIt(self):
        v2 = self.releaseV2()
        preview = self.tech.choose(v2)["importPreview"]
        counting = list(filter(lambda x: x["section"] == "counting", preview["sections"]))[0]
        self.assertEqual((counting["status"], counting["have"], counting["issued"]["version"]), ("newer", 1, 2))
        self.assertEqual(sorted(counting["users"]), ["Mine", "Other"])
        summary = self.assertImported(self.tech.api.applyImport(["counting"], {"kind": "existing", "profileId": self.techId}))
        update = summary["updates"][0]
        self.assertEqual((update["section"], update["from"], update["to"], sorted(update["profiles"])), ("counting", 1, 2, ["Mine", "Other"]))
        self.assertEqual((update["added"], update["removed"], update["renamed"]), (["Vacuole"], ["Tail Coil"], [{"old": "DMR", "new": "DMR cells"}]))
        for profileId in (self.techId, self.otherId):
            names = cl.countingNames(self.tech.profile(profileId)["columns"])
            self.assertIn("DMR cells", names)
            self.assertIn("Vacuole", names)
            self.assertNotIn("Tail Coil", names)
        self.assertEqual(self.tech.store().issued[self.issuedId("counting")]["version"], 2)
        self.assertEqual(sorted(map(lambda x: (x["profile"], x["name"]), summary["keyless"])), [("Mine", "Vacuole"), ("Other", "Vacuole")])
        dropped = sorted(map(lambda x: (x["profile"], x["name"], tuple(x["keys"])), summary["dropped"]))
        self.assertEqual(dropped, [("Mine", "Tail Coil", ("R",)), ("Other", "Tail Coil", ("R",))])

    def testTheSameVersionAgainIsUpToDate(self):
        before = folderState(self.tech.dataDir)
        summary = self.assertImported(self.tech.into(self.v1, self.techId))
        self.assertFalse(summary["changed"])
        self.assertEqual(summary["upToDate"], ["fields", "counting", "calculated"])
        self.assertEqual(folderState(self.tech.dataDir), before)

    def testAnOlderVersionIsRefused(self):
        v2 = self.releaseV2()
        self.assertImported(self.tech.into(v2, self.techId))
        problem = self.assertRefused(self.tech, self.v1, {"kind": "existing", "profileId": self.otherId}, "olderVersion", ["counting"])
        self.assertEqual((problem["have"], problem["version"], problem["source"]), (2, 1, SOURCE))
        self.assertEqual(self.tech.choose(self.v1)["importPreview"]["sections"][1]["status"], "older")

    def testANewVersionThatBreaksAnotherProfileIsRefused(self):
        vacuoleRatio = {"name": "Pct DMR", "type": "ratio", "numerator": "dmr", "denominator": "total", "scale": "percent", "decimals": 2}
        lone = self.tech.copy("Lone")
        self.assertImported(self.tech.into(self.v1, lone, ["counting"]))
        self.assertIn("calculatedSaved", self.tech.api.saveCalculated(lone, None, vacuoleRatio, True))
        self.org.api.removeColumn(self.bullId, "dmr", True)
        v2 = self.issue("v2.json", ["counting"])
        problem = self.assertRefused(self.tech, v2, {"kind": "existing", "profileId": self.otherId}, "missingInput")
        self.assertEqual((problem["profile"], problem["name"], problem["missing"]), ("Lone", "Pct DMR", "DMR"))


class TestRememberedKeys(IssuedCase):
    # Issue #17 (D8.3): a key whose column a new version removes is remembered, and comes back with the column.
    def removeTailCoil(self):
        self.org.api.removeColumn(self.bullId, "tailCoil", True)
        self.assertImported(self.tech.into(self.issue("v2.json", ["counting"]), self.techId, ["counting"]))

    def bringBackTailCoil(self):
        profile = self.org.profile(self.bullId)
        columns = {**profile["columns"], "counting": [*profile["columns"]["counting"], {"id": "tailCoil", "name": "Tail Coil"}]}
        self.org.api._profiles.update(self.bullId, columns=columns)
        ret = self.assertImported(self.tech.into(self.issue("v3.json", ["counting"]), self.techId, ["counting"]))
        return ret

    def keysOf(self, profileId, columnId):
        ret = km.bindingsOf(self.tech.profile(profileId)["keyMap"], columnId)
        return ret

    def testTheKeyComesBackWithTheColumn(self):
        before = self.keysOf(self.techId, "tailCoil")
        self.assertTrue(before)
        self.removeTailCoil()
        self.assertEqual(self.tech.profile(self.techId)["rememberedKeys"], {"tailCoil": before})
        summary = self.bringBackTailCoil()
        self.assertEqual(self.keysOf(self.techId, "tailCoil"), before)
        self.assertEqual(self.keysOf(self.otherId, "tailCoil"), before)
        restored = sorted(map(lambda x: (x["profile"], x["name"]), summary["restored"]))
        self.assertEqual(restored, [("Mine", "Tail Coil"), ("Other", "Tail Coil")])
        self.assertEqual(self.tech.profile(self.techId)["rememberedKeys"], {})

    def testAKeyBoundToSomethingElseMeanwhileIsNotTakenBack(self):
        before = self.keysOf(self.techId, "tailCoil")
        self.removeTailCoil()
        self.tech.api.assignKey(self.techId, "normal", before[0], "add")
        summary = self.bringBackTailCoil()
        self.assertEqual(self.keysOf(self.techId, "tailCoil"), [])
        self.assertIn(before[0], self.keysOf(self.techId, "normal"))
        notRestored = list(map(lambda x: (x["profile"], x["name"]), summary["notRestored"]))
        self.assertIn(("Mine", "Tail Coil"), notRestored)


class TestReplacingAnIssuedSection(IssuedCase):
    def testReplacingAnIssuedSectionAsksFirst(self):
        path = self.path("plain.json")
        self.org.export(self.bullId, path, ["calculated"])
        state = self.tech.into(path, self.techId, confirmed=False)
        self.assertEqual(state["confirmImport"]["replacedIssued"], [{"section": "calculated", "source": SOURCE}])
        self.assertIn("calculated", self.tech.profile(self.techId)["issued"])
        self.assertImported(self.tech.api.applyImport(["calculated"], {"kind": "existing", "profileId": self.techId}, True))
        self.assertNotIn("calculated", self.tech.profile(self.techId)["issued"])


class TestPersonalCopy(IssuedCase):
    def testTheSectionBecomesTheUsersOwn(self):
        countingId = self.issuedId("counting")
        state = self.tech.api.makePersonalCopy(self.techId, "counting")
        self.assertEqual(state["personalCopy"], {"section": "counting"})
        mine = self.tech.profile(self.techId)
        self.assertNotIn("counting", mine["issued"])
        self.assertIn("columnAdded", self.tech.api.addColumn(self.techId, "Vacuole"))
        self.assertEqual(self.issuedId("counting", self.otherId), countingId)
        self.assertTrue(self.tech.store().issuedPaths[countingId].exists())
        self.assertIn("counting", ut.readJson(self.tech.store().pathOf(self.techId))["columns"])

    def testTheLastCopyRemovesTheIssuedFile(self):
        countingId = self.issuedId("counting")
        path = self.tech.store().issuedPaths[countingId]
        self.tech.api.makePersonalCopy(self.techId, "counting")
        self.tech.api.makePersonalCopy(self.otherId, "counting")
        self.assertFalse(path.exists())
        self.tech.restart()
        self.assertNotIn(countingId, self.tech.store().issued)

    def testACopyNoLongerTakesUpdates(self):
        self.tech.api.makePersonalCopy(self.techId, "counting")
        self.org.api.renameColumn(self.bullId, "dmr", "DMR cells", True)
        v2 = self.issue("v2.json", ["counting"])
        self.assertImported(self.tech.into(v2, self.otherId))
        self.assertIn("DMR", cl.countingNames(self.tech.profile(self.techId)["columns"]))
        self.assertIn("DMR cells", cl.countingNames(self.tech.profile(self.otherId)["columns"]))


class TestEditedByHand(IssuedCase):
    def editIssued(self, change):
        path = self.tech.store().issuedPaths[self.issuedId("counting")]
        sc.setReadOnly(path, False)
        data = ut.readJson(path)
        change(data)
        path.write_text(json.dumps(data), encoding="utf-8")

    def testAValidEditIsLoaded(self):
        self.editIssued(renameFirst)
        self.tech.restart()
        for profileId in (self.techId, self.otherId):
            self.assertEqual(cl.countingNames(self.tech.profile(profileId)["columns"])[0], "Normal cells")

    def testAnInvalidEditIsReportedAndOtherProfilesStillLoad(self):
        self.editIssued(breakContent)
        lastProfile = self.tech.copy("Untouched")
        api = self.tech.restart()
        kinds = list(map(lambda x: x["kind"], api._notices))
        self.assertEqual(kinds.count("issuedUnreadable"), 1)
        self.assertEqual(kinds.count("profileUnreadable"), 2)
        self.assertFalse(self.tech.store().has(self.techId))
        self.assertFalse(self.tech.store().has(self.otherId))
        self.assertTrue(self.tech.store().has(lastProfile))

    def testAnEditThatBreaksOneProfileOnlyStopsThatOne(self):
        self.tech.api.removeKey(self.techId, "dmr", 0)
        self.editIssued(dropDmr)
        api = self.tech.restart()
        unreadable = list(filter(lambda x: x["kind"] == "profileUnreadable", api._notices))
        self.assertEqual(len(unreadable), 1)
        self.assertIn(".json", unreadable[0]["detail"])
        self.assertTrue(self.tech.store().has(self.techId))
        self.assertFalse(self.tech.store().has(self.otherId))


class TestSessionsRecordIssuedSections(IssuedCase):
    def testTheSessionNamesItsIssuedSections(self):
        self.tech.api.switchProfile(self.techId)
        session = self.tech.api._session.meta["sessions"][-1]
        recorded = list(map(lambda x: (x["section"], x["id"], x["version"], x["source"]), session["issued"]))
        expected = list(map(lambda x: (x, self.issuedId(x), 1, SOURCE), ["fields", "counting", "calculated"]))
        self.assertEqual(recorded, expected)

    def testTheMetadataFormatWentUp(self):
        # Step 7 raised it to 3 for the issued sections; step 8 to 4 for the content hash (#41).
        self.assertEqual(md.META_FORMAT, 4)
        csvPath = self.tech.dataDir / "dummy.csv"
        self.tech.api.switchProfile(self.techId)
        ah.saveAsTo(self.tech.api, csvPath, "csv")
        data = ah.metaOf(csvPath)
        self.assertEqual(data["format"], 4)
        self.assertEqual(len(data["sessions"][-1]["issued"]), 3)

    def testAnImportIntoTheActiveProfileStartsANewSession(self):
        self.tech.api.switchProfile(self.techId)
        self.org.api.renameColumn(self.bullId, "dmr", "DMR cells", True)
        v2 = self.issue("v2.json", ["counting"])
        self.assertImported(self.tech.into(v2, self.techId))
        session = self.tech.api._session.meta["sessions"][-1]
        counting = list(filter(lambda x: x["section"] == "counting", session["issued"]))[0]
        self.assertEqual(counting["version"], 2)
        self.assertIn("DMR cells", cl.countingNames(self.tech.api._session.layout))


if __name__ == "__main__":
    unittest.main()
