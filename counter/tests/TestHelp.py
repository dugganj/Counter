# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import json
import re
import unittest
from pathlib import Path

import TestUtils as tu

tu.addAppToPath()

import Help as hp
import KeyMap as km
import Settings as st
import Utils as ut
from ApiHelpers import newApi

APP_JS = tu.APP_DIR / "ui" / "app.js"
INDEX_HTML = tu.APP_DIR / "ui" / "index.html"
QUICK_START_MAX_WORDS = 200
QUICK_START_MAX_LINES = 16
QUICK_START_TOPICS = ["profile", "**New**", "**Open…**", "key for each cell", "**Esc**", "**Ctrl+Z**", "**Ctrl+Space**", "Saving is automatic", "**F1**"]
PAGE_PLACE_VARIABLES = ["place", "options.place", "`notice.${notice.kind}`"]


def guideText():
    ret = hp.GUIDE_FILE.read_text(encoding="utf-8")
    return ret


def pageSource():
    ret = APP_JS.read_text(encoding="utf-8")
    return ret


def placesUsedByPage():
    # Every place the page names: in a dialog's place option, as showMessage's first argument, a dialog's three-way choice, or a banner's data-help.
    source = pageSource()
    found = set(re.findall(r'place: "([\w.]+)"', source))
    found.update(re.findall(r'showMessage\("([\w.]+)"', source))
    found.update(re.findall(r'askFormat\("([\w.]+)"', source))
    found.update(re.findall(r'"(message\.\w+)"', source))
    found.update(re.findall(r'data-help="([\w.]+)"', INDEX_HTML.read_text(encoding="utf-8")))
    found.update(re.findall(r'return "(tab\.\w+|assignKey|calculatedColumn|metadataField|import|export|profileList)"', source))
    for pair in re.findall(r'\? "(tab\.\w+|import|export)" : "(tab\.\w+|import|export)"', source):
        found.update(pair)
    found.discard("here")
    ret = found
    return ret


def noticeKinds():
    # The kinds of message Counter shows at start: the problems Settings.py and main.py add to the notices.
    sources = (tu.APP_DIR / "Settings.py").read_text(encoding="utf-8") + (tu.APP_DIR / "main.py").read_text(encoding="utf-8")
    kinds = set(re.findall(r'\{"kind": "(\w+)"', sources))
    files = re.findall(r'"(\w+)", SET_ASIDE_\w+, stamp\)', sources)
    kinds.update(map(lambda x: f"{x}Newer", files))
    kinds.update(map(lambda x: f"{x}Unreadable", files))
    kinds.update(["profileUnreadable", "issuedUnreadable", "columnRenamed"])
    # meta, outside and journal (step 10) are kinds of the "Not saved" banner, not start-up messages.
    ret = kinds - {"meta", "outside", "journal"}
    return ret


class TestMarkdown(unittest.TestCase):
    def testHeadingsAndParagraphs(self):
        html = hp.renderMarkdown("# Guide\n\nOne line\nand the next.\n\n## Two words\n\n### Three")
        self.assertEqual(html, '<h1 id="guide">Guide</h1>\n<p>One line and the next.</p>\n<h2 id="two-words">Two words</h2>\n<h3 id="three">Three</h3>')

    def testNestedLists(self):
        html = hp.renderMarkdown("- a\n  - b\n  - c\n- d\n\n1. one\n   1. sub\n2. two")
        self.assertEqual(html, "<ul><li>a<ul><li>b</li><li>c</li></ul></li><li>d</li></ul>\n<ol><li>one<ol><li>sub</li></ol></li><li>two</li></ol>")

    def testTable(self):
        html = hp.renderMarkdown("| Key | Command |\n|---|:---:|\n| **Esc** | Pause |\n| Ctrl+S | Save |")
        self.assertEqual(html, "<table><thead><tr><th>Key</th><th>Command</th></tr></thead><tbody><tr><td><strong>Esc</strong></td><td>Pause</td></tr><tr><td>Ctrl+S</td><td>Save</td></tr></tbody></table>")

    def testInlineMarks(self):
        html = hp.renderMarkdown("**bold** *it* `RunStep.bat 3` [site](https://example.com)")
        self.assertEqual(html, "<p><strong>bold</strong> <em>it</em> <code>RunStep.bat 3</code> site (https://example.com)</p>")

    def testEverythingIsEscaped(self):
        html = hp.renderMarkdown("<script>alert(1)</script> & `<b>`\n\n```\n<img src=x>\n```")
        self.assertNotIn("<script>", html)
        self.assertNotIn("<img", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("<code>&lt;b&gt;</code>", html)
        self.assertIn("<pre><code>&lt;img src=x&gt;</code></pre>", html)

    def testLinksNeverBecomeLinks(self):
        self.assertNotIn("<a", hp.renderMarkdown("[x](javascript:alert(1))"))
        self.assertNotIn("<a", hp.renderMarkdown("[x](https://example.com/#top)"))

    def testALinkToASectionIsALink(self):
        # S9.8: a link inside the guide goes to its section, and nowhere else.
        html = hp.renderMarkdown('See [Changing keys](#changing-keys) and [odd](#"><b>)')
        self.assertIn('<a href="#changing-keys" data-section="changing-keys">Changing keys</a>', html)
        self.assertNotIn("<b>", html)

    def testHeadingsOfTheSameNameGetTheirOwnIds(self):
        html = hp.renderMarkdown("## Warnings\n\n### Warnings\n\n## Other\n\n### Warnings")
        self.assertEqual(hp.sectionIds(html), ["warnings", "warnings-2", "other", "warnings-3"])


class TestTheGuide(unittest.TestCase):
    def testTheAppShowsTheGuideFile(self):
        self.assertEqual(hp.GUIDE_FILE, tu.APP_DIR / "docs" / "UserGuide.md")
        html = hp.guideHtml()
        self.assertIn('<h1 id="counter-user-guide">Counter User Guide</h1>', html)
        self.assertIn("<h2", html)
        self.assertIn("<ul>", html)
        self.assertIn("<table>", html)
        self.assertNotIn("**", html)

    def testEveryHeadingIdIsUnique(self):
        ids = hp.sectionIds(hp.guideHtml())
        self.assertEqual(len(ids), len(set(ids)))

    def testHelpPageThroughTheApi(self):
        api = newApi(tu.newDataDir())
        self.addCleanup(api._journal.close)
        page = api.helpPage()
        self.assertEqual(page["html"], hp.guideHtml())
        self.assertEqual(page["contents"], hp.contents(page["html"]))
        self.assertEqual(page["quickStart"], hp.quickStartHtml())
        self.assertTrue(page["quickStartAtStart"])
        ids = hp.sectionIds(page["html"])
        for place, section in page["places"].items():
            self.assertIn(section, ids, place)


class TestContents(unittest.TestCase):
    # S9.6: the contents are built from the guide's headings.
    def testOneEntryForEachSectionAndSubsection(self):
        headings = re.findall(r"^(##|###) (.+)$", guideText(), re.MULTILINE)
        entries = hp.contents(hp.guideHtml())
        self.assertEqual(list(map(lambda x: (x["level"], x["text"]), entries)), list(map(lambda x: (len(x[0]), x[1].replace("**", "").replace("`", "")), headings)))

    def testEachEntryGoesToItsHeading(self):
        html = hp.guideHtml()
        for entry in hp.contents(html):
            self.assertIn(f'<h{entry["level"]} id="{entry["id"]}">', html)

    def testTheTitleIsNotAnEntry(self):
        entries = hp.contents(hp.renderMarkdown("# Title\n\n## One\n\n### One a\n\n#### Too deep\n\n## Two `code` & **bold**"))
        self.assertEqual(entries, [{"id": "one", "text": "One", "level": 2}, {"id": "one-a", "text": "One a", "level": 3}, {"id": "two-code-bold", "text": "Two code & bold", "level": 2}])


class TestSearch(unittest.TestCase):
    PAGE = hp.renderMarkdown(
        "# Guide\n\n## Keys\n\nPress **F1** for help.\n\n- a list item about Tail Coil\n  - nested Tail coil\n\n"
        "## Table\n\n| Key | Does |\n|---|---|\n| F1 | Opens the guide |\n\n### Deeper\n\nText with <angle> & ampersand, and `code F1`."
    )

    def testNoMatch(self):
        page, matches = hp.markMatches(self.PAGE, "microscope")
        self.assertEqual(matches, [])
        self.assertEqual(page, self.PAGE)

    def testAnEmptySearchMatchesNothing(self):
        self.assertEqual(hp.markMatches(self.PAGE, "   "), (self.PAGE, []))

    def testEachMatchInItsSection(self):
        page, matches = hp.markMatches(self.PAGE, "f1")
        self.assertEqual(matches, ["keys", "table", "deeper"])
        self.assertEqual(page.count('<mark class="hit"'), 3)
        self.assertIn('<strong><mark class="hit" data-hit="0">F1</mark></strong>', page)
        self.assertIn('<code>code <mark class="hit" data-hit="2">F1</mark></code>', page)

    def testWordsInTablesAndLists(self):
        page, matches = hp.markMatches(self.PAGE, "opens the guide")
        self.assertEqual(matches, ["table"])
        self.assertIn('<td><mark class="hit" data-hit="0">Opens the guide</mark></td>', page)
        page, matches = hp.markMatches(self.PAGE, "tail  coil")
        self.assertEqual(matches, ["keys", "keys"])

    def testCapitalsDontMatter(self):
        self.assertEqual(len(hp.markMatches(self.PAGE, "TAIL COIL")[1]), 2)

    def testTagsAreNeverMatched(self):
        for query in ["strong", "class", "td", "h2", "id="]:
            self.assertEqual(hp.markMatches(self.PAGE, query)[1], [], query)

    def testSpecialCharactersAreTextAndStayEscaped(self):
        page, matches = hp.markMatches(self.PAGE, "<angle> &")
        self.assertEqual(matches, ["deeper"])
        self.assertIn('<mark class="hit" data-hit="0">&lt;angle&gt; &amp;</mark>', page)
        self.assertNotIn("<angle>", page)
        self.assertEqual(hp.markMatches(self.PAGE, ".*")[1], [])

    def testTheRealGuide(self):
        page, matches = hp.markMatches(hp.guideHtml(), "input method")
        self.assertGreater(len(matches), 0)
        self.assertIn("the-input-method-message", matches)

    def testSearchThroughTheApi(self):
        api = newApi(tu.newDataDir())
        self.addCleanup(api._journal.close)
        result = api.helpSearch("zero-width")
        self.assertGreater(len(result["matches"]), 0)
        self.assertEqual(result["html"].count('<mark class="hit"'), len(result["matches"]))
        self.assertEqual(api.helpSearch("no such words anywhere")["matches"], [])


class TestPlaces(unittest.TestCase):
    # S9.3: one table maps each place to its section, and renaming a heading can't silently break Help.
    def setUp(self):
        self.places = hp.loadPlaces()

    def testEveryPlaceHasASectionInTheGuide(self):
        self.assertEqual(hp.missingSections(self.places, guideText()), [])
        for place, section in hp.placeSections(self.places, guideText()).items():
            self.assertIsNotNone(section, place)

    def testARenamedHeadingIsCaught(self):
        renamed = guideText().replace("### Assigning a key", "### Giving a key")
        self.assertEqual(hp.missingSections(self.places, renamed), ["Assigning a key"])

    def testTheTabsAndDialogsOfS91(self):
        self.assertEqual(self.places["tab.counting"], "Counting")
        self.assertEqual(self.places["tab.keys"], "Changing keys")
        self.assertEqual(self.places["assignKey"], "Assigning a key")
        self.assertEqual(self.places["calculatedColumn"], "Calculated columns")
        self.assertEqual(self.places["metadataField"], "Changing the fields")
        self.assertIn("import", self.places["import"])
        self.assertIn("export", self.places["export"])

    def testTheBannersOfS92(self):
        self.assertEqual(self.places["banner.notSaved"], 'The "Not saved" message')
        self.assertEqual(self.places["banner.error"], "When something goes wrong")
        self.assertEqual(self.places["banner.inputMethod"], "The input method message")
        self.assertIn("banner.editing", self.places)

    def testEveryPlaceThePageUsesIsInTheTable(self):
        used = placesUsedByPage()
        self.assertGreater(len(used), 50)
        self.assertEqual(sorted(used - set(self.places)), [])

    def testEveryPlaceInTheTableIsUsed(self):
        notices = set(map(lambda x: f"notice.{x}", noticeKinds()))
        self.assertEqual(sorted(set(self.places) - placesUsedByPage() - notices), [])

    def testEveryStartMessageHasAPlace(self):
        kinds = noticeKinds()
        self.assertIn("recovered", kinds)
        self.assertIn("userSettingsNewer", kinds)
        for kind in kinds:
            self.assertIn(f"notice.{kind}", self.places, kind)

    def testEveryDialogNamesItsPlace(self):
        # Each showModal call names its place first, so a new dialog without one fails here rather than opening Help at the top.
        source = pageSource()
        calls = re.findall(r"showModal\(\{\s*(\S+)", source)
        self.assertGreater(len(calls), 30)
        self.assertEqual(list(filter(lambda x: x != "place:", calls)), [])
        values = re.findall(r"showModal\(\{\s*place: (\{[^}]*\}\[kind\]|[^,\n]+)", source)
        self.assertEqual(len(values), len(calls))
        for value in values:
            self.assertTrue(value.startswith('"') or value.startswith("{ open:") or value.startswith("isEditedField") or value in PAGE_PLACE_VARIABLES, value)
        messages = re.findall(r"showMessage\(([^,\n]+),", source)
        for value in messages:
            self.assertTrue(value.startswith('"') or value in PAGE_PLACE_VARIABLES, value)


class TestQuickStart(unittest.TestCase):
    # S9.9, the rules a test can check: short, on topic, no names.
    def setUp(self):
        self.text = hp.QUICK_START_FILE.read_text(encoding="utf-8")

    def testItIsShort(self):
        words = re.findall(r"[\w+…'’-]+", self.text)
        self.assertLessEqual(len(words), QUICK_START_MAX_WORDS)
        lines = list(filter(lambda x: x.strip() != "", self.text.splitlines()))
        self.assertLessEqual(len(lines), QUICK_START_MAX_LINES)

    def testItCoversTheFirstDay(self):
        for topic in QUICK_START_TOPICS:
            self.assertIn(topic, self.text)

    def testItUsesNoNames(self):
        # Every capitalised word must be one Counter's own text or the guide already uses: the Quick start brings in no person's or place's name.
        known = guideText() + json.dumps(ut.loadStrings(), ensure_ascii=False)
        capitalised = set(re.findall(r"\b[A-Z][a-z]+\b", self.text))
        self.assertEqual(sorted(filter(lambda x: x not in known, capitalised)), [])

    def testItRendersWithItsTitle(self):
        self.assertIn('<h1 id="quick-start">Quick start</h1>', hp.quickStartHtml())

    def testTheGuideSaysHowToOpenIt(self):
        help = guideText().split("## Help")[1].split("\n## ")[0]
        self.assertIn("Quick start", help)
        self.assertIn("Show this at start", help)
        self.assertIn("**F1**", help)


class TestShowAtStart(unittest.TestCase):
    # S9.10 and D9.1: kept in the user settings, a file per Windows user in the data folder.
    def newApi(self, dataDir, configDir=None):
        api = newApi(dataDir, configDir=configDir)
        self.addCleanup(api._journal.close)
        return api

    def testTickedAtFirstStart(self):
        api = self.newApi(tu.newDataDir())
        self.assertTrue(api.init()["quickStartAtStart"])
        self.assertFalse(st.userSettingsPath(api._dataDir).exists())

    def testUntickingIsSavedAndReadBack(self):
        dataDir = tu.newDataDir()
        api = self.newApi(dataDir)
        self.assertEqual(api.setQuickStartAtStart(False), {"on": False, "kept": True})
        saved = json.loads(st.userSettingsPath(dataDir).read_text(encoding="utf-8"))
        self.assertEqual(saved, {"format": st.USER_SETTINGS_FORMAT, "quickStartAtStart": False})
        api._journal.close()
        again = self.newApi(dataDir)
        self.assertFalse(again.init()["quickStartAtStart"])
        self.assertFalse(again.helpPage()["quickStartAtStart"])
        self.assertEqual(again.setQuickStartAtStart(True), {"on": True, "kept": True})
        self.assertTrue(st.loadUserSettings(dataDir, "x")[0]["quickStartAtStart"])

    def testKeptPerUser(self):
        # Two technicians on one laptop share the folder Counter starts in, but each has their own data folder.
        shared = tu.newDataDir()
        first = self.newApi(tu.newDataDir(), configDir=shared)
        first.setQuickStartAtStart(False)
        second = self.newApi(tu.newDataDir(), configDir=shared)
        self.assertTrue(second.init()["quickStartAtStart"])
        self.assertFalse(first.init()["quickStartAtStart"])
        self.assertFalse(Path(shared, st.USER_SETTINGS_NAME).exists())
        self.assertNotIn("quickStartAtStart", st.loadSettings(shared, "x")[0])

    def testAStepEightSettingsFileShowsItAtStart(self):
        dataDir = tu.newDataDir()
        Path(dataDir, st.SETTINGS_NAME).write_text(json.dumps({"format": 2, "profile": "rightHand", "soundOn": False, "zoom": 1.0, "operator": "Dummy Operator", "carried": {}, "widths": {}}), encoding="utf-8")
        api = self.newApi(dataDir)
        init = api.init()
        self.assertTrue(init["quickStartAtStart"])
        self.assertEqual(init["notices"], [])
        self.assertEqual(api._settings["profile"], "rightHand")

    def testANewerUserSettingsFileIsLeftAlone(self):
        dataDir = tu.newDataDir()
        path = st.userSettingsPath(dataDir)
        text = json.dumps({"format": 99, "quickStartAtStart": False, "more": 1})
        path.write_text(text, encoding="utf-8")
        api = self.newApi(dataDir)
        init = api.init()
        self.assertTrue(init["quickStartAtStart"])
        self.assertEqual(list(map(lambda x: x["kind"], init["notices"])), ["userSettingsNewer"])
        self.assertEqual(api.setQuickStartAtStart(False), {"on": False, "kept": False})
        self.assertEqual(path.read_text(encoding="utf-8"), text)

    def testAnUnreadableUserSettingsFileIsSetAside(self):
        dataDir = tu.newDataDir()
        path = st.userSettingsPath(dataDir)
        for bad in ["{not json", json.dumps({"format": 1, "quickStartAtStart": "no"}), json.dumps({"quickStartAtStart": False})]:
            path.write_text(bad, encoding="utf-8")
            api = self.newApi(dataDir)
            init = api.init()
            self.assertTrue(init["quickStartAtStart"], bad)
            self.assertEqual(list(map(lambda x: x["kind"], init["notices"])), ["userSettingsUnreadable"], bad)
            self.assertFalse(path.exists())
            self.assertEqual(len(list(Path(dataDir).glob("user-settings-unreadable-*.json"))), 1)
            Path(init["notices"][0]["file"]).unlink()
            api._journal.close()

    def testAChoiceThatCantBeSavedLastsTheRun(self):
        dataDir = tu.newDataDir()
        api = self.newApi(dataDir)
        st.userSettingsPath(dataDir).mkdir()
        self.assertEqual(api.setQuickStartAtStart(False), {"on": False, "kept": False})
        self.assertFalse(api.helpPage()["quickStartAtStart"])


class TestHelpKey(unittest.TestCase):
    # S9.4: F1, the Windows standard, in the example profiles; the user's own profiles aren't changed.
    def testTheExampleProfilesUseF1(self):
        examples = ut.readJson(st.EXAMPLES_FILE)["profiles"]
        self.assertEqual(sorted(examples), ["leftHand", "rightHand", "twoHanded"])
        for profileId, profile in examples.items():
            self.assertEqual(profile["keyMap"]["commands"]["help"], [{"code": "F1"}], profileId)
            self.assertEqual(profile["version"], 3, profileId)
            self.assertIsNone(km.bindingProblem({"code": "F1"}))

    def testF1IsNotUsedForAnythingElse(self):
        for profileId, profile in ut.readJson(st.EXAMPLES_FILE)["profiles"].items():
            keyMap = profile["keyMap"]
            others = list(filter(lambda x: x[0] != "help", list(keyMap["commands"].items()) + list(keyMap["counting"].items())))
            for action, bindings in others:
                self.assertNotIn("F1", list(map(lambda x: x["code"], bindings)), f"{profileId} {action}")

    def testAUsersOwnProfileKeepsItsKeys(self):
        dataDir = tu.newDataDir()
        api = newApi(dataDir)
        self.addCleanup(api._journal.close)
        api.copyProfile("leftHand", "Dummy Profile")
        profileId = next(filter(lambda x: x["name"] == "Dummy Profile", api._profiles.summaries()))["id"]
        path = next(Path(dataDir, "profiles").glob("Dummy Profile.json"))
        data = json.loads(path.read_text(encoding="utf-8"))
        data["keyMap"]["commands"]["help"] = []
        path.write_text(json.dumps(data), encoding="utf-8")
        api._journal.close()
        again = newApi(dataDir)
        self.addCleanup(again._journal.close)
        self.assertEqual(again._profiles.get(profileId)["keyMap"]["commands"]["help"], [])


if __name__ == "__main__":
    unittest.main()
