# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import json
import os
import shutil
import unittest

import ApiHelpers as ah
import TestUtils as tu
from TestColumnFiles import OTHER_PROFILE_ROWS
from TestFields import FieldsCase, fieldDefinition

tu.addAppToPath()

import Columns as cl
import DataFiles as df
import Engine as en
import Metadata as md

STEP_FOUR_HEADER = "Timestamp,AnimalID,Run #,Normal,Free Head,Abnormal Head,DMR,Proximal,Distal,Tail Defect,Midpiece Defect,Tail Coil,Total,Pct Normal,Target"
STEP_FOUR_ROWS = [
    STEP_FOUR_HEADER,
    "2026-01-01 10:00:00,Dummy-1,1,3,0,0,1,0,0,0,0,0,4,75.00,100",
    "2026-01-01 10:05:00,Dummy-1,2,2,0,0,0,0,0,0,0,0,2,100.00,100",
]


def csvRows(path):
    ret = path.read_text(encoding="utf-8-sig").splitlines()
    return ret


def touchOutside(path, rows):
    path.write_text("\r\n".join(rows) + "\r\n", encoding="utf-8-sig", newline="")
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 5_000_000_000))


class MetaCase(FieldsCase):
    def metaPath(self):
        ret = md.metaPathFor(self.csvPath)
        return ret

    def meta(self):
        ret = ah.metaOf(self.csvPath)
        return ret

    def freshApi(self):
        api = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.close, api)
        ret = api
        return ret

    def startFile(self):
        self.csvPath = self.dataDir / "Bull-QC.csv"
        super().startFile()
        self.api.count("dmr")
        self.api.count("dmr")
        self.api.finishRecord()


class TestTheMetadataFile(MetaCase):
    def testEveryCsvHasAMetadataFileNamedAfterIt(self):
        self.startFile()
        self.assertTrue((self.dataDir / "Bull-QC.counter.json").exists())
        data = json.loads(self.metaPath().read_text(encoding="utf-8"))
        self.assertEqual(data["format"], md.META_FORMAT)
        self.assertEqual(data["csv"], "Bull-QC.csv")
        self.assertEqual(data["appVersion"], ah.mn.VERSION)
        self.assertIn("\n  ", self.metaPath().read_text(encoding="utf-8"))

    def testItHoldsTheSessionsAndValues(self):
        lab = self.addField("Lab", level="file")
        stain = self.addField("Stain", level="session")
        self.api.setFieldValue(lab, "North")
        self.api.setOperator("Dummy Operator")
        self.api.setFieldValue(stain, "Eosin")
        self.startFile()
        data = self.meta()
        self.assertEqual(data["fileValues"], {"Lab": "North"})
        session = data["sessions"][-1]
        self.assertEqual(set(session), {"id", "start", "end", "operator", "profile", "issued", "appVersion", "values"})
        self.assertEqual((session["operator"], session["values"], session["profile"]["name"]), ("Dummy Operator", {"Stain": "Eosin"}, "Dummy fields"))
        self.assertEqual(list(map(lambda x: x["name"], data["fields"])), ["Lab", "Stain"])
        rows = df.readCsv(self.csvPath, self.api._session.layout)
        self.assertEqual(set(rows["SessionID"]), {session["id"]})

    def testItRecordsEveryColumnWithItsKind(self):
        self.startFile()
        columns = dict(map(lambda x: (x["name"], x), self.meta()["columns"]))
        self.assertEqual(list(columns)[:5], ["SessionID", "RecordID", "Timestamp", "AnimalID", "Run #"])
        self.assertEqual(columns["SessionID"], {"name": "SessionID", "kind": "managed"})
        self.assertEqual(columns["Target"]["kind"], "managed")
        self.assertEqual(columns["Normal"], {"name": "Normal", "kind": "counting"})
        self.assertEqual(columns["Run #"]["definition"]["resetOn"], "AnimalID")
        self.assertEqual(columns["Pct Normal"]["definition"], {"name": "Pct Normal", "type": "ratio", "numerator": "Normal", "denominator": "Total", "scale": "percent", "decimals": 2})

    def testAColumnTheProfileDropsKeepsItsKind(self):
        self.startFile()
        self.api.removeColumn(self.profileId, "pctNormal", True)
        columns = dict(map(lambda x: (x["name"], x), self.meta()["columns"]))
        self.assertEqual(columns["Pct Normal"]["kind"], "calculated")
        self.assertEqual(self.api._state()["columns"][-1], {"name": "Pct Normal", "kind": "other", "id": None, "color": None, "textColor": None})

    def testACalculatedColumnIsNeverTakenOverAsCounts(self):
        self.startFile()
        self.api.saveCalculated(self.profileId, None, {"name": "Heads", "type": "sum", "inputs": ["freeHead", "abnormalHead"]})
        heads = cl.fieldByName(self.api._session.layout, "Heads") or list(filter(lambda x: x["name"] == "Heads", self.api._session.layout["calculated"]))[0]
        self.api.removeColumn(self.profileId, heads["id"], True)
        state = self.api.addColumn(self.profileId, "Heads")
        self.assertEqual(state["columnProblem"]["kind"], "nameInFileKind")
        self.assertEqual(state["columnProblem"]["recordedName"], "calculated")

    def testAnUnknownColumnCanStillBeTakenOver(self):
        self.csvPath.write_text("\r\n".join(OTHER_PROFILE_ROWS) + "\r\n", encoding="utf-8-sig", newline="")
        ah.openIn(self.api, self.csvPath)
        self.assertEqual(self.api._session.columnKind("Vacuole"), "unknown")
        self.assertTrue(self.api.addColumn(self.profileId, "Vacuole")["columnAdded"]["adopted"])
        self.assertEqual(self.api._session.columnKind("Vacuole"), "counting")

    def testColumnChangesAreRecorded(self):
        self.startFile()
        sessionId = self.api._session.sessionId
        self.api.addColumn(self.profileId, "Vacuole")
        self.api.renameColumn(self.profileId, "dmr", "DMR cells", True)
        self.api.moveColumn(self.profileId, "tailCoil", -1)
        self.api.saveCalculated(self.profileId, "pctNormal", {"name": "Pct Normal", "type": "ratio", "numerator": "normal", "denominator": "total", "decimals": 1}, True)
        self.api.removeColumn(self.profileId, "distal", True)
        changes = self.meta()["columnChanges"]
        kinds = list(map(lambda x: (x["change"], x.get("column")), changes))
        self.assertEqual(kinds, [("added", "Vacuole"), ("renamed", "DMR cells"), ("reordered", None), ("redefined", "Pct Normal"), ("removed", "Distal")])
        self.assertEqual(changes[1]["old"], "DMR")
        self.assertEqual((changes[3]["old"]["decimals"], changes[3]["new"]["decimals"]), (2, 1))
        self.assertTrue(all(map(lambda x: x["session"] == sessionId and x["time"], changes)))
        self.assertEqual(changes[2]["new"].index("Tail Coil") + 1, changes[2]["new"].index("Midpiece Defect"))

    def testOpeningTheMetadataFileOpensThePair(self):
        self.startFile()
        api = self.freshApi()
        state = ah.openIn(api, self.metaPath())
        self.assertTrue(state["opened"])
        self.assertEqual(state["fileName"], "Bull-QC.csv")
        self.assertEqual(len(state["records"]), 2)

    def testThePairCanBeMovedTogether(self):
        self.startFile()
        self.api.newFile()
        moved = self.dataDir / "moved"
        moved.mkdir()
        shutil.move(str(self.csvPath), moved)
        shutil.move(str(self.metaPath()), moved)
        state = ah.openIn(self.freshApi(), moved / "Bull-QC.counter.json")
        self.assertTrue(state["opened"])
        self.assertIsNone(state["outsideChange"])

    def testAMetadataFileWhoseCsvIsMissing(self):
        self.startFile()
        self.api.newFile()
        self.csvPath.unlink()
        state = ah.openIn(self.freshApi(), self.metaPath())
        self.assertIn("Bull-QC.csv", state["openFailed"]["detail"])

    def testSavingWritesBothAndNoInvisibleContent(self):
        session = en.Session()
        session.startSession(tu.sessionEntry(operator="Dummy\tOperator"))
        with self.assertRaises(df.CheckFailed):
            md.saveMeta(self.dataDir / "x.counter.json", session.metadata("x.csv", "test"))
        self.assertFalse((self.dataDir / "x.counter.json").exists())

    def testANewerFormatIsRefused(self):
        self.startFile()
        self.api.newFile()
        data = self.meta()
        data["format"] = md.META_FORMAT + 1
        self.metaPath().write_text(json.dumps(data), encoding="utf-8")
        state = ah.openIn(self.freshApi(), self.csvPath)
        self.assertIn("newer version", state["openFailed"]["detail"])


class TestHandEdits(MetaCase):
    def recordIds(self):
        ret = list(self.api._session.records["RecordID"])
        return ret

    def testAHandEditAsksThenChangesAndRecalculates(self):
        self.startFile()
        first = self.recordIds()[0]
        state = self.api.handEdit(first, "DMR", "4")
        self.assertEqual(state["confirmHandEdit"], {"recordId": first, "column": "DMR", "old": "0", "new": "4", "row": 1})
        self.assertEqual(state["records"] if "records" in state else None, None)
        state = self.api.handEdit(first, "DMR", "4", True)
        self.assertEqual(state["handEdited"], {"recordId": first, "column": "DMR", "old": "0", "new": "4"})
        rows = df.readCsv(self.csvPath, self.api._session.layout)
        self.assertEqual((rows.iloc[0]["DMR"], rows.iloc[0]["Total"], rows.iloc[0]["Pct Normal"]), (4, "5", "20.00"))
        edit = self.meta()["handEdits"][-1]
        self.assertEqual((edit["recordId"], edit["column"], edit["old"], edit["new"], edit["by"], edit["session"]), (first, "DMR", "0", "4", "hand", self.api._session.sessionId))
        self.assertTrue(edit["time"])

    def testHandEditedCellsAreMarked(self):
        self.startFile()
        second = self.recordIds()[1]
        state = self.api.handEdit(second, "AnimalID", "Bull-9", True)
        column = list(map(lambda x: x["name"], state["columns"])).index("AnimalID")
        self.assertEqual(state["edits"], [[1, column, ""]])

    def testCountsAndRecordFieldsOnly(self):
        self.startFile()
        first = self.recordIds()[0]
        for column in ["Total", "SessionID", "RecordID", "Timestamp", "Target"]:
            self.assertEqual(self.api.handEdit(first, column, "1", True)["error"]["action"], "handEdit", column)
        state = self.api.handEdit(first, "Normal", "-1")
        self.assertEqual(state["fieldProblem"]["kind"], "badCount")
        state = self.api.handEdit(first, "Run #", "two")
        self.assertEqual(state["fieldProblem"]["kind"], "badWhole")
        self.assertEqual(self.api.handEdit(first, "Normal", "")["confirmHandEdit"]["new"], "")

    def testTheCurrentRecordIsStillLocked(self):
        self.startFile()
        current = self.api._session.current["RecordID"]
        self.assertEqual(self.api.handEdit(current, "Normal", "5", True)["error"]["action"], "handEdit")
        self.api.count("dmr")
        self.assertEqual(self.api._session.records.iloc[0]["DMR"], 0)

    def testTheRowIsFoundAfterSortingInExcel(self):
        self.startFile()
        second = self.recordIds()[1]
        self.api.handEdit(second, "DMR", "7", True)
        self.api.newFile()
        rows = csvRows(self.csvPath)
        touchOutside(self.csvPath, [rows[0], rows[2], rows[1]])
        state = ah.openIn(self.freshApi(), self.csvPath)
        self.assertEqual(state["outsideChange"], {"fileName": "Bull-QC.csv", "workbook": False})
        recordColumn = list(map(lambda x: x["name"], state["columns"])).index("RecordID")
        dmrColumn = list(map(lambda x: x["name"], state["columns"])).index("DMR")
        self.assertEqual(state["records"][0][recordColumn], second)
        self.assertEqual(state["edits"], [[0, dmrColumn, "2"]])

    def testCleanUpRecordsEachCellItChanges(self):
        self.startFile()
        self.api.newFile()
        rows = csvRows(self.csvPath)
        cells = rows[1].split(",")
        cells[3] = "Bull 1 "
        touchOutside(self.csvPath, [rows[0], ",".join(cells), rows[2]])
        api = self.freshApi()
        check = ah.openIn(api, self.csvPath)["fileCheck"]
        self.assertEqual(list(map(lambda x: (x["row"], x["column"]), check["problems"])), [(2, "AnimalID")])
        self.assertTrue(api.cleanUpFile()["cleaned"])
        edits = list(filter(lambda x: x["by"] == "cleanUp", self.meta()["handEdits"]))
        self.assertEqual(len(edits), 1)
        self.assertEqual((edits[0]["recordId"], edits[0]["column"], edits[0]["old"], edits[0]["new"], edits[0]["row"]), (cells[1], "AnimalID", "Bull·1·", "Bull 1", 2))
        self.assertEqual(edits[0]["session"], api._session.sessionId)
        self.assertEqual(api._state(withRecords=True)["edits"], [])


class TestFilesChangedOrMissing(MetaCase):
    def testACopiedMetadataFileDoesntOpenTheOriginal(self):
        self.startFile()
        self.api.newFile()
        copyCsv = self.dataDir / "Bull-QC - Copy.csv"
        copyMeta = self.dataDir / "Bull-QC - Copy.counter.json"
        shutil.copy2(self.csvPath, copyCsv)
        shutil.copy2(self.metaPath(), copyMeta)
        api = self.freshApi()
        ah.openIn(api, self.csvPath)
        api.count("normal")
        api.finishRecord()
        api.newFile()
        before = self.metaPath().read_bytes()
        api = self.freshApi()
        state = ah.openIn(api, copyMeta)
        self.assertFalse(state["opened"])
        self.assertEqual(state["openFailed"]["fileName"], "Bull-QC - Copy.counter.json")
        self.assertIn("Bull-QC.counter.json", state["openFailed"]["detail"])
        self.assertIn("Bull-QC - Copy.csv", state["openFailed"]["detail"])
        self.assertIsNone(api._session.filePath)
        api.newFile()
        self.assertEqual(self.metaPath().read_bytes(), before)
        self.assertTrue(copyMeta.exists())

    def testAMetadataFileUnderAnotherNameStillOpensItsCsv(self):
        self.startFile()
        self.api.newFile()
        moved = self.dataDir / "Bull-QC-notes.counter.json"
        self.metaPath().rename(moved)
        api = self.freshApi()
        state = ah.openIn(api, moved)
        self.assertTrue(state["opened"])
        self.assertTrue(self.metaPath().exists())
        self.assertFalse(moved.exists())

    def testACsvChangedOutsideCounterIsNoticed(self):
        self.startFile()
        self.api.newFile()
        rows = csvRows(self.csvPath)
        cells = rows[1].split(",")
        cells[3] = "Bull 99"
        touchOutside(self.csvPath, [rows[0], ",".join(cells), *rows[2:]])
        api = self.freshApi()
        state = ah.openIn(api, self.csvPath)
        self.assertEqual(state["outsideChange"], {"fileName": "Bull-QC.csv", "workbook": False})
        self.assertTrue(state["opened"])
        notes = self.meta()["outsideChanges"]
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["session"], api._session.sessionId)
        self.assertNotEqual(notes[0]["found"], notes[0]["expected"])
        api.newFile()
        self.assertIsNone(ah.openIn(self.freshApi(), self.csvPath)["outsideChange"])

    def testAnUnchangedCsvIsNotReported(self):
        self.startFile()
        self.api.newFile()
        self.assertIsNone(ah.openIn(self.freshApi(), self.csvPath)["outsideChange"])

    def testTheSameContentWithANewTimeIsntAChange(self):
        # Issue #41: a zip, a USB stick or a sync tool keeps the content but not the exact time.
        self.startFile()
        self.api.newFile()
        stat = self.csvPath.stat()
        os.utime(self.csvPath, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))
        state = ah.openIn(self.freshApi(), self.csvPath)
        self.assertIsNone(state["outsideChange"])
        self.assertEqual(self.meta()["outsideChanges"], [])

    def testAChangeThatKeepsTheSizeAndTimeIsStillSeen(self):
        self.startFile()
        self.api.newFile()
        stat = self.csvPath.stat()
        data = self.csvPath.read_bytes()
        changed = data.replace(b"Dummy", b"Dumby", 1) if b"Dummy" in data else data[:-3] + b"9" + data[-2:]
        self.assertEqual(len(changed), len(data))
        self.assertNotEqual(changed, data)
        self.csvPath.write_bytes(changed)
        os.utime(self.csvPath, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        state = ah.openIn(self.freshApi(), self.csvPath)
        self.assertIsNotNone(state["outsideChange"])

    def testOlderMetadataWithoutAHashFallsBackToTheTime(self):
        self.startFile()
        self.api.newFile()
        data = json.loads(self.metaPath().read_text(encoding="utf-8"))
        data["csvCheck"].pop("hash", None)
        data["format"] = 3
        self.metaPath().write_text(json.dumps(data), encoding="utf-8")
        stat = self.csvPath.stat()
        os.utime(self.csvPath, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))
        state = ah.openIn(self.freshApi(), self.csvPath)
        self.assertIsNotNone(state["outsideChange"])

    def testClosingDoesNotOverwriteChangesMadeOutside(self):
        self.startFile()
        rows = csvRows(self.csvPath)
        changed = [rows[0], rows[1].replace(",Dummy", ",Dummy"), rows[2] + ""]
        touchOutside(self.csvPath, rows[:2])
        self.api.newFile()
        self.assertEqual(csvRows(self.csvPath), rows[:2])
        self.assertIsNotNone(self.meta()["sessions"][-1]["end"])
        self.assertTrue(changed)

    def testAStepFourFileCanContinueWithANewMetadataFile(self):
        ah.stepFourCsv(self.csvPath, "\r\n".join(STEP_FOUR_ROWS) + "\r\n")
        state = ah.openIn(self.api, self.csvPath, continueMissing=False)
        self.assertEqual(state["metaMissing"], {"fileName": "dummy.csv", "metaName": "dummy.counter.json", "workbook": False})
        self.assertFalse(self.metaPath().exists())
        state = self.api.continueOpen()
        self.assertTrue(state["opened"])
        self.assertEqual(state["columnsNotice"]["added"], ["SessionID", "RecordID"])
        data = self.meta()
        unknown = data["sessions"][0]
        self.assertTrue(unknown["unknown"])
        self.assertEqual(unknown["note"], "unknown (created before this metadata file)")
        rows = df.readCsv(self.csvPath, self.api._session.layout)
        self.assertEqual(list(rows["SessionID"]), [unknown["id"]] * 2)
        self.assertEqual(list(rows["RecordID"]), [f"{unknown['id']}-0001", f"{unknown['id']}-0002"])
        self.assertEqual(csvRows(self.csvPath)[0].split(",")[:3], ["SessionID", "RecordID", "Timestamp"])
        self.assertEqual(data["sessions"][-1]["id"], self.api._session.sessionId)

    def testColumnsTheProfileDoesntHaveAreRecordedAsUnknown(self):
        ah.stepFourCsv(self.csvPath, "\r\n".join(OTHER_PROFILE_ROWS) + "\r\n")
        ah.openIn(self.api, self.csvPath)
        columns = dict(map(lambda x: (x["name"], x["kind"]), self.meta()["columns"]))
        self.assertEqual((columns["Vacuole"], columns["Score"], columns["Notes"]), ("unknown", "unknown", "unknown"))

    def testCancelLeavesEverythingAsItWas(self):
        ah.stepFourCsv(self.csvPath, "\r\n".join(STEP_FOUR_ROWS) + "\r\n")
        ah.openIn(self.api, self.csvPath, continueMissing=False)
        state = self.api.cancelOpen()
        self.assertIsNone(state["fileName"])
        self.assertFalse(self.metaPath().exists())
        self.assertEqual(csvRows(self.csvPath), STEP_FOUR_ROWS)

    def testARenamedCsvIsFoundWithLocate(self):
        self.startFile()
        self.api.newFile()
        sessions = len(self.meta()["sessions"])
        renamed = self.dataDir / "Bull-QC-final.csv"
        self.csvPath.rename(renamed)
        api = self.freshApi()
        state = ah.openIn(api, renamed, continueMissing=False)
        self.assertEqual(state["metaMissing"]["metaName"], "Bull-QC-final.counter.json")
        api._askMetaPath = lambda: str(self.metaPath())
        state = api.locateMeta()
        self.assertTrue(state["opened"])
        self.assertEqual(len(state["records"]), 2)
        self.assertFalse(self.metaPath().exists())
        data = md.readMeta(self.dataDir / "Bull-QC-final.counter.json")
        self.assertEqual(data["csv"], "Bull-QC-final.csv")
        self.assertEqual(len(data["sessions"]), sessions + 1)

    def testLocateRefusesTheMetadataFileOfAnotherCsv(self):
        self.startFile()
        self.api.newFile()
        other = self.dataDir / "other.csv"
        ah.stepFourCsv(other, "\r\n".join(STEP_FOUR_ROWS) + "\r\n")
        api = self.freshApi()
        ah.openIn(api, other, continueMissing=False)
        api._askMetaPath = lambda: str(self.metaPath())
        state = api.locateMeta()
        self.assertEqual(state["locateFailed"], {"fileName": "Bull-QC.counter.json", "other": "Bull-QC.csv"})
        self.assertTrue(state["metaMissing"])
        self.assertTrue(self.metaPath().exists())
        api._askMetaPath = lambda: None
        self.assertTrue(api.locateMeta()["metaMissing"])

    def testTheFileCheckLooksAtSessionIds(self):
        self.startFile()
        self.api.newFile()
        rows = csvRows(self.csvPath)
        first = rows[1].split(",")
        second = rows[2].split(",")
        first[0] = ""
        second[0] = "20200101-000000-ABCD"
        touchOutside(self.csvPath, [rows[0], ",".join(first), ",".join(second)])
        api = self.freshApi()
        check = ah.openIn(api, self.csvPath)["fileCheck"]
        found = list(map(lambda x: (x["row"], x["column"], x["kinds"]), check["problems"]))
        self.assertEqual(found, [(2, "SessionID", ["noSessionId"]), (3, "SessionID", ["unknownSessionId"])])
        self.assertTrue(check["canClean"])
        self.assertTrue(api.cleanUpFile()["cleaned"])
        sessions = self.meta()["sessions"]
        unknown = list(filter(lambda x: x.get("unknown"), sessions))
        self.assertEqual(sorted(map(lambda x: x["id"], unknown))[0], "20200101-000000-ABCD")
        self.assertEqual(len(unknown), 2)
        rows = df.readCsv(self.csvPath, api._session.layout, md.sessionIds(api._session.meta))
        self.assertTrue(all(map(lambda x: x != "", rows["SessionID"])))

    def testADuplicatedRecordIdIsCleanedUp(self):
        self.startFile()
        self.api.newFile()
        rows = csvRows(self.csvPath)
        touchOutside(self.csvPath, [rows[0], rows[1], rows[1]])
        api = self.freshApi()
        check = ah.openIn(api, self.csvPath)["fileCheck"]
        self.assertEqual(list(map(lambda x: x["kinds"], check["problems"])), [["duplicateRecordId"]])
        api.cleanUpFile()
        ids = list(api._session.records["RecordID"])
        self.assertEqual(len(set(ids)), 2)


class TestDamagedOrForeignFiles(MetaCase):
    # Issue #42: messages in the user's words, and nothing half-opened.
    def testAnAnsiCsvSaysHowToSaveIt(self):
        path = self.dataDir / "ansi.csv"
        path.write_bytes(("Timestamp,AnimalID,Run #,Normal,Total,Target\r\n2026-01-01 10:00:00,A1 " + "x" * 5000 + ",1,3,3,100\r\n").encode("ascii") + b"\xb5\r\n")
        api = self.freshApi()
        with self.assertLogs(level="ERROR") as logs:
            state = ah.openIn(api, path)
        self.assertIn("CSV UTF-8", state["openFailed"]["detail"])
        self.assertLess(max(map(len, logs.output)), 1000)

    def damagedMeta(self, change):
        self.startFile()
        self.api.newFile()
        data = json.loads(self.metaPath().read_text(encoding="utf-8"))
        change(data)
        self.metaPath().write_text(json.dumps(data), encoding="utf-8")
        api = self.freshApi()
        state = ah.openIn(api, self.csvPath)
        ret = (api, state)
        return ret

    def testASessionWithoutAnId(self):
        api, state = self.damagedMeta(lambda data: data["sessions"][0].pop("id"))
        self.assertIn("damaged session", state["openFailed"]["detail"])
        self.assertTrue(api._journal.isEmpty())

    def testASessionThatIsntAnObject(self):
        api, state = self.damagedMeta(lambda data: data["sessions"].append("not a session"))
        self.assertIn("damaged session", state["openFailed"]["detail"])

    def testAColumnWithoutAName(self):
        api, state = self.damagedMeta(lambda data: data["columns"][0].pop("name"))
        self.assertIn("damaged column", state["openFailed"]["detail"])
        self.assertTrue(api._journal.isEmpty())
        self.assertIsNone(api._session.filePath)


class TestRecoveryWithMetadata(MetaCase):
    def testACrashKeepsTheMetadataChanges(self):
        lab = self.addField("Lab", level="file")
        stain = self.addField("Stain", level="session")
        self.startFile()
        self.api.setFieldValue(lab, "North")
        self.api.setFieldValue(stain, "Eosin")
        self.api.count("normal")
        sessionId = self.api._session.sessionId
        self.api._cancelTimer()
        self.api._journal.close()
        self.assertNotEqual(self.meta()["fileValues"], {"Lab": "North"})
        restarted = self.freshApi()
        notice = restarted.recover()
        self.assertEqual(notice["kind"], "recovered")
        self.assertTrue(notice["saved"])
        data = self.meta()
        self.assertEqual(data["fileValues"], {"Lab": "North"})
        self.assertEqual(data["sessions"][-1]["id"], sessionId)
        self.assertEqual(data["sessions"][-1]["values"], {"Stain": "Eosin"})
        rows = df.readCsv(self.csvPath, restarted._session.layout)
        self.assertEqual(rows.iloc[-1]["SessionID"], sessionId)

    def testACrashAfterAHandEditKeepsIt(self):
        self.startFile()
        first = self.api._session.records.iloc[0]["RecordID"]
        with self.csvPath.open("rb"):
            self.api.handEdit(first, "Normal", "9", True)
        self.api._cancelTimer()
        self.api._journal.close()
        restarted = self.freshApi()
        notice = restarted.recover()
        self.assertEqual(notice["changes"], {"handEdit": 1})
        self.assertEqual(self.meta()["handEdits"][-1]["new"], "9")
        self.assertEqual(df.readCsv(self.csvPath, restarted._session.layout).iloc[0]["Normal"], 9)


if __name__ == "__main__":
    unittest.main()
