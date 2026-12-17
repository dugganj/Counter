# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import functools
import json
import logging
import os
import tempfile
import time
import unittest
from pathlib import Path

from unittest import mock

import ApiHelpers as ah
import TestUtils as tu
from TestFileSafety import DIRTY_TEXT

tu.addAppToPath()

import Columns as cl
import DataFiles as df
import Journal as jn
import main as mn
import Metadata as md
import Settings as st
import Utils as ut

LAYOUT = cl.defaultLayout()
RETRY_SECONDS = 0.3
WAIT_SECONDS = 15
POLL_SECONDS = 0.05
BROWSER_SHORTCUTS = [
    ("KeyR", True, False),
    ("F5", False, False),
    ("KeyF", True, False),
    ("KeyO", True, False),
    ("KeyH", True, False),
    ("Equal", True, False),
    ("Minus", True, False),
    ("KeyU", True, False),
    ("F12", False, False),
    ("KeyI", True, True),
]


def windowTestsEnabled():
    ret = os.environ.get(tu.WINDOW_TESTS_VAR) == "1"
    return ret


def js(window, script):
    ret = window.evaluate_js(script)
    return ret


def waitFor(window, script):
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        if js(window, script):
            return True
        time.sleep(POLL_SECONDS)
    raise TimeoutError(script)


def settle(window):
    waitFor(window, "counterApp.pending === 0")


def keyEvent(window, kind, code, key="", ctrl=False, shift=False, alt=False, repeat=False):
    options = json.dumps({"code": code, "key": key, "ctrlKey": ctrl, "shiftKey": shift, "altKey": alt, "repeat": repeat, "bubbles": True, "cancelable": True})
    script = (
        "(() => { const target = document.activeElement || document.body;"
        f" const event = new KeyboardEvent('{kind}', {options});"
        " target.dispatchEvent(event); return event.defaultPrevented; })()"
    )
    ret = js(window, script)
    return ret


def press(window, code, ctrl=False, shift=False, repeat=False, alt=False, key=""):
    ret = keyEvent(window, "keydown", code, key=key, ctrl=ctrl, shift=shift, alt=alt, repeat=repeat)
    settle(window)
    return ret


def pressWithCtrl(window, ctrlCode, code):
    keyEvent(window, "keydown", ctrlCode, ctrl=True)
    ret = keyEvent(window, "keydown", code, ctrl=True)
    keyEvent(window, "keyup", code, ctrl=True)
    keyEvent(window, "keyup", ctrlCode)
    settle(window)
    return ret


def click(window, selector):
    js(window, f"document.querySelector({json.dumps(selector)}).click()")
    settle(window)


def captureLabel(window, label):
    waitFor(window, f"counterApp.capture !== null && counterApp.capture.check !== null && counterApp.capture.check.label === {json.dumps(label)}")


def captureNotes(window):
    ret = js(window, "Array.from(document.querySelectorAll('#captureNotes li')).map(li => li.textContent)")
    return ret


def kbdOf(window, selector):
    ret = text(window, f"{selector} kbd")
    return ret


def setLayout(window, layout):
    before = js(window, "counterApp.layoutRefreshes")
    js(window, f"navigator.keyboard.getLayoutMap = async () => new Map(Object.entries({json.dumps(layout)}))")
    return before


def typeInto(window, fieldId, value):
    js(window, f"document.getElementById('{fieldId}').focus()")
    js(window, f"document.getElementById('{fieldId}').value = {json.dumps(value)}")


def text(window, selector):
    ret = js(window, f"document.querySelector({json.dumps(selector)}).textContent")
    return ret


def tileCount(window, columnId):
    ret = text(window, f'.tile[data-column="{columnId}"] .count')
    return ret


class ErrorCollector(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.ERROR)
        self.messages = []

    def emit(self, record):
        self.messages.append(record.getMessage())


def wheel(window, deltaY, ctrl=True):
    options = json.dumps({"deltaY": deltaY, "ctrlKey": ctrl, "bubbles": True, "cancelable": True})
    ret = js(window, f"(() => {{ const event = new WheelEvent('wheel', {options}); window.dispatchEvent(event); return event.defaultPrevented; }})()")
    settle(window)
    return ret


def readZoom(window):
    from System import Func, Object

    ret = round(float(window.native.Invoke(Func[Object](functools.partial(mn.readZoomFactor, window)))), 2)
    return ret


def visible(window, elementId):
    ret = js(window, f"!document.getElementById('{elementId}').hidden")
    return ret


def clickChoice(window, choice):
    js(window, f"document.querySelector('#modalButtons [data-choice=\"{choice}\"]').click()")


def modalChoices(window):
    ret = js(window, "Array.from(document.querySelectorAll('#modalButtons button')).map(b => b.dataset.choice)")
    return ret


def chip(window):
    ret = js(window, "(() => { const c = document.getElementById('saveStatus'); return [c.hidden, c.className, c.textContent]; })()")
    return ret


def driveBanner(window, api, csvPath, obs):
    session = api._session
    press(window, "KeyS", ctrl=True)
    obs["chipSaved"] = chip(window)
    handle = csvPath.open("rb")
    try:
        press(window, "KeyA")
        obs["chipPending"] = chip(window)
        press(window, "KeyS", ctrl=True)
        obs["chipFailed"] = chip(window)
        obs["bannerShown"] = visible(window, "saveBanner")
        obs["bannerText"] = text(window, "#saveBannerText")
        # S9.2: the banner's Help button opens at the section that explains it.
        click(window, "#saveBanner [data-help]")
        obs["s9HelpFromBanner"] = openedHelp(window)[0]
        press(window, "Escape")
        before = session.counted()
        press(window, "KeyA")
        obs["countedWhileLocked"] = session.counted() - before
        obs["bannerStillShown"] = visible(window, "saveBanner")
    finally:
        handle.close()
    waitFor(window, "document.getElementById('saveBanner').hidden")
    obs["chipAfterRetry"] = chip(window)
    obs["savedAfterRetry"] = int(df.readCsv(csvPath, LAYOUT).iloc[-1]["Total"])
    obs["dirtyAfterRetry"] = session.dirty


def driveZoom(window, obs):
    obs["zoomStart"] = readZoom(window)
    obs["wheelPrevented"] = wheel(window, -100)
    wheel(window, -100)
    obs["zoomIn"] = (js(window, "counterApp.zoom"), readZoom(window), text(window, "#btnZoom"), visible(window, "btnZoom"))
    wheel(window, -100, ctrl=False)
    obs["plainWheel"] = js(window, "counterApp.zoom")
    for _ in range(20):
        wheel(window, -100)
    obs["zoomMax"] = readZoom(window)
    for _ in range(30):
        wheel(window, 100)
    obs["zoomMin"] = readZoom(window)
    press(window, "Digit0", ctrl=True)
    obs["zoomReset"] = (readZoom(window), visible(window, "btnZoom"))
    wheel(window, 100)
    js(window, "document.getElementById('btnZoom').click()")
    settle(window)
    obs["zoomButtonReset"] = readZoom(window)


def continueWithoutMetadata(window, fileName):
    openModal(window, f"{fileName} has no metadata file")
    clickChoice(window, "continue")


def driveFileCheck(window, api, dirtyPath, obs):
    dirtyPath.write_text(DIRTY_TEXT, encoding="utf-8-sig", newline="")
    api._askOpenPath = lambda: str(dirtyPath)
    js(window, "document.getElementById('btnOpen').click()")
    continueWithoutMetadata(window, "dirty.csv")
    waitFor(window, "!document.getElementById('modalBackdrop').hidden && !document.getElementById('modalList').hidden")
    obs["checkTitle"] = text(window, "#modalTitle")
    obs["checkItems"] = js(window, "Array.from(document.querySelectorAll('#modalList li')).map(li => li.textContent)")
    obs["checkChoices"] = modalChoices(window)
    obs["checkNotOpened"] = Path(api._session.filePath).name
    clickChoice(window, "cancel")
    settle(window)
    obs["unchangedAfterCancel"] = dirtyPath.read_text(encoding="utf-8-sig", newline="") == DIRTY_TEXT
    js(window, "document.getElementById('btnOpen').click()")
    continueWithoutMetadata(window, "dirty.csv")
    waitFor(window, "!document.getElementById('modalBackdrop').hidden && !document.getElementById('modalList').hidden")
    clickChoice(window, "cleanUp")
    waitFor(window, "document.getElementById('modalList').hidden && !document.getElementById('modalBackdrop').hidden")
    obs["confirmTitle"] = text(window, "#modalTitle")
    obs["confirmBody"] = text(window, "#modalBody")
    obs["unchangedBeforeConfirm"] = dirtyPath.read_text(encoding="utf-8-sig", newline="") == DIRTY_TEXT
    clickChoice(window, "confirm")
    waitFor(window, "!document.getElementById('modalBackdrop').hidden && document.getElementById('modalTitle').textContent.includes('different columns')")
    obs["cleanUpNotice"] = text(window, "#modalTitle")
    clickChoice(window, "ok")
    waitFor(window, "document.getElementById('modalBackdrop').hidden && counterApp.pending === 0")
    obs["openedAfterCleanUp"] = text(window, "#fileName")
    obs["problemsAfterCleanUp"] = len(df.scanTable(df.readTable(dirtyPath), LAYOUT))


def driveTargetChoice(window, api, obs):
    press(window, "KeyA")
    press(window, "KeyA")
    typeInto(window, "target", "2")
    press(window, "Enter")
    waitFor(window, "!document.getElementById('modalBackdrop').hidden")
    obs["targetChoices"] = modalChoices(window)
    clickChoice(window, "new")
    settle(window)
    obs["targetNewOnly"] = (api._session.target, api._session.current["Target"], js(window, "document.getElementById('target').value"))
    typeInto(window, "target", "2")
    press(window, "Enter")
    waitFor(window, "!document.getElementById('modalBackdrop').hidden")
    obs["sameTargetAsksAgain"] = modalChoices(window)
    alerts = js(window, "counterApp.targetAlerts")
    clickChoice(window, "current")
    settle(window)
    obs["targetChoiceAlerts"] = js(window, "counterApp.targetAlerts") - alerts
    obs["targetChoiceCurrent"] = api._session.current["Target"]


def drivePageError(window, obs, handler):
    js(window, "setTimeout(() => { throw new Error('dummy page error'); }, 0)")
    waitFor(window, "!document.getElementById('errorBanner').hidden")
    deadline = time.monotonic() + WAIT_SECONDS
    while not handler.messages and time.monotonic() < deadline:
        time.sleep(POLL_SECONDS)
    obs["pageErrorLogged"] = list(handler.messages)
    obs["pageErrorText"] = text(window, "#errorBannerText")
    js(window, "document.getElementById('btnDismissError').click()")
    obs["pageErrorDismissed"] = not visible(window, "errorBanner")


def readSetting(window):
    ret = bool(window.native.webview.CoreWebView2.Settings.AreBrowserAcceleratorKeysEnabled)
    return ret


def acceleratorKeysEnabled(window):
    from System import Func, Object

    ret = window.native.Invoke(Func[Object](functools.partial(readSetting, window)))
    return ret


FRENCH = {"KeyQ": "a", "KeyW": "z", "KeyA": "q", "KeyZ": "w", "Semicolon": "m", "BracketLeft": "^", "KeyM": ","}
GERMAN = {"KeyQ": "q", "KeyW": "w", "KeyA": "a", "KeyZ": "y", "KeyY": "z", "Semicolon": "ö", "BracketLeft": "ü"}


def driveSwitcher(window, api, obs):
    session = api._session
    press(window, "Space", ctrl=True)
    obs["switchKeyPrevented"] = press(window, "KeyP", ctrl=True)
    obs["listOpen"] = (visible(window, "profileList"), js(window, "document.getElementById('mode').className"))
    obs["listItems"] = js(window, "Array.from(document.querySelectorAll('#profileList li')).map(li => li.textContent)")
    press(window, "KeyA")
    obs["countWhileListOpen"] = session.current["Normal"]
    press(window, "ArrowDown")
    press(window, "Escape")
    obs["escClosesList"] = (visible(window, "profileList"), api._settings["profile"])
    press(window, "KeyA")
    press(window, "KeyP", ctrl=True)
    press(window, "ArrowDown")
    press(window, "Enter")
    waitFor(window, "!document.getElementById('modalBackdrop').hidden")
    obs["blockedTitle"] = text(window, "#modalTitle")
    # From step 8 (D8.1) Counter offers to finish the record first; Cancel changes nothing.
    clickChoice(window, "cancel")
    settle(window)
    obs["blockedProfile"] = api._settings["profile"]
    press(window, "Space", ctrl=True)
    press(window, "KeyP", ctrl=True)
    press(window, "ArrowDown")
    press(window, "Enter")
    obs["switchedTo"] = (api._settings["profile"], text(window, "#profileName"), kbdOf(window, '.tile[data-column="normal"]'))
    before = session.current["Normal"]
    press(window, "KeyJ")
    press(window, "KeyA")
    obs["rightHandCounts"] = session.current["Normal"] - before
    obs["rightHandButtons"] = (kbdOf(window, "#btnUndo"), js(window, "document.querySelector('#btnRedo kbd').hidden"), kbdOf(window, "#btnSave"))
    pressWithCtrl(window, "ControlLeft", "KeyS")
    obs["leftCtrlSaveDirty"] = session.dirty
    pressWithCtrl(window, "ControlRight", "KeyS")
    obs["rightCtrlSaveDirty"] = session.dirty
    press(window, "Enter")
    obs["enterFinished"] = session.counted()
    click(window, "#btnProfile")
    click(window, '#profileList li[data-id="leftHand"]')
    obs["mouseSwitch"] = (api._settings["profile"], kbdOf(window, '.tile[data-column="normal"]'))


def driveEditor(window, api, obs):
    session = api._session
    click(window, "#tabKeys")
    obs["keysTabMode"] = js(window, "document.getElementById('mode').className")
    before = session.counted()
    press(window, "KeyA")
    obs["countOnKeysTab"] = session.counted() - before
    obs["exampleLocked"] = (visible(window, "exampleNote"), js(window, "document.getElementById('btnRenameProfile').disabled"), js(window, "document.querySelector('#keyRows button[data-op=\"replace\"]').disabled"))
    click(window, "#btnCopyProfile")
    waitFor(window, "!document.getElementById('modalInput').hidden")
    js(window, "document.getElementById('modalInput').value = 'Left hand'")
    clickChoice(window, "ok")
    waitFor(window, "!document.getElementById('modalError').hidden")
    obs["duplicateName"] = text(window, "#modalError")
    js(window, "document.getElementById('modalInput').value = '  Dummy   profile '")
    clickChoice(window, "ok")
    settle(window)
    waitFor(window, "document.getElementById('modalBackdrop').hidden")
    obs["copied"] = (api._editId, api._profiles.get(api._editId)["name"], visible(window, "exampleNote"))
    click(window, '#keyRows button[data-op="replace"][data-action="normal"]')
    obs["captureOpen"] = (visible(window, "captureBackdrop"), js(window, "document.getElementById('mode').className"))
    before = session.counted()
    press(window, "KeyA")
    obs["countWhileCapturing"] = session.counted() - before
    press(window, "KeyS")
    captureLabel(window, "S")
    obs["conflictNotes"] = captureNotes(window)
    press(window, "KeyQ")
    captureLabel(window, "Q")
    click(window, "#btnCaptureAssign")
    obs["assignedNormal"] = (api._profiles.get(api._editId)["keyMap"]["counting"]["normal"], text(window, "#toast"))
    obs["pictureQ"] = (js(window, "document.querySelector('.key[data-code=\"KeyQ\"]').className"), text(window, '.key[data-code="KeyQ"] .uses'))
    click(window, '#keyRows button[data-op="replace"][data-action="save"]')
    pressWithCtrl(window, "ControlRight", "KeyK")
    captureLabel(window, "Ctrl+K")
    obs["sideChoice"] = js(window, "document.getElementById('captureSides').textContent")
    click(window, "#captureSides input")
    captureLabel(window, "Right Ctrl+K")
    obs["sideWarning"] = captureNotes(window)
    click(window, "#btnCaptureAssign")
    click(window, '#keyRows button[data-op="replace"][data-action="help"]')
    # S9.4: the key-assigning window takes F1 as the key; its Help button still opens Help, and closing Help keeps the window as it was (S9.5).
    press(window, "F1")
    captureLabel(window, "F1")
    obs["s9F1Captured"] = js(window, "counterApp.help === null")
    click(window, '#captureBackdrop [data-help="here"]')
    obs["s9HelpFromCapture"] = openedHelp(window)[0]
    press(window, "Escape")
    obs["s9CaptureKept"] = (visible(window, "captureBackdrop"), js(window, "counterApp.capture.pressed.code"), js(window, "counterApp.help === null"))
    press(window, "Tab", alt=True)
    captureLabel(window, "Alt+Tab")
    obs["windowsChord"] = (captureNotes(window), js(window, "document.getElementById('btnCaptureAssign').disabled"))
    press(window, "ControlLeft", ctrl=True)
    obs["modifierAloneIgnored"] = text(window, "#captureKey")
    press(window, "Escape")
    captureLabel(window, "Esc")
    obs["escCaptured"] = visible(window, "captureBackdrop")
    click(window, "#btnCaptureCancel")
    obs["helpKeysAfterCancel"] = api._profiles.get(api._editId)["keyMap"]["commands"]["help"]
    click(window, '#keyRows button[data-op="add"][data-action="tailCoil"]')
    press(window, "BracketLeft", key="Dead")
    captureLabel(window, "[")
    click(window, "#btnCaptureAssign")
    obs["tailCoilKeys"] = api._profiles.get(api._editId)["keyMap"]["counting"]["tailCoil"]
    click(window, '#keyRows button[data-op="remove"][data-action="tailCoil"][data-index="0"]')
    obs["afterRemove"] = api._profiles.get(api._editId)["keyMap"]["counting"]["tailCoil"]
    click(window, "#btnProfile")
    click(window, f'#profileList li[data-id="{api._editId}"]')
    click(window, "#tabCounting")
    obs["countingTabMode"] = js(window, "document.getElementById('mode').className")
    before = (session.current["Normal"], session.current["Tail Coil"])
    press(window, "KeyQ")
    press(window, "KeyA")
    press(window, "BracketLeft", key="Dead")
    press(window, "KeyQ", key="â")
    obs["changedMapCounts"] = (session.current["Normal"] - before[0], session.current["Tail Coil"] - before[1])
    pressWithCtrl(window, "ControlLeft", "KeyK")
    obs["leftCtrlKDirty"] = session.dirty
    pressWithCtrl(window, "ControlRight", "KeyK")
    obs["rightCtrlKDirty"] = session.dirty


def driveLayout(window, obs):
    before = setLayout(window, FRENCH)
    js(window, "counterApp.refreshLayout()")
    waitFor(window, f"counterApp.layoutRefreshes > {before} && counterApp.pending === 0")
    obs["frenchLabels"] = (
        kbdOf(window, '.tile[data-column="normal"]'),
        kbdOf(window, '.tile[data-column="tailCoil"]'),
        kbdOf(window, "#btnUndo"),
        text(window, '.key[data-code="KeyQ"] .cap'),
        text(window, '.key[data-code="KeyA"] .cap'),
    )
    before = setLayout(window, GERMAN)
    press(window, "KeyA", key="a")
    waitFor(window, f"counterApp.layoutRefreshes > {before} && counterApp.pending === 0")
    obs["germanLabels"] = (kbdOf(window, '.tile[data-column="normal"]'), kbdOf(window, "#btnUndo"))
    before = setLayout(window, {})
    js(window, "delete navigator.keyboard.getLayoutMap")
    js(window, "counterApp.refreshLayout()")
    waitFor(window, f"counterApp.layoutRefreshes > {before} && counterApp.pending === 0")
    obs["usLabelsAgain"] = kbdOf(window, '.tile[data-column="normal"]')


def driveIme(window, api, obs):
    session = api._session
    before = session.counted()
    obs["imePrevented"] = press(window, "KeyQ", key="Process")
    # From step 9 the banner also has a Help button (S9.2), so the message is read from its own span.
    obs["imeBanner"] = (visible(window, "imeBanner"), text(window, "#imeBanner > span"))
    obs["imeCounted"] = session.counted() - before
    press(window, "KeyQ", key="q")
    obs["imeAfter"] = (visible(window, "imeBanner"), session.counted() - before)


def driveHelp(window, api, obs):
    session = api._session
    click(window, "#btnHelp")
    waitFor(window, "document.querySelector('#helpBody h1') !== null")
    obs["helpOpen"] = (visible(window, "helpBackdrop"), js(window, "document.getElementById('mode').className"))
    obs["helpContent"] = js(window, "(() => { const b = document.getElementById('helpBody'); return [b.querySelector('h1').textContent, b.querySelectorAll('h2').length, b.querySelectorAll('table th').length, b.querySelectorAll('li').length, b.querySelectorAll('strong').length]; })()")
    before = session.counted()
    press(window, "KeyQ")
    obs["countWhileHelp"] = session.counted() - before
    press(window, "Escape")
    obs["helpClosed"] = (visible(window, "helpBackdrop"), js(window, "counterApp.paused"), js(window, "document.getElementById('mode').className"))
    press(window, "Escape")
    click(window, "#tabKeys")
    click(window, "#btnHelp")
    waitFor(window, "document.querySelector('#helpBody h1') !== null")
    click(window, "#btnCloseHelp")
    obs["helpBackToKeysTab"] = (js(window, "counterApp.tab"), js(window, "counterApp.paused"), visible(window, "keysPage"))
    click(window, "#tabCounting")
    press(window, "Escape")
    typeInto(window, "field-animalId", "Dummy-02")
    click(window, "#btnHelp")
    waitFor(window, "document.querySelector('#helpBody h1') !== null")
    click(window, "#btnCloseHelp")
    obs["helpBackToField"] = js(window, "document.activeElement.id")
    press(window, "Escape")


def driveUploadToLims(window, api, obs):
    session = api._session
    before = (session.counted(), len(session.records), session.filePath, session.dirty)
    js(window, "document.getElementById('btnUploadToLims').click()")
    waitFor(window, "!document.getElementById('modalBackdrop').hidden")
    obs["uploadDialog"] = (text(window, "#btnUploadToLims"), text(window, "#modalTitle"), text(window, "#modalBody"), js(window, "Array.from(document.querySelectorAll('#modalButtons button')).map(b => b.dataset.choice)"))
    press(window, "F1")
    waitFor(window, "counterApp.help !== null && counterApp.help.loaded")
    obs["uploadHelp"] = helpCurrent(window)
    press(window, "Escape")
    js(window, "document.querySelector('#modalButtons [data-choice=\"ok\"]').click()")
    settle(window)
    obs["uploadAfter"] = (visible(window, "modalBackdrop"), (session.counted(), len(session.records), session.filePath, session.dirty) == before)


def helpCurrent(window):
    ret = js(window, "counterApp.help === null ? null : counterApp.help.current")
    return ret


def openedHelp(window):
    # The section Help opened at, and whether its heading is at the top of the text.
    waitFor(window, "counterApp.help !== null && counterApp.help.loaded")
    atTop = js(window, "(() => { const b = document.getElementById('helpBody'); const h = document.getElementById(counterApp.help.current); return h !== null && Math.abs(h.offsetTop - b.offsetTop - b.scrollTop) < 2; })()")
    ret = (helpCurrent(window), atTop)
    return ret


def typeSearch(window, value):
    js(window, f"(() => {{ const box = document.getElementById('helpSearch'); box.focus(); box.value = {json.dumps(value)}; box.dispatchEvent(new Event('input', {{ bubbles: true }})); }})()")


def searchStatus(window):
    ret = (js(window, "counterApp.help.hit"), js(window, "counterApp.help.hits"), text(window, "#helpMatches"))
    return ret


def driveHelpPlaces(window, api, obs):
    session = api._session
    obs["s9HelpKey"] = api._activeProfile()["keyMap"]["commands"]["help"]
    press(window, "F1")
    obs["s9HelpCounting"] = openedHelp(window)
    obs["s9HelpMode"] = js(window, "document.getElementById('mode').className")
    before = session.counted()
    press(window, "KeyA")
    obs["s9CountWhileHelp"] = session.counted() - before
    press(window, "Escape")
    click(window, "#btnHelp")
    obs["s9HelpButtonCounting"] = openedHelp(window)
    press(window, "Escape")
    obs["s9AfterClose"] = (js(window, "counterApp.help === null"), js(window, "document.getElementById('mode').className"))
    click(window, "#tabKeys")
    press(window, "F1")
    obs["s9HelpKeys"] = openedHelp(window)
    press(window, "Escape")
    click(window, "#btnCopyProfile")
    waitFor(window, "!document.getElementById('modalInput').hidden")
    js(window, "document.getElementById('modalInput').value = 'Dummy typed name'")
    js(window, "document.getElementById('modalInput').focus()")
    press(window, "F1")
    obs["s9HelpFromDialog"] = openedHelp(window)[0]
    press(window, "Escape")
    obs["s9DialogKept"] = (visible(window, "modalBackdrop"), js(window, "document.getElementById('modalInput').value"), js(window, "document.activeElement.id"), js(window, "counterApp.modal !== null"))
    click(window, "#btnModalHelp")
    obs["s9HelpFromDialogButton"] = openedHelp(window)[0]
    click(window, "#btnCloseHelp")
    obs["s9DialogKeptAfterButton"] = (visible(window, "modalBackdrop"), js(window, "document.getElementById('modalInput').value"))
    press(window, "Escape")
    names = list(map(lambda x: x["name"], api._profiles.summaries()))
    obs["s9DialogCancelled"] = (js(window, "counterApp.modal === null"), "Dummy typed name" in names)
    click(window, "#tabCounting")


def driveHelpKeyboard(window, obs):
    press(window, "F1")
    openedHelp(window)
    # Help opens with the focus in the text; Shift+Tab goes back to the contents, at the entry of the section being read.
    for _ in range(12):
        if js(window, "document.activeElement.classList.contains('contents-entry')"):
            break
        press(window, "Tab", shift=True)
    obs["s9TabToContents"] = (js(window, "document.activeElement.dataset.section"), helpCurrent(window))
    press(window, "ArrowDown")
    chosen = js(window, "document.activeElement.dataset.section")
    press(window, "Enter")
    obs["s9ContentsEnter"] = (chosen, openedHelp(window), js(window, "document.activeElement.dataset.section"))
    press(window, "Home")
    press(window, "Enter")
    obs["s9ContentsQuickStart"] = (helpCurrent(window), visible(window, "helpQuick"), visible(window, "helpQuickCheck"), js(window, "document.getElementById('helpQuickCheck').checked"))
    press(window, "KeyF", ctrl=True)
    obs["s9CtrlF"] = js(window, "document.activeElement.id")
    typeSearch(window, "input method")
    waitFor(window, "counterApp.help.hits > 0 && counterApp.help.hit === 0")
    obs["s9SearchFirst"] = (searchStatus(window), helpCurrent(window), visible(window, "helpBody"))
    press(window, "Enter")
    obs["s9SearchNext"] = searchStatus(window)
    press(window, "Enter", shift=True)
    obs["s9SearchPrevious"] = searchStatus(window)
    press(window, "Enter", shift=True)
    obs["s9SearchWraps"] = searchStatus(window)
    press(window, "F3")
    obs["s9SearchF3"] = searchStatus(window)
    typeSearch(window, "Show the user guide")
    waitFor(window, "Array.from(document.querySelectorAll('#helpBody mark.hit')).some(m => m.textContent === 'Show the user guide')")
    obs["s9SearchInTable"] = js(window, "Array.from(document.querySelectorAll('#helpBody mark.hit')).some(m => m.closest('td') !== null)")
    typeSearch(window, "zzqx nothing like this")
    waitFor(window, "document.getElementById('helpMatches').textContent.includes('zzqx')")
    obs["s9SearchNone"] = searchStatus(window)
    typeSearch(window, "")
    waitFor(window, "counterApp.help.query === ''")
    obs["s9SearchCleared"] = js(window, "document.querySelectorAll('#helpBody mark').length")
    js(window, "document.querySelector('#helpBody a[data-section=assigning-a-key]').focus()")
    press(window, "Enter")
    obs["s9Link"] = helpCurrent(window)
    press(window, "Escape")
    obs["s9KeyboardClosed"] = js(window, "counterApp.help === null")


def driveStepNine(window, api, obs):
    driveHelpPlaces(window, api, obs)
    driveHelpKeyboard(window, obs)


def driveStepTen(window, api, obs):
    # S10.20: the journal's drive goes away. Counting goes on, the banner says so, and closing warns that the counts would be lost.
    click(window, "#tabCounting")
    settle(window)
    before = api._session.counted()
    with mock.patch.object(jn.os, "fsync", side_effect=OSError(19, "The device is not ready")):
        press(window, "KeyA")
        press(window, "KeyA")
        obs["s10Counted"] = api._session.counted() - before
        waitFor(window, "!document.getElementById('saveBanner').hidden")
        obs["s10Banner"] = text(window, "#saveBannerText")
        obs["s10Chip"] = chip(window)
        js(window, "void counterApp.confirmClose('journalLost')")
        waitFor(window, "counterApp.modal !== null")
        obs["s10CloseTitle"] = js(window, "document.getElementById('modalTitle').textContent")
        obs["s10CloseBody"] = js(window, "document.getElementById('modalBody').textContent")
        obs["s10CloseChoices"] = modalChoices(window)
        clickChoice(window, "cancel")
        settle(window)
        obs["s10StillOpen"] = not window.events.closed.is_set()
    waitFor(window, "document.getElementById('saveBanner').hidden")
    obs["s10JournalBack"] = (api._journal.lost, api._saveError)


def driveStepThree(window, api, obs):
    driveSwitcher(window, api, obs)
    driveEditor(window, api, obs)
    driveLayout(window, obs)
    driveIme(window, api, obs)
    driveHelp(window, api, obs)
    press(window, "Space", ctrl=True)
    click(window, "#btnProfile")
    click(window, '#profileList li[data-id="leftHand"]')
    obs["backToLeftHand"] = api._settings["profile"]


def openModal(window, title):
    waitFor(window, f"!document.getElementById('modalBackdrop').hidden && document.getElementById('modalTitle').textContent.startsWith({json.dumps(title)})")


def answerName(window, value):
    waitFor(window, "!document.getElementById('modalBackdrop').hidden && !document.getElementById('modalInput').hidden")
    js(window, f"document.getElementById('modalInput').value = {json.dumps(value)}")
    clickChoice(window, "ok")
    settle(window)


def headerCells(window):
    ret = js(window, "Array.from(document.querySelectorAll('#headRow th')).map(th => [th.textContent, th.className])")
    return ret


def statText(window, columnId):
    ret = text(window, f'.stat[data-column="{columnId}"] strong')
    return ret


def columnIdOf(api, profileId, name):
    columns = api._profiles.get(profileId)["columns"]
    ret = list(filter(lambda x: x["name"] == name, columns["counting"] + columns["calculated"]))[0]["id"]
    return ret


def tileLayout(window):
    script = (
        "(() => { const tiles = Array.from(document.querySelectorAll('#tiles .tile'));"
        " const box = document.getElementById('tiles').getBoundingClientRect();"
        " const widths = tiles.map(t => t.getBoundingClientRect().width);"
        " const labels = tiles.map(t => t.querySelector('.label').getBoundingClientRect().width);"
        " const inside = tiles.every(t => { const r = t.getBoundingClientRect(); return r.left >= box.left - 1 && r.right <= box.right + 1; });"
        " const tilesBox = document.getElementById('tiles');"
        " return [tiles.length, Math.min(...widths), Math.min(...labels), inside,"
        " document.documentElement.scrollWidth <= document.documentElement.clientWidth,"
        " tilesBox.scrollHeight > tilesBox.clientHeight,"
        " document.getElementById('tableWrap').getBoundingClientRect().height]; })()"
    )
    ret = js(window, script)
    return ret


def resizeWindow(window, width, height):
    window.resize(width, height)
    time.sleep(0.5)


def driveStepFour(window, api, obs):
    session = api._session
    profileId = "profile-1"
    press(window, "Space", ctrl=True)
    click(window, "#btnProfile")
    click(window, f'#profileList li[data-id="{profileId}"]')
    obs["s4Profile"] = api._settings["profile"]
    rows = len(session.records)
    click(window, "#tabKeys")
    js(window, f"(() => {{ const s = document.getElementById('editProfile'); s.value = '{profileId}'; s.dispatchEvent(new Event('change')); }})()")
    settle(window)

    click(window, "#btnAddColumn")
    answerName(window, " Vacuole ")
    vacuole = columnIdOf(api, profileId, "Vacuole")
    obs["s4AddedToast"] = text(window, "#toast")
    obs["s4NoKeyNote"] = text(window, f'#keyRows tr[data-action="{vacuole}"] .warn-line')
    obs["s4HeaderAfterAdd"] = list(map(lambda x: x[0], headerCells(window)))
    obs["s4FileEmpty"] = list(df.readCsv(session.filePath, session.layout)["Vacuole"])
    click(window, f'#keyRows button[data-op="replace"][data-action="{vacuole}"]')
    press(window, "KeyB")
    captureLabel(window, "B")
    click(window, "#btnCaptureAssign")
    click(window, "#tabCounting")
    press(window, "KeyB")
    press(window, "KeyB")
    obs["s4VacuoleTile"] = (tileCount(window, vacuole), kbdOf(window, f'.tile[data-column="{vacuole}"]'))
    obs["s4TotalLive"] = statText(window, "total")
    obs["s4EmptyCells"] = js(window, "Array.from(document.querySelectorAll('#recordRows tr:first-child td.empty')).map(c => c.textContent)")
    press(window, "Space", ctrl=True)

    click(window, "#tabKeys")
    click(window, "#btnAddSum")
    waitFor(window, "!document.getElementById('calcBackdrop').hidden")
    obs["s4CalcMode"] = js(window, "document.getElementById('mode').className")
    js(window, "document.getElementById('calcName').value = 'Heads'")
    js(window, "document.querySelector('#calcInputs input[value=\"freeHead\"]').click()")
    js(window, "document.querySelector('#calcInputs input[value=\"abnormalHead\"]').click()")
    obs["s4ChosenMode"] = js(window, "document.getElementById('calcSumChosen').checked")
    js(window, "document.getElementById('calcName').blur()")
    press(window, "KeyQ")
    obs["s4CountWhileCalc"] = session.counted()
    click(window, "#btnCalcSave")
    waitFor(window, "document.getElementById('calcBackdrop').hidden")
    heads = columnIdOf(api, profileId, "Heads")
    click(window, "#btnAddRatio")
    waitFor(window, "!document.getElementById('calcBackdrop').hidden")
    js(window, "document.getElementById('calcName').value = 'Pct Normal'")
    js(window, f"document.getElementById('calcNumerator').value = '{heads}'")
    js(window, "document.getElementById('calcDenominator').value = 'total'")
    click(window, "#btnCalcSave")
    obs["s4RatioNameTaken"] = (visible(window, "calcBackdrop"), text(window, "#calcError"))
    js(window, "document.getElementById('calcName').value = 'Pct Heads'")
    js(window, "document.getElementById('calcDecimals').value = '1'")
    click(window, "#btnCalcSave")
    waitFor(window, "document.getElementById('calcBackdrop').hidden")
    pctHeads = columnIdOf(api, profileId, "Pct Heads")
    obs["s4CalcRows"] = js(window, "Array.from(document.querySelectorAll('#calcRows tr')).map(r => r.querySelector('.calc-what').firstChild.textContent)")
    click(window, "#tabCounting")
    obs["s4StatsBefore"] = (statText(window, heads), statText(window, pctHeads))
    press(window, "KeyS")
    obs["s4StatsAfterOne"] = (statText(window, heads), statText(window, pctHeads), statText(window, "total"))
    press(window, "KeyQ")
    press(window, "KeyD")
    obs["s4StatsAfterThree"] = (statText(window, heads), statText(window, pctHeads))
    press(window, "KeyZ", ctrl=True)
    obs["s4StatsAfterUndo"] = (statText(window, heads), statText(window, pctHeads))
    obs["s4CurrentRowCells"] = js(window, "(() => { const names = Array.from(document.querySelectorAll('#headRow th')).map(th => th.textContent); const cells = Array.from(document.querySelectorAll('#recordRows tr.current td')).map(c => c.textContent); return ['Total', 'Pct Normal', 'Heads', 'Pct Heads'].map(n => cells[names.indexOf(n)]); })()")
    press(window, "Space", ctrl=True)

    click(window, "#tabKeys")
    click(window, '#keyRows button[data-op="renameColumn"][data-column="dmr"]')
    answerName(window, "DMR cells")
    openModal(window, "Rename DMR to DMR cells?")
    obs["s4RenameBody"] = text(window, "#modalBody")
    clickChoice(window, "rename")
    settle(window)
    obs["s4RenamedHeader"] = list(map(lambda x: x[0], headerCells(window)))
    obs["s4RenamedFile"] = df.readTable(session.filePath).header

    click(window, '#keyRows button[data-op="removeColumn"][data-column="proximal"]')
    openModal(window, "Remove Proximal?")
    obs["s4RemoveBody"] = text(window, "#modalBody")
    clickChoice(window, "remove")
    settle(window)
    obs["s4GreyedHeader"] = list(filter(lambda x: x[0] == "Proximal", headerCells(window)))
    obs["s4GreyedCells"] = js(window, "(() => { const i = Array.from(document.querySelectorAll('#headRow th')).findIndex(th => th.textContent === 'Proximal'); return Array.from(document.querySelectorAll('#recordRows tr')).map(r => r.children[i].className); })()")
    obs["s4ProximalTile"] = js(window, "document.querySelector('.tile[data-column=\"proximal\"]') === null")
    obs["s4RowsKept"] = (rows, len(session.records))

    for number in range(1, 27):
        api._push(api.addColumn(profileId, f"Extra {number:02d}"))
    settle(window)
    click(window, "#tabCounting")
    obs["s4ManyTiles"] = tileLayout(window)
    resizeWindow(window, 900, 600)
    obs["s4ManyTilesSmall"] = tileLayout(window)
    for _ in range(10):
        wheel(window, -100)
    obs["s4ManyTilesZoomed"] = tileLayout(window)
    press(window, "Digit0", ctrl=True)
    resizeWindow(window, mn.WINDOW_SIZE[0], mn.WINDOW_SIZE[1])

    click(window, "#btnProfile")
    click(window, '#profileList li[data-id="leftHand"]')
    openModal(window, "Left hand has different columns")
    obs["s4SwitchChoices"] = modalChoices(window)
    clickChoice(window, "useHere")
    openModal(window, "dirty.csv now uses Left hand")
    obs["s4SwitchNotice"] = js(window, "Array.from(document.querySelectorAll('#modalList li')).map(li => li.textContent)")
    clickChoice(window, "ok")
    settle(window)
    obs["s4BackToLeftHand"] = (api._settings["profile"], len(df.readTable(session.filePath).header))


def addFieldInDialog(window, name, level, fill="typed", fieldType="text", required=False, choices=None):
    click(window, "#btnAddField")
    waitFor(window, "!document.getElementById('fieldBackdrop').hidden")
    js(window, f"document.getElementById('fieldName').value = {json.dumps(name)}")
    for elementId, value in [("fieldLevel", level), ("fieldFill", fill), ("fieldType", fieldType)]:
        js(window, f"(() => {{ const s = document.getElementById('{elementId}'); s.value = '{value}'; s.dispatchEvent(new Event('change')); }})()")
    if choices is not None:
        js(window, f"document.getElementById('fieldChoices').value = {json.dumps(chr(10).join(choices))}")
    if required:
        js(window, "document.getElementById('fieldRequired').click()")
    click(window, "#btnFieldSave")
    waitFor(window, "document.getElementById('fieldBackdrop').hidden")
    settle(window)


def fieldIdOf(api, name):
    ret = cl.fieldByName(api._session.layout, name)["id"]
    return ret


def enterValue(window, elementId, value):
    typeInto(window, elementId, value)
    press(window, "Enter")


def chooseValue(window, elementId, value):
    js(window, f"(() => {{ const s = document.getElementById('{elementId}'); s.focus(); s.value = {json.dumps(value)}; s.dispatchEvent(new Event('change')); }})()")
    settle(window)


def cellScript(row, name):
    script = (
        "(() => { const names = Array.from(document.querySelectorAll('#headRow th')).map(th => th.textContent);"
        f" return document.querySelectorAll('#recordRows tr')[{row}].children[names.indexOf({json.dumps(name)})]; }})()"
    )
    ret = script
    return ret


def driveStepFive(window, api, csvPath, obs):
    session = api._session
    press(window, "Space", ctrl=True)
    click(window, "#tabKeys")
    js(window, "(() => { const s = document.getElementById('editProfile'); s.value = 'leftHand'; s.dispatchEvent(new Event('change')); })()")
    settle(window)
    click(window, "#btnCopyProfile")
    answerName(window, "Fields profile")
    profileId = api._editId
    click(window, "#btnProfile")
    click(window, f'#profileList li[data-id="{profileId}"]')
    obs["s5Profile"] = api._settings["profile"] == profileId

    addFieldInDialog(window, "Slide", "record", required=True)
    addFieldInDialog(window, "Stain", "session", fieldType="choice", choices=["Eosin", "Nigrosin"])
    addFieldInDialog(window, "Lab", "file")
    obs["s5FieldRows"] = js(window, "Array.from(document.querySelectorAll('#fieldRows .name-text')).map(e => e.textContent)")
    obs["s5FieldWhat"] = js(window, "Array.from(document.querySelectorAll('#fieldRows .calc-what')).map(e => e.firstChild.textContent)")
    slide, stain, lab = fieldIdOf(api, "Slide"), fieldIdOf(api, "Stain"), fieldIdOf(api, "Lab")
    click(window, "#tabCounting")
    obs["s5Boxes"] = js(window, "Array.from(document.querySelectorAll('[data-field]')).map(e => [e.id, e.closest('.fields').id, e.tagName])")
    obs["s5FieldIds"] = list(map(lambda x: f"field-{fieldIdOf(api, x)}", ["Slide", "Stain", "Lab"]))
    obs["s5Needed"] = js(window, f"document.getElementById('field-{slide}').closest('.field').className")

    before = session.counted()
    press(window, "KeyA")
    obs["s5RequiredCount"] = (session.counted() - before, text(window, "#toast"))
    enterValue(window, f"field-{slide}", "S-1")
    press(window, "KeyA")
    obs["s5CountAfterFilling"] = session.counted() - before
    enterValue(window, f"field-{slide}", "")
    rows = len(session.records)
    press(window, "Space", ctrl=True)
    obs["s5RequiredFinish"] = (len(session.records) - rows, text(window, "#toast"))
    enterValue(window, f"field-{slide}", "S-2")
    press(window, "Space", ctrl=True)
    obs["s5FinishedWithSlide"] = (len(session.records) - rows, session.records.iloc[-1]["Slide"])

    sessionId = session.sessionId
    chooseValue(window, f"field-{stain}", "Eosin")
    obs["s5SessionValue"] = (session.sessionId != sessionId, session.currentSession()["values"], text(window, "#toast"))
    enterValue(window, f"field-{lab}", "North")
    obs["s5FileValue"] = (session.meta["fileValues"], text(window, "#toast"))
    sessionId = session.sessionId
    enterValue(window, "operator", "Dummy Operator")
    obs["s5Operator"] = (session.sessionId != sessionId, session.operator(), text(window, "#toast"), api._settings["operator"])
    enterValue(window, f"field-{slide}", "S-3")
    press(window, "KeyA")
    enterValue(window, "operator", "Someone Else")
    openModal(window, "Finish the record first?")
    obs["s5OperatorBlocked"] = (text(window, "#modalBody"), session.operator())
    clickChoice(window, "cancel")
    settle(window)
    obs["s5OperatorBoxReverted"] = js(window, "document.getElementById('operator').value")
    press(window, "Space", ctrl=True)

    rowCount = len(session.records)
    obs["s5OldNormal"] = str(session.records.iloc[0]["Normal"])
    js(window, f"{cellScript(0, 'Normal')}.dispatchEvent(new MouseEvent('dblclick', {{ bubbles: true }}))")
    openModal(window, "Correct Normal")
    obs["s5HandEditBody"] = text(window, "#modalBody")
    js(window, "document.getElementById('modalInput').value = '7'")
    clickChoice(window, "next")
    openModal(window, "Change Normal from")
    obs["s5HandEditConfirm"] = (text(window, "#modalTitle"), modalChoices(window))
    clickChoice(window, "record")
    settle(window)
    obs["s5HandEdited"] = (int(session.records.iloc[0]["Normal"]), text(window, "#toast"), len(session.records) == rowCount)
    obs["s5Mark"] = js(window, f"(() => {{ const c = {cellScript(0, 'Normal')}; return [c.className, c.textContent, c.title]; }})()")
    obs["s5MarkInMeta"] = md.readMeta(md.metaPathFor(session.filePath))["handEdits"][-1]["by"]
    js(window, f"{cellScript(0, 'Total')}.dispatchEvent(new MouseEvent('dblclick', {{ bubbles: true }}))")
    obs["s5HandEditTotal"] = (text(window, "#toast"), js(window, "document.getElementById('modalBackdrop').hidden"))

    oldPath = csvPath.with_name("step4.csv")
    oldPath.write_text("Timestamp,AnimalID,Run #,Normal,Total,Target\r\n2026-01-01 10:00:00,Dummy-9,1,3,3,100\r\n", encoding="utf-8-sig", newline="")
    api._askOpenPath = lambda: str(oldPath)
    api._askMetaPath = lambda: None
    click(window, "#btnOpen")
    openModal(window, "step4.csv has no metadata file")
    obs["s5MissingChoices"] = (modalChoices(window), text(window, "#modalBody"))
    clickChoice(window, "locate")
    openModal(window, "step4.csv has no metadata file")
    obs["s5LocateCancelled"] = Path(session.filePath).name
    clickChoice(window, "cancel")
    settle(window)
    obs["s5CancelKeptFile"] = (Path(session.filePath).name, md.metaPathFor(oldPath).exists())
    click(window, "#btnOpen")
    continueWithoutMetadata(window, "step4.csv")
    openModal(window, "step4.csv has different columns")
    obs["s5ContinueNotice"] = js(window, "Array.from(document.querySelectorAll('#modalList li')).map(li => li.textContent)")
    clickChoice(window, "ok")
    settle(window)
    obs["s5Continued"] = (Path(session.filePath).name, md.metaPathFor(oldPath).exists(), list(map(lambda x: x[0], headerCells(window)))[:3])
    obs["s5IdColumns"] = js(window, "Array.from(document.querySelectorAll('#headRow th.id-col')).map(th => th.textContent)")
    enterValue(window, f"field-{slide}", "S-3")


def cssOf(window, selector, prop):
    ret = js(window, f"getComputedStyle(document.querySelector({json.dumps(selector)})).{prop}")
    return ret


def chooseFormat(window, title, fileFormat, protect):
    openModal(window, title)
    js(window, f"(() => {{ const s = document.getElementById('modalSelect'); s.value = {json.dumps(fileFormat)}; s.dispatchEvent(new Event('change')); }})()")
    shown = visible(window, "modalCheckWrap")
    js(window, f"document.getElementById('modalCheck').checked = {json.dumps(protect)}")
    clickChoice(window, "ok")
    settle(window)
    return shown


def driveStepSix(window, api, csvPath, obs):
    session = api._session
    click(window, "#btnNew")
    openModal(window, "New file")
    obs["s6NewChoices"] = (js(window, "Array.from(document.querySelectorAll('#modalSelect option')).map(o => o.value)"), js(window, "document.getElementById('modalSelect').value"), visible(window, "modalCheckWrap"))
    obs["s6CheckForCsv"] = chooseFormat(window, "New file", "csv", True)
    obs["s6NewCsv"] = (api._session.fileFormat, api._session.meta["csvProtected"], text(window, "#fileFormat"), text(window, "#fileName"))
    click(window, "#btnNew")
    obs["s6CheckForXlsx"] = chooseFormat(window, "New file", "xlsx", True)
    obs["s6NewXlsx"] = (api._session.fileFormat, api._session.meta["csvProtected"], text(window, "#fileFormat"))

    click(window, "#tabKeys")
    click(window, '#keyRows button[data-op="color"][data-column="dmr"]')
    openModal(window, "Colour of DMR")
    obs["s6Palette"] = js(window, "document.querySelectorAll('#modalPalette .palette-swatch').length")
    js(window, "document.getElementById('modalInput').value = 'teal'")
    clickChoice(window, "ok")
    waitFor(window, "!document.getElementById('modalError').hidden")
    obs["s6BadColour"] = text(window, "#modalError")
    js(window, "document.querySelector('#modalPalette .palette-swatch[data-color=\"#D4EDF4\"]').click()")
    obs["s6SwatchFillsInput"] = js(window, "document.getElementById('modalInput').value")
    obs["s6PickerFollowsSwatch"] = (visible(window, "modalPickerWrap"), js(window, "document.getElementById('modalPicker').value"))
    js(window, "const p = document.getElementById('modalPicker'); p.value = '#3a7bd5'; p.dispatchEvent(new Event('input'))")
    obs["s6PickerFillsInput"] = js(window, "document.getElementById('modalInput').value")
    js(window, "const i = document.getElementById('modalInput'); i.value = '#D4EDF4'; i.dispatchEvent(new Event('input'))")
    obs["s6InputMovesPicker"] = js(window, "document.getElementById('modalPicker').value")
    clickChoice(window, "ok")
    settle(window)
    obs["s6ColourSaved"] = cl.columnById(api._activeProfile()["columns"], "dmr").get("color")
    obs["s6ColourButton"] = cssOf(window, '#keyRows button[data-op="color"][data-column="dmr"] .swatch-dot', "backgroundColor")
    click(window, "#tabCounting")
    enterValue(window, f"field-{fieldIdOf(api, 'Slide')}", "S-6")
    press(window, "KeyF")
    waitFor(window, "document.querySelector('.tile[data-column=\"dmr\"]').getAnimations().length === 0")
    obs["s6Tile"] = (cssOf(window, '.tile[data-column="dmr"]', "backgroundColor"), cssOf(window, '.tile[data-column="dmr"]', "color"))
    names = js(window, "Array.from(document.querySelectorAll('#headRow th')).map(th => th.textContent)")
    index = names.index("DMR") + 1
    obs["s6Header"] = cssOf(window, f"#headRow th:nth-child({index})", "backgroundColor")
    obs["s6CurrentCell"] = (cssOf(window, f"#recordRows tr.current td:nth-child({index})", "backgroundColor"), text(window, f"#recordRows tr.current td:nth-child({index})"))
    obs["s6CurrentOutline"] = cssOf(window, f"#recordRows tr.current td:nth-child({index})", "boxShadow")
    obs["s6PlainCurrentCell"] = cssOf(window, "#recordRows tr.current td:nth-child(3)", "backgroundColor")

    bookPath = csvPath.with_name("locked.xlsx")
    api._askSavePath = lambda fileFormat: bookPath
    # New has already created a file (#16), so Ctrl+S just saves it: Save As makes the workbook to lock.
    click(window, "#btnSaveAs")
    chooseFormat(window, "Save As", "xlsx", False)
    obs["s6SavedBook"] = (bookPath.exists(), text(window, "#fileName"), md.workbookMeta(bookPath) is not None)
    handle = bookPath.open("rb")
    try:
        press(window, "KeyF")
        press(window, "KeyS", ctrl=True)
        obs["s6LockedBanner"] = (visible(window, "saveBanner"), text(window, "#saveBannerText"))
    finally:
        handle.close()
    waitFor(window, "document.getElementById('saveBanner').hidden")
    layout = api._session.layout
    obs["s6SavedAfterRetry"] = md.readRecords(bookPath, layout, md.workbookMeta(bookPath)).iloc[-1]["DMR"]


def setChecked(window, selector, checked):
    js(window, f"(() => {{ const box = document.querySelector({json.dumps(selector)}); box.checked = {json.dumps(checked)}; box.dispatchEvent(new Event('change', {{ bubbles: true }})); }})()")


def modalLines(window):
    ret = js(window, "Array.from(document.querySelectorAll('#modalList li')).map(li => li.textContent)")
    return ret


def chooseEdited(window, profileId):
    js(window, f"(() => {{ const s = document.getElementById('editProfile'); s.value = {json.dumps(profileId)}; s.dispatchEvent(new Event('change')); }})()")
    settle(window)


def driveStepSeven(window, api, csvPath, obs):
    exportPath = csvPath.with_name("Org QC.counterprofile.json")
    orgId = api.copyProfile("leftHand", "Org QC")["profileState"]["editId"]
    api._push(api._profilesResult(withRecords=True))
    settle(window)
    click(window, "#tabKeys")
    chooseEdited(window, orgId)
    click(window, "#btnExportProfile")
    waitFor(window, "!document.getElementById('shareBackdrop').hidden")
    obs["s7ExportDialog"] = (text(window, "#shareTitle"), js(window, "Array.from(document.querySelectorAll('#shareSections input')).map(b => [b.value, b.checked])"), visible(window, "shareSourceWrap"))
    setChecked(window, '#shareSections input[value="keyMap"]', False)
    setChecked(window, '#shareSections input[value="settings"]', False)
    setChecked(window, "#shareIssueCheck", True)
    obs["s7SourceShown"] = visible(window, "shareSourceWrap")
    js(window, "document.getElementById('shareSource').value = 'Central Lab QC'")
    api._askExportPath = lambda fileName: exportPath
    click(window, "#btnShareOk")
    openModal(window, "Profile exported")
    obs["s7Exported"] = (text(window, "#modalBody"), modalLines(window))
    clickChoice(window, "ok")
    settle(window)
    data = json.loads(exportPath.read_text(encoding="utf-8"))
    obs["s7File"] = dict(map(lambda x: (x[0], x[1]["issued"]["version"] if x[1]["issued"] else None), data["sections"].items()))

    api._askImportPath = lambda: str(exportPath)
    click(window, "#btnImportProfile")
    waitFor(window, "!document.getElementById('shareBackdrop').hidden && document.getElementById('shareTitle').textContent.startsWith('Import')")
    obs["s7ImportRows"] = js(window, "Array.from(document.querySelectorAll('#shareSections label')).map(l => l.textContent)")
    setChecked(window, "#shareToNew", True)
    obs["s7NewParts"] = (visible(window, "shareNameWrap"), visible(window, "shareProfileWrap"), text(window, "#shareBaseNote"))
    js(window, "document.getElementById('shareName').value = 'Tech QC'")
    click(window, "#btnShareOk")
    openModal(window, "Profile imported")
    obs["s7Imported"] = text(window, "#modalBody")
    clickChoice(window, "ok")
    settle(window)
    techId = list(filter(lambda x: x["name"] == "Tech QC", api._profiles.all()))[0]["id"]
    obs["s7TechIssued"] = sorted(api._profiles.get(techId)["issued"])
    obs["s7EditedAfterImport"] = js(window, "counterApp.profileState.editId") == techId
    obs["s7Notes"] = js(window, "Array.from(document.querySelectorAll('.issued-note')).filter(n => !n.hidden).map(n => [n.dataset.section, n.querySelector('.lock').textContent])")
    obs["s7Locked"] = js(
        window,
        "[document.getElementById('btnAddColumn').disabled, document.querySelector('#keyRows button[data-op=\"renameColumn\"][data-column=\"dmr\"]').disabled,"
        " document.getElementById('btnAddSum').disabled, document.getElementById('btnAddField').disabled, document.getElementById('targetColumn').disabled,"
        " document.querySelector('#keyRows button[data-op=\"replace\"][data-action=\"dmr\"]').disabled, document.getElementById('profileHand').disabled]",
    )

    api.renameColumn(orgId, "dmr", "DMR cells", True)
    newerPath = csvPath.with_name("Org QC v2.counterprofile.json")
    api._askExportPath = lambda fileName: newerPath
    api.exportProfile(orgId, ["fields", "counting", "calculated"], True, "Central Lab QC")
    api._askImportPath = lambda: str(newerPath)
    chooseEdited(window, techId)
    click(window, "#btnImportProfile")
    waitFor(window, "!document.getElementById('shareBackdrop').hidden && document.getElementById('shareTitle').textContent.startsWith('Import')")
    obs["s7NewerRows"] = js(window, "Array.from(document.querySelectorAll('#shareSections label')).map(l => l.textContent)")
    obs["s7NewerDefault"] = (js(window, "document.getElementById('shareToExisting').checked"), js(window, "document.getElementById('shareProfile').value") == techId)
    click(window, "#btnShareOk")
    openModal(window, "Profile imported")
    obs["s7Summary"] = modalLines(window)
    clickChoice(window, "ok")
    settle(window)
    obs["s7Renamed"] = cl.nameOf(api._profiles.get(techId)["columns"], "dmr")

    click(window, '.issued-note[data-section="counting"] button')
    openModal(window, "Make a personal copy")
    obs["s7CopyAsk"] = (text(window, "#modalBody"), modalChoices(window))
    clickChoice(window, "copy")
    settle(window)
    obs["s7AfterCopy"] = (sorted(api._profiles.get(techId)["issued"]), visibleNote(window, "counting"), js(window, "document.getElementById('btnAddColumn').disabled"))
    click(window, "#tabCounting")


def visibleNote(window, section):
    ret = js(window, f"!document.querySelector('.issued-note[data-section=\"{section}\"]').hidden")
    return ret


def fieldNames(api, profileId):
    ret = list(map(lambda x: x["name"], api._profiles.get(profileId)["columns"]["fields"]))
    return ret


def fieldButton(fieldId, op):
    ret = f'#fieldRows button[data-op="{op}"][data-column="{fieldId}"]'
    return ret


def driveFieldButtons(window, api, obs):
    # Issue #14: every button on a metadata field row, clicked as the user would.
    click(window, "#tabKeys")
    chooseEdited(window, "leftHand")
    click(window, "#btnCopyProfile")
    answerName(window, "Step 8 fields")
    profileId = api._editId
    first, second = map(lambda x: x["id"], api._profiles.get(profileId)["columns"]["fields"][:2])
    obs["s8FieldsBefore"] = fieldNames(api, profileId)
    click(window, fieldButton(first, "moveDown"))
    obs["s8AfterMoveDown"] = fieldNames(api, profileId)
    click(window, fieldButton(first, "moveUp"))
    obs["s8AfterMoveUp"] = fieldNames(api, profileId)
    click(window, fieldButton(first, "editColumn"))
    waitFor(window, "!document.getElementById('fieldBackdrop').hidden")
    obs["s8EditForm"] = js(window, "document.getElementById('fieldName').value")
    click(window, "#btnFieldCancel")
    waitFor(window, "document.getElementById('fieldBackdrop').hidden")
    click(window, fieldButton(first, "renameColumn"))
    answerName(window, "Animal")
    waitFor(window, "!document.getElementById('modalBackdrop').hidden && document.querySelector('#modalButtons [data-choice=\"rename\"]') !== null")
    clickChoice(window, "rename")
    settle(window)
    waitFor(window, "document.getElementById('modalBackdrop').hidden")
    obs["s8AfterRename"] = fieldNames(api, profileId)
    click(window, fieldButton(second, "removeColumn"))
    openModal(window, "")
    clickChoice(window, "remove")
    settle(window)
    waitFor(window, "document.getElementById('modalBackdrop').hidden")
    obs["s8AfterRemove"] = fieldNames(api, profileId)
    click(window, "#tabCounting")


def driveCloseOverADialog(window, api, obs):
    # Issue #1: a close request replaces whatever dialog is open, and the dialog it replaces is answered as Cancel.
    click(window, "#tabCounting")
    settle(window)
    click(window, "#btnSaveAs")
    waitFor(window, "counterApp.modal !== null")
    obs["s8FirstDialog"] = js(window, "document.getElementById('modalTitle').textContent")
    js(window, "void counterApp.confirmClose('notSaved')")
    waitFor(window, "document.getElementById('modalTitle').textContent !== " + json.dumps(obs["s8FirstDialog"]))
    obs["s8CloseDialog"] = js(window, "document.getElementById('modalTitle').textContent")
    obs["s8CloseChoices"] = modalChoices(window)
    clickChoice(window, "cancel")
    settle(window)
    obs["s8DialogsLeft"] = js(window, "counterApp.modal === null && document.getElementById('modalBackdrop').hidden")
    obs["s8SaveAsAfterCancel"] = api._session.filePath


def dismissNotices(window):
    for _ in range(3):
        time.sleep(0.3)
        if js(window, "counterApp.modal === null"):
            return
        clickChoice(window, "ok")
        settle(window)


def driveOutsideChange(window, api, obs):
    # Issue #9: a save never writes over a change made outside Counter; the user chooses.
    messages = ut.loadStrings()["messages"]
    api.__dict__.pop("_askSavePath", None)
    click(window, "#btnNew")
    chooseFormat(window, "New file", "csv", False)
    countingId = api._activeProfile()["columns"]["counting"][0]["id"]

    def conflict(path):
        # A real change of content: since #41 a new time alone isn't one. The last row's target goes up by one.
        api.count(countingId)
        lines = path.read_bytes().split(b"\r\n")
        last = max(filter(lambda x: lines[x], range(len(lines))))
        head, target = lines[last].rsplit(b",", 1)
        lines[last] = head + b"," + str(int(target) + 1).encode("ascii")
        path.write_bytes(b"\r\n".join(lines))
        click(window, "#btnSave")
        openModal(window, messages["outsideConflictTitle"].format(file=path.name))

    path = Path(api._session.filePath)
    enterValue(window, f"field-{fieldIdOf(api, 'Slide')}", "S-8")
    api.count(countingId)
    api.finishRecord()
    conflict(path)
    obs["s8OutsideChoices"] = modalChoices(window)
    obs["s8OutsideBanner"] = (visible(window, "saveBanner"), visible(window, "saveBannerAction"))
    other = path.with_name("outside-mine.csv")
    before = path.read_bytes()
    api._askSavePath = lambda fileFormat: other
    clickChoice(window, "saveAs")
    settle(window)
    waitFor(window, "document.getElementById('modalBackdrop').hidden")
    obs["s8OutsideSaveAs"] = (api._session.filePath == str(other), path.read_bytes() == before, other.exists())
    api.__dict__.pop("_askSavePath", None)

    conflict(other)
    clickChoice(window, "reload")
    openModal(window, messages["reloadTitle"].format(file=other.name))
    obs["s8ReloadConfirm"] = modalChoices(window)
    clickChoice(window, "reload")
    settle(window)
    dismissNotices(window)
    obs["s8AfterReload"] = (api._session.filePath == str(other), api._saveError is None)

    conflict(other)
    clickChoice(window, "overwrite")
    openModal(window, messages["overwriteTitle"])
    clickChoice(window, "overwrite")
    settle(window)
    obs["s8AfterOverwrite"] = (api._saveError is None, len(md.readMeta(md.metaPathFor(other))["outsideChanges"]) >= 1)
    dismissNotices(window)
    obs["s8ModeAfterOutside"] = js(window, "document.getElementById('mode').className")
    if "paused" in obs["s8ModeAfterOutside"]:
        click(window, "#btnPause")
    # The New above started a file whose required Slide is empty, as a user's would be: fill it in again.
    enterValue(window, f"field-{fieldIdOf(api, 'Slide')}", "S-8")


def driveStaleState(window, api, obs):
    # Issue #39: a state older than the one shown is ignored.
    columnId = api._activeProfile()["columns"]["counting"][0]["id"]
    before = tileCount(window, columnId)
    js(window, f"counterApp.update(Object.assign({{}}, counterApp.state, {{seq: 1, current: Object.assign({{}}, counterApp.state.current, {{counts: Object.assign({{}}, counterApp.state.current.counts, {{{json.dumps(columnId)}: 999}})}})}}))")
    obs["s8StaleIgnored"] = (before, tileCount(window, columnId))


def driveSavingChip(window, api, obs):
    # #32: a save that takes a moment shows "Saving..."; the start and end signals may arrive in either order.
    js(window, "counterApp.saving(9001, true)")
    obs["s8ChipAtOnce"] = text(window, "#saveStatus")
    time.sleep(0.6)
    obs["s8ChipWhileSaving"] = text(window, "#saveStatus")
    js(window, "counterApp.saving(9001, false)")
    obs["s8ChipAfter"] = text(window, "#saveStatus")
    js(window, "counterApp.saving(9002, false)")
    js(window, "counterApp.saving(9002, true)")
    time.sleep(0.6)
    obs["s8ChipEndFirst"] = text(window, "#saveStatus")


def driveFinishFirst(window, api, obs):
    # #2, #8 (D8.1): a mid-record change that starts a session offers to finish the record first.
    columnId = api._activeProfile()["columns"]["counting"][0]["id"]
    api.count(columnId)
    rows = len(api._session.records)
    enterValue(window, "operator", "Dummy Operator Two")
    openModal(window, ut.loadStrings()["messages"]["finishFirstTitle"])
    obs["s8FinishFirstChoices"] = modalChoices(window)
    clickChoice(window, "finish")
    settle(window)
    waitFor(window, "counterApp.modal === null")
    settle(window)
    obs["s8FinishFirst"] = (len(api._session.records) - rows, api._session.counted(), api._settings["operator"])


def driveColumnResize(window, api, obs):
    # #13: drag a header border to resize, double-click it to fit; widths are kept per profile and column.
    click(window, "#tabCounting")
    column = api._activeProfile()["columns"]["counting"][0]
    index = js(window, f"Array.from(document.querySelectorAll('#headRow th')).findIndex(th => th.firstChild.textContent === {json.dumps(column['name'])})") + 1
    handle = f"#headRow th:nth-child({index}) .col-resize"
    before = js(window, f"document.querySelector('#headRow th:nth-child({index})').getBoundingClientRect().width")
    js(window, f"(() => {{ const h = document.querySelector('{handle}'); const x = h.getBoundingClientRect().left; h.dispatchEvent(new MouseEvent('mousedown', {{bubbles: true, button: 0, clientX: x}})); document.dispatchEvent(new MouseEvent('mousemove', {{bubbles: true, clientX: x + 60}})); document.dispatchEvent(new MouseEvent('mouseup', {{bubbles: true, clientX: x + 60}})); }})()")
    settle(window)
    after = js(window, f"document.querySelector('#headRow th:nth-child({index})').getBoundingClientRect().width")
    saved = api._columnWidths().get(column["id"])
    obs["s8Resize"] = (round(after - before), saved, js(window, f"document.querySelector('{handle}').tabIndex"))
    js(window, f"document.querySelector('{handle}').dispatchEvent(new MouseEvent('dblclick', {{bubbles: true}}))")
    settle(window)
    fitted = api._columnWidths().get(column["id"])
    obs["s8Fit"] = (fitted, fitted is not None and fitted < saved)


def driveRecordsKeyboard(window, api, obs):
    # #11: while paused, the arrow keys move through the records, and F2 or Enter opens the correction form.
    click(window, "#tabCounting")
    if "paused" not in js(window, "document.getElementById('mode').className"):
        press(window, "Escape")
    selected = "(() => { const c = document.querySelector('#recordRows td.selected'); return c ? [Array.from(c.parentElement.parentElement.children).indexOf(c.parentElement), Array.from(c.parentElement.children).indexOf(c)] : null; })()"
    press(window, "ArrowDown")
    first = js(window, selected)
    press(window, "ArrowRight")
    moved = js(window, selected)
    press(window, "KeyA")
    afterCountingKey = js(window, selected)
    press(window, "F2")
    waitFor(window, "counterApp.modal !== null")
    obs["s8RecordsKeyboard"] = (first, moved, afterCountingKey, text(window, "#modalTitle"))
    clickChoice(window, "cancel")
    settle(window)
    press(window, "Escape")


def driveChoiceByKeyboard(window, api, obs):
    # #36: a choice changed from the keyboard waits for Enter or for focus to leave; Escape puts it back.
    click(window, "#tabCounting")
    if "paused" in js(window, "document.getElementById('mode').className"):
        press(window, "Escape")
    api.clearCounts()
    settle(window)
    element = f"field-{fieldIdOf(api, 'Stain')}"
    before = api._session.sessionValues().get("Stain")
    other = "Nigrosin" if before != "Nigrosin" else "Eosin"
    change = f"(() => {{ const s = document.getElementById('{element}'); s.value = {json.dumps(other)}; s.dispatchEvent(new Event('change')); }})()"
    js(window, f"document.getElementById('{element}').focus()")
    press(window, "KeyN")
    js(window, change)
    settle(window)
    waiting = (api._session.sessionValues().get("Stain"), js(window, f"document.getElementById('{element}').value"))
    press(window, "Escape")
    settle(window)
    reverted = (api._session.sessionValues().get("Stain"), js(window, f"document.getElementById('{element}').value"))
    js(window, f"document.getElementById('{element}').focus()")
    press(window, "KeyN")
    js(window, change)
    press(window, "Enter")
    settle(window)
    committed = api._session.sessionValues().get("Stain")
    obs["s8ChoiceByKeyboard"] = (before, other, waiting, reverted, committed)


def driveDrop(window, api, obs):
    # #33: the page never lets the browser replace it with a dropped file.
    prevented = "(() => { const e = new DragEvent('{kind}', {bubbles: true, cancelable: true, dataTransfer: new DataTransfer()}); document.body.dispatchEvent(e); return e.defaultPrevented; })()"
    obs["s8DropPrevented"] = (js(window, prevented.replace("{kind}", "dragover")), js(window, prevented.replace("{kind}", "drop")), js(window, "typeof counterApp.openDropped"))


def driveEditingBanner(window, api, obs):
    # #19: the tab says which profile it edits, in a header that stays in view, and says plainly when it isn't the one in use.
    click(window, "#tabKeys")
    active = api._activeProfile()
    other = "leftHand" if active["id"] != "leftHand" else "twoHanded"
    chooseEdited(window, other)
    otherName = api._profiles.get(other)["name"]
    banner = (visible(window, "editingBanner"), text(window, "#editingBannerText"), text(window, "#btnUseEdited"), text(window, "#btnEditActive"))
    header = (text(window, "#editingName"), js(window, "getComputedStyle(document.getElementById('editingHeader')).position"))
    click(window, "#btnEditActive")
    settle(window)
    afterEditActive = (api._editId == active["id"], visible(window, "editingBanner"))
    obs["s8EditingBanner"] = (active["name"], otherName, banner, header, afterEditActive)
    click(window, "#tabCounting")


def driveStepEight(window, api, csvPath, obs):
    driveFieldButtons(window, api, obs)
    driveCloseOverADialog(window, api, obs)
    driveOutsideChange(window, api, obs)
    driveStaleState(window, api, obs)
    driveSavingChip(window, api, obs)
    driveFinishFirst(window, api, obs)
    driveColumnResize(window, api, obs)
    driveRecordsKeyboard(window, api, obs)
    driveChoiceByKeyboard(window, api, obs)
    driveDrop(window, api, obs)
    driveEditingBanner(window, api, obs)


def closeLikeUser(window):
    from System import Action

    window.native.Invoke(Action(window.native.Close))


def drive(window, api, csvPath, obs):
    try:
        session = api._session
        waitFor(window, "window.counterApp !== undefined && counterApp.ready")
        obs["soundOn"] = js(window, "counterApp.soundOn")
        obs["httpServer"] = mn.webview.http.global_server
        obs["acceleratorKeys"] = acceleratorKeysEnabled(window)
        obs["mode"] = js(window, "document.getElementById('mode').className")

        press(window, "KeyA")
        press(window, "KeyA", shift=True)
        obs["countedLetter"] = press(window, "KeyS")
        obs["afterThree"] = dict(session.current)
        obs["tileNormal"] = tileCount(window, "normal")
        obs["pctText"] = text(window, '.stat[data-column="pctNormal"] strong')
        obs["currentRowCells"] = js(window, "Array.from(document.querySelectorAll('#recordRows tr.current td')).map(c => c.textContent)")

        press(window, "KeyD")
        press(window, "KeyD", repeat=True)
        press(window, "KeyD", repeat=True)
        obs["afterRepeat"] = session.current["Abnormal Head"]

        obs["ctrlLetterPrevented"] = press(window, "KeyF", ctrl=True)
        obs["afterCtrlLetter"] = session.current["DMR"]

        press(window, "Escape")
        obs["pausedMode"] = js(window, "document.getElementById('mode').className")
        press(window, "KeyF")
        obs["whilePaused"] = session.current["DMR"]
        js(window, "document.getElementById('btnPause').click()")
        obs["resumedMode"] = js(window, "document.getElementById('mode').className")
        press(window, "KeyF")
        obs["afterResume"] = session.current["DMR"]

        press(window, "KeyZ", ctrl=True)
        obs["afterUndo"] = session.current["DMR"]
        press(window, "KeyZ", ctrl=True, shift=True)
        obs["afterRedo"] = session.current["DMR"]
        js(window, "document.getElementById('btnUndo').click()")
        settle(window)
        obs["afterUndoButton"] = session.current["DMR"]

        typeInto(window, "field-animalId", "Dummy-01")
        obs["typingMode"] = js(window, "document.getElementById('mode').className")
        press(window, "KeyG")
        obs["whileTyping"] = session.current["Distal"]
        press(window, "Enter")
        obs["recordsAfterAnimal"] = len(session.records)
        obs["currentAfterAnimal"] = (session.current["AnimalID"], session.current["Run #"], session.counted())
        obs["finishedAnimal"] = (cl.cellText(session.records.iloc[0]["AnimalID"]), int(session.records.iloc[0]["Total"]))
        obs["tableRows"] = js(window, "document.querySelectorAll('#recordRows tr').length")

        typeInto(window, "target", "3")
        press(window, "Enter")
        obs["target"] = session.target
        press(window, "KeyE")
        press(window, "KeyE")
        obs["alertsBefore"] = js(window, "counterApp.targetAlerts")
        press(window, "KeyR")
        obs["alertsAtTarget"] = js(window, "counterApp.targetAlerts")
        obs["reachedClass"] = js(window, "document.querySelector('.panel.current').classList.contains('reached')")
        obs["badgeVisible"] = js(window, "getComputedStyle(document.getElementById('targetBadge')).visibility")
        press(window, "KeyR")
        obs["alertsAfter"] = js(window, "counterApp.targetAlerts")

        press(window, "Space", ctrl=True)
        obs["recordsAfterFinish"] = len(session.records)
        obs["runAfterFinish"] = session.current["Run #"]

        press(window, "KeyV")
        press(window, "Backspace", ctrl=True, shift=True)
        obs["modalOpen"] = js(window, "!document.getElementById('modalBackdrop').hidden")
        press(window, "KeyV")
        obs["countWhileModal"] = session.current["Tail Defect"]
        press(window, "Escape")
        obs["afterCancelClear"] = session.current["Tail Defect"]
        press(window, "Backspace", ctrl=True, shift=True)
        js(window, "document.querySelector('#modalButtons [data-choice=\"clear\"]').click()")
        settle(window)
        obs["afterClear"] = session.counted()

        obs["shortcutsPrevented"] = list(map(lambda x: press(window, x[0], ctrl=x[1], shift=x[2]), BROWSER_SHORTCUTS))

        session.filePath = str(csvPath)
        press(window, "KeyA")
        press(window, "KeyS", ctrl=True)
        obs["savedRows"] = len(df.readCsv(csvPath, LAYOUT))
        obs["dirtyAfterSave"] = session.dirty

        press(window, "KeyT")
        obs["closeWithFileAllowed"] = api._onClosing()
        api._closeApproved = False
        obs["savedOnClose"] = df.readCsv(csvPath, LAYOUT)

        driveBanner(window, api, csvPath, obs)
        driveZoom(window, obs)
        driveFileCheck(window, api, csvPath.with_name("dirty.csv"), obs)
        driveTargetChoice(window, api, obs)
        handler = ErrorCollector()
        logging.getLogger().addHandler(handler)
        try:
            drivePageError(window, obs, handler)
        finally:
            logging.getLogger().removeHandler(handler)
        errorsBefore = js(window, "counterApp.errorsShown")
        driveStepThree(window, api, obs)
        obs["stepThreePageErrors"] = (js(window, "counterApp.errorsShown") - errorsBefore, text(window, "#errorBannerText"))
        driveStepFour(window, api, obs)
        obs["stepFourPageErrors"] = (js(window, "counterApp.errorsShown") - errorsBefore, text(window, "#errorBannerText"))
        driveStepFive(window, api, csvPath, obs)
        obs["stepFivePageErrors"] = (js(window, "counterApp.errorsShown") - errorsBefore, text(window, "#errorBannerText"))
        driveStepSix(window, api, csvPath, obs)
        obs["stepSixPageErrors"] = (js(window, "counterApp.errorsShown") - errorsBefore, text(window, "#errorBannerText"))
        driveStepSeven(window, api, csvPath, obs)
        obs["stepSevenPageErrors"] = (js(window, "counterApp.errorsShown") - errorsBefore, text(window, "#errorBannerText"))
        driveStepEight(window, api, csvPath, obs)
        obs["stepEightPageErrors"] = (js(window, "counterApp.errorsShown") - errorsBefore, text(window, "#errorBannerText"))
        driveStepNine(window, api, obs)
        obs["stepNinePageErrors"] = (js(window, "counterApp.errorsShown") - errorsBefore, text(window, "#errorBannerText"))
        driveStepTen(window, api, obs)
        obs["stepTenPageErrors"] = (js(window, "counterApp.errorsShown") - errorsBefore, text(window, "#errorBannerText"))
        driveUploadToLims(window, api, obs)
        obs["uploadPageErrors"] = (js(window, "counterApp.errorsShown") - errorsBefore, text(window, "#errorBannerText"))
        obs["tonesPlayed"] = js(window, "counterApp.tonesPlayed")

        api._session.filePath = None
        press(window, "KeyA")
        closeLikeUser(window)
        waitFor(window, "!document.getElementById('modalBackdrop').hidden")
        obs["closeAsked"] = js(window, "document.getElementById('modalTitle').textContent")
        obs["closeChoices"] = js(window, "Array.from(document.querySelectorAll('#modalButtons button')).map(b => b.dataset.choice)")
        js(window, "document.querySelector('#modalButtons [data-choice=\"dontSave\"]').click()")
        obs["closedAfterDontSave"] = window.events.closed.wait(WAIT_SECONDS)
    except Exception as e:
        logging.exception("window test driver failed")
        obs["error"] = repr(e)
    finally:
        window.destroy()


def setUpModule():
    if windowTestsEnabled():
        ut.setUpLogging()
        logging.info("TestWindow: opening one Counter window; the test drives it with in-page events and closes it. Sounds are off. Its data folder is temporary.")


@unittest.skipUnless(windowTestsEnabled(), f"opens a window; set {tu.WINDOW_TESTS_VAR}=1 to run")
class TestCounterWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tempDir = tempfile.TemporaryDirectory()
        cls.csvPath = Path(cls.tempDir.name) / "dummy.csv"
        dataDir = tu.newDataDir()
        # The Quick start would open at start (S9.10). TestQuickStart starts Counter for it; here it stays out of the way.
        st.saveUserSettings(dataDir, {"quickStartAtStart": False})
        cls.api = mn.Api(soundOn=False, dataDir=dataDir, retrySeconds=RETRY_SECONDS)
        # New asks where to save (#16). The native Save dialog can't be driven from the page, so the test answers it.
        cls.api._chooseSavePath = functools.partial(ah.newFilePath, Path(cls.tempDir.name) / "new-files")
        cls.obs = {}
        window = mn.createWindow(cls.api)
        mn.webview.start(drive, (window, cls.api, cls.csvPath, cls.obs))

    @classmethod
    def tearDownClass(cls):
        cls.tempDir.cleanup()

    def setUp(self):
        self.assertNotIn("error", self.obs)

    def testSoundOffAndNothingPlayed(self):
        self.assertFalse(self.obs["soundOn"])
        self.assertEqual(self.obs["tonesPlayed"], 0)

    def testNoServerAndNoBrowserShortcuts(self):
        self.assertIsNone(self.obs["httpServer"])
        self.assertFalse(self.obs["acceleratorKeys"])
        self.assertEqual(self.obs["shortcutsPrevented"], [True] * len(BROWSER_SHORTCUTS))

    def testKeysCountByPositionIgnoringShift(self):
        self.assertIn("counting", self.obs["mode"])
        self.assertTrue(self.obs["countedLetter"])
        current = self.obs["afterThree"]
        self.assertEqual((current["Normal"], current["Free Head"], current["Total"], current["Pct Normal"]), (2, 1, "3", "66.67"))
        self.assertEqual(self.obs["tileNormal"], "2")
        self.assertEqual(self.obs["pctText"], "66.67")
        self.assertEqual(self.obs["currentRowCells"][5:7], ["2", "1"])
        self.assertEqual(self.obs["currentRowCells"][-3:], ["3", "66.67", "100"])

    def testHeldKeyCountsOnce(self):
        self.assertEqual(self.obs["afterRepeat"], 1)

    def testCtrlLetterDoesNotCount(self):
        self.assertTrue(self.obs["ctrlLetterPrevented"])
        self.assertEqual(self.obs["afterCtrlLetter"], 0)

    def testPauseAndResume(self):
        self.assertIn("paused", self.obs["pausedMode"])
        self.assertEqual(self.obs["whilePaused"], 0)
        self.assertIn("counting", self.obs["resumedMode"])
        self.assertEqual(self.obs["afterResume"], 1)

    def testUndoRedo(self):
        self.assertEqual((self.obs["afterUndo"], self.obs["afterRedo"], self.obs["afterUndoButton"]), (0, 1, 0))

    def testTypingPausesAndAnimalIdStartsNewRecord(self):
        self.assertIn("typing", self.obs["typingMode"])
        self.assertEqual(self.obs["whileTyping"], 0)
        self.assertEqual(self.obs["recordsAfterAnimal"], 1)
        self.assertEqual(self.obs["finishedAnimal"], ("", 4))
        self.assertEqual(self.obs["currentAfterAnimal"], ("Dummy-01", 1, 0))
        self.assertEqual(self.obs["tableRows"], 2)

    def testTargetAlertOnce(self):
        self.assertEqual(self.obs["target"], 3)
        self.assertEqual((self.obs["alertsBefore"], self.obs["alertsAtTarget"], self.obs["alertsAfter"]), (0, 1, 1))
        self.assertTrue(self.obs["reachedClass"])
        self.assertEqual(self.obs["badgeVisible"], "visible")

    def testFinishRecord(self):
        self.assertEqual(self.obs["recordsAfterFinish"], 2)
        self.assertEqual(self.obs["runAfterFinish"], 2)

    def testClearAsksFirst(self):
        self.assertTrue(self.obs["modalOpen"])
        self.assertEqual(self.obs["countWhileModal"], 1)
        self.assertEqual(self.obs["afterCancelClear"], 1)
        self.assertEqual(self.obs["afterClear"], 0)

    def testSaveAndSaveOnClose(self):
        self.assertEqual(self.obs["savedRows"], 3)
        self.assertFalse(self.obs["dirtyAfterSave"])
        self.assertTrue(self.obs["closeWithFileAllowed"])
        saved = self.obs["savedOnClose"]
        last = saved.iloc[-1]
        self.assertEqual(len(saved), 3)
        self.assertEqual((last["AnimalID"], int(last["Normal"]), int(last["Proximal"]), int(last["Target"])), ("Dummy-01", 1, 1, 3))

    def testNotSavedBanner(self):
        self.assertTrue(self.obs["bannerShown"])
        self.assertEqual(self.obs["bannerText"], ut.loadStrings()["messages"]["notSavedLocked"])
        self.assertEqual(self.obs["countedWhileLocked"], 1)
        self.assertTrue(self.obs["bannerStillShown"])
        self.assertEqual(self.obs["savedAfterRetry"], 4)
        self.assertFalse(self.obs["dirtyAfterRetry"])

    def testSaveStatusChip(self):
        strings = ut.loadStrings()["labels"]
        hidden, className, label = self.obs["chipSaved"]
        self.assertFalse(hidden)
        self.assertEqual(className, "save-status saved")
        self.assertRegex(label, r"^✓ Saved \d\d:\d\d:\d\d$")
        self.assertEqual(self.obs["chipPending"], [False, "save-status pending", strings["notSavedYet"]])
        self.assertEqual(self.obs["chipFailed"], [False, "save-status failed", strings["saveFailed"]])
        self.assertEqual(self.obs["chipAfterRetry"][1], "save-status saved")

    def testZoom(self):
        self.assertEqual(self.obs["zoomStart"], 1.0)
        self.assertTrue(self.obs["wheelPrevented"])
        self.assertEqual(self.obs["zoomIn"], (1.2, 1.2, "120%", True))
        self.assertEqual(self.obs["plainWheel"], 1.2)
        self.assertEqual(self.obs["zoomMax"], 2.0)
        self.assertEqual(self.obs["zoomMin"], 0.5)
        self.assertEqual(self.obs["zoomReset"], (1.0, False))
        self.assertEqual(self.obs["zoomButtonReset"], 1.0)

    def testFileCheckList(self):
        self.assertEqual(self.obs["checkTitle"], "dirty.csv has invisible content")
        self.assertIn("row 1, AnimalID — trailing space: AnimalID·", self.obs["checkItems"])
        self.assertIn("row 2, AnimalID — trailing space: Bull·12·", self.obs["checkItems"])
        self.assertIn("row 5, AnimalID — zero-width character, leading non-breaking space, doubled or unusual spaces inside the text: °Ram⟨U+200B⟩··7", self.obs["checkItems"])
        self.assertIn("row 4 — blank row: ,,,,,,,,,,,,,,,,,", self.obs["checkItems"])
        self.assertIn("row 1, (no name) — column with no name", self.obs["checkItems"])
        self.assertEqual(self.obs["checkChoices"], ["cancel", "cleanUp"])
        self.assertEqual(self.obs["checkNotOpened"], "dummy.csv")
        self.assertTrue(self.obs["unchangedAfterCancel"])

    def testCleanUpAsksFirst(self):
        self.assertEqual(self.obs["confirmTitle"], "Clean up dirty.csv?")
        self.assertIn("row 1, Normal", self.obs["confirmBody"])
        self.assertNotIn("Notes", self.obs["confirmBody"])
        self.assertEqual(self.obs["cleanUpNotice"], "dirty.csv has different columns")
        self.assertTrue(self.obs["unchangedBeforeConfirm"])
        self.assertEqual(self.obs["openedAfterCleanUp"], "dirty.csv")
        self.assertEqual(self.obs["problemsAfterCleanUp"], 0)

    def testLoweringTargetAsks(self):
        self.assertEqual(self.obs["targetChoices"], ["cancel", "current", "new"])
        self.assertEqual(self.obs["targetNewOnly"], (2, 3, "2"))
        self.assertEqual(self.obs["sameTargetAsksAgain"], ["cancel", "current", "new"])
        self.assertEqual(self.obs["targetChoiceAlerts"], 1)
        self.assertEqual(self.obs["targetChoiceCurrent"], 2)

    def testPageErrorShownAndLogged(self):
        self.assertIn("dummy page error", self.obs["pageErrorText"])
        self.assertIn("log", self.obs["pageErrorText"])
        self.assertTrue(self.obs["pageErrorDismissed"])
        self.assertTrue(any(map(lambda x: "dummy page error" in x, self.obs["pageErrorLogged"])))

    def testNoPageErrorsInStepThree(self):
        self.assertEqual(self.obs["stepThreePageErrors"][0], 0, self.obs["stepThreePageErrors"][1])

    def testProfileSwitcher(self):
        strings = ut.loadStrings()
        self.assertTrue(self.obs["switchKeyPrevented"])
        self.assertTrue(self.obs["listOpen"][0])
        self.assertIn("paused", self.obs["listOpen"][1])
        self.assertEqual(self.obs["listItems"], ["Left hand (example)", "Right hand (example)", "Two-handed (example)"])
        self.assertEqual(self.obs["countWhileListOpen"], 0)
        self.assertEqual(self.obs["escClosesList"], (False, "leftHand"))
        self.assertEqual(self.obs["blockedTitle"], strings["messages"]["finishFirstTitle"])
        self.assertEqual(self.obs["blockedProfile"], "leftHand")
        self.assertEqual(self.obs["switchedTo"], ("rightHand", "Right hand", "J"))
        self.assertEqual(self.obs["rightHandCounts"], 1)
        self.assertEqual(self.obs["rightHandButtons"], ("Backspace", True, "Right Ctrl+S"))
        self.assertTrue(self.obs["leftCtrlSaveDirty"])
        self.assertFalse(self.obs["rightCtrlSaveDirty"])
        self.assertEqual(self.obs["enterFinished"], 0)
        self.assertEqual(self.obs["mouseSwitch"], ("leftHand", "A"))
        self.assertEqual(self.obs["backToLeftHand"], "leftHand")

    def testAssigningKeysInTheEditor(self):
        self.assertIn("paused", self.obs["keysTabMode"])
        self.assertEqual(self.obs["countOnKeysTab"], 0)
        self.assertEqual(self.obs["exampleLocked"], (True, True, True))
        self.assertEqual(self.obs["duplicateName"], ut.loadStrings()["messages"]["nameTaken"])
        self.assertEqual(self.obs["copied"], ("profile-1", "Dummy profile", False))
        self.assertTrue(self.obs["captureOpen"][0])
        self.assertIn("paused", self.obs["captureOpen"][1])
        self.assertEqual(self.obs["countWhileCapturing"], 0)
        self.assertIn("S is now used by Free Head. If you assign it here, it is taken away from Free Head.", self.obs["conflictNotes"])
        self.assertEqual(self.obs["assignedNormal"], ([{"code": "KeyQ"}], "Q now: Normal."))
        self.assertIn("count", self.obs["pictureQ"][0])
        self.assertEqual(self.obs["pictureQ"][1], "Normal")
        self.assertEqual(self.obs["sideChoice"], "Only Right Ctrl, not the other one")
        self.assertTrue(any(map(lambda x: "outside the profile's hand" in x, self.obs["sideWarning"])))
        self.assertEqual(self.obs["windowsChord"], (["Alt+Tab belongs to Windows and can't be used."], True))
        self.assertEqual(self.obs["modifierAloneIgnored"], "Alt+Tab")
        self.assertTrue(self.obs["escCaptured"])
        # From step 9 the example profiles, and so this copy, give Help F1 (S9.4).
        self.assertEqual(self.obs["helpKeysAfterCancel"], [{"code": "F1"}])
        self.assertEqual(self.obs["tailCoilKeys"], [{"code": "KeyR"}, {"code": "BracketLeft"}])
        self.assertEqual(self.obs["afterRemove"], [{"code": "BracketLeft"}])

    def testCountingWithAChangedKeyMap(self):
        self.assertIn("counting", self.obs["countingTabMode"])
        self.assertEqual(self.obs["changedMapCounts"], (2, 1))
        self.assertTrue(self.obs["leftCtrlKDirty"])
        self.assertFalse(self.obs["rightCtrlKDirty"])

    def testLabelsFromASimulatedLayout(self):
        self.assertEqual(self.obs["frenchLabels"], ("A", "^", "Ctrl+W", "A", "Q"))
        self.assertEqual(self.obs["germanLabels"], ("Q", "Ctrl+Y"))
        self.assertEqual(self.obs["usLabelsAgain"], "Q")

    def testInputMethodMessage(self):
        self.assertTrue(self.obs["imePrevented"])
        self.assertEqual(self.obs["imeBanner"], (True, ut.loadStrings()["messages"]["imeOn"]))
        self.assertEqual(self.obs["imeCounted"], 0)
        self.assertEqual(self.obs["imeAfter"], (False, 1))

    def testUploadToLimsIsUnderConstruction(self):
        label, title, body, choices = self.obs["uploadDialog"]
        self.assertEqual((label, title, choices), ("Upload to LIMS…", "Upload to LIMS", ["ok"]))
        self.assertIn("Under construction", body)
        self.assertEqual(self.obs["uploadHelp"], "upload-to-lims")
        self.assertEqual(self.obs["uploadAfter"], (False, True))
        self.assertEqual(self.obs["uploadPageErrors"][0], 0, self.obs["uploadPageErrors"][1])

    def testHelpAtThePartYoureIn(self):
        # S9.1, S9.4: F1 and the Help button open at the tab's section, with its heading at the top.
        self.assertEqual(self.obs["s9HelpKey"], [{"code": "F1"}])
        self.assertEqual(self.obs["s9HelpCounting"], ("counting", True))
        self.assertEqual(self.obs["s9HelpButtonCounting"], ("counting", True))
        self.assertEqual(self.obs["s9HelpKeys"], ("changing-keys", True))
        self.assertIn("paused", self.obs["s9HelpMode"])
        self.assertEqual(self.obs["s9CountWhileHelp"], 0)
        self.assertEqual(self.obs["s9AfterClose"][0], True)
        self.assertIn("counting", self.obs["s9AfterClose"][1])

    def testHelpFromADialogKeepsIt(self):
        # S9.1, S9.5: the dialog's own section, and the dialog as it was, with what was typed and the focus where it was.
        self.assertEqual(self.obs["s9HelpFromDialog"], "choosing-copying-renaming-and-deleting-profiles")
        self.assertEqual(self.obs["s9DialogKept"], (True, "Dummy typed name", "modalInput", True))
        self.assertEqual(self.obs["s9HelpFromDialogButton"], "choosing-copying-renaming-and-deleting-profiles")
        self.assertEqual(self.obs["s9DialogKeptAfterButton"], (True, "Dummy typed name"))
        self.assertEqual(self.obs["s9DialogCancelled"], (True, False))
        self.assertTrue(self.obs["s9F1Captured"])
        self.assertEqual(self.obs["s9HelpFromCapture"], "assigning-a-key")
        self.assertEqual(self.obs["s9CaptureKept"], (True, "F1", True))

    def testHelpFromTheNotSavedBanner(self):
        self.assertEqual(self.obs["s9HelpFromBanner"], "the-not-saved-message")

    def testContentsFromTheKeyboard(self):
        # S9.6, S9.8, S9.12: Tab reaches the contents at the current entry; the arrows choose and Enter goes; the Quick start is the first entry.
        self.assertEqual(self.obs["s9TabToContents"], ("counting", "counting"))
        chosen, (current, atTop), focused = self.obs["s9ContentsEnter"]
        self.assertEqual(chosen, "counting-mode-pausing-and-resuming")
        self.assertEqual((current, atTop, focused), (chosen, True, chosen))
        self.assertEqual(self.obs["s9ContentsQuickStart"], ("quickStart", True, True, False))
        self.assertEqual(self.obs["s9Link"], "assigning-a-key")
        self.assertTrue(self.obs["s9KeyboardClosed"])

    def testSearchFromTheKeyboard(self):
        # S9.7: each match in its section, next and previous, words in tables, and a plain "no matches".
        self.assertEqual(self.obs["s9CtrlF"], "helpSearch")
        (hit, hits, status), section, guideShown = self.obs["s9SearchFirst"]
        self.assertGreater(hits, 2)
        self.assertEqual(hit, 0)
        self.assertTrue(guideShown)
        self.assertEqual(status, f"1 of {hits}, in {status.split(', in ')[1]}")
        self.assertEqual(self.obs["s9SearchNext"][0], 1)
        self.assertEqual(self.obs["s9SearchPrevious"][0], 0)
        self.assertEqual(self.obs["s9SearchWraps"][0], hits - 1)
        self.assertEqual(self.obs["s9SearchF3"][0], 0)
        self.assertTrue(self.obs["s9SearchInTable"])
        self.assertEqual(self.obs["s9SearchNone"], (-1, 0, "No matches for “zzqx nothing like this”."))
        self.assertEqual(self.obs["s9SearchCleared"], 0)
        self.assertEqual(self.obs["stepNinePageErrors"][0], 0, self.obs["stepNinePageErrors"][1])

    def testJournalThatCantBeWritten(self):
        # S10.20
        self.assertEqual(self.obs["s10Counted"], 2)
        self.assertIn("Counter can't write its recovery journal", self.obs["s10Banner"])
        self.assertIn("Save As", self.obs["s10Banner"])
        self.assertEqual(self.obs["s10Chip"][1], "save-status failed")
        self.assertEqual(self.obs["s10CloseTitle"], "Your latest counts would be lost")
        self.assertIn("they're lost", self.obs["s10CloseBody"])
        self.assertEqual(self.obs["s10CloseChoices"], ["cancel", "loseCounts", "save", "retryJournal"])
        self.assertTrue(self.obs["s10StillOpen"])
        self.assertEqual(self.obs["s10JournalBack"], (False, None))
        self.assertEqual(self.obs["stepTenPageErrors"][0], 0, self.obs["stepTenPageErrors"][1])

    def testHelp(self):
        self.assertTrue(self.obs["helpOpen"][0])
        self.assertIn("paused", self.obs["helpOpen"][1])
        title, sections, headers, items, strong = self.obs["helpContent"]
        self.assertEqual(title, "Counter User Guide")
        self.assertGreater(sections, 10)
        # Step 10 adds the table of where Counter keeps its files, with three headers.
        self.assertEqual(headers, 9)
        self.assertGreater(items, 50)
        self.assertGreater(strong, 50)
        self.assertEqual(self.obs["countWhileHelp"], 0)
        self.assertFalse(self.obs["helpClosed"][0])
        self.assertFalse(self.obs["helpClosed"][1])
        self.assertIn("counting", self.obs["helpClosed"][2])
        self.assertEqual(self.obs["helpBackToKeysTab"], ("keys", True, True))
        self.assertEqual(self.obs["helpBackToField"], "field-animalId")

    def testNoPageErrorsInStepFour(self):
        self.assertEqual(self.obs["stepFourPageErrors"][0], 0, self.obs["stepFourPageErrors"][1])

    def testAddingACountingColumnAndCountingIntoIt(self):
        self.assertEqual(self.obs["s4Profile"], "profile-1")
        self.assertEqual(self.obs["s4AddedToast"], "Added the column Vacuole. Give it a key to count it.")
        self.assertIn("can't be counted", self.obs["s4NoKeyNote"])
        self.assertEqual(self.obs["s4HeaderAfterAdd"][14], "Vacuole")
        self.assertTrue(all(map(lambda x: x is None, self.obs["s4FileEmpty"])))
        self.assertEqual(self.obs["s4VacuoleTile"], ("2", "B"))
        self.assertEqual(self.obs["s4TotalLive"], "2")
        self.assertIn("—", self.obs["s4EmptyCells"])

    def testAddingASumAndARatioUpdatesLive(self):
        self.assertIn("paused", self.obs["s4CalcMode"])
        self.assertTrue(self.obs["s4ChosenMode"])
        self.assertEqual(self.obs["s4CountWhileCalc"], 0)
        self.assertEqual(self.obs["s4RatioNameTaken"], (True, "The profile already has a column called Pct Normal."))
        self.assertEqual(self.obs["s4CalcRows"], ["Sum of all counting columns", "Normal ÷ Total as a percentage, 2 decimal places", "Sum of Free Head, Abnormal Head", "Heads ÷ Total as a percentage, 1 decimal place"])
        self.assertEqual(self.obs["s4StatsBefore"], ("0", "—"))
        self.assertEqual(self.obs["s4StatsAfterOne"], ("1", "100.0", "1"))
        self.assertEqual(self.obs["s4StatsAfterThree"], ("2", "66.7"))
        self.assertEqual(self.obs["s4StatsAfterUndo"], ("1", "50.0"))
        self.assertEqual(self.obs["s4CurrentRowCells"], ["2", "50.00", "1", "50.0"])

    def testRenameColumn(self):
        self.assertIn("renamed in dirty.csv too", self.obs["s4RenameBody"])
        self.assertIn("Total, Pct Normal", self.obs["s4RenameBody"])
        self.assertIn("DMR cells", self.obs["s4RenamedHeader"])
        self.assertNotIn("DMR", self.obs["s4RenamedHeader"])
        self.assertIn("DMR cells", self.obs["s4RenamedFile"])

    def testRemovedColumnIsGreyed(self):
        self.assertIn("dirty.csv keeps Proximal", self.obs["s4RemoveBody"])
        self.assertIn("Total", self.obs["s4RemoveBody"])
        self.assertEqual(self.obs["s4GreyedHeader"], [["Proximal", "greyed left"]])
        self.assertTrue(all(map(lambda x: "greyed" in x, self.obs["s4GreyedCells"])))
        self.assertTrue(self.obs["s4ProximalTile"])
        self.assertEqual(self.obs["s4RowsKept"][0] + 2, self.obs["s4RowsKept"][1])

    def testTilesWithManyColumns(self):
        for key in ["s4ManyTiles", "s4ManyTilesSmall", "s4ManyTilesZoomed"]:
            count, narrowest, narrowestLabel, inside, noSideScroll, tilesScroll, tableHeight = self.obs[key]
            self.assertEqual(count, 35, key)
            self.assertGreaterEqual(narrowest, 110, key)
            self.assertGreater(narrowestLabel, 20, key)
            self.assertTrue(inside, key)
            self.assertTrue(noSideScroll, key)
            self.assertGreater(tableHeight, 100, key)
        self.assertTrue(self.obs["s4ManyTilesZoomed"][5])

    def testSwitchingToAProfileWithOtherColumns(self):
        self.assertEqual(self.obs["s4SwitchChoices"], ["cancel", "useHere", "newFile"])
        notice = self.obs["s4SwitchNotice"]
        self.assertTrue(notice[0].startswith("Columns your profile doesn't have"))
        self.assertIn("Vacuole", notice[0])
        self.assertIn("Extra 26", notice[0])
        self.assertIn("DMR", notice[1])
        self.assertEqual(self.obs["s4BackToLeftHand"][0], "leftHand")

    def testNoPageErrorsInStepFive(self):
        self.assertEqual(self.obs["stepFivePageErrors"][0], 0, self.obs["stepFivePageErrors"][1])

    def testAddingAFieldOfEachLevelAndFillingIt(self):
        self.assertTrue(self.obs["s5Profile"])
        self.assertEqual(self.obs["s5FieldRows"], ["AnimalID", "Run #", "Slide", "Stain", "Lab"])
        self.assertEqual(self.obs["s5FieldWhat"][2:], ["Record · Text · typed in · required", "Session · Choice from a list · typed in · Eosin, Nigrosin", "File · Text · typed in"])
        boxes = dict(map(lambda x: (x[0], (x[1], x[2])), self.obs["s5Boxes"]))
        self.assertEqual(boxes["field-animalId"], ("recordFields", "INPUT"))
        self.assertEqual(boxes["field-runNumber"], ("recordFields", "OUTPUT"))
        slide, stain, lab = self.obs["s5FieldIds"]
        self.assertEqual((boxes[slide], boxes[stain], boxes[lab]), (("recordFields", "INPUT"), ("sessionFields", "SELECT"), ("fileFields", "INPUT")))
        self.assertIn("needed", self.obs["s5Needed"])
        self.assertEqual(self.obs["s5SessionValue"], (True, {"Stain": "Eosin"}, "Stain set to Eosin. A new session started."))
        self.assertEqual(self.obs["s5FileValue"], ({"Lab": "North"}, "Lab set to North for the whole file."))

    def testARequiredFieldStopsCountingAndFinishing(self):
        # D8.1 (#8), replacing D5.8: counting goes ahead while Slide is empty; finishing is what waits for it.
        self.assertEqual(self.obs["s5RequiredCount"][0], 1)
        self.assertEqual(self.obs["s5CountAfterFilling"], 2)
        self.assertEqual(self.obs["s5RequiredFinish"], (0, "Fill in Slide first: required to finish the record."))
        self.assertEqual(self.obs["s5FinishedWithSlide"], (1, "S-2"))

    def testChangingTheOperatorStartsASession(self):
        self.assertEqual(self.obs["s5Operator"], (True, "Dummy Operator", "Operator: Dummy Operator. A new session started.", "Dummy Operator"))
        self.assertIn("starts a new session", self.obs["s5OperatorBlocked"][0])
        self.assertEqual(self.obs["s5OperatorBlocked"][1], "Dummy Operator")
        self.assertEqual(self.obs["s5OperatorBoxReverted"], "Dummy Operator")

    def testAHandEditAndItsMark(self):
        old = self.obs["s5OldNormal"]
        self.assertIn(f"is {old} now", self.obs["s5HandEditBody"])
        self.assertEqual(self.obs["s5HandEditConfirm"], (f"Change Normal from {old} to 7?", ["cancel", "record"]))
        self.assertEqual(self.obs["s5HandEdited"], (7, f"Normal corrected: {old} → 7.", True))
        className, cellText, title = self.obs["s5Mark"]
        self.assertIn("hand-edited", className)
        self.assertEqual(cellText, "7✎")
        self.assertEqual(title, f"Corrected by hand. The value before: {old}")
        self.assertEqual(self.obs["s5MarkInMeta"], "hand")
        self.assertEqual(self.obs["s5HandEditTotal"], ("Only counts and record fields of finished records can be corrected by hand.", True))

    def testTheMissingMetadataFileChoices(self):
        choices, body = self.obs["s5MissingChoices"]
        self.assertEqual(choices, ["cancel", "locate", "continue"])
        self.assertIn("step4.counter.json", body)
        self.assertEqual(self.obs["s5LocateCancelled"], "dirty.csv")
        self.assertEqual(self.obs["s5CancelKeptFile"], ("dirty.csv", False))
        self.assertTrue(any(map(lambda x: "SessionID, RecordID" in x, self.obs["s5ContinueNotice"])))
        self.assertEqual(self.obs["s5Continued"], ("step4.csv", True, ["SessionID", "RecordID", "Timestamp"]))
        self.assertEqual(self.obs["s5IdColumns"], ["SessionID", "RecordID"])

    def testNoPageErrorsInStepSix(self):
        self.assertEqual(self.obs["stepSixPageErrors"][0], 0, self.obs["stepSixPageErrors"][1])

    def testChoosingTheFormatInNew(self):
        self.assertEqual(self.obs["s6NewChoices"], (["xlsx", "csv"], "xlsx", False))
        self.assertTrue(self.obs["s6CheckForCsv"])
        self.assertEqual(self.obs["s6NewCsv"], ("csv", True, "CSV, protected", "new-1.csv"))
        self.assertFalse(self.obs["s6CheckForXlsx"])
        self.assertEqual(self.obs["s6NewXlsx"], ("xlsx", False, "Excel"))

    def testPickingAColumnColour(self):
        self.assertEqual(self.obs["s6Palette"], len(cl.PALETTE))
        self.assertIn("hex digits", self.obs["s6BadColour"])
        self.assertEqual(self.obs["s6SwatchFillsInput"], "#D4EDF4")
        self.assertEqual(self.obs["s6PickerFollowsSwatch"], (True, "#d4edf4"))
        self.assertEqual(self.obs["s6PickerFillsInput"], "#3A7BD5")
        self.assertEqual(self.obs["s6InputMovesPicker"], "#d4edf4")
        self.assertEqual(self.obs["s6ColourSaved"], "#D4EDF4")
        self.assertEqual(self.obs["s6ColourButton"], "rgb(212, 237, 244)")
        self.assertEqual(self.obs["s6Tile"], ("rgb(212, 237, 244)", "rgb(0, 0, 0)"))
        self.assertEqual(self.obs["s6Header"], "rgb(212, 237, 244)")
        self.assertEqual(self.obs["s6CurrentCell"], ("rgb(212, 237, 244)", "1"))

    def testTheCurrentRecordIsOutlinedNotFilled(self):
        self.assertIn("inset", self.obs["s6CurrentOutline"])
        self.assertEqual(self.obs["s6PlainCurrentCell"], "rgb(255, 255, 255)")

    def testTheBannerWithALockedWorkbook(self):
        self.assertEqual(self.obs["s6SavedBook"], (True, "locked.xlsx", True))
        shown, bannerText = self.obs["s6LockedBanner"]
        self.assertTrue(shown)
        self.assertIn("open in another program", bannerText)
        self.assertEqual(self.obs["s6SavedAfterRetry"], 2)

    def testNoPageErrorsInStepSeven(self):
        self.assertEqual(self.obs["stepSevenPageErrors"][0], 0, self.obs["stepSevenPageErrors"][1])

    def testIssuingChosenSections(self):
        title, boxes, sourceShown = self.obs["s7ExportDialog"]
        self.assertEqual(title, "Export Org QC")
        self.assertEqual(boxes, [["fields", True], ["counting", True], ["calculated", True], ["keyMap", True], ["settings", True]])
        self.assertFalse(sourceShown)
        self.assertTrue(self.obs["s7SourceShown"])
        body, lines = self.obs["s7Exported"]
        self.assertEqual(body, "Saved as Org QC.counterprofile.json.")
        self.assertEqual(lines, ["Metadata fields: issued by Central Lab QC as version 1", "Counting columns: issued by Central Lab QC as version 1", "Calculated columns: issued by Central Lab QC as version 1"])
        self.assertEqual(self.obs["s7File"], {"fields": 1, "counting": 1, "calculated": 1})

    def testImportingIntoANewProfile(self):
        self.assertEqual(self.obs["s7ImportRows"][1], "Counting columnsissued by Central Lab QC, version 1: read-only once imported")
        self.assertEqual(self.obs["s7NewParts"][:2], (True, False))
        self.assertIn("copied from Org QC", self.obs["s7NewParts"][2])
        self.assertIn("Tech QC", self.obs["s7Imported"])
        self.assertEqual(self.obs["s7TechIssued"], ["calculated", "counting", "fields"])
        self.assertTrue(self.obs["s7EditedAfterImport"])

    def testTheReadOnlyMarkInTheEditor(self):
        notes = dict(self.obs["s7Notes"])
        self.assertEqual(sorted(notes), ["calculated", "counting", "fields"])
        self.assertEqual(notes["counting"], "🔒 Read-only: Counting columns, issued by Central Lab QC, version 1.")
        self.assertEqual(self.obs["s7Locked"], [True, True, True, True, True, False, False])

    def testANewVersionsSummary(self):
        self.assertIn("newer than your version 1", self.obs["s7NewerRows"][1])
        self.assertEqual(self.obs["s7NewerDefault"], (True, True))
        self.assertIn("Counting columns from Central Lab QC: version 1 → 2, in Tech QC.", self.obs["s7Summary"])
        self.assertIn("– renamed: DMR → DMR cells", self.obs["s7Summary"])
        self.assertEqual(self.obs["s7Renamed"], "DMR cells")

    def testMakeAPersonalCopy(self):
        body, choices = self.obs["s7CopyAsk"]
        self.assertIn("no longer receive updates from Central Lab QC", body)
        self.assertEqual(choices, ["cancel", "copy"])
        self.assertEqual(self.obs["s7AfterCopy"], (["calculated", "fields"], False, False))

    def testCloseWithoutFileAsks(self):
        self.assertEqual(self.obs["closeAsked"], "Save your counts?")
        self.assertEqual(self.obs["closeChoices"], ["cancel", "dontSave", "save"])
        self.assertTrue(self.obs["closedAfterDontSave"])
        self.assertEqual(len(df.readCsv(self.csvPath, LAYOUT)), 3)

    def testNoPageErrorsInStepEight(self):
        self.assertEqual(self.obs["stepEightPageErrors"][0], 0, self.obs["stepEightPageErrors"][1])

    def testTheTabSaysWhichProfileItEdits(self):
        activeName, otherName, banner, header, afterEditActive = self.obs["s8EditingBanner"]
        self.assertEqual(banner, (True, f"You are editing {otherName}. You are counting with {activeName}.", f"Use {otherName}", f"Edit {activeName}"))
        self.assertEqual(header, (f"Editing: {otherName}", "sticky"))
        self.assertEqual(afterEditActive, (True, False))

    def testADroppedFileCantReplaceThePage(self):
        self.assertEqual(self.obs["s8DropPrevented"], (True, True, "function"))

    def testAChoiceChangedByKeyboardWaitsForEnter(self):
        before, other, waiting, reverted, committed = self.obs["s8ChoiceByKeyboard"]
        self.assertEqual(waiting, (before, other))
        self.assertEqual(reverted, (before, before or ""))
        self.assertEqual(committed, other)

    def testCorrectingARecordFromTheKeyboard(self):
        first, moved, afterCountingKey, title = self.obs["s8RecordsKeyboard"]
        self.assertIsNotNone(first)
        self.assertEqual(moved[0], first[0])
        self.assertGreater(moved[1], first[1])
        self.assertEqual(afterCountingKey, moved)
        self.assertTrue(title.startswith("Correct "), title)

    def testColumnsResizeWithTheMouse(self):
        moved, saved, tabIndex = self.obs["s8Resize"]
        self.assertGreaterEqual(moved, 55)
        self.assertIsNotNone(saved)
        self.assertEqual(tabIndex, -1)
        fitted, narrower = self.obs["s8Fit"]
        self.assertIsNotNone(fitted)
        self.assertTrue(narrower)

    def testAMidRecordChangeOffersToFinishTheRecord(self):
        self.assertEqual(self.obs["s8FinishFirstChoices"], ["cancel", "finish"])
        self.assertEqual(self.obs["s8FinishFirst"], (1, 0, "Dummy Operator Two"))

    def testSavingIsShownWhileASaveTakesAMoment(self):
        saving = ut.loadStrings()["labels"]["saving"]
        self.assertNotEqual(self.obs["s8ChipAtOnce"], saving)
        self.assertEqual(self.obs["s8ChipWhileSaving"], saving)
        self.assertNotEqual(self.obs["s8ChipAfter"], saving)
        self.assertNotEqual(self.obs["s8ChipEndFirst"], saving)

    def testAnOlderStateIsIgnored(self):
        before, after = self.obs["s8StaleIgnored"]
        self.assertEqual(after, before)
        self.assertNotEqual(after, "999")

    def testTheOutsideChangeChoices(self):
        self.assertEqual(self.obs["s8OutsideChoices"], ["cancel", "overwrite", "reload", "saveAs"])
        self.assertEqual(self.obs["s8OutsideBanner"], (True, True))
        self.assertEqual(self.obs["s8OutsideSaveAs"], (True, True, True))
        self.assertEqual(self.obs["s8ReloadConfirm"], ["cancel", "reload"])
        self.assertEqual(self.obs["s8AfterReload"], (True, True))
        self.assertEqual(self.obs["s8AfterOverwrite"], (True, True))

    def testACloseRequestReplacesAnOpenDialog(self):
        messages = ut.loadStrings()["messages"]
        self.assertEqual(self.obs["s8FirstDialog"], messages["saveAsTitle"])
        self.assertEqual(self.obs["s8CloseDialog"], messages["closeNotSavedTitle"])
        self.assertEqual(self.obs["s8CloseChoices"], ["cancel", "closeAnyway", "retry"])
        self.assertTrue(self.obs["s8DialogsLeft"])

    def testTheFieldRowButtons(self):
        before = self.obs["s8FieldsBefore"]
        self.assertEqual(before[:2], ["AnimalID", "Run #"])
        self.assertEqual(self.obs["s8AfterMoveDown"][:2], ["Run #", "AnimalID"])
        self.assertEqual(self.obs["s8AfterMoveUp"], before)
        self.assertEqual(self.obs["s8EditForm"], "AnimalID")
        self.assertEqual(self.obs["s8AfterRename"][:2], ["Animal", "Run #"])
        self.assertEqual(self.obs["s8AfterRemove"], ["Animal"] + before[2:])


if __name__ == "__main__":
    unittest.main()
