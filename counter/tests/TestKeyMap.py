# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import unittest

import TestUtils as tu

tu.addAppToPath()

import Columns as cl
import KeyMap as km
import Settings as st
import Utils as ut

FRENCH = {"KeyQ": "a", "KeyW": "z", "KeyA": "q", "KeyZ": "w", "KeyM": ",", "Semicolon": "m", "Digit1": "&", "Digit2": "é", "BracketLeft": "^", "IntlBackslash": "<"}
CATEGORIES = cl.countingIds(cl.defaultLayout())
NAMES = cl.namesById(cl.defaultLayout())
GERMAN = {"KeyY": "z", "KeyZ": "y", "Minus": "ß", "Semicolon": "ö", "Equal": "́"}


def example(profileId):
    ret = list(filter(lambda x: x["id"] == profileId, st.loadExamples()))[0]
    return ret


def bindingsFor(keyMap, action):
    ret = km.bindingsOf(keyMap, action)
    return ret


class TestMatching(unittest.TestCase):
    def setUp(self):
        self.left = km.pressMap(example("leftHand")["keyMap"])
        self.right = km.pressMap(example("rightHand")["keyMap"])

    def testSingleKeyCounts(self):
        self.assertEqual(self.left["KeyA:---"], "normal")
        self.assertEqual(self.left["KeyR:---"], "tailCoil")

    def testShiftMakesNoDifferenceToCountingKeys(self):
        self.assertEqual(self.left["KeyA:--L"], "normal")
        self.assertEqual(self.left["KeyA:--R"], "normal")

    def testCtrlOrAltStopsACountingKey(self):
        self.assertNotIn("KeyA:L--", self.left)
        self.assertNotIn("KeyA:-L-", self.left)

    def testChordMatchesEitherCtrl(self):
        self.assertEqual(self.left["KeyZ:L--"], "undo")
        self.assertEqual(self.left["KeyZ:R--"], "undo")
        self.assertEqual(self.left["KeyZ:L-R"], "redo")
        self.assertEqual(self.left["KeyZ:R-L"], "redo")
        self.assertNotIn("KeyZ:---", self.left)

    def testCommandsMatchShiftExactly(self):
        self.assertEqual(self.left["KeyS:L--"], "save")
        self.assertNotIn("KeyS:L-L", self.left)
        self.assertEqual(self.left["Backspace:L-R"], "clear")
        self.assertNotIn("Backspace:L--", self.left)

    def testOneSideOnly(self):
        self.assertEqual(self.right["KeyS:R--"], "save")
        self.assertNotIn("KeyS:L--", self.right)
        self.assertEqual(self.right["Space:R--"], "pause")
        self.assertNotIn("Space:L--", self.right)

    def testSideForShiftAndAlt(self):
        keyMap, removed = km.assignKey(km.emptyKeyMap(CATEGORIES), "undo", {"code": "KeyQ", "alt": "left", "shift": "right"}, "replace")
        presses = km.pressMap(keyMap)
        self.assertEqual(presses, {"KeyQ:-LR": "undo"})

    def testSeveralKeysForOneCommand(self):
        self.assertEqual(self.left["Digit0:L--"], "zoomReset")
        self.assertEqual(self.left["Numpad0:R--"], "zoomReset")


class TestKeyMapRules(unittest.TestCase):
    def setUp(self):
        self.keyMap = example("leftHand")["keyMap"]

    def testNoKeyTwice(self):
        raw = {"counting": {"normal": [{"code": "KeyA"}], "freeHead": [{"code": "KeyA"}]}}
        with self.assertRaisesRegex(ValueError, "already used"):
            km.normalKeyMap(raw, CATEGORIES)

    def testCountingKeyClashesWithItsShiftChord(self):
        raw = {"counting": {"normal": [{"code": "KeyA"}]}, "commands": {"undo": [{"code": "KeyA", "shift": "either"}]}}
        with self.assertRaisesRegex(ValueError, "already used"):
            km.normalKeyMap(raw, CATEGORIES)

    def testEitherSideClashesWithOneSide(self):
        self.assertTrue(km.overlaps({"code": "KeyS", "ctrl": "either"}, False, {"code": "KeyS", "ctrl": "right"}, False))
        self.assertFalse(km.overlaps({"code": "KeyS", "ctrl": "left"}, False, {"code": "KeyS", "ctrl": "right"}, False))
        self.assertFalse(km.overlaps({"code": "KeyS"}, True, {"code": "KeyS", "ctrl": "either"}, False))

    def testAssignMovesAKeyAlreadyInUse(self):
        keyMap, removed = km.assignKey(self.keyMap, "freeHead", {"code": "KeyA"}, "replace")
        self.assertEqual(removed, ["normal"])
        self.assertEqual(bindingsFor(keyMap, "normal"), [])
        self.assertEqual(bindingsFor(keyMap, "freeHead"), [{"code": "KeyA"}])
        self.assertEqual(bindingsFor(self.keyMap, "normal"), [{"code": "KeyA"}])

    def testAssignAddKeepsTheOtherKeys(self):
        keyMap, removed = km.assignKey(self.keyMap, "normal", {"code": "Numpad1"}, "add")
        self.assertEqual(removed, [])
        self.assertEqual(bindingsFor(keyMap, "normal"), [{"code": "KeyA"}, {"code": "Numpad1"}])

    def testCheckKeyReportsConflictsAndOwnKey(self):
        strings = ut.loadStrings()
        check = km.checkKey(self.keyMap, NAMES, "undo", {"code": "KeyS", "ctrl": "right"}, "replace", "left", {}, strings)
        self.assertEqual(check["conflicts"], [{"action": "save", "name": "Save now", "label": "Ctrl+S"}])
        self.assertIsNone(check["problem"])
        self.assertEqual(check["label"], "Right Ctrl+S")
        self.assertIn("outsideHand", check["warnings"])
        again = km.checkKey(self.keyMap, NAMES, "normal", {"code": "KeyA"}, "add", "left", {}, strings)
        self.assertTrue(again["alreadyThis"])
        self.assertEqual(again["conflicts"], [])

    def testRemoveKey(self):
        keyMap = km.removeKey(self.keyMap, "zoomReset", 1)
        self.assertEqual(bindingsFor(keyMap, "zoomReset"), [{"code": "Digit0", "ctrl": "either"}])
        # From step 9 Help has one key, F1 (S9.4), so there is no second key to remove.
        with self.assertRaises(ValueError):
            km.removeKey(self.keyMap, "help", 1)

    def testKeysThatCantBeBound(self):
        cases = [
            ({"code": "ControlLeft"}, "modifierAlone"),
            ({"code": "ShiftRight", "ctrl": "either"}, "modifierAlone"),
            ({"code": "AltRight"}, "modifierAlone"),
            ({"code": "MetaLeft"}, "windowsKey"),
            ({"code": "Tab", "alt": "either"}, "windowsChord"),
            ({"code": "Tab", "alt": "left", "shift": "either"}, "windowsChord"),
            ({"code": "F4", "alt": "either"}, "windowsChord"),
            ({"code": "Delete", "ctrl": "either", "alt": "either"}, "windowsChord"),
            ({"code": "Escape", "ctrl": "either", "shift": "either"}, "windowsChord"),
        ]
        for binding, problem in cases:
            self.assertEqual(km.bindingProblem(binding), problem, binding)
            with self.assertRaises(ValueError):
                km.assignKey(self.keyMap, "help", binding, "replace")

    def testAnyOtherKeyCanBeBound(self):
        keys = [
            {"code": "F1"}, {"code": "F12"}, {"code": "Enter"}, {"code": "Numpad5"}, {"code": "CapsLock"}, {"code": "Escape"}, {"code": "Tab"}, {"code": "Delete", "ctrl": "either"},
            {"code": "F4"}, {"code": "Space"}, {"code": "Escape", "shift": "left"}, {"code": "AudioVolumeMute"}, {"code": "IntlRo"},
        ]
        for binding in keys:
            self.assertIsNone(km.bindingProblem(km.normalBinding(binding)), binding)

    def testBadKeyData(self):
        for raw in [{}, {"code": ""}, {"code": "Key A"}, {"code": "Unidentified"}, {"code": "KeyA", "ctrl": "middle"}, {"code": "KeyA", "meta": "either"}, "KeyA"]:
            with self.assertRaises(ValueError, msg=raw):
                km.normalBinding(raw)

    def testUnknownActionsAreRejected(self):
        with self.assertRaisesRegex(ValueError, "unknown"):
            km.normalKeyMap({"counting": {"coiled": [{"code": "KeyQ"}]}}, CATEGORIES)
        with self.assertRaisesRegex(ValueError, "unknown"):
            km.normalKeyMap({"columns": {}}, CATEGORIES)

    def testMissingActionsHaveNoKey(self):
        keyMap = km.normalKeyMap({"counting": {"normal": [{"code": "KeyA"}]}}, CATEGORIES)
        self.assertEqual(bindingsFor(keyMap, "freeHead"), [])
        self.assertEqual(bindingsFor(keyMap, "help"), [])
        self.assertEqual(list(keyMap["counting"]), CATEGORIES)


class TestWarnings(unittest.TestCase):
    def testOutsideTheHand(self):
        self.assertEqual(km.bindingWarnings({"code": "KeyJ"}, "left"), ["outsideHand"])
        self.assertEqual(km.bindingWarnings({"code": "KeyA"}, "left"), [])
        self.assertEqual(km.bindingWarnings({"code": "KeyA", "ctrl": "either"}, "left"), [])
        self.assertEqual(km.bindingWarnings({"code": "KeyA", "ctrl": "right"}, "left"), ["outsideHand"])
        self.assertEqual(km.bindingWarnings({"code": "KeyA"}, "right"), ["outsideHand"])
        self.assertEqual(km.bindingWarnings({"code": "Space", "ctrl": "right"}, "right"), [])
        self.assertEqual(km.bindingWarnings({"code": "KeyJ", "ctrl": "left"}, "both"), [])

    def testNotOnAllKeyboards(self):
        for code in ["IntlBackslash", "IntlRo", "IntlYen", "NonConvert", "Convert", "KanaMode", "NumpadComma"]:
            self.assertIn("notOnAllKeyboards", km.bindingWarnings({"code": code}, "both"), code)
        self.assertNotIn("notOnAllKeyboards", km.bindingWarnings({"code": "Backslash"}, "both"))

    def testAltGr(self):
        self.assertEqual(km.bindingWarnings({"code": "KeyE", "ctrl": "either", "alt": "either"}, "both"), ["altGr"])
        self.assertEqual(km.bindingWarnings({"code": "KeyE", "alt": "right"}, "both"), ["altGr"])
        self.assertEqual(km.bindingWarnings({"code": "KeyE", "alt": "either"}, "both"), [])

    def testRareKeysOfAProfile(self):
        keyMap, removed = km.assignKey(example("leftHand")["keyMap"], "normal", {"code": "IntlBackslash"}, "add")
        self.assertEqual(km.rareLabels(keyMap, FRENCH, ut.loadStrings()), ["<"])
        self.assertEqual(km.rareLabels(example("leftHand")["keyMap"], {}, ut.loadStrings()), [])


class TestLabels(unittest.TestCase):
    def setUp(self):
        self.strings = ut.loadStrings()

    def label(self, binding, layout):
        ret = km.bindingLabel(binding, layout, self.strings)
        return ret

    def testUsLabelsWithoutALayout(self):
        cases = {"KeyA": "A", "Digit7": "7", "Semicolon": ";", "Escape": "Esc", "Numpad0": "Num 0", "ArrowUp": "↑", "F11": "F11", "IntlBackslash": "\\", "AudioVolumeMute": "AudioVolumeMute"}
        for code, label in cases.items():
            self.assertEqual(km.keyLabel(code, {}, self.strings), label, code)

    def testFrenchLayout(self):
        self.assertEqual(km.keyLabel("KeyQ", FRENCH, self.strings), "A")
        self.assertEqual(km.keyLabel("KeyA", FRENCH, self.strings), "Q")
        self.assertEqual(km.keyLabel("Semicolon", FRENCH, self.strings), "M")
        self.assertEqual(km.keyLabel("Digit2", FRENCH, self.strings), "É")
        self.assertEqual(km.keyLabel("Digit1", FRENCH, self.strings), "&")
        self.assertEqual(km.keyLabel("BracketLeft", FRENCH, self.strings), "^")
        self.assertEqual(self.label({"code": "KeyZ", "ctrl": "either"}, FRENCH), "Ctrl+W")

    def testGermanLayout(self):
        self.assertEqual(self.label({"code": "KeyZ", "ctrl": "either", "shift": "either"}, GERMAN), "Ctrl+Shift+Y")
        self.assertEqual(km.keyLabel("Minus", GERMAN, self.strings), "ß")
        self.assertEqual(km.keyLabel("Semicolon", GERMAN, self.strings), "Ö")
        self.assertEqual(km.keyLabel("Equal", GERMAN, self.strings), "◌́")

    def testKeysOutsideTheLayoutKeepTheirNames(self):
        self.assertEqual(self.label({"code": "Backspace", "ctrl": "either", "shift": "either"}, FRENCH), "Ctrl+Shift+Backspace")
        self.assertEqual(self.label({"code": "Space", "ctrl": "right"}, FRENCH), "Right Ctrl+Space")
        self.assertEqual(self.label({"code": "KeyQ", "alt": "left", "shift": "either"}, FRENCH), "Left Alt+Shift+A")

    def testDeadAndBlankLayoutValuesFallBack(self):
        self.assertEqual(km.keyLabel("BracketLeft", {"BracketLeft": "Dead"}, self.strings), "[")
        self.assertEqual(km.keyLabel("KeyA", {"KeyA": " "}, self.strings), "A")

    def testLayoutFromThePageIsChecked(self):
        layout = km.normalLayout({"KeyQ": "a", "Bad Code": "x", "KeyW": "", "KeyE": 5, "KeyR": "toolong"})
        self.assertEqual(layout, {"KeyQ": "a"})
        with self.assertRaises(ValueError):
            km.normalLayout(["KeyQ"])
        with self.assertRaises(ValueError):
            km.normalLayout(dict(map(lambda x: (f"Key{x}", "a"), range(300))))

    def testEveryPictureKeyHasALabel(self):
        labels = km.keyLabels(FRENCH, self.strings)
        self.assertEqual(labels["KeyQ"], "A")
        self.assertEqual(set(labels), set(km.KEYBOARD_CODES))
        self.assertTrue(all(map(lambda x: x != "", labels.values())))

    def testKeyboardViewShowsAssignments(self):
        view = km.keyMapView(example("leftHand")["keyMap"], NAMES, "left", FRENCH, self.strings)
        uses = view["keyboard"]["KeyZ"]
        self.assertEqual(list(map(lambda x: (x["action"], x["label"], x["modifiers"]), uses)), [("undo", "Ctrl+W", "Ctrl+"), ("redo", "Ctrl+Shift+W", "Ctrl+Shift+")])
        self.assertEqual(view["keyboard"]["KeyA"][0]["short"], "Normal")
        self.assertEqual(view["keyboard"]["KeyP"][0]["warnings"], ["outsideHand"])


class TestPictureMatchesThePage(unittest.TestCase):
    def testPageKeyboardUsesKnownCodes(self):
        import re

        script = (tu.APP_DIR / "ui" / "app.js").read_text(encoding="utf-8")
        start = script.index("const KEYBOARD_ROWS")
        end = script.index("const app = {")
        codes = set(re.findall(r'\["([A-Za-z0-9]+)"', script[start:end]))
        self.assertEqual(codes, set(km.KEYBOARD_CODES))


if __name__ == "__main__":
    unittest.main()
