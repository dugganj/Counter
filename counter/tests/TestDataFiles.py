# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import tempfile
import unittest
from pathlib import Path

import pandas as pd

import TestUtils as tu

tu.addAppToPath()

import Columns as cl
import DataFiles as df
import Engine as en

LAYOUT = cl.defaultLayout()

UNKNOWN_ID = "20250101-000000-FFFF"
EXPECTED_HEADERS = [
    "SessionID",
    "RecordID",
    "Timestamp",
    "AnimalID",
    "Run #",
    "Normal",
    "Free Head",
    "Abnormal Head",
    "DMR",
    "Proximal",
    "Distal",
    "Tail Defect",
    "Midpiece Defect",
    "Tail Coil",
    "Total",
    "Pct Normal",
    "Target",
]


def dummySession():
    session = en.Session(target=4)
    session.startSession(tu.sessionEntry())
    session.setField("animalId", "Souris-é01")
    for category in ["normal", "normal", "freeHead", "tailCoil"]:
        session.count(category)
    session.finishRecord()
    session.count("dmr")
    session.finishRecord()
    session.setField("animalId", "007")
    session.setTarget(200)
    session.count("normal")
    return session


class TestCsv(unittest.TestCase):
    def setUp(self):
        self.tempDir = tempfile.TemporaryDirectory()
        self.path = Path(self.tempDir.name) / "dummy.csv"

    def tearDown(self):
        self.tempDir.cleanup()

    def testRoundTrip(self):
        session = dummySession()
        saved = session.savedFrame()
        df.saveCsv(saved, self.path, LAYOUT)
        loaded = df.readCsv(self.path, LAYOUT)
        pd.testing.assert_frame_equal(loaded.map(cl.cellText), saved, check_dtype=False)
        self.assertEqual(list(loaded["AnimalID"]), ["Souris-é01", "Souris-é01", "007"])
        self.assertEqual(list(loaded["Run #"]), ["1", "2", "1"])
        self.assertEqual(list(loaded["SessionID"]), ["20260101-000000-AAAA"] * 3)
        self.assertEqual(list(loaded["RecordID"]), ["20260101-000000-AAAA-0001", "20260101-000000-AAAA-0002", "20260101-000000-AAAA-0003"])
        self.assertEqual(list(loaded["Target"]), [4, 4, 200])
        self.assertEqual(list(loaded["Normal"]), [2, 0, 1])
        self.assertEqual(list(loaded["Pct Normal"]), ["50.00", "0.00", "100.00"])

    def testHeadersAreOnScreenNames(self):
        df.saveCsv(dummySession().savedFrame(), self.path, LAYOUT)
        header = self.path.read_text(encoding="utf-8-sig").splitlines()[0]
        self.assertEqual(header.split(","), EXPECTED_HEADERS)
        self.assertEqual(cl.fileOrder(LAYOUT, []), EXPECTED_HEADERS)

    def testUtf8WithBom(self):
        df.saveCsv(dummySession().savedFrame(), self.path, LAYOUT)
        raw = self.path.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(raw.count(b"\xef\xbb\xbf"), 1)
        self.assertIn("Souris-é01".encode("utf-8"), raw)

    def testPlainCsv(self):
        df.saveCsv(dummySession().savedFrame(), self.path, LAYOUT)
        lines = self.path.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(len(lines), 4)
        self.assertTrue(all(map(lambda x: len(x.split(",")) == len(EXPECTED_HEADERS), lines)))
        self.assertEqual(lines[1].split(",")[3:], ["Souris-é01", "1", "2", "1", "0", "0", "0", "0", "0", "0", "1", "4", "50.00", "4"])

    def testEmptyFileRoundTrip(self):
        df.saveCsv(en.Session().savedFrame(), self.path, LAYOUT)
        self.assertEqual(self.path.read_text(encoding="utf-8-sig").splitlines(), [",".join(EXPECTED_HEADERS)])
        loaded = df.readCsv(self.path, LAYOUT)
        self.assertEqual(len(loaded), 0)

    def testOpenContinuesNumbering(self):
        df.saveCsv(dummySession().savedFrame(), self.path, LAYOUT)
        session = en.Session()
        session.load(df.readCsv(self.path, LAYOUT), None, UNKNOWN_ID, {})
        self.assertEqual(session.current["AnimalID"], "007")
        self.assertEqual(session.current["Run #"], 2)

    def testTotalsRecalculatedOnRead(self):
        df.saveCsv(dummySession().savedFrame(), self.path, LAYOUT)
        text = self.path.read_text(encoding="utf-8-sig").replace(",4,50.00,4", ",99,1.00,4")
        self.path.write_text(text, encoding="utf-8-sig")
        session = en.Session()
        report = session.load(df.readCsv(self.path, LAYOUT), None, UNKNOWN_ID, {})
        self.assertEqual(session.records.iloc[0]["Total"], "4")
        self.assertEqual(session.records.iloc[0]["Pct Normal"], "50.00")
        self.assertEqual(report["recalculated"], [{"name": "Total", "rows": 1}, {"name": "Pct Normal", "rows": 1}])

    def testMissingManagedColumnsRejected(self):
        self.path.write_text("Timestamp,AnimalID\n2026-01-01 00:00:00,A\n", encoding="utf-8")
        with self.assertRaises(df.FileProblems) as caught:
            df.readCsv(self.path, LAYOUT)
        problems = caught.exception.problems
        missing = list(problems[problems["kinds"].map(lambda x: "missingColumn" in x)]["column"])
        self.assertEqual(missing, ["Target"])
        self.assertFalse(problems["fixable"].all())

    def testMissingIdColumnsCanBeAddedWhenThereIsAMetadataFile(self):
        self.path.write_text("Timestamp,Target\n2026-01-01 00:00:00,100\n", encoding="utf-8")
        self.assertEqual(len(df.scanTable(df.readTable(self.path), LAYOUT, None)), 0)
        problems = df.scanTable(df.readTable(self.path), LAYOUT, set())
        self.assertEqual(list(problems["column"]), ["SessionID", "RecordID"])
        self.assertEqual(list(problems["kinds"]), [["missingIdColumn"], ["missingIdColumn"]])
        self.assertTrue(problems["fixable"].all())


if __name__ == "__main__":
    unittest.main()
