# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import TestUtils as tu

tu.addAppToPath()

import Columns as cl
import DataFiles as df
import Engine as en
from TestDataFiles import EXPECTED_HEADERS, LAYOUT, UNKNOWN_ID, dummySession

STEP_FOUR_HEADERS = EXPECTED_HEADERS[2:]
ANIMAL = 4
NORMAL = 6
PCT_NORMAL = 16

DIRTY_ROWS = [
    "Timestamp,AnimalID ,Run #,Normal,Free Head,Abnormal Head,DMR,Proximal,Distal,Tail Defect,Midpiece Defect,Tail Coil,Total,Pct Normal,Target,,Notes,Normal",
    '2026-01-01 10:00:00,Bull 12 ,1,"3",0,0,0,0,0,0,0,0,3,100.00,100,,,',
    "   ,,,,,,,,,,,,,,,,,",
    ",,,,,,,,,,,,,,,,,",
    "2026-01-01 10:05:00, Ram​  7,2,1\t,0,0,0,0,0,0,0,0,1,100.00,100,,keep me,",
    '2026-01-01 10:06:00,"",3,2,0,0,0,0,0,0,0,0,2,100.00,100,,,9',
    "",
]
DIRTY_TEXT = "\r\n".join(DIRTY_ROWS)


def awkwardSession():
    session = en.Session(target=5)
    session.setField("animalId", "seed")
    session.current["AnimalID"] = "  Bull\t​ 12⁠ "
    session.count("normal")
    session.finishRecord()
    session.current["AnimalID"] = "  ​"
    session.count("dmr")
    session.finishRecord()
    session.current["AnimalID"] = "0042"
    session.count("normal")
    return session


def problemsFor(problems, row, column):
    match = problems[(problems["row"] == row) & (problems["column"] == column)]
    if len(match) == 1:
        ret = list(match["kinds"].iloc[0])
    else:
        ret = list(map(list, match["kinds"]))
    return ret


def halfWrite(frame, handle, protected=False):
    handle.write("Timestamp,AnimalID\r\n2026-01-01 00:00")
    raise OSError("the power went off")


def badWrite(frame, handle, protected=False):
    handle.write(",".join(EXPECTED_HEADERS) + "\r\n")
    handle.write("2026-01-01 00:00:00, Bull ,1,1,0,0,0,0,0,0,0,0,1,100.00,100\r\n\r\n")


def shownFor(problems, row, column):
    ret = problems[(problems["row"] == row) & (problems["column"] == column)]["shown"].iloc[0]
    return ret


class TempFolder(unittest.TestCase):
    def setUp(self):
        self.tempDir = tempfile.TemporaryDirectory()
        self.folder = Path(self.tempDir.name)

    def tearDown(self):
        self.tempDir.cleanup()

    def folderNames(self):
        ret = sorted(map(lambda x: x.name, self.folder.iterdir()))
        return ret


class TestWriter(TempFolder):
    def setUp(self):
        super().setUp()
        self.path = self.folder / "dummy.csv"

    def testAwkwardTextIsCleaned(self):
        df.saveCsv(awkwardSession().savedFrame(), self.path, LAYOUT)
        lines = self.path.read_text(encoding="utf-8-sig", newline="").split("\r\n")
        self.assertEqual(lines[1].split(",")[ANIMAL - 1], "Bull 12")
        self.assertEqual(lines[2].split(",")[ANIMAL - 1], "")
        self.assertEqual(lines[3].split(",")[ANIMAL - 1], "0042")

    def testEmptyIsAnEmptyField(self):
        df.saveCsv(awkwardSession().savedFrame(), self.path, LAYOUT)
        text = self.path.read_text(encoding="utf-8-sig", newline="")
        self.assertNotIn('""', text)
        self.assertRegex(text.split("\r\n")[2], r"^[^,]*,[^,]*,[^,]+,,2,")

    def testNumbersAreNumbers(self):
        df.saveCsv(awkwardSession().savedFrame(), self.path, LAYOUT)
        table = df.readTable(self.path)
        self.assertFalse(table.quoted.to_numpy().any())
        self.assertEqual(list(table.values[NORMAL - 1]), ["1", "0", "1"])
        self.assertEqual(list(table.values[PCT_NORMAL - 1]), ["100.00", "0.00", "100.00"])

    def testPaddedNumbersFailTheCheck(self):
        frame = awkwardSession().savedFrame()
        frame = frame.assign(**{"Normal": frame["Normal"].map(lambda x: f" {x} ")})
        with self.assertRaises(df.CheckFailed):
            df.saveCsv(frame, self.path, LAYOUT)
        self.assertEqual(self.folderNames(), [])

    def testNoBlankRowsAndNothingInvisible(self):
        df.saveCsv(awkwardSession().savedFrame(), self.path, LAYOUT)
        raw = self.path.read_bytes()
        self.assertTrue(raw.endswith(b",5\r\n"))
        self.assertNotIn(b"\r\n\r\n", raw)
        self.assertEqual(len(df.scanTable(df.readTable(self.path), LAYOUT)), 0)

    def testOneWritingFunction(self):
        sources = list(map(lambda x: x.read_text(encoding="utf-8"), tu.APP_DIR.glob("*.py")))
        self.assertEqual(sum(map(lambda x: x.count(".to_csv("), sources)), 1)
        self.assertEqual(sum(map(lambda x: x.count("writeCsv("), sources)), 2)
        self.assertEqual(sum(map(lambda x: x.count("df.saveCsv("), sources)), 1)


class TestSafeSaving(TempFolder):
    def setUp(self):
        super().setUp()
        self.path = self.folder / "dummy.csv"
        df.saveCsv(dummySession().savedFrame(), self.path, LAYOUT)
        self.before = self.path.read_bytes()

    def assertOldFileIntact(self):
        self.assertEqual(self.path.read_bytes(), self.before)
        self.assertEqual(self.folderNames(), ["dummy.csv"])

    def testInterruptedWriteLeavesOldFile(self):
        with mock.patch.object(df, "writeCsv", side_effect=halfWrite):
            with self.assertRaises(OSError):
                df.saveCsv(awkwardSession().savedFrame(), self.path, LAYOUT)
        self.assertOldFileIntact()

    def testInterruptedBeforeRenameLeavesOldFile(self):
        with mock.patch.object(Path, "replace", side_effect=OSError("crash before the rename")):
            with self.assertRaises(OSError):
                df.saveCsv(awkwardSession().savedFrame(), self.path, LAYOUT)
        self.assertOldFileIntact()

    def testFailedCheckKeepsOldFile(self):
        with mock.patch.object(df, "writeCsv", side_effect=badWrite):
            with self.assertRaises(df.CheckFailed):
                df.saveCsv(awkwardSession().savedFrame(), self.path, LAYOUT)
        self.assertOldFileIntact()

    def testCheckComparesContent(self):
        frame = awkwardSession().savedFrame()
        df.saveCsv(frame, self.path, LAYOUT)
        df.checkWritten(self.path, frame, LAYOUT)
        with self.assertRaises(df.CheckFailed):
            df.checkWritten(self.path, frame.assign(**{"Normal": frame["Normal"] + "1"}), LAYOUT)
        with self.assertRaises(df.CheckFailed):
            df.checkWritten(self.path, frame.iloc[:-1], LAYOUT)

    def testSaveReplacesFile(self):
        df.saveCsv(awkwardSession().savedFrame(), self.path, LAYOUT)
        self.assertEqual(len(df.readCsv(self.path, LAYOUT)), 3)
        self.assertEqual(self.folderNames(), ["dummy.csv"])

    def testLockedFileFails(self):
        with self.path.open("rb"):
            with self.assertRaises(PermissionError):
                df.saveCsv(awkwardSession().savedFrame(), self.path, LAYOUT)
        self.assertOldFileIntact()


class TestScanner(TempFolder):
    def setUp(self):
        super().setUp()
        self.path = self.folder / "dirty.csv"
        self.path.write_text(DIRTY_TEXT, encoding="utf-8-sig", newline="")
        self.problems = df.scanTable(df.readTable(self.path), LAYOUT)

    def testHeaderProblems(self):
        self.assertEqual(problemsFor(self.problems, 1, "AnimalID"), ["trailingSpace"])
        self.assertEqual(problemsFor(self.problems, 1, ""), ["blankColumn"])
        self.assertEqual(problemsFor(self.problems, 1, "Notes"), [])
        self.assertEqual(problemsFor(self.problems, 1, "Normal"), ["duplicateColumn"])
        self.assertEqual(shownFor(self.problems, 1, "AnimalID"), "AnimalID·")

    def testCellProblems(self):
        self.assertEqual(problemsFor(self.problems, 2, "AnimalID"), ["trailingSpace"])
        self.assertEqual(problemsFor(self.problems, 2, "Normal"), ["numberAsText"])
        self.assertEqual(problemsFor(self.problems, 5, "AnimalID"), ["zeroWidth", "leadingNbsp", "innerWhitespace"])
        self.assertEqual(problemsFor(self.problems, 5, "Normal"), ["trailingTab"])
        self.assertEqual(problemsFor(self.problems, 6, "AnimalID"), ["emptyString"])

    def testRowProblems(self):
        self.assertEqual(problemsFor(self.problems, 3, ""), ["looksEmptyRow"])
        self.assertEqual(problemsFor(self.problems, 4, ""), ["blankRow"])

    def testWhitespaceMadeVisible(self):
        self.assertEqual(shownFor(self.problems, 5, "AnimalID"), "°Ram⟨U+200B⟩··7")
        self.assertEqual(shownFor(self.problems, 5, "Normal"), "1→")
        self.assertEqual(shownFor(self.problems, 3, "")[:3], "···")

    def testDataInDroppedColumnsIsFlagged(self):
        dropping = self.problems[self.problems["dropsData"]]
        self.assertEqual(sorted(dropping["column"]), ["Normal"])
        self.assertTrue(self.problems["fixable"].all())

    def testUnfixableIsNotCleaned(self):
        text = DIRTY_TEXT.replace(",2,1\t,", ",2,one,")
        self.path.write_text(text, encoding="utf-8-sig", newline="")
        problems = df.scanTable(df.readTable(self.path), LAYOUT)
        self.assertIn("notANumber", problemsFor(problems, 5, "Normal"))
        self.assertFalse(problems["fixable"].all())
        with self.assertRaises(ValueError):
            df.cleanUp(self.path, LAYOUT, None, UNKNOWN_ID)
        self.assertEqual(self.path.read_text(encoding="utf-8-sig", newline=""), text)

    def testShortRowUnfixable(self):
        self.path.write_text(DIRTY_TEXT + "2026-01-01 10:07:00,Ewe,4\r\n", encoding="utf-8-sig", newline="")
        problems = df.scanTable(df.readTable(self.path), LAYOUT)
        self.assertEqual(problemsFor(problems, 7, ""), ["shortRow"])
        self.assertFalse(problems["fixable"].all())

    def testAnUnclosedQuoteCantBeCleanedUp(self):
        text = DIRTY_TEXT.replace(",,keep me,", ',,"slide 3 smeared,')
        self.path.write_text(text, encoding="utf-8-sig", newline="")
        problems = df.scanTable(df.readTable(self.path), LAYOUT)
        self.assertEqual(problemsFor(problems, 5, "Notes"), ["unclosedQuote"])
        self.assertFalse(problems["fixable"].all())
        with self.assertRaises(ValueError):
            df.cleanUp(self.path, LAYOUT, None, UNKNOWN_ID)
        self.assertEqual(self.path.read_text(encoding="utf-8-sig", newline=""), text)

    def testTextAfterAClosingQuoteIsKeptAsWritten(self):
        text = DIRTY_TEXT.replace(",,keep me,", ',,"big" cells,')
        self.path.write_text(text, encoding="utf-8-sig", newline="")
        problems = df.scanTable(df.readTable(self.path), LAYOUT)
        self.assertEqual(problemsFor(problems, 5, "Notes"), ["strayQuote"])
        self.assertEqual(shownFor(problems, 5, "Notes"), '"big"·cells')
        frame, edits, newSessions = df.cleanUp(self.path, LAYOUT, None, UNKNOWN_ID)
        self.assertEqual(list(frame["Notes"]), ["", '"big" cells', ""])

    def withValue(self, column, value):
        # A clean file written by Counter, with one value changed as another program might.
        df.saveCsv(dummySession().savedFrame(), self.path, LAYOUT)
        lines = self.path.read_text(encoding="utf-8-sig").splitlines()
        header = lines[0].split(",")
        cells = lines[1].split(",")
        cells[header.index(column)] = value
        self.path.write_text("\r\n".join([lines[0], ",".join(cells), *lines[2:]]) + "\r\n", encoding="utf-8-sig", newline="")
        ret = df.scanTable(df.readTable(self.path), LAYOUT)
        return ret

    def testValuesCounterWouldNeverWrite(self):
        # Issue #34: each of these used to load without a word.
        cases = [
            ("Normal", "-4", "negativeCount"),
            ("Target", "0", "targetBelowOne"),
            ("Target", "-100", "targetBelowOne"),
            ("Run #", "3.0", "badFieldValue"),
            ("Run #", "three", "badFieldValue"),
        ]
        for column, value, kind in cases:
            problems = self.withValue(column, value)
            self.assertIn(kind, problemsFor(problems, 2, column), (column, value))
            self.assertFalse(problems["fixable"].all(), (column, value))

    def testGoodValuesStillPass(self):
        for column, value in [("Normal", "0"), ("Target", "1"), ("Run #", "3")]:
            self.assertEqual(len(self.withValue(column, value)), 0, (column, value))

    def testCleanFileHasNoProblems(self):
        df.saveCsv(dummySession().savedFrame(), self.path, LAYOUT)
        self.assertEqual(len(df.scanTable(df.readTable(self.path), LAYOUT)), 0)

    def testStepOneFileIsClean(self):
        header = ",".join(STEP_FOUR_HEADERS)
        self.path.write_text(f"{header}\r\n2026-01-01 10:00:00,Bull 12,1,2,0,0,0,0,0,0,0,0,2,100.00,100\r\n", encoding="utf-8-sig", newline="")
        self.assertEqual(len(df.readCsv(self.path, LAYOUT)), 1)

    def testScanningDoesNotChangeTheFile(self):
        with self.assertRaises(df.FileProblems):
            df.readCsv(self.path, LAYOUT)
        self.assertEqual(self.path.read_text(encoding="utf-8-sig", newline=""), DIRTY_TEXT)

    def testCleanUp(self):
        frame, edits, newSessions = df.cleanUp(self.path, LAYOUT, None, UNKNOWN_ID)
        self.assertEqual(newSessions, [UNKNOWN_ID])
        self.assertEqual(list(frame["SessionID"]), [UNKNOWN_ID] * 3)
        self.assertEqual(list(frame["RecordID"]), [f"{UNKNOWN_ID}-0001", f"{UNKNOWN_ID}-0002", f"{UNKNOWN_ID}-0003"])
        self.assertEqual(list(frame["AnimalID"]), ["Bull 12", "Ram 7", ""])
        self.assertEqual(list(frame["Normal"]), [3, 1, 2])
        self.assertEqual(list(frame["Notes"]), ["", "keep me", ""])
        lines = self.path.read_text(encoding="utf-8-sig", newline="").split("\r\n")
        self.assertEqual(lines[0], ",".join([*EXPECTED_HEADERS, "Notes"]))
        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[-1], "")
        self.assertEqual(len(df.scanTable(df.readTable(self.path), LAYOUT)), 0)
        self.assertEqual(self.folderNames(), ["dirty.csv"])


if __name__ == "__main__":
    unittest.main()
