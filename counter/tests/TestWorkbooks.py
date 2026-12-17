# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import json
import unittest
import zipfile
from pathlib import Path

import openpyxl

import ApiHelpers as ah
import TestUtils as tu

tu.addAppToPath()

import Columns as cl
import DataFiles as df
import Engine as en
import KeyMap as km
import Metadata as md
import Settings as st
import Workbooks as wb

SESSION = "20260101-000000-AAAA"
AWKWARD_TEXTS = ["=SUM(A1:A9)", "+1 cell", "-see slide 2", "@home", "'=quoted", "null", "[1, 2]", '{"a": 1}', '"in quotes"', "007", "Ünïcødé ✓", "x" * 300]


def examples():
    ret = st.loadExamples()[0]["columns"]
    return ret


def sessionWith(layout, animals):
    session = en.Session(layout=layout)
    session.startSession(tu.sessionEntry(SESSION))
    for animal, counts in animals:
        session.setField("animalId", animal)
        for columnId in counts:
            session.count(columnId)
        session.finishRecord()
    return session


def loaded(path, dataOnly=False):
    ret = openpyxl.load_workbook(path, data_only=dataOnly)
    return ret


def columnOf(path, name):
    header = list(map(lambda x: x.value, loaded(path)["Data"][1]))
    ret = df.columnLetter(header.index(name))
    return ret


def problemsIn(path, layout, meta):
    table = md.readTable(path, layout, meta)
    ret = df.scanTable(table, layout, md.sessionIds(meta))
    return ret


def kindsAt(problems, cell):
    found = problems[problems["cell"] == cell]
    ret = sum(map(list, found["kinds"]), [])
    return ret


class WorkbookCase(unittest.TestCase):
    def setUp(self):
        self.folder = tu.newDataDir()
        self.path = self.folder / "dummy.xlsx"
        self.layout = examples()

    def saveSession(self, session, path=None):
        path = path or self.path
        md.saveRecords(session.savedFrame(), path, session.layout, session.meta, "test")
        return path


class TestTheWorkbook(WorkbookCase):
    def setUp(self):
        super().setUp()
        self.session = sessionWith(self.layout, [("Bull 1", ["normal", "normal", "dmr"]), ("Bull 2", ["dmr"])])
        self.session.setField("animalId", "Bull 3")
        self.session.count("freeHead")
        self.saveSession(self.session)

    def testTwoSheetsOpeningOnData(self):
        book = loaded(self.path)
        self.assertEqual(book.sheetnames, ["Metadata", "Data"])
        self.assertEqual(book.active.title, "Data")
        self.assertEqual(book["Data"].freeze_panes, "A2")

    def testDataHasTheCsvColumnsAndOneRowPerRecord(self):
        sheet = loaded(self.path)["Data"]
        header = list(map(lambda x: x.value, sheet[1]))
        self.assertEqual(header, self.session.fileColumns)
        self.assertEqual(sheet.max_row, 4)
        self.assertEqual(sheet[f"{columnOf(self.path, 'AnimalID')}4"].value, "Bull 3")

    def testFormulasAndTheirStoredValues(self):
        letter = dict(map(lambda x: (x, columnOf(self.path, x)), ["Normal", "DMR", "Tail Coil", "Total", "Pct Normal"]))
        formulas = loaded(self.path)["Data"]
        values = loaded(self.path, True)["Data"]
        self.assertEqual(formulas[f"{letter['Total']}2"].value, f"=SUM({letter['Normal']}2:{letter['Tail Coil']}2)")
        self.assertEqual(formulas[f"{letter['Pct Normal']}2"].value, f'=IF(OR({letter["Normal"]}2="",{letter["Total"]}2="",{letter["Total"]}2=0),"",{letter["Normal"]}2/{letter["Total"]}2*100)')
        self.assertEqual(values[f"{letter['Total']}2"].value, 3)
        self.assertEqual(values[f"{letter['Pct Normal']}2"].value, 2 / 3 * 100)
        self.assertEqual(values[f"{letter['Pct Normal']}3"].value, 0)

    def testRoundingKeepsFullPrecisionWithADecimalsFormat(self):
        letter = columnOf(self.path, "Pct Normal")
        cell = loaded(self.path)["Data"][f"{letter}2"]
        self.assertEqual(cell.number_format, "0.00")
        self.assertEqual(self.session.records.iloc[0]["Pct Normal"], "66.67")
        self.assertNotEqual(loaded(self.path, True)["Data"][f"{letter}2"].value, 66.67)

    def testAZeroDenominatorIsEmpty(self):
        layout = cl.normalLayout({**self.layout, "calculated": [*self.layout["calculated"], {"id": "pctDmr", "name": "DMR of Free Head", "type": "ratio", "numerator": "dmr", "denominator": "freeHead", "scale": "plain", "decimals": 1}]})
        session = sessionWith(layout, [("Bull 1", ["dmr"])])
        self.saveSession(session)
        letter = columnOf(self.path, "DMR of Free Head")
        self.assertIn('{d}2=0),"",'.format(d=columnOf(self.path, "Free Head")), loaded(self.path)["Data"][f"{letter}2"].value)
        self.assertIsNone(loaded(self.path, True)["Data"][f"{letter}2"].value)

    def testNotCountedIsATrulyEmptyCell(self):
        session = sessionWith(self.layout, [("Bull 1", ["dmr"])])
        session.handEdit(session.records.iloc[0][cl.RECORD_ID], "Normal", None, "2026-01-01 00:00:01")
        self.saveSession(session)
        with zipfile.ZipFile(self.path) as archive:
            sheet = archive.read("xl/worksheets/sheet2.xml").decode("utf-8")
        self.assertNotIn(f'r="{columnOf(self.path, "Normal")}2"', sheet)

    def testEmptyCellsAreHatched(self):
        sheet = loaded(self.path)["Data"]
        rules = list(sheet.conditional_formatting)
        self.assertEqual(len(rules), len(self.session.fileColumns))
        for rule in rules:
            bounds = list(rule.sqref.ranges)[0]
            self.assertEqual((bounds.min_row, bounds.max_row), (2, 4))
            self.assertEqual(rule.rules[0].type, "containsBlanks")
            self.assertEqual(rule.rules[0].dxf.fill.patternType, "lightUp")

    def testFormattingStopsAtTheData(self):
        sheet = loaded(self.path)["Data"]
        styledOutside = list(filter(lambda x: x[1].has_style and (x[0][0] > 4 or x[0][1] > len(self.session.fileColumns)), sheet._cells.items()))
        self.assertEqual(styledOutside, [])
        self.assertFalse(any(map(lambda x: x.has_style, sheet.column_dimensions.values())))
        self.assertFalse(any(map(lambda x: x.has_style, sheet.row_dimensions.values())))

    def testColoursAreExactRgbFillsWithAContrastingText(self):
        sheet = loaded(self.path)["Data"]
        letter = columnOf(self.path, "Normal")
        for cell in [sheet[f"{letter}1"], sheet[f"{letter}2"]]:
            self.assertEqual(cell.fill.fgColor.rgb, "FFE2F0D9")
            self.assertEqual(cell.fill.fgColor.type, "rgb")
            self.assertEqual(cell.font.color.rgb, "FF000000")

    def testADarkColourGetsWhiteText(self):
        layout = cl.setColor(self.layout, "dmr", "#1F3864")
        self.saveSession(sessionWith(layout, [("Bull 1", ["dmr"])]))
        cell = loaded(self.path)["Data"][f"{columnOf(self.path, 'DMR')}2"]
        self.assertEqual(cell.font.color.rgb, "FFFFFFFF")
        self.assertEqual(cl.textColor("#1F3864"), "#FFFFFF")
        self.assertEqual(cl.textColor("#FDE2E1"), "#000000")

    def testTextThatLooksLikeAFormulaIsText(self):
        session = sessionWith(self.layout, [("=1+1", ["dmr"]), ("@cmd", ["dmr"])])
        self.saveSession(session)
        sheet = loaded(self.path)["Data"]
        letter = columnOf(self.path, "AnimalID")
        self.assertEqual((sheet[f"{letter}2"].value, sheet[f"{letter}2"].data_type), ("=1+1", "s"))
        self.assertEqual(sheet[f"{letter}3"].value, "@cmd")

    def testTheMetadataSheetReadsBackExactly(self):
        meta = md.workbookMeta(self.path)
        self.assertEqual(meta["sessions"], self.session.meta["sessions"])
        self.assertEqual(meta["columns"], self.session.meta["columns"])
        self.assertEqual(meta["workbookCheck"], wb.workbookCheck(self.path))

    def testTheMetadataSheetIsReadable(self):
        sheet = loaded(self.path)["Metadata"]
        firstColumn = list(map(lambda x: x.value, sheet["A"]))
        self.assertEqual(firstColumn[0], "Counter metadata")
        for title in ["Counter", "File values", "Sessions", "Columns", "Column changes", "Hand edits and Clean up changes", "Changes made outside Counter", "Saved as"]:
            self.assertIn(title, firstColumn)
        sessions = firstColumn.index("Sessions") + 1
        self.assertEqual(list(map(lambda x: x.value, sheet[sessions + 1]))[:3], ["id", "start", "operator"])
        self.assertEqual(sheet.cell(row=sessions + 2, column=1).value, SESSION)

    def testRecalculatedOnOpenNotTakenFromStoredValues(self):
        book = loaded(self.path)
        book["Data"][f"{columnOf(self.path, 'Normal')}2"].value = 7
        book.save(self.path)
        frame = md.readRecords(self.path, self.layout, md.workbookMeta(self.path))
        session = en.Session(layout=self.layout)
        session.load(frame, md.workbookMeta(self.path), "x", {})
        self.assertEqual(session.records.iloc[0]["Total"], "8")
        self.assertEqual(session.records.iloc[0]["Pct Normal"], "87.50")


class TestFindingTheSheets(WorkbookCase):
    def setUp(self):
        super().setUp()
        self.saveSession(sessionWith(self.layout, [("Bull 1", ["dmr"])]))

    def testSheetsAreFoundByNameAfterAReorder(self):
        book = loaded(self.path)
        book.move_sheet("Data", offset=-1)
        book.save(self.path)
        self.assertEqual(loaded(self.path).sheetnames, ["Data", "Metadata"])
        meta = md.workbookMeta(self.path)
        self.assertEqual(len(problemsIn(self.path, self.layout, meta)), 0)
        self.assertEqual(len(md.readRecords(self.path, self.layout, meta)), 1)

    def testARenamedSheetIsReportedAndCleanedUp(self):
        book = loaded(self.path)
        book["Data"].title = "Sheet2"
        book.save(self.path)
        meta = md.workbookMeta(self.path)
        problems = problemsIn(self.path, self.layout, meta)
        self.assertEqual(kindsAt(problems, "Sheet2"), ["renamedSheet"])
        md.cleanUp(self.path, self.layout, meta, "unknown", "test")
        self.assertEqual(loaded(self.path).sheetnames, ["Metadata", "Data"])

    def testAMissingDataSheetCantBeOpened(self):
        book = loaded(self.path)
        del book["Data"]
        book.save(self.path)
        with self.assertRaises(wb.SheetMissing):
            md.workbookMeta(self.path)

    def testAMissingMetadataSheetLeavesNoMetadata(self):
        book = loaded(self.path)
        del book["Metadata"]
        book.save(self.path)
        self.assertIsNone(md.workbookMeta(self.path))


class TestAwkwardInput(WorkbookCase):
    def testTextRoundTripsExactly(self):
        session = sessionWith(self.layout, list(map(lambda x: (x, ["dmr"]), AWKWARD_TEXTS)))
        session.meta["fileValues"] = dict(map(lambda x: (f"v{x[0]}", x[1]), enumerate([*AWKWARD_TEXTS, "", None, 5, True])))
        self.saveSession(session)
        meta = md.workbookMeta(self.path)
        self.assertEqual(meta["fileValues"], session.meta["fileValues"])
        frame = md.readRecords(self.path, self.layout, meta)
        self.assertEqual(list(frame["AnimalID"]), AWKWARD_TEXTS)

    def testNumbersAndEmptyValuesKeepTheirMeaning(self):
        layout = cl.normalLayout({**self.layout, "fields": [*self.layout["fields"], {"id": "weight", "name": "Weight", "type": "decimal", "level": "record", "fill": "typed", "required": False, "default": None}]})
        session = sessionWith(layout, [("007", ["dmr"])])
        session.records.at[0, "Weight"] = "2.50"
        self.saveSession(session)
        sheet = loaded(self.path)["Data"]
        self.assertEqual(sheet[f"{columnOf(self.path, 'AnimalID')}2"].value, "007")
        self.assertEqual(sheet[f"{columnOf(self.path, 'Weight')}2"].value, 2.5)
        self.assertEqual(sheet[f"{columnOf(self.path, 'Run #')}2"].value, 1)
        self.assertEqual(sheet[f"{columnOf(self.path, 'DMR')}2"].data_type, "n")

    def testInvisibleContentIsRefused(self):
        session = sessionWith(self.layout, [("Bull", ["dmr"])])
        session.meta["fileValues"] = {"Lab": "trailing "}
        with self.assertRaises(df.CheckFailed):
            self.saveSession(session)
        self.assertFalse(self.path.exists())

    def testAFailedCheckKeepsTheOldWorkbook(self):
        self.saveSession(sessionWith(self.layout, [("Bull", ["dmr"])]))
        before = self.path.read_bytes()
        original = wb.writtenValue
        wb.writtenValue = lambda kind, field, name, text: "changed" if name == "AnimalID" and text != "" else original(kind, field, name, text)
        try:
            with self.assertRaises(df.CheckFailed):
                wb.checkData(wb.Book(self.path), sessionWith(self.layout, [("Bull", ["dmr"])]).savedFrame(), self.layout)
        finally:
            wb.writtenValue = original
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(sorted(map(lambda x: x.name, self.folder.iterdir())), ["dummy.xlsx"])


class TestTheFileCheck(WorkbookCase):
    def setUp(self):
        super().setUp()
        self.saveSession(sessionWith(self.layout, [("Bull 1", ["dmr", "normal"]), ("Bull 2", ["dmr"])]))
        self.meta = md.workbookMeta(self.path)
        self.letters = dict(map(lambda x: (x, columnOf(self.path, x)), ["AnimalID", "Normal", "Total", "DMR"]))
        book = loaded(self.path)
        sheet = book["Data"]
        sheet[f"{self.letters['AnimalID']}3"].value = "   "
        sheet[f"{self.letters['Normal']}2"].value = "4"
        sheet[f"{self.letters['Total']}3"].value = 1
        sheet[f"{self.letters['DMR']}3"].value = "=1+1"
        sheet["C30"].font = openpyxl.styles.Font(bold=True)
        book.create_sheet("Chart data")["A1"].value = "dummy"
        book.save(self.path)
        self.problems = problemsIn(self.path, self.layout, self.meta)

    def testProblemsAreReportedBySheetAndCell(self):
        self.assertEqual(kindsAt(self.problems, f"Data!{self.letters['AnimalID']}3"), ["looksEmpty"])
        self.assertEqual(kindsAt(self.problems, f"Data!{self.letters['Normal']}2"), ["numberAsText"])
        self.assertEqual(kindsAt(self.problems, f"Data!{self.letters['Total']}3"), ["formulaChanged"])
        self.assertEqual(kindsAt(self.problems, f"Data!{self.letters['DMR']}3"), ["inputFormula"])
        self.assertEqual(kindsAt(self.problems, "Data!C30:C30"), ["formatPastData"])
        self.assertEqual(kindsAt(self.problems, "Chart data"), ["extraSheet"])
        self.assertTrue(bool(self.problems[self.problems["cell"] == "Chart data"]["dropsData"].iloc[0]))
        shown = self.problems[self.problems["cell"] == f"Data!{self.letters['AnimalID']}3"]["shown"].iloc[0]
        self.assertEqual(shown, "···")

    def testCleanUpFixesThemAndRecordsItsChanges(self):
        frame, edits, newSessions = md.cleanUp(self.path, self.layout, self.meta, "unknown", "test")
        self.assertEqual(len(problemsIn(self.path, self.layout, md.workbookMeta(self.path))), 0)
        self.assertEqual(loaded(self.path).sheetnames, ["Metadata", "Data"])
        recorded = list(map(lambda x: (x["column"], x["new"]), edits))
        self.assertIn(("Total", "formulaChanged"), recorded)
        self.assertIn(("DMR", "inputFormula"), recorded)
        self.assertIn(("Chart data", None), recorded)
        self.assertIn(("Normal", "4"), recorded)
        self.assertIsNone(frame.iloc[1]["DMR"])


class TestCsvProtection(unittest.TestCase):
    def testProtectingRoundTripsExactly(self):
        values = ["=1+1", "'=1+1", "''@x", "-see slide 2", "-5", "+3.5", "plain", "'plain", ""]
        for value in values:
            self.assertEqual(df.unprotect(df.protect(value)), value)
        self.assertEqual(df.protect("=1+1"), "'=1+1")
        self.assertEqual(df.protect("-5"), "-5")
        self.assertEqual(df.protect("'plain"), "'plain")

    def testAProtectedCsvKeepsItsValues(self):
        folder = tu.newDataDir()
        path = folder / "dummy.csv"
        layout = examples()
        session = sessionWith(layout, list(map(lambda x: (x, ["dmr"]), ["=SUM(A1)", "-ve", "'@x"])))
        session.meta["csvProtected"] = True
        md.saveRecords(session.savedFrame(), path, layout, session.meta, "test")
        text = path.read_text(encoding="utf-8-sig")
        self.assertIn("'=SUM(A1)", text)
        self.assertIn("''@x", text)
        data = md.readMeta(md.metaPathFor(path))
        self.assertTrue(data["csvProtected"])
        frame = md.readRecords(path, layout, md.engineMeta(data))
        self.assertEqual(list(frame["AnimalID"]), ["=SUM(A1)", "-ve", "'@x"])

    def testAnUnprotectedCsvWarnsAboutFormulaLikeText(self):
        folder = tu.newDataDir()
        path = folder / "dummy.csv"
        layout = examples()
        session = sessionWith(layout, [("=SUM(A1)", ["dmr"]), ("Bull", ["dmr"])])
        md.saveRecords(session.savedFrame(), path, layout, session.meta, "test")
        meta = md.engineMeta(md.readMeta(md.metaPathFor(path)))
        warnings = md.formulaWarnings(path, md.readTable(path, layout, meta), meta)
        self.assertEqual(list(map(lambda x: (x["row"], x["column"], x["kinds"]), warnings.to_dict("records"))), [(2, "AnimalID", ["formulaLike"])])
        meta["csvProtected"] = True
        self.assertEqual(len(md.formulaWarnings(path, md.readTable(path, layout, meta), meta)), 0)


class ApiCase(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()
        self.api = self.makeApi()

    def makeApi(self):
        api = ah.newApi(self.dataDir / "app", idleSeconds=60, retrySeconds=60)
        self.addCleanup(api._journal.close)
        self.addCleanup(api._cancelTimer)
        return api

    def saveNew(self, name, fileFormat=None, protected=None):
        path = self.dataDir / name
        state = ah.saveAsTo(self.api, lambda chosen: md.withSuffix(path, chosen), fileFormat, protected)
        self.assertTrue(state["saved"], state)
        ret = Path(self.api._session.filePath)
        return ret

    def countRecord(self, animal, columns):
        self.api.setFieldValue("animalId", animal)
        for columnId in columns:
            self.api.count(columnId)
        self.api.finishRecord()


class TestFormatChoice(ApiCase):
    def testExcelIsTheAppDefault(self):
        self.assertEqual(st.DEFAULT_FILE_FORMAT, "xlsx")
        self.assertEqual(st.profileFromData({"format": 1, "name": "Old", "hand": "left", "target": 100, "keyMap": km.emptyKeyMap(cl.countingIds(cl.defaultLayout()))}, "p", False)["fileFormat"], "xlsx")
        self.assertEqual(self.api._state()["fileFormat"], "xlsx")
        self.countRecord("Bull 1", ["dmr"])
        self.assertEqual(self.saveNew("first").suffix, ".xlsx")

    def testAProfileCanDefaultToCsv(self):
        profileId = self.api.copyProfile("leftHand", "CSV profile")["profileState"]["editId"]
        state = self.api.setProfileFormat(profileId, "csv", True)
        self.assertEqual(state["profileState"]["edited"]["fileFormat"], "csv")
        self.api.switchProfile(profileId)
        state = self.api.newFile()
        self.assertEqual((state["fileFormat"], state["csvProtected"]), ("csv", True))
        stored = json.loads(self.api._profiles.pathOf(profileId).read_text(encoding="utf-8"))
        self.assertEqual((stored["format"], stored["fileFormat"], stored["csvProtected"]), (st.PROFILE_FORMAT, "csv", True))

    def testNewCanChooseTheFormat(self):
        state = self.api.newFile(False, "csv", False)
        self.assertEqual(state["fileFormat"], "csv")
        self.countRecord("Bull 1", ["dmr"])
        path = self.saveNew("chosen")
        self.assertEqual(path.suffix, ".csv")
        self.assertTrue(md.metaPathFor(path).exists())
        state = self.api.newFile(False, "xlsx", True)
        self.assertEqual((state["fileFormat"], state["csvProtected"]), ("xlsx", False))

    def testOpenCarriesOnInTheFilesFormat(self):
        self.countRecord("Bull 1", ["dmr"])
        path = self.saveNew("book")
        self.api.newFile(False, "csv")
        state = ah.openIn(self.api, path)
        self.assertEqual((state["fileName"], state["fileFormat"]), ("book.xlsx", "xlsx"))
        self.countRecord("Bull 2", ["normal"])
        self.assertEqual(len(md.readRecords(path, self.api._session.layout, md.workbookMeta(path))), 2)


class TestSaveAs(ApiCase):
    def setUp(self):
        super().setUp()
        self.api.newFile(False, "csv")
        self.countRecord("Bull 1", ["dmr", "normal"])
        self.csvPath = self.saveNew("start", "csv")
        recordId = self.api._session.records.iloc[0][cl.RECORD_ID]
        self.api.handEdit(recordId, "Normal", "4", True)
        self.countRecord("Bull 2", ["dmr"])

    def testCsvToWorkbookAndBack(self):
        book = self.saveNew("copy", "xlsx")
        meta = md.workbookMeta(book)
        csvMeta = md.engineMeta(md.readMeta(md.metaPathFor(self.csvPath)))
        self.assertEqual(meta["sessions"][0]["id"], csvMeta["sessions"][0]["id"])
        self.assertEqual(meta["handEdits"], self.api._session.meta["handEdits"])
        self.assertEqual(meta["savedAs"][-1]["from"], "start.csv")
        self.assertEqual(meta["savedAs"][-1]["toFormat"], "xlsx")
        frame = md.readRecords(book, self.api._session.layout, meta)
        self.assertEqual(list(frame["Normal"]), [4, 0])
        back = self.saveNew("back", "csv", True)
        data = md.readMeta(md.metaPathFor(back))
        self.assertEqual(data["savedAs"][-1]["from"], "copy.xlsx")
        self.assertTrue(data["csvProtected"])
        self.assertEqual(list(md.readRecords(back, self.api._session.layout, md.engineMeta(data))["Normal"]), [4, 0])
        self.assertEqual(self.api._state()["fileFormat"], "csv")

    def testTheOriginalIsLeftAlone(self):
        before = self.csvPath.read_bytes()
        self.saveNew("copy", "xlsx")
        self.countRecord("Bull 3", ["dmr"])
        self.assertEqual(self.csvPath.read_bytes(), before)


class TestSafety(ApiCase):
    def setUp(self):
        super().setUp()
        self.countRecord("Bull 1", ["dmr"])
        self.path = self.saveNew("book")

    def testALockedWorkbookShowsTheBannerAndKeepsTheOldFile(self):
        before = self.path.read_bytes()
        self.api.count("normal")
        with self.path.open("rb"):
            state = self.api.save()
            self.assertEqual(state["saveError"]["kind"], "locked")
            self.assertEqual(self.path.read_bytes(), before)
        self.assertTrue(self.api.save()["saved"])
        self.assertIsNone(self.api._state()["saveError"])

    def testRecoveryRebuildsTheWorkbook(self):
        with self.path.open("rb"):
            self.countRecord("Bull 2", ["normal", "normal"])
            self.api.setFieldValue("animalId", "Bull 3")
        self.api._journal.close()
        api = self.makeApi()
        notice = api.recover()
        self.assertEqual(notice["kind"], "recovered")
        self.assertTrue(notice["saved"])
        meta = md.workbookMeta(self.path)
        frame = md.readRecords(self.path, api._session.layout, meta)
        self.assertEqual(list(frame["AnimalID"]), ["Bull 1", "Bull 2"])
        self.assertEqual(list(frame["Total"]), ["1", "2"])
        self.assertEqual(len(meta["sessions"]), len(api._session.meta["sessions"]))

    def testAnOutsideChangeIsReportedAndRecorded(self):
        self.api.newFile(False, "xlsx")
        book = loaded(self.path)
        book["Data"][f"{columnOf(self.path, 'Normal')}2"].value = 3
        book.save(self.path)
        state = ah.openIn(self.api, self.path)
        self.assertEqual(state["outsideChange"], {"fileName": "book.xlsx", "workbook": True})
        self.assertEqual(self.api._session.records.iloc[0]["Total"], "4")
        self.assertEqual(len(md.workbookMeta(self.path)["outsideChanges"]), 1)
        self.assertIsNone(md.changedOutside(self.path, md.workbookMeta(self.path)))

    def testEndingASessionDoesntOverwriteAnOutsideChange(self):
        book = loaded(self.path)
        book["Data"][f"{columnOf(self.path, 'Normal')}2"].value = 9
        book.save(self.path)
        before = self.path.read_bytes()
        self.api.newFile(False, "xlsx")
        self.assertEqual(self.path.read_bytes(), before)


class TestColumnColours(ApiCase):
    def setUp(self):
        super().setUp()
        self.profileId = self.api.copyProfile("leftHand", "Colours")["profileState"]["editId"]
        self.api.switchProfile(self.profileId)

    def testAColourIsStoredAndShown(self):
        state = self.api.setColumnColor(self.profileId, "dmr", "#d4edf4")
        self.assertEqual(state["colorSet"], {"name": "DMR", "color": "#D4EDF4"})
        column = list(filter(lambda x: x["name"] == "DMR", state["columns"]))[0]
        self.assertEqual((column["color"], column["textColor"]), ("#D4EDF4", "#000000"))
        self.assertEqual(state["profileState"]["active"]["textColors"]["dmr"], "#000000")

    def testABadColourIsRefused(self):
        state = self.api.setColumnColor(self.profileId, "dmr", "teal")
        self.assertEqual(state["columnProblem"]["kind"], "badColor")

    def testNoColourClearsIt(self):
        self.api.setColumnColor(self.profileId, "normal", None)
        self.assertNotIn("color", cl.columnById(self.api._profiles.get(self.profileId)["columns"], "normal"))

    def testEditingACalculatedColumnKeepsItsColour(self):
        definition = {"name": "Pct Normal", "type": "ratio", "numerator": "normal", "denominator": "total", "scale": "percent", "decimals": 1}
        self.api.saveCalculated(self.profileId, "pctNormal", definition, True)
        self.assertEqual(cl.columnById(self.api._profiles.get(self.profileId)["columns"], "pctNormal")["color"], "#DDEBF7")

    def testColoursArentRecordedAsDefinitions(self):
        self.api.newFile(False, "xlsx")
        self.countRecord("Bull 1", ["dmr"])
        path = self.saveNew("colours")
        self.api.setColumnColor(self.profileId, "dmr", "#FFF2CC")
        self.assertEqual(md.workbookMeta(path)["columnChanges"], [])
        self.assertEqual(loaded(path)["Data"][f"{columnOf(path, 'DMR')}2"].fill.fgColor.rgb, "FFFFF2CC")


if __name__ == "__main__":
    unittest.main()
