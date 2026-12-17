# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import json
import logging
import sys
import time
from pathlib import Path

import TestUtils as tu

tu.addAppToPath()

import main as mn
import TestWindow as tw
import Utils as ut

SETTLE_SECONDS = 1.5


def quickStartShown(window):
    ret = tw.js(window, "counterApp.help !== null && counterApp.help.loaded && counterApp.help.view === 'quick' && !document.getElementById('helpQuick').hidden")
    return ret


def quickStartState(window):
    script = (
        "(() => { const q = document.getElementById('helpQuick'); return {"
        " current: counterApp.help.current, checked: document.getElementById('helpQuickCheck').checked,"
        " checkShown: document.getElementById('helpQuickCheck').offsetParent !== null,"
        " fits: q.scrollHeight <= q.clientHeight, title: q.querySelector('h1').textContent,"
        " firstEntry: document.querySelector('#helpContentsList .contents-entry').dataset.section,"
        " mode: document.getElementById('mode').className }; })()"
    )
    ret = tw.js(window, script)
    return ret


def settleStart(window):
    tw.waitFor(window, "window.counterApp !== undefined && counterApp.ready")
    deadline = time.monotonic() + SETTLE_SECONDS
    while time.monotonic() < deadline:
        time.sleep(tw.POLL_SECONDS)


def driveFirstStart(window, api, obs):
    tw.waitFor(window, "window.counterApp !== undefined && counterApp.ready")
    tw.waitFor(window, "counterApp.help !== null && counterApp.help.loaded")
    obs["shown"] = quickStartShown(window)
    obs["state"] = quickStartState(window)
    before = api._session.counted()
    tw.press(window, "KeyA")
    obs["countedWhileOpen"] = api._session.counted() - before
    tw.click(window, "#helpQuickCheck")
    tw.waitFor(window, "!counterApp.quickStartAtStart")
    obs["noteAfterUntick"] = tw.visible(window, "helpQuickNote")
    tw.press(window, "Escape")
    obs["closed"] = (tw.js(window, "counterApp.help === null"), tw.js(window, "document.getElementById('mode').className"))


def driveNextStart(window, api, obs):
    settleStart(window)
    obs["shownAtStart"] = tw.js(window, "counterApp.help !== null")
    tw.press(window, "F1")
    tw.waitFor(window, "counterApp.help !== null && counterApp.help.loaded")
    tw.js(window, "document.querySelector('#helpContentsList [data-section=quickStart]').focus()")
    tw.press(window, "Enter")
    obs["fromContents"] = quickStartState(window)
    obs["shown"] = quickStartShown(window)
    tw.js(window, "document.getElementById('helpQuickCheck').focus()")
    tw.press(window, "Space")
    tw.waitFor(window, "counterApp.quickStartAtStart")
    obs["tickedAgain"] = tw.js(window, "document.getElementById('helpQuickCheck').checked")
    tw.press(window, "Escape")


def driveBehindRecovery(window, api, obs):
    settleStart(window)
    obs["messageFirst"] = (tw.visible(window, "modalBackdrop"), tw.js(window, "counterApp.modal === null ? null : counterApp.modal.place"), tw.js(window, "counterApp.help === null"))
    tw.js(window, "document.querySelector('#modalButtons [data-choice=\"ok\"]').click()")
    tw.waitFor(window, "counterApp.help !== null && counterApp.help.loaded")
    obs["shownAfter"] = (quickStartShown(window), tw.js(window, "counterApp.modal === null"))
    tw.press(window, "Escape")


DRIVERS = {"first": driveFirstStart, "next": driveNextStart, "recovery": driveBehindRecovery}


def crashWithCounts(dataDir):
    api = mn.Api(soundOn=False, dataDir=dataDir)
    api.count("normal")
    api.count("normal")
    api._cancelTimer()
    api._journal.close()


def drive(window, api, obs, scenario):
    try:
        DRIVERS[scenario](window, api, obs)
    except Exception as e:
        logging.exception("Quick start window driver failed")
        obs["error"] = repr(e)
    finally:
        api._closeApproved = True
        window.destroy()


def main():
    scenario, dataDir, outPath = sys.argv[1:4]
    ut.setUpLogging()
    logging.info(f"QuickStartWindow: opening one Counter window for the {scenario} start; it is driven with in-page events and closes itself. Sounds are off.")
    if scenario == "recovery":
        crashWithCounts(dataDir)
    api = mn.Api(soundOn=False, dataDir=dataDir)
    api.recover()
    obs = {}
    window = mn.createWindow(api)
    mn.webview.start(drive, (window, api, obs, scenario))
    api._cancelTimer()
    api._journal.close()
    Path(outPath).write_text(json.dumps(obs), encoding="utf-8")


if __name__ == "__main__":
    main()
