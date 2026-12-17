# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import unittest

import ApiHelpers as ah
import TestUtils as tu

tu.addAppToPath()

import Columns as cl
import DataFiles as df

DEFAULT_HEADER = "SessionID,RecordID,Timestamp,AnimalID,Run #,Normal,Free Head,Abnormal Head,DMR,Proximal,Distal,Tail Defect,Midpiece Defect,Tail Coil,Total,Pct Normal,Target"
OTHER_PROFILE_ROWS = [
    "Timestamp,AnimalID,Run #,Normal,Vacuole,Score,Total,Target,Notes",
    "2026-01-01 10:00:00,Dummy-1,1,3,1,12.50,4,100,first",
    "2026-01-01 10:05:00,Dummy-1,2,1,0,7.0,1,100,",
]


def lines(path):
    ret = path.read_text(encoding="utf-8-sig").splitlines()
    return ret


def column(path, name):
    rows = list(map(lambda x: x.split(","), lines(path)))
    index = rows[0].index(name)
    ret = list(map(lambda x: x[index], rows[1:]))
    return ret


class ColumnCase(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()
        self.csvPath = self.dataDir / "dummy.csv"
        self.api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.close, self.api)
        state = self.api.copyProfile("leftHand", "Dummy profile")
        self.profileId = state["profileState"]["editId"]
        self.api.switchProfile(self.profileId)

    def close(self, api):
        api._cancelTimer()
        api._journal.close()

    def startFile(self, api=None):
        api = api or self.api
        for columnId in ["normal", "normal", "dmr"]:
            api.count(columnId)
        ah.saveAsTo(api, self.csvPath)
        api.finishRecord()
        api.count("normal")
        api.finishRecord()

    def layout(self):
        ret = self.api._profiles.get(self.profileId)["columns"]
        return ret

    def newId(self, name):
        ret = list(filter(lambda x: x["name"] == name, cl.allColumns(self.layout())))[0]["id"]
        return ret


class TestCountingColumns(ColumnCase):
    def testAddingAColumnAddsItEmpty(self):
        self.startFile()
        state = self.api.addColumn(self.profileId, " Vacuole ")
        self.assertEqual(state["columnAdded"], {"name": "Vacuole", "adopted": False})
        self.assertEqual(column(self.csvPath, "Vacuole"), ["", ""])
        self.assertEqual(lines(self.csvPath)[0], DEFAULT_HEADER.replace(",Tail Coil,", ",Tail Coil,Vacuole,"))
        vacuole = self.newId("Vacuole")
        self.api.count(vacuole)
        self.api.count(vacuole)
        self.api.count("normal")
        self.api.finishRecord()
        self.assertEqual(column(self.csvPath, "Vacuole"), ["", "", "2"])
        self.assertEqual(column(self.csvPath, "Total"), ["3", "1", "3"])
        self.assertEqual(len(df.scanTable(df.readTable(self.csvPath), self.layout())), 0)
        self.assertIsNone(df.readCsv(self.csvPath, self.layout())["Vacuole"].iloc[0])

    def testANewColumnHasNoKeyYet(self):
        state = self.api.addColumn(self.profileId, "Vacuole")
        actions = state["profileState"]["edited"]["actions"]
        added = list(filter(lambda x: x["name"] == "Vacuole", actions))[0]
        self.assertEqual((added["section"], added["keys"]), ("counting", []))
        self.assertNotIn(added["id"], state["profileState"]["active"]["pressMap"].values())

    def testRenameAsksThenRenamesInTheFile(self):
        self.startFile()
        before = self.csvPath.read_text(encoding="utf-8-sig")
        state = self.api.renameColumn(self.profileId, "dmr", "DMR cells")
        info = state["confirmRename"]
        self.assertEqual((info["old"], info["new"], info["inUse"], info["rows"]), ("DMR", "DMR cells", True, 2))
        self.assertEqual(info["dependents"], ["Total", "Pct Normal"])
        self.assertEqual(self.csvPath.read_text(encoding="utf-8-sig"), before)
        self.assertEqual(cl.nameOf(self.layout(), "dmr"), "DMR")
        state = self.api.renameColumn(self.profileId, "dmr", "DMR cells", True)
        self.assertEqual(state["columnRenamed"], {"old": "DMR", "new": "DMR cells"})
        self.assertEqual(lines(self.csvPath)[0], DEFAULT_HEADER.replace(",DMR,", ",DMR cells,"))
        self.assertEqual(column(self.csvPath, "DMR cells"), ["1", "0"])
        self.api.count("dmr")
        self.assertEqual(self.api._session.current["DMR cells"], 1)

    def testRemovingKeepsTheColumnInTheFile(self):
        self.startFile()
        state = self.api.removeColumn(self.profileId, "dmr")
        self.assertEqual(state["confirmRemove"]["changed"], ["Total", "Pct Normal"])
        self.assertIn("DMR", self.layout()["counting"][3]["name"])
        self.api.removeColumn(self.profileId, "dmr", True)
        self.assertNotIn("dmr", cl.countingIds(self.layout()))
        self.assertEqual(lines(self.csvPath)[0], DEFAULT_HEADER.replace(",DMR,", ",") + ",DMR")
        self.assertEqual(column(self.csvPath, "DMR"), ["1", "0"])
        self.assertEqual(column(self.csvPath, "Total"), ["2", "1"])
        self.api.count("normal")
        state = self.api.finishRecord()
        self.assertEqual(column(self.csvPath, "DMR"), ["1", "0", ""])
        greyed = list(filter(lambda x: x["name"] == "DMR", state["columns"]))[0]
        self.assertEqual((greyed["kind"], greyed["id"]), ("other", None))
        self.assertNotIn("dmr", self.api._profileState()["active"]["pressMap"].values())

    def testRemovingRemovesTheCalculationsThatUseIt(self):
        self.startFile()
        info = self.api.removeColumn(self.profileId, "normal")["confirmRemove"]
        self.assertEqual(info["removed"], ["Normal", "Pct Normal"])
        self.api.removeColumn(self.profileId, "normal", True)
        self.assertEqual(cl.calculatedNames(self.layout()), ["Total"])
        self.assertEqual(column(self.csvPath, "Pct Normal"), ["66.67", "100.00"])
        self.api.count("dmr")
        self.api.finishRecord()
        self.assertEqual(column(self.csvPath, "Pct Normal"), ["66.67", "100.00", ""])
        self.assertEqual(column(self.csvPath, "Normal"), ["2", "1", ""])

    def testReorderingRewritesTheFile(self):
        self.startFile()
        self.api.moveColumn(self.profileId, "dmr", -1)
        self.api.moveColumn(self.profileId, "dmr", -1)
        self.assertEqual(lines(self.csvPath)[0], DEFAULT_HEADER.replace("Normal,Free Head,Abnormal Head,DMR", "Normal,DMR,Free Head,Abnormal Head"))
        self.assertEqual(column(self.csvPath, "DMR"), ["1", "0"])

    def testColumnsWaitForAnEmptyRecord(self):
        self.api.count("normal")
        for state in [
            self.api.addColumn(self.profileId, "Vacuole"),
            self.api.removeColumn(self.profileId, "dmr"),
            self.api.renameColumn(self.profileId, "dmr", "X"),
            self.api.moveColumn(self.profileId, "dmr", 1),
            self.api.setTargetColumn(self.profileId, "normal"),
            self.api.addPercentColumns(self.profileId, "total"),
        ]:
            self.assertTrue(state["columnsBlocked"])
        self.assertEqual(self.layout(), cl.defaultLayout())

    def testOtherProfilesDontTouchTheOpenFile(self):
        self.startFile()
        before = self.csvPath.read_text(encoding="utf-8-sig")
        other = self.api.copyProfile("leftHand", "Other profile")["profileState"]["editId"]
        self.api.count("normal")
        state = self.api.removeColumn(other, "dmr", True)
        self.assertNotIn("columnsBlocked", state)
        self.assertEqual(self.csvPath.read_text(encoding="utf-8-sig"), before)
        self.assertEqual(self.api._session.layout, cl.defaultLayout())

    def testExamplesStayLocked(self):
        with self.assertLogs(level="ERROR"):
            state = self.api.addColumn("leftHand", "Vacuole")
        self.assertEqual(state["error"]["action"], "columns")

    def testNameProblemsAreReturned(self):
        self.assertEqual(self.api.addColumn(self.profileId, "total")["columnProblem"], {"kind": "nameTaken", "name": "total"})
        self.assertEqual(self.api.addColumn(self.profileId, "SessionID")["columnProblem"]["kind"], "nameManaged")


class TestCalculatedColumns(ColumnCase):
    def testAddingASumAndARatioFillsEveryRow(self):
        self.startFile()
        state = self.api.saveCalculated(self.profileId, None, {"name": "Abnormal", "type": "sum", "inputs": ["freeHead", "abnormalHead", "dmr"]})
        self.assertEqual(state["calculatedSaved"], {"name": "Abnormal", "added": True})
        abnormal = self.newId("Abnormal")
        self.api.saveCalculated(self.profileId, None, {"name": "Abnormal ratio", "type": "ratio", "numerator": abnormal, "denominator": "normal", "scale": "plain", "decimals": 1})
        self.assertEqual(column(self.csvPath, "Abnormal"), ["1", "0"])
        self.assertEqual(column(self.csvPath, "Abnormal ratio"), ["0.5", "0.0"])
        self.api.count("dmr")
        current = self.api.count("dmr")["current"]
        self.assertEqual(current["values"][abnormal], "2")
        self.assertEqual(current["values"][self.newId("Abnormal ratio")], "")

    def testChangingADefinitionWarnsAndRecalculates(self):
        self.startFile()
        definition = {"name": "Pct Normal", "type": "ratio", "numerator": "normal", "denominator": "total", "scale": "plain", "decimals": 3}
        info = self.api.saveCalculated(self.profileId, "pctNormal", definition)["confirmCalculated"]
        self.assertEqual((info["redefined"], info["renamed"], info["rows"]), (True, False, 2))
        self.assertEqual(column(self.csvPath, "Pct Normal"), ["66.67", "100.00"])
        self.api.saveCalculated(self.profileId, "pctNormal", definition, True)
        changes = list(filter(lambda x: x["change"] == "redefined", ah.metaOf(self.csvPath)["columnChanges"]))
        self.assertEqual(len(changes), 1)
        self.assertEqual((changes[0]["column"], changes[0]["old"]["scale"], changes[0]["new"]["scale"]), ("Pct Normal", "percent", "plain"))
        self.assertEqual(changes[0]["session"], self.api._session.sessionId)
        self.assertEqual(column(self.csvPath, "Pct Normal"), ["0.667", "1.000"])

    def testRenamingInTheDialogIsRemoveAndAdd(self):
        self.startFile()
        definition = {"name": "Share normal", "type": "ratio", "numerator": "normal", "denominator": "total"}
        info = self.api.saveCalculated(self.profileId, "pctNormal", definition)["confirmCalculated"]
        self.assertTrue(info["renamed"])
        self.api.saveCalculated(self.profileId, "pctNormal", definition, True)
        self.assertEqual(column(self.csvPath, "Pct Normal"), ["66.67", "100.00"])
        self.assertEqual(column(self.csvPath, "Share normal"), ["66.67", "100.00"])
        self.assertEqual(lines(self.csvPath)[0].split(",")[-1], "Pct Normal")

    def testPercentShortcutFillsEveryRow(self):
        self.startFile()
        result = self.api.addPercentColumns(self.profileId, "total")["percentAdded"]
        self.assertEqual(len(result["added"]), 8)
        self.assertEqual(result["skipped"], ["Pct Normal"])
        self.assertEqual(column(self.csvPath, "Pct DMR"), ["33.33", "0.00"])

    def testTargetColumn(self):
        self.api.setTargetColumn(self.profileId, "normal")
        self.api.setTarget("2")
        self.assertFalse(self.api.count("dmr")["targetAlert"])
        self.assertFalse(self.api.count("normal")["targetAlert"])
        state = self.api.count("normal")
        self.assertTrue(state["targetAlert"])
        self.assertEqual((state["current"]["targetName"], state["current"]["targetValue"]), ("Normal", 2))
        self.api.clearCounts()
        self.assertEqual(self.api.setTargetColumn(self.profileId, "pctNormal")["columnProblem"]["kind"], "badTarget")


class TestAHeaderThatDiffersOnlyInCapitals(ColumnCase):
    def lowerCaseNormal(self):
        self.startFile()
        self.api.newFile()
        text = self.csvPath.read_text(encoding="utf-8-sig")
        self.csvPath.write_text(text.replace(",Normal,", ",normal,", 1), encoding="utf-8-sig", newline="")
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.close, api)
        api.switchProfile(self.profileId)
        ret = api
        return ret

    def testCounterAsksWhetherItsTheSameColumn(self):
        api = self.lowerCaseNormal()
        state = ah.openIn(api, self.csvPath)
        self.assertFalse(state["opened"])
        self.assertEqual(state["caseMatch"], {"fileName": "dummy.csv", "columns": [{"found": "normal", "profile": "Normal"}]})
        self.assertNotEqual(api._session.filePath, str(self.csvPath))

    def testYesRenamesTheFilesColumn(self):
        api = self.lowerCaseNormal()
        ah.openIn(api, self.csvPath)
        state = api.answerCase(True)
        self.assertTrue(state["opened"])
        api.count("normal")
        api.finishRecord()
        self.assertEqual(lines(self.csvPath)[0], DEFAULT_HEADER)
        self.assertEqual(column(self.csvPath, "Normal"), ["2", "1", "1"])
        renamed = list(filter(lambda x: x["change"] == "renamed", ah.metaOf(self.csvPath)["columnChanges"]))
        self.assertEqual(list(map(lambda x: (x["old"], x["new"]), renamed)), [("normal", "Normal")])
        self.assertIsNotNone(renamed[0]["session"])

    def testNoKeepsBoth(self):
        api = self.lowerCaseNormal()
        ah.openIn(api, self.csvPath)
        state = api.answerCase(False)
        self.assertTrue(state["opened"])
        self.assertEqual(state["columnsNotice"]["greyed"], ["normal"])
        self.assertIn("Normal", state["columnsNotice"]["added"])

    def testTheRenameIsReplayedAfterACrash(self):
        api = self.lowerCaseNormal()
        ah.openIn(api, self.csvPath)
        api.answerCase(True)
        api.count("dmr")
        self.close(api)
        restarted = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.close, restarted)
        notice = restarted.recover()
        self.assertTrue(notice["saved"])
        self.assertEqual(lines(self.csvPath)[0], DEFAULT_HEADER)
        self.assertEqual(column(self.csvPath, "Normal")[:2], ["2", "1"])


class TestOpeningOtherFiles(ColumnCase):
    def writeOther(self):
        self.csvPath.write_text("\r\n".join(OTHER_PROFILE_ROWS) + "\r\n", encoding="utf-8-sig", newline="")

    def testEveryColumnIsKept(self):
        self.writeOther()
        state = ah.openIn(self.api, self.csvPath)
        notice = state["columnsNotice"]
        self.assertTrue(state["opened"])
        self.assertEqual(notice["greyed"], ["Vacuole", "Score", "Notes"])
        self.assertEqual(notice["added"][:5], ["SessionID", "RecordID", "Free Head", "Abnormal Head", "DMR"])
        self.assertIn("Pct Normal", notice["added"])
        self.assertEqual(notice["recalculated"], [{"name": "Total", "rows": 1}])
        self.assertEqual(list(map(lambda x: x["kind"], state["columns"]))[-3:], ["other", "other", "other"])
        self.api.count("dmr")
        self.api.finishRecord()
        self.assertEqual(column(self.csvPath, "Score"), ["12.50", "7.0", ""])
        self.assertEqual(column(self.csvPath, "Notes"), ["first", "", ""])
        self.assertEqual(column(self.csvPath, "Vacuole"), ["1", "0", ""])
        self.assertEqual(column(self.csvPath, "DMR"), ["", "", "1"])
        self.assertEqual(column(self.csvPath, "Total"), ["3", "1", "1"])
        self.assertEqual(column(self.csvPath, "Pct Normal"), ["100.00", "100.00", "0.00"])

    def testOpeningKeepsEveryValueAndAddsTheIdColumns(self):
        self.writeOther()
        state = ah.openIn(self.api, self.csvPath)
        self.assertEqual(state["columnsNotice"]["added"][:2], ["SessionID", "RecordID"])
        self.assertEqual(lines(self.csvPath)[0].split(",")[:3], ["SessionID", "RecordID", "Timestamp"])
        self.assertEqual(column(self.csvPath, "Score"), ["12.50", "7.0"])
        self.assertEqual(column(self.csvPath, "Notes"), ["first", ""])

    def testRecalculatedValuesAreReported(self):
        self.startFile()
        text = self.csvPath.read_text(encoding="utf-8-sig").replace(",3,66.67,", ",9,66.67,")
        self.csvPath.write_text(text, encoding="utf-8-sig")
        state = ah.openIn(self.api, self.csvPath)
        self.assertEqual(state["columnsNotice"]["recalculated"], [{"name": "Total", "rows": 1}])
        self.assertEqual(state["columnsNotice"]["greyed"], [])

    def testMatchingFileHasNoNotice(self):
        self.startFile()
        self.assertIsNone(ah.openIn(self.api, self.csvPath)["columnsNotice"])

    def testFileCheckWithAnotherProfilesColumns(self):
        rows = list(OTHER_PROFILE_ROWS)
        rows[1] = rows[1].replace(",first", ",fir​st ")
        self.csvPath.write_text("\r\n".join(rows) + "\r\n", encoding="utf-8-sig", newline="")
        check = ah.openIn(self.api, self.csvPath)["fileCheck"]
        self.assertEqual(list(map(lambda x: (x["row"], x["column"]), check["problems"])), [(2, "Notes")])
        self.assertEqual(check["drops"], [])
        state = self.api.cleanUpFile()
        self.assertTrue(state["cleaned"])
        self.assertEqual(column(self.csvPath, "Notes"), ["first", ""])
        self.assertEqual(column(self.csvPath, "Score"), ["12.50", "7.0"])

    def testEmptyCountsAreNotProblems(self):
        self.csvPath.write_text(DEFAULT_HEADER + "\r\nS1,S1-0001,2026-01-01 10:00:00,Dummy-1,1,2,,,,,,,,,2,100.00,100\r\n", encoding="utf-8-sig", newline="")
        problems = df.scanTable(df.readTable(self.csvPath), self.layout())
        self.assertEqual(len(problems), 0)
        self.csvPath.write_text(DEFAULT_HEADER + '\r\nS1,S1-0001,2026-01-01 10:00:00,Dummy-1,1,2,"",,,,,,,,2,100.00,100\r\n', encoding="utf-8-sig", newline="")
        problems = df.scanTable(df.readTable(self.csvPath), self.layout())
        self.assertEqual(list(problems["kinds"]), [["emptyString"]])
        self.csvPath.write_text(DEFAULT_HEADER + "\r\nS1,S1-0001,2026-01-01 10:00:00,Dummy-1,1,2,x,,,,,,,,2,100.00,100\r\n", encoding="utf-8-sig", newline="")
        problems = df.scanTable(df.readTable(self.csvPath), self.layout())
        self.assertEqual(list(problems["kinds"]), [["notANumber"]])

    def testAddingAColumnTheFileHas(self):
        self.writeOther()
        ah.openIn(self.api, self.csvPath)
        state = self.api.addColumn(self.profileId, "Vacuole")
        self.assertEqual(state["columnAdded"], {"name": "Vacuole", "adopted": True})
        self.assertEqual(column(self.csvPath, "Vacuole"), ["1", "0"])
        self.assertEqual(column(self.csvPath, "Total"), ["4", "1"])
        problem = self.api.addColumn(self.profileId, "Notes")["columnProblem"]
        self.assertEqual(problem, {"kind": "nameInFile", "name": "Notes"})
        problem = self.api.saveCalculated(self.profileId, None, {"name": "score", "type": "sum", "inputs": "all"})["columnProblem"]
        self.assertEqual(problem, {"kind": "nameInFile", "name": "Score"})
        problem = self.api.renameColumn(self.profileId, "dmr", "Score")["columnProblem"]
        self.assertEqual(problem["kind"], "nameInFile")


class TestSwitchingProfiles(ColumnCase):
    def testSameColumnsSwitchQuietly(self):
        self.startFile()
        state = self.api.switchProfile("rightHand")
        self.assertTrue(state["switched"])
        self.assertIsNone(state["columnsNotice"])

    def testDifferentColumnsOfferANewFile(self):
        self.api.addColumn(self.profileId, "Vacuole")
        self.startFile()
        before = self.csvPath.read_text(encoding="utf-8-sig")
        state = self.api.switchProfile("leftHand")
        self.assertEqual(state["switchChoice"], {"profileId": "leftHand", "name": "Left hand"})
        self.assertFalse(state["switched"])
        self.assertEqual(self.api._settings["profile"], self.profileId)
        self.assertEqual(self.csvPath.read_text(encoding="utf-8-sig"), before)
        self.api.newFile()
        self.assertTrue(self.api.switchProfile("leftHand")["switched"])

    def testUsingItInThisFile(self):
        self.api.addColumn(self.profileId, "Vacuole")
        self.startFile()
        state = self.api.switchProfile("leftHand", "useHere")
        self.assertTrue(state["switched"])
        self.assertEqual(state["columnsNotice"]["greyed"], ["Vacuole"])
        self.assertEqual(lines(self.csvPath)[0], DEFAULT_HEADER + ",Vacuole")
        self.assertEqual(column(self.csvPath, "Vacuole"), ["0", "0"])
        self.api.count("normal")
        self.api.finishRecord()
        self.assertEqual(column(self.csvPath, "Vacuole"), ["0", "0", ""])

    def testNothingOpenSwitchesQuietly(self):
        self.api.addColumn(self.profileId, "Vacuole")
        state = self.api.switchProfile("leftHand")
        self.assertTrue(state["switched"])
        self.assertEqual(self.api._session.layout, cl.defaultLayout())


class TestRecoveryAfterColumnChanges(ColumnCase):
    def testColumnChangesAreReplayed(self):
        self.startFile()
        with self.csvPath.open("rb"):
            self.api.addColumn(self.profileId, "Vacuole")
            vacuole = self.newId("Vacuole")
            self.api.count(vacuole)
            self.api.count("dmr")
            self.api.finishRecord()
            self.api.renameColumn(self.profileId, "dmr", "DMR cells", True)
            self.api.removeColumn(self.profileId, "normal", True)
            self.api.count(vacuole)
            self.api.count("dmr")
            self.api.count("dmr")
        expected = self.api._session.savedFrame()
        self.assertIn("columns", ah.journalOps(self.api))
        self.close(self.api)

        restarted = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.close, restarted)
        notice = restarted.recover()
        self.assertEqual(notice["kind"], "recovered")
        self.assertTrue(notice["saved"])
        self.assertEqual(notice["changes"]["columns"], 3)
        saved = df.readTable(self.csvPath)
        self.assertEqual(saved.header, list(expected.columns))
        self.assertEqual(column(self.csvPath, "Vacuole"), ["", "", "1", "1"])
        self.assertEqual(column(self.csvPath, "DMR cells"), ["1", "0", "1", "2"])
        self.assertEqual(column(self.csvPath, "Normal"), ["2", "1", "0", ""])
        self.assertEqual(column(self.csvPath, "Total"), ["1", "0", "2", "3"])
        self.assertEqual(restarted._session.layout, self.layout())

    def testRecoveryUsesTheJournalsColumnsNotTheProfiles(self):
        self.startFile()
        with self.csvPath.open("rb"):
            self.api.addColumn(self.profileId, "Vacuole")
            self.api.count(self.newId("Vacuole"))
            self.api.finishRecord()
        self.close(self.api)
        self.api._profiles.setColumns(self.profileId, cl.defaultLayout())

        restarted = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.close, restarted)
        notice = restarted.recover()
        self.assertTrue(notice["saved"])
        self.assertEqual(column(self.csvPath, "Vacuole"), ["", "", "1"])
        self.assertEqual(restarted._session.layout, cl.defaultLayout())

    def testTheRecoveryMessageListsTheColumnChanges(self):
        # Issue #7: the records switched to the profile's columns, and only the log said so.
        self.startFile()
        with self.csvPath.open("rb"):
            self.api.addColumn(self.profileId, "Vacuole")
            self.api.count(self.newId("Vacuole"))
            self.api.finishRecord()
        self.close(self.api)
        self.api._profiles.setColumns(self.profileId, cl.defaultLayout())

        restarted = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.close, restarted)
        notice = restarted.recover()
        self.assertEqual(notice["columns"]["greyed"], ["Vacuole"])
        self.assertEqual(notice["columns"]["fileName"], self.csvPath.name)
        self.assertEqual(restarted.init()["notices"][-1]["columns"]["greyed"], ["Vacuole"])

    def testNoColumnChangesNoList(self):
        self.startFile()
        with self.csvPath.open("rb"):
            self.api.count("normal")
            self.api.finishRecord()
        self.close(self.api)
        restarted = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.close, restarted)
        notice = restarted.recover()
        self.assertEqual(notice["kind"], "recovered")
        self.assertIsNone(notice["columns"])


if __name__ == "__main__":
    unittest.main()
