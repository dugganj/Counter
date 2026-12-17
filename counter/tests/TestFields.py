# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import copy
import json
import unittest
from unittest import mock

import ApiHelpers as ah
import TestUtils as tu

tu.addAppToPath()

import Columns as cl
import DataFiles as df
import Engine as en
import Settings as st
import Fields as fd


def fieldDefinition(name, **settings):
    ret = {"name": name, "type": "text", "level": "record", "fill": "typed", "required": False, "default": None, **settings}
    return ret


def layoutWith(*definitions):
    layout = cl.defaultLayout()
    for definition in definitions:
        layout, _ = cl.saveField(layout, None, definition)
    return layout


def fieldId(layout, name):
    ret = cl.fieldByName(layout, name)["id"]
    return ret


class TestTypes(unittest.TestCase):
    def testEachTypeIsCleanedAndKept(self):
        cases = [
            ("text", "  Bull \t 7 ", "Bull 7"),
            ("whole", " 12 ", 12),
            ("whole", "-3", -3),
            ("decimal", "2.50", "2.50"),
            ("datetime", "2026-11-02 14:30:05", "2026-11-02 14:30:05"),
            ("datetime", "2026-11-02 14:30", "2026-11-02 14:30:00"),
            ("datetime", "2026-11-02", "2026-11-02 00:00:00"),
        ]
        for kind, value, expected in cases:
            self.assertEqual(fd.parseValue({"type": kind}, value), expected, (kind, value))
        self.assertEqual(fd.parseValue({"type": "choice", "choices": ["Fresh", "Frozen"]}, " frozen "), "Frozen")

    def testWrongTypeIsRefusedSayingWhatIsExpected(self):
        cases = [("whole", "2.5", "badWhole"), ("whole", "twelve", "badWhole"), ("decimal", "1,5", "badDecimal"), ("datetime", "02/11/2026", "badDatetime"), ("datetime", "2026-13-01", "badDatetime")]
        for kind, value, problem in cases:
            with self.assertRaises(fd.ValueProblem) as caught:
                fd.parseValue({"type": kind}, value)
            self.assertEqual(caught.exception.kind, problem, (kind, value))
        with self.assertRaises(fd.ValueProblem) as caught:
            fd.parseValue({"type": "choice", "choices": ["Fresh", "Frozen"]}, "Thawed")
        self.assertEqual(caught.exception.details["choices"], ["Fresh", "Frozen"])

    def testEmptyIsNoValue(self):
        for kind in fd.TYPES:
            self.assertIsNone(fd.parseValue({"type": kind, "choices": ["A"]}, " ​ "))


class TestDefinitions(unittest.TestCase):
    def testExamplesHaveAnimalIdAndRunNumber(self):
        fields = cl.defaultLayout()["fields"]
        self.assertEqual(list(map(lambda x: (x["name"], x["level"], x["fill"], x["type"]), fields)), [("AnimalID", "record", "carried", "text"), ("Run #", "record", "countUp", "whole")])
        self.assertEqual(fields[1]["resetOn"], "animalId")

    def testOnlyRecordFieldsCountUpOrAreStamped(self):
        for level in ["session", "file"]:
            for fill, kind in [("countUp", "whole"), ("stamped", "datetime")]:
                with self.assertRaises(cl.ColumnProblem) as caught:
                    cl.saveField(cl.defaultLayout(), None, fieldDefinition("Slide", level=level, fill=fill, type=kind))
                self.assertEqual(caught.exception.kind, "fillNeedsRecord")

    def testFillDecidesTheType(self):
        for fill, problem in [("countUp", "countUpNeedsType"), ("stamped", "stampedNeedsType")]:
            with self.assertRaises(cl.ColumnProblem) as caught:
                cl.saveField(cl.defaultLayout(), None, fieldDefinition("Slide", fill=fill))
            self.assertEqual(caught.exception.kind, problem)

    def testChoices(self):
        for choices, problem in [([], "choicesEmpty"), (["  ", ""], "choicesEmpty"), (["A", "a"], "choicesRepeated")]:
            with self.assertRaises(cl.ColumnProblem) as caught:
                cl.saveField(cl.defaultLayout(), None, fieldDefinition("Stain", type="choice", choices=choices))
            self.assertEqual(caught.exception.kind, problem)
        layout = layoutWith(fieldDefinition("Stain", type="choice", choices=[" Eosin ", "", "Nigrosin"]))
        self.assertEqual(cl.fieldByName(layout, "Stain")["choices"], ["Eosin", "Nigrosin"])

    def testDefaultMustFitTheType(self):
        with self.assertRaises(cl.ColumnProblem) as caught:
            cl.saveField(cl.defaultLayout(), None, fieldDefinition("Slides", type="whole", default="many"))
        self.assertEqual(caught.exception.kind, "badDefault")
        layout = layoutWith(fieldDefinition("Slides", type="whole", default=" 7 "))
        self.assertEqual(cl.fieldByName(layout, "Slides")["default"], 7)

    def testResetMustBeAnotherRecordField(self):
        layout = layoutWith(fieldDefinition("Lab", level="session"))
        lab = fieldId(layout, "Lab")
        for resetOn in [lab, "nothing"]:
            with self.assertRaises(cl.ColumnProblem) as caught:
                cl.saveField(layout, None, fieldDefinition("Slide no", type="whole", fill="countUp", resetOn=resetOn))
            self.assertEqual(caught.exception.kind, "badReset")
        with self.assertRaises(cl.ColumnProblem) as caught:
            cl.saveField(layout, "runNumber", fieldDefinition("Run #", type="whole", fill="countUp", resetOn="runNumber"))
        self.assertEqual(caught.exception.kind, "badReset")
        with self.assertRaises(cl.ColumnProblem) as caught:
            cl.saveField(layout, "animalId", fieldDefinition("AnimalID", level="session"))
        self.assertEqual(caught.exception.kind, "resetUsed")

    def testNamesFollowTheColumnRules(self):
        cases = [("", "nameEmpty"), ("Normal", "nameTaken"), ("total", "nameTaken"), ("animalid", "nameTaken"), ("sessionid", "nameManaged"), ("RecordID", "nameManaged"), ("timestamp", "nameManaged"), ("Target", "nameManaged")]
        for level in ["record", "session", "file"]:
            for name, problem in cases:
                with self.assertRaises(cl.ColumnProblem) as caught:
                    cl.saveField(cl.defaultLayout(), None, fieldDefinition(name, level=level))
                self.assertEqual(caught.exception.kind, problem, (level, name))
        layout = layoutWith(fieldDefinition("  Lab ​  room ", level="file"))
        self.assertEqual(cl.fieldsAt(layout, "file")[0]["name"], "Lab room")
        with self.assertRaises(cl.ColumnProblem) as caught:
            cl.addCounting(layout, "LAB ROOM")
        self.assertEqual(caught.exception.kind, "nameTaken")

    def testRemovingTheResetFieldStopsTheReset(self):
        layout, report = cl.removeField(cl.defaultLayout(), "animalId")
        self.assertIsNone(cl.fieldByName(layout, "Run #")["resetOn"])
        self.assertEqual(report["changed"], ["Run #"])
        self.assertEqual(report["level"], "record")

    def testReorderingChangesTheColumnOrder(self):
        layout = cl.moveColumn(cl.defaultLayout(), "runNumber", -1)
        self.assertEqual(cl.fileOrder(layout, [])[3:5], ["Run #", "AnimalID"])

    def testStoredAsSettings(self):
        layout = layoutWith(
            fieldDefinition("Lab", level="file", required=True, default="North"),
            fieldDefinition("Stain", level="session", type="choice", choices=["Eosin", "Nigrosin"], fill="carried"),
            fieldDefinition("Slide", type="whole", fill="countUp", resetOn="animalId"),
            fieldDefinition("Fixed", type="datetime", fill="stamped"),
            fieldDefinition("Weight", type="decimal", default="2.5"),
        )
        again = cl.normalLayout(json.loads(json.dumps(layout)))
        self.assertEqual(again, layout)
        self.assertEqual(cl.fieldByName(again, "Weight")["default"], "2.5")

    def testOlderProfilesGetTheExampleFields(self):
        raw = copy.deepcopy(cl.DEFAULT_LAYOUT)
        del raw["fields"]
        self.assertEqual(cl.normalLayout(raw)["fields"], cl.defaultLayout()["fields"])


class TestFilling(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(cl, "nextId", tu.oldStyleIds)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.layout = layoutWith(
            fieldDefinition("Slide", default="S-1"),
            fieldDefinition("Weight", type="decimal"),
            fieldDefinition("Fixed", type="datetime", fill="stamped"),
            fieldDefinition("Smear", type="whole", fill="countUp", resetOn="col1"),
        )
        self.session = en.Session(layout=self.layout)
        self.session.startSession(tu.sessionEntry())

    def finishWith(self, column="normal"):
        self.session.count(column)
        self.session.finishRecord()

    def testTypedStartsFromItsDefault(self):
        self.assertEqual(self.session.current["Slide"], "S-1")
        self.session.setField("col2", "3.25")
        self.finishWith()
        self.assertEqual(self.session.current["Weight"], None)
        self.assertEqual(self.session.records.iloc[0]["Weight"], "3.25")

    def testCarriedOver(self):
        self.session.setField("animalId", "Bull-1")
        self.finishWith()
        self.assertEqual(self.session.current["AnimalID"], "Bull-1")

    def testCountingUpAndBackToOne(self):
        self.finishWith()
        self.finishWith()
        self.assertEqual(list(self.session.records["Smear"]), [1, 2])
        self.assertEqual(self.session.current["Smear"], 3)
        self.session.setField("col1", "S-2")
        self.assertEqual(self.session.current["Smear"], 1)
        self.assertEqual(self.session.current["Run #"], 3)

    def testChangingTheResetFieldFinishesARecordWithCounts(self):
        self.session.count("normal")
        self.assertTrue(self.session.setField("col1", "S-2"))
        self.assertEqual(len(self.session.records), 1)
        self.assertEqual(self.session.records.iloc[0]["Slide"], "S-1")
        self.assertEqual((self.session.current["Slide"], self.session.current["Smear"]), ("S-2", 1))

    def testOtherFieldsDontFinishTheRecord(self):
        self.session.count("normal")
        self.assertTrue(self.session.setField("col2", "1.5"))
        self.assertEqual(len(self.session.records), 0)
        self.assertEqual(self.session.current["Normal"], 1)

    def testStampedWhenTheRecordIsCreated(self):
        self.session.fixedTime = "2026-03-04 05:06:07"
        self.finishWith()
        self.assertEqual(self.session.current["Fixed"], "2026-03-04 05:06:07")
        self.assertEqual(self.session.current["Fixed"], self.session.current["Timestamp"])
        self.session.fixedTime = "2026-03-04 05:09:00"
        self.session.count("normal")
        self.assertEqual(self.session.current["Fixed"], "2026-03-04 05:06:07")

    def testWrongTypeIsRefusedByTheEngine(self):
        with self.assertRaises(fd.ValueProblem):
            self.session.setField("col2", "heavy")

    def testNumbersAreWrittenAsNumbers(self):
        self.session.setField("col2", "0.75")
        self.finishWith()
        path = tu.newDataDir() / "numbers.csv"
        df.saveCsv(self.session.savedFrame(), path, self.layout)
        table = df.readTable(path)
        self.assertFalse(table.quoted.to_numpy().any())
        header = table.header
        self.assertEqual(table.values.iloc[0, header.index("Weight")], "0.75")
        self.assertEqual(table.values.iloc[0, header.index("Smear")], "1")


class FieldsCase(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()
        self.csvPath = self.dataDir / "dummy.csv"
        self.api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.close, self.api)
        state = self.api.copyProfile("leftHand", "Dummy fields")
        self.profileId = state["profileState"]["editId"]
        self.api.switchProfile(self.profileId)

    def close(self, api):
        api._cancelTimer()
        api._journal.close()

    def addField(self, name, **settings):
        state = self.api.saveField(self.profileId, None, fieldDefinition(name, **settings))
        self.assertIn("fieldSaved", state, state.get("columnProblem"))
        ret = fieldId(self.api._session.layout, name)
        return ret

    def startFile(self):
        self.api.count("normal")
        ah.saveAsTo(self.api, self.csvPath)
        self.api.finishRecord()

    def header(self):
        ret = self.csvPath.read_text(encoding="utf-8-sig").splitlines()[0].split(",")
        return ret


class TestFieldsInTheApp(FieldsCase):
    def testARequiredRecordFieldIsCheckedWhenTheRecordIsFinished(self):
        # D8.1 (#8), replacing D5.8: counting is never refused; finishing is, while a required field is empty.
        slide = self.addField("Slide", required=True)
        state = self.api.count("normal")
        self.assertNotIn("requiredMissing", state)
        self.assertEqual(state["current"]["counted"], 1)
        state = self.api.finishRecord()
        self.assertFalse(state["finished"])
        self.assertEqual(state["requiredMissing"], {"names": ["Slide"], "action": "finish"})
        self.assertEqual(state["current"]["counted"], 1)
        self.api.setFieldValue(slide, "S-2")
        self.assertTrue(self.api.finishRecord()["finished"])

    def testRequiredSessionAndFileFieldsAreCheckedAtTheFinishToo(self):
        lab = self.addField("Lab", level="file", required=True)
        stain = self.addField("Stain", level="session", required=True)
        self.assertEqual(self.api.count("normal")["current"]["counted"], 1)
        self.assertEqual(self.api.finishRecord()["requiredMissing"]["names"], ["Lab", "Stain"])
        self.api.setFieldValue(lab, "North")
        self.assertEqual(self.api.finishRecord()["requiredMissing"]["names"], ["Stain"])

    def testWrongTypeIsRefusedWhenEntered(self):
        weight = self.addField("Weight", type="decimal")
        state = self.api.setFieldValue(weight, "heavy")
        self.assertEqual(state["fieldProblem"], {"name": "Weight", "kind": "badDecimal", "value": "heavy"})
        self.assertEqual(state["current"]["fields"][weight], "")

    def testValuesAreCleaned(self):
        state = self.api.setFieldValue("animalId", "  Bull​  7 ")
        self.assertEqual(state["current"]["fields"]["animalId"], "Bull 7")

    def testDefaultsFillNewRecordsSessionsAndFiles(self):
        slide = self.addField("Slide", default="S-1")
        stain = self.addField("Stain", level="session", default="Eosin")
        lab = self.addField("Lab", level="file", default="North")
        self.api.newFile()
        state = self.api._state()
        self.assertEqual((state["current"]["fields"][slide], state["session"]["values"][stain], state["session"]["fileValues"][lab]), ("S-1", "Eosin", "North"))
        self.api.setFieldValue(slide, "S-9")
        self.api.count("normal")
        state = self.api.finishRecord()
        self.assertEqual(state["current"]["fields"][slide], "S-1")

    def testCarriedSessionAndFileValuesGoToTheNextFile(self):
        stain = self.addField("Stain", level="session", fill="carried")
        operatorNote = self.addField("Note", level="session")
        lab = self.addField("Lab", level="file", fill="carried")
        room = self.addField("Room", level="file")
        for field, value in [(stain, "Eosin"), (operatorNote, "first"), (lab, "North"), (room, "12")]:
            self.api.setFieldValue(field, value)
        self.assertTrue(self.api.newFile()["needsChoice"])
        state = self.api.newFile(True)
        self.assertEqual(state["session"]["values"], {stain: "Eosin", operatorNote: ""})
        self.assertEqual(state["session"]["fileValues"], {lab: "North", room: ""})

    def testSessionValueStartsANewSessionAndFileValueDoesNot(self):
        stain = self.addField("Stain", level="session")
        lab = self.addField("Lab", level="file")
        before = self.api._session.sessionId
        state = self.api.setFieldValue(lab, "North")
        self.assertEqual(state["fieldChanged"], {"name": "Lab", "value": "North", "file": True})
        self.assertEqual(self.api._session.sessionId, before)
        self.assertEqual(self.api._session.meta["fileValues"], {"Lab": "North"})
        state = self.api.setFieldValue(stain, "Eosin")
        self.assertTrue(state["fieldChanged"]["session"])
        self.assertNotEqual(self.api._session.sessionId, before)
        self.assertEqual(self.api._session.currentSession()["values"], {"Stain": "Eosin"})

    def testAddingAFieldWithAFileOpenAddsAnEmptyColumn(self):
        self.startFile()
        self.addField("Slide")
        self.assertEqual(self.header()[3:6], ["AnimalID", "Run #", "Slide"])
        rows = df.readCsv(self.csvPath, self.api._session.layout)
        self.assertEqual(list(rows["Slide"]), [""])

    def testRemovingAFieldKeepsItsColumnGreyed(self):
        self.startFile()
        state = self.api.removeColumn(self.profileId, "animalId")
        self.assertEqual(state["confirmRemove"]["changed"], ["Run #"])
        state = self.api.removeColumn(self.profileId, "animalId", True)
        self.assertEqual(self.header()[-1], "AnimalID")
        self.assertEqual(state["columns"][-1], {"name": "AnimalID", "kind": "other", "id": None, "color": None, "textColor": None})

    def testRenamingAFieldRenamesTheColumnAfterAsking(self):
        self.api.setFieldValue("animalId", "Bull-1")
        self.startFile()
        info = self.api.renameColumn(self.profileId, "animalId", "Animal")["confirmRename"]
        self.assertEqual((info["old"], info["new"], info["level"], info["dependents"]), ("AnimalID", "Animal", "record", ["Run #"]))
        self.assertEqual(self.header()[3], "AnimalID")
        self.api.renameColumn(self.profileId, "animalId", "Animal", True)
        self.assertEqual(self.header()[3], "Animal")
        self.assertEqual(list(df.readCsv(self.csvPath, self.api._session.layout)["Animal"]), ["Bull-1"])

    def testRenamingAFileFieldKeepsItsValue(self):
        lab = self.addField("Lab", level="file")
        self.api.setFieldValue(lab, "North")
        self.api.renameColumn(self.profileId, lab, "Laboratory", True)
        self.assertEqual(self.api._session.meta["fileValues"], {"Laboratory": "North"})

    def testReorderingFieldsRewritesTheFile(self):
        self.startFile()
        self.api.moveColumn(self.profileId, "runNumber", -1)
        self.assertEqual(self.header()[3:5], ["Run #", "AnimalID"])

    def testChangingAFieldsLevelAsksFirstWithAFileOpen(self):
        self.startFile()
        slide = self.addField("Slide")
        state = self.api.saveField(self.profileId, slide, fieldDefinition("Slide", level="session"))
        self.assertEqual(state["confirmField"]["oldLevel"], "record")
        self.api.saveField(self.profileId, slide, fieldDefinition("Slide", level="session"), True)
        self.assertEqual(self.header()[-1], "Slide")
        self.assertEqual(self.api._state()["columns"][-1]["kind"], "other")

    def testExampleProfilesStayLocked(self):
        state = self.api.saveField("leftHand", None, fieldDefinition("Slide"))
        self.assertEqual(state["error"]["action"], "columns")


class TestCarriedValuesAfterARestart(FieldsCase):
    # Issue #12 (D8.2): carried session and file values are kept between runs, per profile, in the settings.
    def restarted(self):
        self.close(self.api)
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.close, api)
        ret = api
        return ret

    def testASessionValueComesBack(self):
        stain = self.addField("Stain", level="session", fill="carried")
        self.api.setFieldValue(stain, "Eosin")
        api = self.restarted()
        self.assertEqual(api._session.sessionValues()["Stain"], "Eosin")

    def testAFileValueComesBack(self):
        lab = self.addField("Lab", level="file", fill="carried")
        self.api.setFieldValue(lab, "North")
        api = self.restarted()
        self.assertEqual(api._session.meta["fileValues"]["Lab"], "North")

    def testATypedValueDoesNot(self):
        slide = self.addField("Slide", level="session", fill="typed")
        self.api.setFieldValue(slide, "S-9")
        api = self.restarted()
        self.assertIsNone(api._session.sessionValues()["Slide"])

    def testEachProfileKeepsItsOwn(self):
        stain = self.addField("Stain", level="session", fill="carried")
        self.api.setFieldValue(stain, "Eosin")
        saved = json.loads((self.dataDir / st.SETTINGS_NAME).read_text(encoding="utf-8"))
        self.assertEqual(saved["format"], st.SETTINGS_FORMAT)
        self.assertEqual(saved["carried"][self.profileId]["session"], {"Stain": "Eosin"})

    def testFormatOneSettingsAreStillRead(self):
        (self.dataDir / st.SETTINGS_NAME).write_text('{"format": 1, "profile": "leftHand", "soundOn": false, "zoom": 1.0, "operator": "Dummy Operator"}', encoding="utf-8")
        settings, problem = st.loadSettings(self.dataDir, "stamp")
        self.assertIsNone(problem)
        self.assertEqual(settings["carried"], {})
        self.assertEqual(settings["widths"], {})
        self.assertEqual(settings["operator"], "Dummy Operator")


if __name__ == "__main__":
    unittest.main()
