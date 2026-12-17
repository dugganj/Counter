# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import unittest

import TestUtils as tu

tu.addAppToPath()

import TextRules as tr


class TestCleanText(unittest.TestCase):
    def testTrimsEveryKindOfWhitespace(self):
        self.assertEqual(tr.cleanText("  Bull 12 "), "Bull 12")
        self.assertEqual(tr.cleanText("\tBull 12\t"), "Bull 12")
        self.assertEqual(tr.cleanText(" Bull 12  "), "Bull 12")
        self.assertEqual(tr.cleanText(" Bull 12　"), "Bull 12")

    def testRunsInsideBecomeOneSpace(self):
        self.assertEqual(tr.cleanText("Bull   12"), "Bull 12")
        self.assertEqual(tr.cleanText("Bull\t  12"), "Bull 12")
        self.assertEqual(tr.cleanText("Bull\r\n12"), "Bull 12")

    def testRemovesZeroWidthAndControlCharacters(self):
        self.assertEqual(tr.cleanText("Bu​ll⁠ 12﻿"), "Bull 12")
        self.assertEqual(tr.cleanText("Bull\x07 12\x00"), "Bull 12")
        self.assertEqual(tr.cleanText("​ ​"), "")

    def testEmptyAfterCleaning(self):
        self.assertEqual(tr.cleanText("   "), "")
        self.assertEqual(tr.cleanText(" \t"), "")
        self.assertEqual(tr.cleanText(""), "")

    def testKeepsRealText(self):
        self.assertEqual(tr.cleanText("Souris-é01"), "Souris-é01")
        self.assertEqual(tr.cleanText("007"), "007")
        self.assertEqual(tr.cleanText("A, B"), "A, B")

    def testCleanTextIsStable(self):
        for value in [" a  b ", "​x", " ", "Bull 12"]:
            once = tr.cleanText(value)
            self.assertEqual(tr.cleanText(once), once)
            self.assertEqual(tr.textProblems(once), [])


class TestShowInvisible(unittest.TestCase):
    def testMarks(self):
        self.assertEqual(tr.showInvisible("Bull 12 "), "Bull·12·")
        self.assertEqual(tr.showInvisible("\tA"), "→A")
        self.assertEqual(tr.showInvisible("A "), "A°")
        self.assertEqual(tr.showInvisible("A​"), "A⟨U+200B⟩")
        self.assertEqual(tr.showInvisible("A\x07"), "A⟨U+0007⟩")


class TestTextProblems(unittest.TestCase):
    def testKinds(self):
        self.assertEqual(tr.textProblems("Bull 12 "), ["trailingSpace"])
        self.assertEqual(tr.textProblems(" Bull 12"), ["leadingSpace"])
        self.assertEqual(tr.textProblems("Bull 12\t"), ["trailingTab"])
        self.assertEqual(tr.textProblems(" Bull"), ["leadingNbsp"])
        self.assertEqual(tr.textProblems("Bull \t"), ["trailingWhitespace"])
        self.assertEqual(tr.textProblems("Bull  12"), ["innerWhitespace"])
        self.assertEqual(tr.textProblems("Bull 12"), ["innerWhitespace"])
        self.assertEqual(tr.textProblems("Bu​ll"), ["zeroWidth"])
        self.assertEqual(tr.textProblems("Bull\x07"), ["control"])
        self.assertEqual(tr.textProblems("   "), ["looksEmpty"])
        self.assertEqual(tr.textProblems("​"), ["zeroWidth", "looksEmpty"])
        self.assertEqual(tr.textProblems(""), [])
        self.assertEqual(tr.textProblems("Bull 12"), [])


if __name__ == "__main__":
    unittest.main()
