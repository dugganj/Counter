# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import functools
import time
from pathlib import Path

import TestUtils as tu

tu.addAppToPath()

import Columns as cl
import DataFiles as df
import Engine as en
import main as mn
import Metadata as md

WAIT_SECONDS = 5
POLL_SECONDS = 0.02


class FakeWindow:
    def __init__(self):
        self.title = ""
        self.scripts = []
        self.destroyed = False
        self.confirmations = []
        self.confirmAnswers = []
        self.savingScripts = []

    def create_confirmation_dialog(self, title, message):
        self.confirmations.append((title, message))
        ret = self.confirmAnswers.pop(0)
        return ret

    def evaluate_js(self, script):
        # The "Saving..." signals (#32) come from their own threads: kept apart so tests that read the last update stay exact.
        if script.startswith("counterApp.saving("):
            self.savingScripts.append(script)
            return
        self.scripts.append(script)

    def destroy(self):
        self.destroyed = True


def waitUntil(check):
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(POLL_SECONDS)
    raise TimeoutError("condition not met")


def emptyCsv(path):
    session = en.Session()
    session.startSession(tu.sessionEntry())
    df.saveCsv(session.savedFrame(), path, cl.defaultLayout(), md.sessionIds(session.meta))
    session.meta["csvCheck"] = md.csvCheck(path)
    md.saveMeta(md.metaPathFor(path), session.metadata(Path(path).name, "test"))
    return Path(path)


def stepFourCsv(path, text):
    Path(path).write_text(text, encoding="utf-8-sig", newline="")
    return Path(path)


def newFilePath(folder, fileFormat):
    # From step 8, New asks where to save (#16). Tests that don't care get a fresh file in a folder of their own.
    folder.mkdir(parents=True, exist_ok=True)
    ret = folder / f"new-{len(list(folder.iterdir())) + 1}{md.SUFFIXES[fileFormat]}"
    return ret


def saveAsTo(api, path, fileFormat=None, protected=None):
    # Answers the Save dialog for this one Save As, so it can't answer a later New as well.
    if callable(path):
        api._askSavePath = path
    else:
        api._askSavePath = lambda chosen: path
    try:
        ret = api.saveAs(fileFormat, protected)
    finally:
        del api._askSavePath
    return ret


def newApi(dataDir, **options):
    api = mn.Api(soundOn=False, dataDir=dataDir, **options)
    api._window = FakeWindow()
    api._chooseSavePath = functools.partial(newFilePath, Path(tu.newDataDir()) / "new-files")
    return api


def openIn(api, path, continueMissing=True):
    api._askOpenPath = lambda: str(path)
    ret = api.openFile()
    if continueMissing and ret.get("metaMissing"):
        ret = api.continueOpen()
    return ret


def metaOf(path):
    ret = md.readMeta(md.metaPathFor(path))
    return ret


def rowsIn(path):
    ret = len(df.readCsv(path, cl.defaultLayout()))
    return ret


def journalOps(api):
    ret = list(map(lambda x: x["op"], api._journal.entries()))
    return ret
