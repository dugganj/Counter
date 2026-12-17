# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import importlib
import json
import os
import re
import subprocess
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

import TestUtils as tu

tu.addAppToPath()

import Columns as cl
import Engine as en
import KeyMap as km
import main as mn
import Settings as st
import Utils as ut

REQUIRED_PACKAGES = {"pywebview": "webview", "XlsxWriter": "xlsxwriter", "openpyxl": "openpyxl", "pandas": "pandas", "PyInstaller": "PyInstaller"}
UI_DIR = tu.APP_DIR / "ui"


class TextCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.text = []
        self.keys = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "title"):
            self.skip += 1
        values = dict(attrs)
        if "data-str" in values:
            self.keys.append(values["data-str"])

    def handle_endtag(self, tag):
        if tag in ("script", "style", "title"):
            self.skip -= 1

    def handle_data(self, data):
        if self.skip == 0 and data.strip():
            self.text.append(data.strip())


def lookup(strings, path):
    node = strings
    for part in path.split("."):
        node = node[part]
    return node


def requirementNames():
    lines = (tu.REPO_DIR / "requirements.txt").read_text().splitlines()
    entries = filter(lambda x: x.strip() and not x.startswith("#"), lines)
    ret = list(map(lambda x: re.split(r"[=<>\s]", x.strip())[0].lower(), entries))
    return ret


def leftHandView():
    profile = list(filter(lambda x: x["id"] == st.DEFAULT_PROFILE, st.loadExamples()))[0]
    ret = mn.profileView(profile, {}, ut.loadStrings())
    return ret


def actionLabels(view, action):
    found = list(filter(lambda x: x["id"] == action, view["actions"]))[0]
    ret = list(map(lambda x: x["label"], found["keys"]))
    return ret


def runDryRun(batName, dryRunVar, args):
    env = dict(os.environ)
    env[dryRunVar] = "1"
    result = subprocess.run(["cmd.exe", "/d", "/c", str(tu.REPO_DIR / batName), *args], capture_output=True, text=True, env=env)
    values = dict(map(lambda x: x.split("=", 1), filter(lambda x: "=" in x, result.stdout.splitlines())))
    ret = (result.returncode, values)
    return ret


class TestEnvironment(unittest.TestCase):
    def testRunningInCounterPortEnvironment(self):
        self.assertEqual(Path(sys.prefix).name, tu.ENV_NAME)

    def testRequirementsCoverEveryPackage(self):
        names = requirementNames()
        for package in REQUIRED_PACKAGES:
            self.assertIn(package.lower(), names)

    def testRequiredPackagesImport(self):
        for module in REQUIRED_PACKAGES.values():
            importlib.import_module(module)

    def testEnvironmentFileUsesRequirements(self):
        text = (tu.REPO_DIR / "environment.yml").read_text()
        self.assertIn(f"name: {tu.ENV_NAME}", text)
        self.assertIn("-r requirements.txt", text)

    def testNoTk(self):
        sources = list(tu.APP_DIR.glob("*.py"))
        self.assertTrue(sources)
        for source in sources:
            self.assertNotRegex(source.read_text(encoding="utf-8"), r"\b(tkinter|tkintertable)\b", source.name)


class TestLaunchers(unittest.TestCase):
    def testRunCounterPicksItsEnvironment(self):
        code, values = runDryRun("RunCounter.bat", "RUNCOUNTER_DRYRUN", [])
        self.assertEqual(code, 0)
        self.assertEqual(values["ENV"], tu.ENV_NAME)
        self.assertTrue(Path(values["PYTHONW"]).samefile(Path(sys.prefix) / "pythonw.exe"))
        self.assertTrue(Path(values["APP_DIR"]).samefile(tu.APP_DIR))
        self.assertEqual(values["APP"], "main.py")

    def testRunTestsPicksItsEnvironment(self):
        code, values = runDryRun("RunTests.bat", "RUNTESTS_DRYRUN", [])
        self.assertEqual(code, 0)
        self.assertEqual(values["ENV"], tu.ENV_NAME)
        self.assertTrue(Path(values["PYTHON"]).samefile(Path(sys.prefix) / "python.exe"))
        self.assertTrue(Path(values["TEST_DIR"]).samefile(Path(__file__).parent))
        self.assertEqual(values["WINDOWS"], "")

    def testRunTestWindowsOption(self):
        code, values = runDryRun("RunTests.bat", "RUNTESTS_DRYRUN", ["windows"])
        self.assertEqual(code, 0)
        self.assertEqual(values["WINDOWS"], "1")

    def testRunTestInstallOption(self):
        code, values = runDryRun("RunTests.bat", "RUNTESTS_DRYRUN", ["install"])
        self.assertEqual(code, 0)
        self.assertEqual((values["WINDOWS"], values["INSTALL"]), ("", "1"))
        code, values = runDryRun("RunTests.bat", "RUNTESTS_DRYRUN", ["windows", "install"])
        self.assertEqual((values["WINDOWS"], values["INSTALL"]), ("1", "1"))
        code, values = runDryRun("RunTests.bat", "RUNTESTS_DRYRUN", ["everything"])
        self.assertEqual(code, 1)

    def testBuildChecksItsToolsFirst(self):
        # S10.22: Build.bat checks its tools before building and says what's missing. BUILD_CHECKONLY stops after the checks.
        script = (tu.REPO_DIR / "Build.bat").read_text(encoding="utf-8")
        self.assertIn("Missing: Inno Setup 6", script)
        self.assertIn("Missing: the CounterPort conda environment", script)
        self.assertIn("Missing: PyInstaller", script)
        self.assertIn("%ENV_DIR%\\Library\\bin;", script)
        env = {**os.environ, "BUILD_CHECKONLY": "1"}
        result = subprocess.run(["cmd.exe", "/d", "/c", str(tu.REPO_DIR / "Build.bat")], capture_output=True, text=True, env=env)
        if result.returncode == 0:
            self.assertIn("CounterPort:", result.stdout)
            self.assertIn("Inno Setup:", result.stdout)
        else:
            self.assertIn("Missing:", result.stdout)


class TestStrings(unittest.TestCase):
    def setUp(self):
        self.strings = ut.loadStrings()

    def testEveryManagedColumnHasALabel(self):
        self.assertEqual(list(self.strings["columns"]), ["sessionId", "recordId", "timestamp", "target"])
        for field in self.strings["columns"]:
            self.assertTrue(self.strings["columns"][field])

    def testPageHasNoHardCodedText(self):
        collector = TextCollector()
        collector.feed((UI_DIR / "index.html").read_text(encoding="utf-8"))
        self.assertEqual(collector.text, [])
        self.assertTrue(collector.keys)
        for key in collector.keys:
            self.assertIsInstance(lookup(self.strings, key), str, key)

    def testScriptStringKeysExist(self):
        script = (UI_DIR / "app.js").read_text(encoding="utf-8")
        keys = re.findall(r'str\("([A-Za-z.]+)"', script)
        self.assertTrue(keys)
        for key in keys:
            self.assertIsInstance(lookup(self.strings, key), str, key)
        for mode in ["counting", "paused", "typing"]:
            self.assertIsInstance(self.strings["mode"][mode], str)
            self.assertIsInstance(self.strings["mode"][f"{mode}Hint"], str)

    def testScriptHasNoEnglishMessages(self):
        script = (UI_DIR / "app.js").read_text(encoding="utf-8")
        literals = re.findall(r'"([^"\\]*)"', script)
        sentences = list(filter(lambda x: re.search(r"[A-Za-z]+ [A-Za-z]+ [A-Za-z]+", x), literals))
        self.assertEqual(sentences, [])

    def testPythonTextComesFromStrings(self):
        source = (tu.APP_DIR / "main.py").read_text(encoding="utf-8")
        self.assertNotIn("CSV files", source)
        self.assertNotIn("Untitled", source)


class TestUserGuide(unittest.TestCase):
    def setUp(self):
        self.guide = (tu.APP_DIR / "docs" / "UserGuide.md").read_text(encoding="utf-8")
        self.strings = ut.loadStrings()

    def testEveryLeftHandKeyAndCategory(self):
        view = leftHandView()
        for column in cl.defaultLayout()["counting"]:
            self.assertIn(f"**{actionLabels(view, column['id'])[0]}**: {column['name']}", self.guide)

    def testEveryLeftHandCommandKeyAndButton(self):
        view = leftHandView()
        for command in km.COMMANDS:
            for label in actionLabels(view, command):
                self.assertIn(f"**{label}**", self.guide, command)
        self.assertIn(self.strings["labels"]["mouseWheel"], self.guide)
        buttons = ["new", "open", "save", "saveAs", "undo", "redo", "finish", "clear", "pause", "resume", "dontSave", "confirmClear", "cancel", "tryAgain", "closeAnyway", "cleanUp", "confirmCleanUp", "dismiss", "targetNew", "targetCurrent"]
        buttons += ["help", "close", "copyProfile", "renameProfile", "deleteProfile", "changeKey", "addKey", "assign", "confirmDelete"]
        for button in buttons:
            label = self.strings["buttons"][button].replace("…", "")
            self.assertIn(label.lower(), self.guide.lower(), button)

    def testStepThreeTopics(self):
        topics = [
            "## Profiles",
            "## Changing keys",
            "## International keyboards",
            "## Help",
            "other profiles differ",
            "AltGr",
            "Dead keys",
            "input method",
            "not on all keyboards",
            "settings.json",
            "profiles",
        ]
        for topic in topics:
            self.assertIn(topic, self.guide)
        for name in ["Left hand", "Right hand", "Two-handed"]:
            self.assertIn(name, self.guide)
        for tab in self.strings["tabs"].values():
            self.assertIn(tab, self.guide)
        for warning in ["outsideHand", "notOnAllKeyboards"]:
            self.assertIn(self.strings["warnings"][warning], self.guide)

    def testModesAndColumns(self):
        for mode in ["counting", "paused", "typing"]:
            self.assertIn(self.strings["mode"][mode], self.guide)
        for name in cl.fileOrder(cl.defaultLayout(), []):
            self.assertIn(name, self.guide)
        self.assertIn(str(en.DEFAULT_TARGET), self.guide)
        self.assertIn(self.strings["messages"]["targetReached"], self.guide)

    def testStepTwoTopics(self):
        self.assertIn(self.strings["messages"]["notSavedLocked"], self.guide)
        topics = ["5 seconds", "every 10 seconds", "Recovery after a crash", "%APPDATA%\\Counter", ut.LOG_NAME, "journal.jsonl", "journal-unrecovered-", "row 27, AnimalID — trailing space: Bull·12·", "`·`", "`→`", "`°`", "## Zoom", "100%", "RunCounter.bat"]
        for topic in topics:
            self.assertIn(topic, self.guide)

    def testStepFourTopics(self):
        topics = ["## Columns", "### Counting columns", "### Calculated columns", "**Sum**", "**Ratio**", "### The % shortcut", "### The target column", "### Renaming a column", "### Removing a column", "### What happens to a file when columns change", "### Opening a file with other columns", "grey `—`", "not counted", "Use it in this file", "Start a new file"]
        for topic in topics:
            self.assertIn(topic, self.guide)

    def testStepFiveTopics(self):
        topics = [
            "## Metadata fields", "### Entering values", "### Changing the fields", "## Sessions and the operator", "### SessionID and RecordID",
            "## The metadata file", "### Correcting a finished record", "### Changes made outside Counter", "### Opening a file whose metadata file is missing",
            "Bull-QC.counter.json", "keep the two files together", "**Locate…**", "**Continue**", "unknown (created before this metadata file)", "**✎**",
            "20261102-143205-7F3A", "20261102-143205-7F3A-0007", "**Required**",
        ]
        for topic in topics:
            self.assertIn(topic, self.guide)
        strings = self.strings
        for group in ["fieldTypes", "fieldFills"]:
            for label in strings[group].values():
                self.assertIn(label, self.guide)
        for level in strings["levelShort"].values():
            self.assertIn(f"**{level}**", self.guide)
        self.assertIn(strings["labels"]["operator"], self.guide)

    def testStepSevenTopics(self):
        topics = [
            "## Sharing profiles", "### For technicians: importing a profile from your lab", "### Read-only sections", "### A new version from your lab",
            "### Make a personal copy", "### For the person who sets up profiles for the lab: exporting", "### Issued sections and the source name",
            "### Releasing a new version", "### Read-only prevents accidents; it isn't security", "Bull QC.counterprofile.json", "Central Lab QC",
            "**Passing a file on doesn't fork it.**", "profiles\\issued", "already up to date",
        ]
        for topic in topics:
            self.assertIn(topic, self.guide)
        for label in self.strings["sections"].values():
            self.assertIn(f"**{label}**", self.guide)
        buttons = self.strings["buttons"]
        for button in ["exportProfile", "importProfile", "makePersonalCopy", "importFile"]:
            self.assertIn(buttons[button], self.guide)
        self.assertIn(self.strings["share"]["issue"], self.guide)

    def testStepSixTopics(self):
        topics = [
            "### Choosing the format", "### Save As in the other format", "### Protecting a CSV file against formulas", "### Column colours",
            "## Excel workbooks", "### The two sheets", "### Formulas and rounding", "### Empty cells", "### Counter owns the workbook",
            "opens on Data", 'sheet_name="Data"', "halves round up as in Excel", "Anything added in Excel is lost at Counter's next save",
            "diagonal lines", "Data!F27", "**Saved as**",
        ]
        # Step 8 (#35) made the screen, the CSV file and the workbook agree, so "the last decimal place can differ" left the guide (#46).
        for topic in topics:
            self.assertIn(topic, self.guide)
        messages = self.strings["messages"]
        self.assertIn(messages["outsideWorkbookBody"], self.guide)
        for label in self.strings["formats"].values():
            self.assertIn(label.split(" (")[0], self.guide)

    def testPlainMarkdown(self):
        self.assertNotRegex(self.guide, r"<[a-zA-Z/][^>]*>")


class TestApi(unittest.TestCase):
    def setUp(self):
        self.dataDir = tu.newDataDir()

    def testInitDescribesPage(self):
        api = mn.Api(soundOn=False, dataDir=self.dataDir)
        init = api.init()
        self.assertFalse(init["soundOn"])
        active = init["profileState"]["active"]
        self.assertEqual(active["name"], "Left hand")
        self.assertEqual(active["columns"], cl.defaultLayout())
        self.assertEqual(active["columns"]["counting"][1]["name"], "Free Head")
        self.assertEqual(list(map(lambda x: x["name"], init["state"]["columns"])), cl.fileOrder(cl.defaultLayout(), []))
        labels = list(map(lambda x: actionLabels(active, x), cl.countingIds(cl.defaultLayout())))
        self.assertEqual(labels, [["A"], ["S"], ["D"], ["F"], ["T"], ["G"], ["V"], ["E"], ["R"]])
        self.assertEqual(init["commands"], km.COMMANDS)
        self.assertEqual(init["zoom"], 1.0)
        self.assertEqual(init["notices"], [])
        self.assertEqual(init["logFile"], str(ut.logPath()))
        json.dumps(init)

    def testCallsReturnState(self):
        api = mn.Api(soundOn=False, dataDir=self.dataDir)
        self.addCleanup(api._journal.close)
        api._session.setTarget(2)
        self.assertFalse(api.count("normal")["targetAlert"])
        state = api.count("normal")
        self.assertTrue(state["targetAlert"])
        self.assertTrue(state["targetReached"])
        self.assertEqual(api.undo()["changed"], "normal")
        self.assertEqual(api.redo()["changed"], "normal")
        state = api.finishRecord()
        self.assertTrue(state["finished"])
        self.assertEqual(len(state["records"]), 1)
        self.assertFalse(api.setTarget("x")["targetValid"])
        state = api.setFieldValue("animalId", "B2")
        self.assertEqual(state["fieldChanged"]["value"], "B2")
        self.assertFalse(state["fieldChanged"]["finished"])
        json.dumps(state)


if __name__ == "__main__":
    unittest.main()
