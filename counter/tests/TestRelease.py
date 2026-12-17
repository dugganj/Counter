# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import pandas as pd

import TestUtils as tu

tu.addAppToPath()
if str(tu.REPO_DIR) not in sys.path:
    sys.path.insert(0, str(tu.REPO_DIR))

import Release as rl

# The release workflow's own steps (S11.20), and the workflow file itself.
WORKFLOW = tu.REPO_DIR / ".github" / "workflows" / "release.yml"
PINNED = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}")
MAX_ARTIFACT_DAYS = 30


def makeRepo(root, version="1.2.3", changelog=None):
    (root / "counter").mkdir(parents=True)
    (root / "counter" / "main.py").write_text(f'import sys\n\nVERSION = "{version}"\n', encoding="utf-8")
    if changelog is None:
        changelog = f"# Changelog\n\n## {version}\n\n- Dummy change one.\n- Dummy change two.\n\n## 1.0.0\n\n- Older.\n"
    (root / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    return root


def workflowSteps(text):
    ret = re.split(r"\n      - name: ", text)[1:]
    return ret


class TestBuildArguments(unittest.TestCase):
    def testBuildRefusesAnUnknownPart(self):
        result = subprocess.run(["cmd.exe", "/d", "/c", str(tu.REPO_DIR / "Build.bat"), "everything"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Usage: Build.bat [app|installer]", result.stdout)


class TestTagAndVersion(unittest.TestCase):
    def setUp(self):
        self.repo = makeRepo(tu.newDataDir())

    def testMatchingTag(self):
        self.assertEqual(rl.checkTag("v1.2.3", self.repo), "1.2.3")

    def testThisVersionHasItsChangelogHeading(self):
        import main as mn
        self.assertEqual(rl.checkTag(f"v{mn.VERSION}"), mn.VERSION)

    def testOtherVersionStops(self):
        for tag in ["v1.2.4", "v1.2.30", "v0.2.3"]:
            with self.assertRaisesRegex(rl.ReleaseError, rf"the tag {tag} doesn't match Counter's version, 1.2.3, in counter/main.py"):
                rl.checkTag(tag, self.repo)

    def testNotAVersionTagStops(self):
        for tag in ["1.2.3", "v1.2", "v1.2.3-test", "release", "v1.2.3.4"]:
            with self.assertRaisesRegex(rl.ReleaseError, "isn't a version tag"):
                rl.checkTag(tag, self.repo)

    def testVersionWithoutChangelogHeadingStops(self):
        repo = makeRepo(tu.newDataDir(), changelog="# Changelog\n\n## 1.0.0\n\n- Older.\n")
        with self.assertRaisesRegex(rl.ReleaseError, "no ## 1.2.3 heading"):
            rl.checkTag("v1.2.3", repo)

    def testCodeWithoutVersionStops(self):
        (self.repo / "counter" / "main.py").write_text("import sys\n", encoding="utf-8")
        with self.assertRaisesRegex(rl.ReleaseError, "no VERSION line"):
            rl.checkTag("v1.2.3", self.repo)


class TestReleaseNotes(unittest.TestCase):
    def setUp(self):
        self.repo = makeRepo(tu.newDataDir())

    def testNotesHoldTheVersionsSection(self):
        notes = rl.releaseNotes(self.repo, "1.2.3", "dummy-owner/Counter", "v1.2.3", True)
        self.assertIn("- Dummy change one.\n- Dummy change two.", notes)
        self.assertNotIn("Older.", notes)
        self.assertIn("`Counter-Setup-1.2.3.exe`", notes)
        self.assertIn("https://github.com/dummy-owner/Counter/blob/v1.2.3/counter/docs/Install.md", notes)

    def testUnsignedNotesAndTitleSaySo(self):
        notes = rl.releaseNotes(self.repo, "1.2.3", "dummy-owner/Counter", "v1.2.3", False)
        self.assertIn(rl.UNSIGNED_NOTE, notes)
        self.assertIn("unsigned", rl.releaseTitle("1.2.3", False))
        self.assertEqual(rl.releaseTitle("1.2.3", True), "Counter 1.2.3")
        signed = rl.releaseNotes(self.repo, "1.2.3", "dummy-owner/Counter", "v1.2.3", True)
        self.assertNotIn("unsigned", signed.lower())

    def testLastSectionRunsToTheEnd(self):
        self.assertEqual(rl.versionSection("# Changelog\n\n## 1.2.3\n\n- Last one.\n", "1.2.3"), "- Last one.")

    def testEmptySectionStops(self):
        with self.assertRaisesRegex(rl.ReleaseError, "section is empty"):
            rl.versionSection("# Changelog\n\n## 1.2.3\n\n## 1.0.0\n\n- Older.\n", "1.2.3")

    def testThisVersionsNotes(self):
        import main as mn
        notes = rl.releaseNotes(tu.REPO_DIR, mn.VERSION, "dummy-owner/Counter", f"v{mn.VERSION}", False)
        self.assertIn(f"## What's new in Counter {mn.VERSION}", notes)
        self.assertGreater(len(notes), len(rl.UNSIGNED_NOTE) + 100)


class TestSignatureCheck(unittest.TestCase):
    # A folder with a file signed by someone other than Microsoft (Anaconda's python.exe), one signed by Microsoft (the Visual C++ runtime) and one nobody signed (a pandas extension module).
    @classmethod
    def setUpClass(cls):
        prefix = Path(sys.prefix)
        cls.signedSource = prefix / "python.exe"
        cls.microsoftSource = prefix / "vcruntime140.dll"
        cls.unsignedSource = sorted(Path(pd.__file__).parent.rglob("*.pyd"))[0]
        # Not a skip: on GitHub a skip here once hid a signature check that couldn't run.
        found = rl.signatures([cls.signedSource, cls.microsoftSource, cls.unsignedSource])
        if list(found["status"]) != ["Valid", "Valid", "NotSigned"]:
            raise AssertionError(f"this environment's sample files aren't signed as expected: {list(found['status'])}")

    def setUp(self):
        self.folder = tu.newDataDir() / "Counter"
        (self.folder / "_internal" / "pandas").mkdir(parents=True)
        shutil.copy2(self.signedSource, self.folder / "Signed.exe")
        shutil.copy2(self.microsoftSource, self.folder / "_internal" / "vcruntime140.dll")
        shutil.copy2(self.unsignedSource, self.folder / "_internal" / "pandas" / "unsigned.pyd")
        (self.folder / "_internal" / "notes.txt").write_text("Not a program file.", encoding="utf-8")

    def testSignaturesAreRead(self):
        table = rl.signatures(rl.signableFiles(self.folder)).assign(name=lambda x: x["path"].map(lambda y: Path(y).name))
        statuses = dict(zip(table["name"], table["status"]))
        self.assertEqual(statuses, {"Signed.exe": "Valid", "vcruntime140.dll": "Valid", "unsigned.pyd": "NotSigned"})
        signers = dict(zip(table["name"], table["signer"].map(rl.signedBy)))
        self.assertIn("Microsoft", signers["vcruntime140.dll"])
        self.assertIn("Anaconda", signers["Signed.exe"])

    def testOneUnsignedFileStopsTheRelease(self):
        with self.assertLogs(level="ERROR") as logs:
            with self.assertRaisesRegex(rl.ReleaseError, "1 of 3 files aren't validly signed"):
                rl.checkSignatures([self.folder], [])
        self.assertEqual(len(logs.output), 1)
        self.assertIn("unsigned.pyd", logs.output[0])

    def testAFolderOfSignedFilesPasses(self):
        (self.folder / "_internal" / "pandas" / "unsigned.pyd").unlink()
        with self.assertLogs(level="INFO") as logs:
            table = rl.checkSignatures([self.folder], [self.folder / "Signed.exe"])
        self.assertEqual(len(table), 3)
        self.assertTrue(any(map(lambda x: "signed by Microsoft" in x, logs.output)))

    def testAnUnsignedInstallerStopsTheRelease(self):
        (self.folder / "_internal" / "pandas" / "unsigned.pyd").unlink()
        installer = tu.newDataDir() / "Counter-Setup-1.2.3.exe"
        shutil.copy2(self.unsignedSource, installer)
        with self.assertLogs(level="ERROR"):
            with self.assertRaisesRegex(rl.ReleaseError, "1 of 3"):
                rl.checkSignatures([self.folder], [installer])

    def testNothingToCheckStops(self):
        with self.assertRaisesRegex(rl.ReleaseError, "no files to check"):
            rl.checkSignatures([tu.newDataDir()], [])

    def testOnlyUnsignedFilesGoToSigning(self):
        # S11.8: files someone else signed are left as they are; only the unsigned ones are sent to be signed, at their places.
        target = tu.newDataDir() / "to-sign"
        files = rl.copyUnsigned(self.folder, target)
        self.assertEqual(list(map(lambda x: x.name, files)), ["unsigned.pyd"])
        sent = sorted(map(lambda x: x.relative_to(target).as_posix(), filter(lambda x: x.is_file(), target.rglob("*"))))
        self.assertEqual(sent, ["_internal/pandas/unsigned.pyd"])

    def testSignedFilesGoBackInPlace(self):
        signed = tu.newDataDir()
        (signed / "_internal" / "pandas").mkdir(parents=True)
        (signed / "_internal" / "pandas" / "unsigned.pyd").write_bytes(b"dummy signed copy")
        microsoftBefore = (self.folder / "_internal" / "vcruntime140.dll").read_bytes()
        rl.putBack(signed, self.folder)
        self.assertEqual((self.folder / "_internal" / "pandas" / "unsigned.pyd").read_bytes(), b"dummy signed copy")
        self.assertEqual((self.folder / "_internal" / "vcruntime140.dll").read_bytes(), microsoftBefore)

    def testAFileThatWasntSentIsRefused(self):
        signed = tu.newDataDir()
        (signed / "Extra.dll").write_bytes(b"dummy")
        with self.assertRaisesRegex(rl.ReleaseError, "Extra.dll was signed, but isn't in the program folder"):
            rl.putBack(signed, self.folder)


class TestWorkflowFile(unittest.TestCase):
    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")
        self.steps = workflowSteps(self.text)

    def testEveryActionIsPinnedByCommit(self):
        uses = re.findall(r"^\s*(?:-\s*)?uses:\s*(\S+)", self.text, re.M)
        self.assertTrue(uses)
        unpinned = list(filter(lambda x: not PINNED.fullmatch(x), uses))
        self.assertEqual(unpinned, [])

    def testStartsOnAVersionTag(self):
        self.assertRegex(self.text, r'on:\n  push:\n    tags:\n      - "v\*"\n')
        self.assertNotRegex(self.text, r"\n  (pull_request|workflow_dispatch|schedule):")

    def testRunsOnGitHubsWindowsMachines(self):
        runsOn = re.findall(r"runs-on:\s*(.+)", self.text)
        self.assertEqual(runsOn, ["windows-2025"])
        self.assertNotIn("self-hosted", self.text)

    def testFewestPermissions(self):
        block = re.search(r"\npermissions:\n((?:  .*\n)+)", self.text).group(1)
        self.assertEqual(block.split(), ["contents:", "write", "id-token:", "write"])
        self.assertEqual(self.text.count("permissions:"), 1)

    def testToolsAtFixedVersionsAndChecked(self):
        self.assertRegex(self.text, r'INNO_SETUP_VERSION: "\d+\.\d+\.\d+"')
        self.assertRegex(self.text, r'INNO_SETUP_SHA256: "[0-9a-f]{64}"')
        self.assertRegex(self.text, r'MINICONDA_INSTALLER: "Miniconda3-py\d+_[\d.]+-\d-Windows-x86_64.exe"')
        self.assertRegex(self.text, r'MINICONDA_SHA256: "[0-9a-f]{64}"')
        self.assertEqual(self.text.count("Get-FileHash"), 2)

    def testTestsComeBeforeTheBuild(self):
        names = list(map(lambda x: x.splitlines()[0], self.steps))
        self.assertLess(names.index("Run the tests that need no window"), names.index("Build the program folder"))
        self.assertLess(names.index("Check the tag"), names.index("Run the tests that need no window"))
        self.assertIn('RunTests.bat < NUL', self.text)
        self.assertNotRegex(self.text, r"RunTests.bat [^\n]*(windows|install)")

    def testTheInstallTestComesBeforeTheBuild(self):
        # It builds into the same dist folder, so it must never come after the program files are signed.
        names = list(map(lambda x: x.splitlines()[0], self.steps))
        step = self.steps[names.index("Run the install test")]
        self.assertIn('COUNTER_INSTALL_TESTS: "1"', step)
        self.assertIn("TestInstaller.py", step)
        self.assertLess(names.index("Run the install test"), names.index("Build the program folder"))

    def testSigningRunsOnlyWhenAzureIsSetUp(self):
        signing = list(filter(lambda x: "azure/" in x or "sign" in x.splitlines()[0].lower(), self.steps))
        self.assertEqual(signing[0].splitlines()[0], "Signed or unsigned")
        for name in ["SIGNING_ENDPOINT", "SIGNING_ACCOUNT", "SIGNING_PROFILE", "SECRETS_SET"]:
            self.assertIn(f"$env:{name}", signing[0])
        self.assertGreaterEqual(len(signing), 8)
        for step in signing[1:]:
            self.assertIn("if: env.SIGNED == 'true'", step, step.splitlines()[0])
        self.assertNotIn("signpath", self.text.lower())

    def testEverythingIsSignedBeforeItIsPacked(self):
        names = list(map(lambda x: x.splitlines()[0], self.steps))
        order = ["Build the program folder", "Sign in to Azure", "Sign the program files", "Put the signed program files back", "Get the uninstaller to sign", "Sign the uninstaller", "Build the installer", "Sign the installer", "Check every file is signed", "Create the draft release"]
        places = list(map(names.index, order))
        self.assertEqual(places, sorted(places))
        self.assertIn("--file $env:UNINSTALLER --file $env:INSTALLER", self.steps[names.index("Check every file is signed")])

    def testSignaturesAreTimestamped(self):
        # The certificates last three days; without a timestamp the signatures would end with them.
        signing = list(filter(lambda x: "azure/artifact-signing-action@" in x, self.steps))
        self.assertEqual(len(signing), 3)
        for step in signing:
            self.assertIn("timestamp-rfc3161: ${{ env.TIMESTAMP_SERVER }}", step)

    def testAzureAcceptsOnlyTheReleaseEnvironment(self):
        self.assertIn("\n    environment: release\n", self.text)

    def testTheReleaseIsAlwaysADraft(self):
        creates = re.findall(r"gh release (\w+)[^\n]*", self.text)
        self.assertEqual(creates, ["create"])
        self.assertRegex(self.text, r"gh release create [^\n]*--draft")
        self.assertNotIn("--draft=false", self.text)

    def testArtifactsAreKeptBriefly(self):
        days = int(re.search(r'ARTIFACT_DAYS: "(\d+)"', self.text).group(1))
        self.assertLessEqual(days, MAX_ARTIFACT_DAYS)
        uploads = list(filter(lambda x: "actions/upload-artifact@" in x, self.steps))
        self.assertEqual(len(uploads), 1)
        for step in uploads:
            self.assertIn("retention-days: ${{ env.ARTIFACT_DAYS }}", step)

    def testTheSecretsNeverReachAScript(self):
        lines = list(filter(lambda x: "secrets." in x, self.text.splitlines()))
        self.assertEqual(len(lines), 4)
        for line in lines:
            self.assertRegex(line.strip(), r"^((client|tenant|subscription)-id: \$\{\{ secrets\.AZURE_\w+ \}\}|SECRETS_SET: \$\{\{ .* \}\})$")


if __name__ == "__main__":
    unittest.main()
