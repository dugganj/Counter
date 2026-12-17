# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import copy
import json
import unittest

import TestUtils as tu

tu.addAppToPath()

import Columns as cl
import Engine as en
import KeyMap as km
import Settings as st

PCT = "Pct {name}"


def smallLayout():
    raw = {
        "counting": [{"id": "a", "name": "Alpha"}, {"id": "b", "name": "Beta"}, {"id": "c", "name": "Gamma"}],
        "calculated": [{"id": "total", "name": "Total", "type": "sum", "inputs": "all"}],
        "target": "total",
    }
    ret = cl.normalLayout(raw)
    return ret


def record(layout, **counts):
    ret = dict(map(lambda x: (x["name"], counts.get(x["id"], 0)), layout["counting"]))
    return ret


def withCalculated(layout, *definitions):
    ret = layout
    for definition in definitions:
        ret, columnId = cl.saveCalculated(ret, None, definition)
    return ret


class TestSum(unittest.TestCase):
    def testAllCountingColumns(self):
        layout = smallLayout()
        self.assertEqual(cl.calculate(layout, record(layout, a=2, b=3, c=4))["Total"], "9")

    def testAllIncludesColumnsAddedLater(self):
        layout, newId = cl.addCounting(smallLayout(), "Delta")
        values = {**record(layout, a=1), "Delta": 5}
        self.assertEqual(cl.calculate(layout, values)["Total"], "6")
        self.assertEqual(cl.columnById(layout, "total")["inputs"], "all")

    def testChosenList(self):
        layout = withCalculated(smallLayout(), {"name": "Heads", "type": "sum", "inputs": ["a", "c"]})
        self.assertEqual(cl.calculate(layout, record(layout, a=2, b=7, c=1))["Heads"], "3")

    def testEmptyCellCountsAsZero(self):
        layout = smallLayout()
        values = {**record(layout, a=2, c=1), "Beta": None}
        self.assertEqual(cl.calculate(layout, values)["Total"], "3")

    def testAllEmptyIsZero(self):
        layout = withCalculated(smallLayout(), {"name": "Some", "type": "sum", "inputs": ["b"]})
        self.assertEqual(cl.calculate(layout, {**record(layout), "Beta": None})["Some"], "0")

    def testSumOfRatiosKeepsTheirDecimals(self):
        layout = withCalculated(
            smallLayout(),
            {"name": "R1", "type": "ratio", "numerator": "a", "denominator": "total", "scale": "percent", "decimals": 1},
            {"name": "R2", "type": "ratio", "numerator": "b", "denominator": "total", "scale": "percent", "decimals": 3},
        )
        ids = list(map(lambda x: x["id"], layout["calculated"][1:]))
        layout = withCalculated(layout, {"name": "Both", "type": "sum", "inputs": ids})
        result = cl.calculate(layout, record(layout, a=1, b=1, c=1))
        # From step 8 (#35) the sum uses the ratios' exact values, as the workbook's SUM does: 66.667, not 33.3 + 33.333.
        self.assertEqual((result["R1"], result["R2"], result["Both"]), ("33.3", "33.333", "66.667"))


class TestRatio(unittest.TestCase):
    def ratio(self, **settings):
        definition = {"name": "R", "type": "ratio", "numerator": "a", "denominator": "b", **settings}
        ret = withCalculated(smallLayout(), definition)
        return ret

    def testPercentIsTheDefault(self):
        layout = self.ratio()
        column = cl.columnById(layout, layout["calculated"][-1]["id"])
        self.assertEqual((column["scale"], column["decimals"]), ("percent", 2))
        self.assertEqual(cl.calculate(layout, record(layout, a=1, b=3))["R"], "33.33")

    def testPlainRatio(self):
        layout = self.ratio(scale="plain", decimals=3)
        self.assertEqual(cl.calculate(layout, record(layout, a=1, b=3))["R"], "0.333")

    def testDecimalPlaces(self):
        for decimals, expected in [(0, "67"), (1, "66.7"), (4, "66.6667"), (6, "66.666667")]:
            layout = self.ratio(decimals=decimals)
            self.assertEqual(cl.calculate(layout, record(layout, a=2, b=3))["R"], expected)

    def testZeroDenominatorIsEmpty(self):
        layout = self.ratio()
        self.assertEqual(cl.calculate(layout, record(layout, a=4, b=0))["R"], "")

    def testEmptyInputIsEmpty(self):
        layout = self.ratio()
        self.assertEqual(cl.calculate(layout, {**record(layout, b=5), "Alpha": None})["R"], "")
        self.assertEqual(cl.calculate(layout, {**record(layout, a=5), "Beta": None})["R"], "")

    def testRatioOfACalculatedColumn(self):
        layout = withCalculated(smallLayout(), {"name": "Share", "type": "ratio", "numerator": "a", "denominator": "total", "scale": "plain", "decimals": 2})
        self.assertEqual(cl.calculate(layout, record(layout, a=1, b=1, c=2))["Share"], "0.25")

    def testDecimalsOutOfRange(self):
        for decimals in [-1, 7, 2.5, True, "2"]:
            with self.assertRaises(cl.ColumnProblem) as caught:
                self.ratio(decimals=decimals)
            self.assertEqual(caught.exception.kind, "badDecimals")

    def testBadScaleAndType(self):
        with self.assertRaises(cl.ColumnProblem):
            self.ratio(scale="times ten")
        with self.assertRaises(cl.ColumnProblem):
            withCalculated(smallLayout(), {"name": "X", "type": "average", "inputs": "all"})


class TestRoundingLikeExcel(unittest.TestCase):
    # Issue #35 (D8.4): calculated columns work from full precision, as the workbook's formulas do, and round halves away from zero.
    def layout(self):
        layout = withCalculated(smallLayout(), {"name": "Ratio", "type": "ratio", "numerator": "a", "denominator": "b", "scale": "plain", "decimals": 0})
        ratioId = list(filter(lambda x: x["name"] == "Ratio", layout["calculated"]))[0]["id"]
        ret = withCalculated(layout, {"name": "Back", "type": "ratio", "numerator": "a", "denominator": ratioId, "scale": "plain", "decimals": 2})
        return ret

    def testAChainedColumnUsesTheExactValue(self):
        values = cl.calculate(self.layout(), {"Alpha": 1, "Beta": 2, "Gamma": 0})
        self.assertEqual(values["Ratio"], "1")
        self.assertEqual(values["Back"], "2.00")

    def testHalvesRoundAwayFromZero(self):
        values = cl.calculate(self.layout(), {"Alpha": 5, "Beta": 2, "Gamma": 0})
        self.assertEqual(values["Ratio"], "3")
        values = cl.calculate(self.layout(), {"Alpha": 3, "Beta": 2, "Gamma": 0})
        self.assertEqual(values["Back"], "2.00")


class TestEarlierColumnsOnly(unittest.TestCase):
    def testLaterInputRejected(self):
        layout = withCalculated(smallLayout(), {"name": "Heads", "type": "sum", "inputs": ["a"]})
        headsId = layout["calculated"][1]["id"]
        with self.assertRaises(cl.ColumnProblem) as caught:
            cl.saveCalculated(layout, "total", {"name": "Total", "type": "sum", "inputs": [headsId]})
        self.assertEqual(caught.exception.kind, "inputNotEarlier")

    def testItselfRejected(self):
        with self.assertRaises(cl.ColumnProblem):
            cl.saveCalculated(smallLayout(), "total", {"name": "Total", "type": "ratio", "numerator": "a", "denominator": "total"})

    def testForwardReferenceInAFileRejected(self):
        raw = copy.deepcopy(cl.DEFAULT_LAYOUT)
        raw["calculated"].reverse()
        with self.assertRaises(ValueError):
            cl.normalLayout(raw)

    def testManagedColumnsAreNotInputs(self):
        for name in ["runNumber", "target", "animalId", "Run #"]:
            with self.assertRaises(cl.ColumnProblem):
                withCalculated(smallLayout(), {"name": "X", "type": "ratio", "numerator": "a", "denominator": name})

    def testMovingKeepsTheOrderRule(self):
        layout = cl.defaultLayout()
        with self.assertRaises(cl.ColumnProblem) as caught:
            cl.moveColumn(layout, "pctNormal", -1)
        self.assertEqual(caught.exception.details, {"name": "Pct Normal", "other": "Total"})
        with self.assertRaises(cl.ColumnProblem):
            cl.moveColumn(layout, "total", 1)

    def testMovingFreely(self):
        layout = withCalculated(cl.defaultLayout(), {"name": "Heads", "type": "sum", "inputs": ["freeHead", "abnormalHead"]})
        moved = cl.moveColumn(layout, layout["calculated"][2]["id"], -1)
        self.assertEqual(cl.calculatedNames(moved), ["Total", "Heads", "Pct Normal"])
        moved = cl.moveColumn(cl.defaultLayout(), "dmr", -1)
        self.assertEqual(cl.countingIds(moved)[2:4], ["dmr", "abnormalHead"])
        self.assertEqual(cl.moveColumn(moved, "normal", -1), moved)


class TestNames(unittest.TestCase):
    def testCleanedAndChecked(self):
        layout, newId = cl.addCounting(smallLayout(), "  Tail​  coil ")
        self.assertEqual(cl.nameOf(layout, newId), "Tail coil")
        problems = [("", "nameEmpty"), ("   ", "nameEmpty"), ("beta", "nameTaken"), ("TOTAL", "nameTaken"), ("target", "nameManaged"), ("Timestamp", "nameManaged"), ("sessionid", "nameManaged"), ("RecordID", "nameManaged"), ("run #", "nameTaken"), ("animalid", "nameTaken")]
        for name, kind in problems:
            with self.assertRaises(cl.ColumnProblem) as caught:
                cl.addCounting(smallLayout(), name)
            self.assertEqual(caught.exception.kind, kind, name)

    def testNamesThatLookTheSameAreTheSame(self):
        # Issue #44: "Café" typed as one character, or as e and a combining accent.
        composed = "Café"
        decomposed = "Café"
        layout, newId = cl.addCounting(smallLayout(), decomposed)
        self.assertEqual(cl.nameOf(layout, newId), composed)
        with self.assertRaises(cl.ColumnProblem) as caught:
            cl.addCounting(layout, composed)
        self.assertEqual(caught.exception.kind, "nameTaken")

    def testProfileNamesThatLookTheSameAreTheSame(self):
        store = st.ProfileStore(tu.newDataDir())
        store.copy("leftHand", "Café")
        with self.assertRaises(st.NameProblem):
            store.cleanName("CAFÉ")
        self.assertEqual(store.cleanName("Lab é"), "Lab é")

    def testRenameKeepsIdAndDefinitions(self):
        layout = cl.renameColumn(cl.defaultLayout(), "normal", "Normal cells")
        self.assertEqual(cl.nameOf(layout, "normal"), "Normal cells")
        self.assertEqual(cl.columnById(layout, "pctNormal")["numerator"], "normal")
        with self.assertRaises(cl.ColumnProblem):
            cl.renameColumn(layout, "normal", "Normal cells")
        with self.assertRaises(cl.ColumnProblem):
            cl.renameColumn(layout, "normal", "dmr")

    def testDependentsAreListed(self):
        layout = cl.defaultLayout()
        self.assertEqual(cl.dependents(layout, "normal"), ["Total", "Pct Normal"])
        self.assertEqual(cl.dependents(layout, "pctNormal"), [])


class TestRemoving(unittest.TestCase):
    def testRemovingACountingColumn(self):
        layout, report = cl.removeColumn(cl.defaultLayout(), "dmr")
        self.assertNotIn("dmr", cl.countingIds(layout))
        self.assertEqual(report, {"removed": ["DMR"], "changed": ["Total", "Pct Normal"], "target": None})

    def testCalculationsUsingItAreRemovedToo(self):
        layout, report = cl.removeColumn(cl.defaultLayout(), "normal")
        self.assertEqual(cl.calculatedNames(layout), ["Total"])
        self.assertEqual(report["removed"], ["Normal", "Pct Normal"])
        layout = withCalculated(cl.defaultLayout(), {"name": "Half", "type": "ratio", "numerator": "pctNormal", "denominator": "total", "scale": "plain"})
        layout, report = cl.removeColumn(layout, "normal")
        self.assertEqual(report["removed"], ["Normal", "Pct Normal", "Half"])
        self.assertTrue(all(map(lambda x: all(map(lambda y: y in cl.allIds(layout), cl.inputIds(layout, x))), layout["calculated"])))

    def testChosenListsShrinkOrGo(self):
        layout = withCalculated(cl.defaultLayout(), {"name": "Heads", "type": "sum", "inputs": ["freeHead", "abnormalHead"]}, {"name": "Free", "type": "sum", "inputs": ["freeHead"]})
        layout, report = cl.removeColumn(layout, "freeHead")
        heads = list(filter(lambda x: x["name"] == "Heads", layout["calculated"]))[0]
        self.assertEqual(heads["inputs"], ["abnormalHead"])
        self.assertNotIn("Free", cl.calculatedNames(layout))
        self.assertEqual(report["removed"], ["Free Head", "Free"])
        self.assertIn("Heads", report["changed"])

    def testTargetFallsBack(self):
        layout = cl.setTarget(cl.defaultLayout(), "dmr")
        layout, report = cl.removeColumn(layout, "dmr")
        self.assertEqual((layout["target"], report["target"]), ("total", "Total"))
        layout, report = cl.removeColumn(cl.defaultLayout(), "total")
        self.assertEqual(layout["target"], "normal")
        self.assertEqual(report["removed"], ["Total", "Pct Normal"])

    def testTheLastCountingColumnStays(self):
        layout = smallLayout()
        layout, report = cl.removeColumn(layout, "a")
        layout, report = cl.removeColumn(layout, "b")
        with self.assertRaises(cl.ColumnProblem) as caught:
            cl.removeColumn(layout, "c")
        self.assertEqual(caught.exception.kind, "lastCounting")


class TestShortcutAndTarget(unittest.TestCase):
    def testPercentForEveryCategory(self):
        layout, added, skipped = cl.percentColumns(cl.defaultLayout(), "total", PCT, [])
        self.assertEqual(skipped, ["Pct Normal"])
        self.assertEqual(added[0], "Pct Free Head")
        self.assertEqual(len(added), 8)
        column = layout["calculated"][-1]
        self.assertEqual((column["type"], column["numerator"], column["denominator"], column["scale"], column["decimals"]), ("ratio", "tailCoil", "total", "percent", 2))
        values = cl.calculate(layout, record(layout, normal=1, tailCoil=3))
        self.assertEqual(values["Pct Tail Coil"], "75.00")

    def testPercentSkipsNamesInTheFile(self):
        layout, added, skipped = cl.percentColumns(cl.defaultLayout(), "total", PCT, ["pct dmr"])
        self.assertIn("Pct DMR", skipped)
        self.assertNotIn("Pct DMR", added)

    def testPercentNeedsASum(self):
        with self.assertRaises(cl.ColumnProblem):
            cl.percentColumns(cl.defaultLayout(), "pctNormal", PCT, [])

    def testTargetColumn(self):
        layout = cl.setTarget(cl.defaultLayout(), "normal")
        session = en.Session(layout=layout, target=2)
        self.assertFalse(session.count("dmr"))
        self.assertFalse(session.count("dmr"))
        self.assertFalse(session.count("normal"))
        self.assertTrue(session.count("normal"))
        self.assertEqual(session.snapshot(False)["current"]["targetName"], "Normal")

    def testTargetMustBeCountingOrSum(self):
        with self.assertRaises(cl.ColumnProblem):
            cl.setTarget(cl.defaultLayout(), "pctNormal")
        with self.assertRaises(cl.ColumnProblem) as caught:
            cl.saveCalculated(cl.defaultLayout(), "total", {"name": "Total", "type": "ratio", "numerator": "normal", "denominator": "dmr"})
        self.assertEqual(caught.exception.kind, "targetMustBeSum")


class TestStoredProfiles(unittest.TestCase):
    def testExamplesKeepTheNineCategories(self):
        for profile in st.loadExamples():
            self.assertEqual(profile["columns"], cl.defaultLayout())
            self.assertEqual(list(profile["keyMap"]["counting"]), cl.countingIds(cl.defaultLayout()))

    def testDefinitionsAreStoredAsSettings(self):
        layout = withCalculated(cl.defaultLayout(), {"name": "Heads", "type": "sum", "inputs": ["freeHead", "abnormalHead"]})
        profile = {"id": "profile-1", "name": "Dummy", "version": 4, "hand": "left", "target": 100, "fileFormat": "xlsx", "csvProtected": False, "columns": layout, "keyMap": km.emptyKeyMap(cl.countingIds(layout)), "extra": {}}
        data = json.loads(json.dumps(st.profileData(profile)))
        self.assertEqual(data["format"], st.PROFILE_FORMAT)
        self.assertEqual(data["version"], 4)
        self.assertEqual(data["columns"]["fields"][1], {"id": "runNumber", "name": "Run #", "type": "whole", "level": "record", "fill": "countUp", "required": False, "resetOn": "animalId", "default": None})
        self.assertEqual(data["columns"]["calculated"][1], {"id": "pctNormal", "name": "Pct Normal", "type": "ratio", "numerator": "normal", "denominator": "total", "scale": "percent", "decimals": 2, "color": "#DDEBF7"})
        heads = data["columns"]["calculated"][2]
        self.assertEqual({**heads, "id": None}, {"id": None, "name": "Heads", "type": "sum", "inputs": ["freeHead", "abnormalHead"]})
        self.assertIsNotNone(cl.ID_PATTERN.fullmatch(heads["id"]))
        again = st.profileFromData(data, "profile-1", False)
        self.assertEqual(again["columns"], layout)

    def testStepThreeProfilesGetTheNineCategories(self):
        data = {"format": 1, "name": "Old", "hand": "left", "target": 100, "keyMap": {"counting": {"normal": [{"code": "KeyQ"}]}}}
        profile = st.profileFromData(data, "profile-1", False)
        self.assertEqual(profile["columns"], cl.defaultLayout())
        self.assertEqual(profile["keyMap"]["counting"]["normal"], [{"code": "KeyQ"}])

    def testFormatTwoNeedsColumns(self):
        data = {"format": 2, "name": "New", "hand": "left", "target": 100, "keyMap": {}}
        with self.assertRaises(ValueError):
            st.profileFromData(data, "profile-1", False)

    def testColumnIdsCantBeCommands(self):
        columns = {"counting": [{"id": "undo", "name": "Undone"}]}
        data = {"format": 2, "name": "New", "hand": "left", "target": 100, "columns": columns, "keyMap": {}}
        with self.assertRaises(ValueError):
            st.profileFromData(data, "profile-1", False)

    def testKeysFollowTheColumns(self):
        layout, newId = cl.addCounting(cl.defaultLayout(), "Vacuole")
        layout = cl.moveColumn(layout, newId, -1)
        keyMap = km.syncKeyMap(st.loadExamples()[0]["keyMap"], cl.countingIds(layout))
        self.assertEqual(list(keyMap["counting"])[-2:], [newId, "tailCoil"])
        self.assertEqual(keyMap["counting"][newId], [])
        layout, report = cl.removeColumn(layout, "dmr")
        self.assertNotIn("dmr", km.syncKeyMap(keyMap, cl.countingIds(layout))["counting"])


if __name__ == "__main__":
    unittest.main()
