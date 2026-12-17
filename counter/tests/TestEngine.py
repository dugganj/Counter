# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import re
import unittest
from datetime import datetime

import TestUtils as tu

tu.addAppToPath()

import Columns as cl
import Engine as en

CATEGORIES = cl.countingIds(cl.defaultLayout())
CATEGORY_NAMES = cl.countingNames(cl.defaultLayout())


def countMany(session, category, times):
    for _ in range(times):
        session.count(category)


class TestCounting(unittest.TestCase):
    def setUp(self):
        self.session = en.Session()

    def testNewRecordStartsAtZero(self):
        current = self.session.current
        self.assertEqual(list(map(lambda x: current[x], CATEGORY_NAMES)), [0] * 9)
        self.assertEqual(current["Total"], "0")
        self.assertEqual(current["Pct Normal"], "")

    def testNineCategoriesAndColumns(self):
        self.assertEqual(CATEGORIES, ["normal", "freeHead", "abnormalHead", "dmr", "proximal", "distal", "tailDefect", "midpiece", "tailCoil"])
        headers = ["SessionID", "RecordID", "Timestamp", "AnimalID", "Run #", *CATEGORY_NAMES, "Total", "Pct Normal", "Target"]
        self.assertEqual(self.session.fileColumns, headers)
        self.assertEqual(list(self.session.savedFrame().columns), headers)

    def testCountUpdatesTotalAndPctNormal(self):
        countMany(self.session, "normal", 2)
        self.session.count("freeHead")
        current = self.session.current
        self.assertEqual(current["Normal"], 2)
        self.assertEqual(current["Free Head"], 1)
        self.assertEqual(current["Total"], "3")
        self.assertEqual(current["Pct Normal"], "66.67")

    def testPctNormalTwoDecimals(self):
        layout = cl.defaultLayout()
        cases = [(1, 3, "33.33"), (1, 2, "50.00"), (0, 5, "0.00"), (7, 7, "100.00"), (0, 0, "")]
        for normal, total, expected in cases:
            record = {"Normal": normal, "Free Head": total - normal}
            record.update(map(lambda x: (x, 0), CATEGORY_NAMES[2:]))
            self.assertEqual(cl.calculate(layout, record)["Pct Normal"], expected)

    def testEveryCategoryCountsTowardTotal(self):
        for category in CATEGORIES:
            self.session.count(category)
        self.assertEqual(self.session.current["Total"], "9")
        self.assertEqual(self.session.current["Pct Normal"], "11.11")

    def testCountMarksDirty(self):
        self.assertFalse(self.session.dirty)
        self.session.count("dmr")
        self.assertTrue(self.session.dirty)

    def testClearCountsKeepsRecordFields(self):
        self.session.setField("animalId", "A-7")
        countMany(self.session, "distal", 4)
        self.session.clearCounts()
        current = self.session.current
        self.assertEqual(current["Total"], "0")
        self.assertEqual(current["Distal"], 0)
        self.assertEqual(current["Pct Normal"], "")
        self.assertEqual(current["AnimalID"], "A-7")
        self.assertEqual(current["Run #"], 1)
        self.assertFalse(self.session.undoStack)


class TestUndoRedo(unittest.TestCase):
    def setUp(self):
        self.session = en.Session()

    def testUndoRedo(self):
        self.session.count("normal")
        self.session.count("tailCoil")
        self.assertEqual(self.session.undo(), "tailCoil")
        self.assertEqual(self.session.current["Tail Coil"], 0)
        self.assertEqual(self.session.current["Total"], "1")
        self.assertEqual(self.session.redo(), ("tailCoil", False))
        self.assertEqual(self.session.current["Tail Coil"], 1)
        self.assertEqual(self.session.current["Total"], "2")

    def testUndoInOrder(self):
        self.session.count("normal")
        self.session.count("dmr")
        self.session.count("normal")
        self.assertEqual(self.session.undo(), "normal")
        self.assertEqual(self.session.undo(), "dmr")
        self.assertEqual(self.session.undo(), "normal")
        self.assertIsNone(self.session.undo())
        self.assertEqual(self.session.current["Total"], "0")

    def testRedoNothing(self):
        self.assertEqual(self.session.redo(), (None, False))

    def testNewCountClearsRedo(self):
        self.session.count("normal")
        self.session.undo()
        self.session.count("dmr")
        self.assertEqual(self.session.redo(), (None, False))
        self.assertEqual(self.session.current["Normal"], 0)

    def testUndoDoesNotReachFinishedRecord(self):
        self.session.count("normal")
        self.session.finishRecord()
        self.assertIsNone(self.session.undo())
        self.assertEqual(int(self.session.records.iloc[0]["Normal"]), 1)


class TestTarget(unittest.TestCase):
    def setUp(self):
        self.session = en.Session(target=3)

    def testDefaultTarget(self):
        self.assertEqual(en.Session().target, 100)
        self.assertEqual(en.Session().current["Target"], 100)

    def testAlertOnceWhenFirstReached(self):
        self.assertFalse(self.session.count("normal"))
        self.assertFalse(self.session.count("normal"))
        self.assertTrue(self.session.count("normal"))
        self.assertFalse(self.session.count("normal"))

    def testNoSecondAlertAfterUndo(self):
        countMany(self.session, "normal", 3)
        self.session.undo()
        self.assertFalse(self.session.count("normal"))

    def testRedoCanReachTarget(self):
        countMany(self.session, "normal", 3)
        self.session.undo()
        self.session.setTarget(3)
        self.assertEqual(self.session.redo(), ("normal", True))

    def testAlertRearmsForNextRecord(self):
        countMany(self.session, "normal", 3)
        self.session.finishRecord()
        self.assertFalse(self.session.count("normal"))
        self.assertFalse(self.session.count("normal"))
        self.assertTrue(self.session.count("normal"))

    def testClearRearmsAlert(self):
        countMany(self.session, "normal", 3)
        self.session.clearCounts()
        countMany(self.session, "normal", 2)
        self.assertTrue(self.session.count("normal"))

    def testRaisingTargetRearmsAlert(self):
        countMany(self.session, "normal", 3)
        self.session.setTarget(5)
        self.assertFalse(self.session.count("normal"))
        self.assertTrue(self.session.count("normal"))

    def testLoweringTargetBelowTotalDoesNotAlert(self):
        countMany(self.session, "normal", 2)
        self.session.setTarget(1)
        self.assertFalse(self.session.count("normal"))

    def testLoweringForNewRecordsOnly(self):
        countMany(self.session, "normal", 2)
        self.assertFalse(self.session.lowersBelowValue(3))
        self.assertTrue(self.session.lowersBelowValue(2))
        self.assertFalse(self.session.setTarget(2, "new"))
        self.assertEqual((self.session.target, self.session.current["Target"]), (2, 3))
        self.assertFalse(self.session.snapshot(False)["targetReached"])
        self.assertTrue(self.session.count("normal"))
        self.session.finishRecord()
        self.assertEqual(self.session.current["Target"], 2)
        self.assertEqual(int(self.session.records.iloc[0]["Target"]), 3)

    def testLoweringForThisRecordTooAlertsNow(self):
        countMany(self.session, "normal", 2)
        self.assertTrue(self.session.setTarget(2, "current"))
        self.assertEqual((self.session.target, self.session.current["Target"]), (2, 2))
        self.assertTrue(self.session.snapshot(False)["targetReached"])
        self.assertFalse(self.session.count("normal"))

    def testLoweringThisRecordAgainAfterReachedDoesNotAlertTwice(self):
        countMany(self.session, "normal", 3)
        self.assertFalse(self.session.setTarget(2, "current"))

    def testUnknownScopeRejected(self):
        with self.assertRaises(ValueError):
            self.session.setTarget(2, "everything")

    def testCheckpointRestores(self):
        self.session.setField("animalId", "Dummy-7")
        countMany(self.session, "normal", 2)
        self.session.finishRecord()
        self.session.count("dmr")
        self.session.undo()
        self.session.count("distal")
        checkpoint = self.session.checkpoint()
        frame = self.session.savedFrame()
        restored = en.Session()
        restored.restore(checkpoint, frame)
        self.assertEqual(restored.current, self.session.current)
        self.assertEqual(len(restored.records), 1)
        self.assertEqual(restored.undo(), "distal")
        self.assertEqual(restored.redo(), ("distal", False))

    def testFixedTimeForReplay(self):
        self.session.fixedTime = "2001-02-03 04:05:06"
        self.session.count("normal")
        self.session.finishRecord()
        self.assertEqual(self.session.current["Timestamp"], "2001-02-03 04:05:06")

    def testTargetSavedWithEachRecord(self):
        self.session.count("normal")
        self.session.finishRecord()
        self.session.setTarget(50)
        self.session.count("normal")
        frame = self.session.savedFrame()
        self.assertEqual(list(frame["Target"]), ["3", "50"])

    def testTargetChangeAppliesToCurrentNotFinished(self):
        self.session.count("normal")
        self.session.finishRecord()
        self.session.setTarget(10)
        self.assertEqual(int(self.session.records.iloc[0]["Target"]), 3)
        self.assertEqual(self.session.current["Target"], 10)
        self.assertEqual(self.session.target, 10)

    def testTargetCarriesToNewRecords(self):
        self.session.setTarget(42)
        self.session.count("normal")
        self.session.finishRecord()
        self.assertEqual(self.session.current["Target"], 42)

    def testBadTargetRejected(self):
        for value in ["0", "-3", "abc", "", "2.5"]:
            with self.assertRaises(ValueError):
                self.session.setTarget(value)
        self.assertEqual(self.session.target, 3)

    def testTargetFromText(self):
        self.session.setTarget(" 120 ")
        self.assertEqual(self.session.target, 120)


class TestRecordFields(unittest.TestCase):
    def setUp(self):
        self.session = en.Session()

    def testTimestampSetAtCreation(self):
        before = datetime.now().replace(microsecond=0)
        session = en.Session()
        after = datetime.now()
        stamp = session.current["Timestamp"]
        self.assertRegex(stamp, r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")
        parsed = datetime.strptime(stamp, en.TIMESTAMP_FORMAT)
        self.assertTrue(before <= parsed <= after)

    def testTimestampNotChangedByCounting(self):
        stamp = self.session.current["Timestamp"]
        self.session.current["Timestamp"] = "2000-01-01 00:00:00"
        self.session.count("normal")
        self.assertEqual(self.session.current["Timestamp"], "2000-01-01 00:00:00")
        self.assertTrue(stamp)

    def testFinishCarriesAnimalIdAndCountsRunUp(self):
        self.session.setField("animalId", "RAT-01")
        self.session.count("normal")
        self.assertTrue(self.session.finishRecord())
        self.session.count("normal")
        self.assertTrue(self.session.finishRecord())
        self.assertEqual(self.session.current["AnimalID"], "RAT-01")
        self.assertEqual(self.session.current["Run #"], 3)
        self.assertEqual(list(self.session.records["Run #"]), [1, 2])
        self.assertEqual(list(self.session.records["AnimalID"]), ["RAT-01", "RAT-01"])

    def testFinishedRecordIsLocked(self):
        self.session.count("normal")
        self.session.finishRecord()
        self.session.count("dmr")
        self.session.count("dmr")
        finished = self.session.records.iloc[0]
        self.assertEqual(int(finished["DMR"]), 0)
        self.assertEqual(int(finished["Total"]), 1)
        self.assertEqual(self.session.current["DMR"], 2)

    def testFinishEmptyRecordDoesNothing(self):
        self.assertFalse(self.session.finishRecord())
        self.assertEqual(len(self.session.records), 0)
        self.assertEqual(self.session.current["Run #"], 1)

    def testFinishedRecordStartsFreshCounts(self):
        countMany(self.session, "normal", 2)
        self.session.finishRecord()
        self.assertEqual(self.session.current["Total"], "0")
        self.assertFalse(self.session.undoStack)

    def testAnimalIdChangeFinishesRecordAndStartsRunOne(self):
        self.session.setField("animalId", "A")
        self.session.count("normal")
        self.session.finishRecord()
        self.session.count("dmr")
        self.assertTrue(self.session.setField("animalId", "B"))
        self.assertEqual(len(self.session.records), 2)
        self.assertEqual(list(self.session.records["AnimalID"]), ["A", "A"])
        self.assertEqual(list(self.session.records["Run #"]), [1, 2])
        self.assertEqual(self.session.current["AnimalID"], "B")
        self.assertEqual(self.session.current["Run #"], 1)
        self.assertEqual(self.session.current["Total"], "0")

    def testAnimalIdChangeOnEmptyRecordReusesIt(self):
        self.session.setField("animalId", "A")
        self.session.count("normal")
        self.session.finishRecord()
        self.assertTrue(self.session.setField("animalId", "B"))
        self.assertEqual(len(self.session.records), 1)
        self.assertEqual(self.session.current["AnimalID"], "B")
        self.assertEqual(self.session.current["Run #"], 1)

    def testSameAnimalIdIsNoChange(self):
        self.session.setField("animalId", "A")
        self.session.count("normal")
        self.assertFalse(self.session.setField("animalId", " A "))
        self.assertEqual(len(self.session.records), 0)
        self.assertEqual(self.session.current["Normal"], 1)

    def testAnimalIdTrimmed(self):
        self.session.setField("animalId", "  C3 ")
        self.assertEqual(self.session.current["AnimalID"], "C3")

    def testSavedFrameSkipsEmptyCurrentRecord(self):
        self.session.count("normal")
        self.session.finishRecord()
        self.assertEqual(len(self.session.savedFrame()), 1)
        self.session.count("normal")
        self.assertEqual(len(self.session.savedFrame()), 2)

    def testLoadContinuesFromLastRecord(self):
        self.session.setField("animalId", "X9")
        countMany(self.session, "normal", 2)
        self.session.finishRecord()
        self.session.count("normal")
        frame = self.session.savedFrame()
        loaded = en.Session()
        loaded.load(frame, None, "20250101-000000-FFFF", {})
        self.assertEqual(len(loaded.records), 2)
        self.assertEqual(loaded.current["AnimalID"], "X9")
        self.assertEqual(loaded.current["Run #"], 3)
        self.assertEqual(loaded.current["Total"], "0")
        self.assertFalse(loaded.dirty)

    def testSnapshot(self):
        self.session.count("normal")
        state = self.session.snapshot(True)
        self.assertEqual(state["current"]["counts"]["normal"], 1)
        self.assertTrue(state["canUndo"])
        self.assertFalse(state["canRedo"])
        self.assertEqual(state["records"], [])
        self.assertNotIn("records", self.session.snapshot(False))
        self.assertTrue(re.fullmatch(r"\d+", str(state["target"])))


if __name__ == "__main__":
    unittest.main()
