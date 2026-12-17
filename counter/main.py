# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import atexit
import copy
import ctypes
import functools
import hashlib
import itertools
import json
import logging
import sys
import threading
from datetime import datetime
from pathlib import Path

import Splash as sp

# Before the imports below, which take most of the time Counter needs to start.
if __name__ == "__main__":
    sp.show()

import webview

import Columns as cl
import DataFiles as df
import Engine as en
import Fields as fd
import Help as hp
import Journal as jn
import KeyMap as km
import Metadata as md
import Sections as sc
import Settings as st
import Sharing as sh
import SingleInstance as si
import TextRules as tr
import Utils as ut
import WebView2 as wv

VERSION = "1.0.1"
APP_USER_MODEL_ID = "SAV.Counter.Port"
# S10.14: the installed Counter's shortcuts carry this ID too, so a pinned Counter and a running one are the same taskbar button.
INSTALLED_APP_USER_MODEL_ID = "SAVInnovations.Counter"
# S10.9: a built Counter holds this mutex while it runs, so the installer and the uninstaller can ask for it to be closed first. They never close it themselves.
RUNNING_MUTEX = "SAVInnovations.Counter.Running"
INDEX_FILE = ut.APP_DIR / "ui" / "index.html"
WINDOW_SIZE = (1280, 780)
MIN_WINDOW_SIZE = (900, 600)
IDLE_SAVE_SECONDS = 5
RETRY_SECONDS = 10
ZOOM_LIMITS = (0.5, 2.0)
SET_ASIDE_STAMP = "%Y%m%d-%H%M%S"
LOG_ERROR_LENGTH = 300
SAVED_AT_FORMAT = "%H:%M:%S"
MESSAGE_BOX_ERROR = 0x10
ADOPTABLE_KINDS = {"counting": ["counting", "unknown"], "field": ["field", "unknown"]}


class SwitchBlocked(Exception):
    def __init__(self, reason=True):
        super().__init__(reason)
        self.reason = reason


class FileUnreadable(Exception):
    pass


class ChangedOutside(Exception):
    pass


def firstPath(result):
    if isinstance(result, (tuple, list)):
        if len(result) == 0:
            return None
        result = result[0]
    return result


def clampZoom(factor):
    low, high = ZOOM_LIMITS
    ret = round(min(high, max(low, float(factor))), 2)
    return ret


def profileView(profile, layout, strings, issued=None):
    columns = profile["columns"]
    sources = list(map(lambda x: x["source"], profile["releases"].values()))
    ret = {
        "id": profile["id"],
        "name": profile["name"],
        "version": profile["version"],
        "example": profile["example"],
        "hand": profile["hand"],
        "target": profile["target"],
        "fileFormat": profile["fileFormat"],
        "csvProtected": profile["csvProtected"],
        "issued": issued or {},
        "lastSource": sources[-1] if sources else "",
        "columns": columns,
        "textColors": dict(map(lambda x: (x["id"], cl.textColor(x.get("color"))), cl.allNamed(columns))),
        "dependents":
 dict(map(lambda x: (x, [*cl.dependents(columns, x), *cl.resetBy(columns, x)]), cl.everyId(columns))),
        **km.keyMapView(profile["keyMap"], cl.namesById(columns), profile["hand"], layout, strings),
    }
    return ret


def problemView(error):
    ret = {"kind": error.kind, **error.details}
    return ret


def wholeOrEmpty(value):
    if value is None or isinstance(value, int):
        ret = True
    else:
        ret = cl.cellText(value) == "" or bool(tr.WHOLE_NUMBER.fullmatch(cl.cellText(value)))
    return ret


def fitsField(field, value):
    try:
        fd.parseValue(field, cl.cellText(value))
        ret = True
    except fd.ValueProblem:
        ret = False
    return ret


def hasDifferences(report):
    ret = bool(report["added"] or report["greyed"] or report["recalculated"] or report.get("renamed"))
    return ret


OPENABLE_SUFFIXES = (".csv", ".xlsx", ".counter.json")


def isOpenable(path):
    ret = str(path).casefold().endswith(OPENABLE_SUFFIXES)
    return ret


def fileHash(path):
    ret = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    return ret


def logText(error):
    # A decode error's repr holds the whole file's bytes: keep log lines short (#42).
    text = repr(error)
    if len(text) > LOG_ERROR_LENGTH:
        ret = text[:LOG_ERROR_LENGTH] + "…"
    else:
        ret = text
    return ret


def errorDetail(error):
    if isinstance(error, UnicodeDecodeError):
        ret = ut.loadStrings()["messages"]["notUtf8"]
        return ret
    if isinstance(error, OSError) and error.strerror:
        ret = error.strerror
    else:
        ret = str(error) or type(error).__name__
    return ret


def saveErrorKind(error):
    if isinstance(error, md.MetaNotSaved):
        ret = "meta"
    elif isinstance(error, FileUnreadable):
        ret = "damaged"
    elif isinstance(error, df.CheckFailed):
        ret = "check"
    elif isinstance(error, PermissionError):
        ret = "locked"
    else:
        ret = "other"
    return ret


def saveErrorInfo(error):
    if isinstance(error, md.MetaNotSaved):
        ret = {"kind": "meta", "detail": errorDetail(error.error), "file": error.path.name}
    else:
        ret = {"kind": saveErrorKind(error), "detail": errorDetail(error)}
    return ret


def fileCheckInfo(path, problems):
    dropping = problems[problems["dropsData"]]
    ret = {
        "fileName": Path(path).name,
        "problems": problems.to_dict("records"),
        "canClean": bool(problems["fixable"].all()),
        "drops": list(map(lambda x: {"row": x[0], "column": x[1]}, zip(dropping["row"], dropping["column"]))),
    }
    return ret


def valueProblemView(field, error):
    ret = {"name": field["name"], "kind": error.kind, **error.details}
    return ret


def countProblem(text):
    clean = tr.cleanText(text)
    if clean == "":
        return None
    if not tr.WHOLE_NUMBER.fullmatch(clean) or int(clean) < 0:
        raise fd.ValueProblem("badCount", value=clean)
    ret = int(clean)
    return ret


def setZoomFactor(window, factor):
    window.native.webview.ZoomFactor = factor


def readZoomFactor(window):
    ret = float(window.native.webview.ZoomFactor)
    return ret


class Api:
    def __init__(self, soundOn=None, dataDir=None, configDir=None, idleSeconds=IDLE_SAVE_SECONDS, retrySeconds=RETRY_SECONDS):
        self._strings = ut.loadStrings()
        self._window = None
        self._lock = threading.RLock()
        self._closeApproved = False
        self._knownHash = None
        self._stateNumbers = itertools.count(1)
        self._saveNumbers = itertools.count(1)
        self._closeWaiting = False
        if configDir is None:
            configDir = ut.configDir() if dataDir is None else dataDir
        if dataDir is None:
            dataDir = ut.dataDir()
        self._dataDir = Path(dataDir)
        self._dataDir.mkdir(parents=True, exist_ok=True)
        self._configDir = Path(configDir)
        self._configDir.mkdir(parents=True, exist_ok=True)
        self._journal = jn.Journal(self._dataDir / jn.JOURNAL_NAME)
        self._idleSeconds = idleSeconds
        self._retrySeconds = retrySeconds
        self._timer = None
        self._saveError = None
        self._savedAt = None
        self._notices = []
        self._pendingOpen = None
        self._pendingCheck = None
        self._movedMeta = None
        self._pendingImport = None
        self._onCloseApproved = None
        self._layout = {}
        self._loadSettings(soundOn)
        self._session = self._newSession()

    def _newSession(self):
        profile = self._activeProfile()
        ret = en.Session(layout=profile["columns"], target=profile["target"], fileFormat=profile["fileFormat"])
        ret.meta["fileValues"] = self._startFileValues({})
        ret.meta["csvProtected"] = profile["csvProtected"] and profile["fileFormat"] == "csv"
        ret.startSession(self._sessionEntry(ret.now(), self._settings["operator"], self._startSessionValues({}, True, {})))
        return ret

    def _loadSettings(self, soundOn):
        stamp = datetime.now().strftime(SET_ASIDE_STAMP)
        self._settings, problem = st.loadSettings(self._configDir, stamp)
        self._settingsWritable = problem is None or problem["kind"] != "settingsNewer"
        if problem is not None:
            self._notices.append(problem)
        self._userSettings, problem = st.loadUserSettings(self._dataDir, stamp)
        self._userSettingsWritable = problem is None or problem["kind"] != "userSettingsNewer"
        if problem is not None:
            self._notices.append(problem)
        self._profiles = st.ProfileStore(self._configDir)
        self._notices.extend(self._profiles.problems)
        wanted = self._settings["profile"]
        self._rememberedProfile = None
        if not self._profiles.has(wanted):
            self._notices.append({"kind": "profileMissing", "profile": wanted, "using": self._profiles.get(st.DEFAULT_PROFILE)["name"]})
            self._settings["profile"] = st.DEFAULT_PROFILE
            # #37: the cause may pass (a file not synced yet, a newer Counter's profile). The user's choice stays in the settings until they choose another profile.
            self._rememberedProfile = wanted
        if soundOn is not None:
            self._settings["soundOn"] = bool(soundOn)
        self._soundOn = self._settings["soundOn"]
        self._zoom = clampZoom(self._settings["zoom"])
        self._editId = self._settings["profile"]
        logging.info(f"profile {self._settings['profile']}, sound {self._soundOn}, zoom {self._zoom}")

    def _updateSettings(self, **changes):
        with self._lock:
            settings = {**self._settings, **changes}
            if "profile" in changes:
                self._rememberedProfile = None
            stored = settings
            if self._rememberedProfile is not None:
                stored = {**settings, "profile": self._rememberedProfile}
            if self._settingsWritable:
                st.saveSettings(self._configDir, stored)
            else:
                logging.info(f"settings changed for this run only, the settings file is a newer Counter's: {changes}")
            self._settings = settings

    def _activeProfile(self):
        ret = self._profiles.get(self._settings["profile"])
        return ret

    def _profileState(self):
        if not self._profiles.has(self._editId):
            self._editId = self._settings["profile"]
        ret = {
            "profiles": self._profiles.summaries(),
            "activeId": self._settings["profile"],
            "active": self._profileView(self._activeProfile()),
            "editId": self._editId,
            "edited": self._profileView(self._profiles.get(self._editId)),
            "keyLabels": km.keyLabels(self._layout, self._strings),
        }
        return ret

    def _profileView(self, profile):
        ret = profileView(profile, self._layout, self._strings, self._profiles.issuedOf(profile))
        return ret

    def _profilesResult(self, withRecords=False, **extra):
        ret = self._state(withRecords=withRecords, profileState=self._profileState(), **extra)
        return ret

    def _attach(self, window):
        self._window = window
        window.events.closing += self._onClosing
        window.events.loaded += self._bindDrop
        window.events.loaded += sp.close

    def _bindDrop(self):
        # #33: a file dropped on the window is opened, like Open. Only Python learns the dropped file's full path.
        from webview.dom import DOMEventHandler

        self._window.dom.document.events.drop += DOMEventHandler(self._onDrop, prevent_default=True, stop_propagation=True)

    def _onDrop(self, event):
        files = (event.get("dataTransfer") or {}).get("files") or []
        paths = list(filter(None, map(lambda x: x.get("pywebviewFullPath"), files)))
        wanted = list(filter(isOpenable, paths))
        if not wanted:
            logging.info(f"ignored a drop of {paths}: not a file Counter opens")
            return
        logging.info(f"dropped {wanted[0]}: opening it")
        threading.Thread(target=self._window.evaluate_js, args=(f"counterApp.openDropped({json.dumps(wanted[0])})",), daemon=True).start()

    def _openDropped(self, path, discard):
        if not isOpenable(path):
            raise ValueError(f"not a file Counter opens: {Path(path).name}")
        with self._lock:
            blocked = self._readyToSwitch(discard)
            if blocked is not None:
                return blocked
            ret = self._openChosen(path)
            return ret

    # ---------- state, errors and the page ----------

    def _state(self, withRecords=False, **extra):
        state = self._session.snapshot(withRecords)
        # Numbered in order, so the page can ignore an older state that arrives after a newer one (#39).
        state["seq"] = next(self._stateNumbers)
        state["columnWidths"] = self._columnWidths()
        filePath = self._session.filePath
        if filePath is None:
            state["fileName"] = None
        else:
            state["fileName"] = Path(filePath).name
        state["saveError"] = self._shownSaveError()
        state["savedAt"] = self._savedAt
        state["fileFormat"] = self._session.fileFormat
        state["csvProtected"] = self._session.meta["csvProtected"]
        state.update(extra)
        self._updateTitle()
        return state

    def _shownSaveError(self):
        # S10.20: when the journal can't be written, counts not yet saved to a file are only in memory. That outranks a file that can't be saved, whose message says the counts are safe in the journal.
        journal = self._journal
        if not journal.lost or (self._saveError is not None and self._saveError["kind"] == "outside"):
            ret = self._saveError
        else:
            ret = {"kind": "journal", "detail": errorDetail(journal.lostError), "folder": str(journal.path.parent)}
        return ret

    def _updateTitle(self):
        if self._window is None:
            return
        appStrings = self._strings["app"]
        if self._session.filePath is None:
            fileName = appStrings["untitled"]
        else:
            fileName = Path(self._session.filePath).name
        if self._session.dirty:
            dirty = appStrings["dirtyMark"]
        else:
            dirty = ""
        title = appStrings["windowTitle"].format(name=appStrings["name"], version=VERSION, file=fileName, dirty=dirty)
        self._window.title = title

    def _errorState(self, action, error):
        logging.error(f"{action} failed: {error!r}", exc_info=error)
        with self._lock:
            ret = self._state(withRecords=True, error={"action": action, "detail": errorDetail(error)})
        return ret

    def _call(self, action, fn, *args, locked=True):
        try:
            if locked:
                with self._lock:
                    ret = fn(*args)
            else:
                ret = fn(*args)
        except Exception as e:
            ret = self._errorState(action, e)
        return ret

    def _push(self, state):
        if self._window is None or self._closeApproved:
            return
        try:
            self._window.evaluate_js(f"counterApp.update({json.dumps(state, default=lambda x: x.item())})")
        except Exception:
            logging.exception("could not update the page")

    # ---------- journal and changes ----------

    def _change(self, op, **fields):
        entry = {"op": op, "time": self._session.now(), **fields}
        start = self._journal.mark()
        if op not in jn.BASE_OPS and self._journal.isEmpty():
            self._journal.append({"op": "checkpoint", "time": entry["time"], **self._session.checkpoint()})
        self._journal.append(entry)
        try:
            ret = jn.applyEntry(self._session, entry)
        except Exception:
            # A change that can't be applied must not stay in the journal, or recovery would fail on it (#42).
            self._journal.rollBack(start)
            raise
        if op not in jn.BASE_OPS:
            self._scheduleAfterChange()
        return ret

    # ---------- sessions ----------

    def _sessionEntry(self, time, operator, values):
        profile = self._activeProfile()
        ret = {
            "id": en.makeSessionId(time),
            "start": time,
            "operator": operator,
            "profile": {"id": profile["id"], "name": profile["name"], "version": profile["version"]},
            "issued": self._issuedEntries(profile),
            "appVersion": VERSION,
            "values": values,
        }
        return ret

    def _issuedEntries(self, profile):
        issued = self._profiles.issuedOf(profile)
        ret = list(map(lambda x: {"section": x, **issued[x]}, filter(lambda x: x in issued, sc.SECTIONS)))
        return ret

    def _startSessionValues(self, previous, fresh, overrides):
        values = {}
        for field in cl.fieldsAt(self._activeProfile()["columns"], "session"):
            name = field["name"]
            if name in overrides:
                values[name] = overrides[name]
            elif fresh and field["fill"] == "typed":
                values[name] = field["default"]
            elif name in previous:
                values[name] = previous[name]
            elif field["fill"] == "carried" and name in self._storedCarried("session"):
                values[name] = self._storedCarried("session")[name]
            else:
                values[name] = field["default"]
        return values

    def _startFileValues(self, previous):
        values = {}
        for field in cl.fieldsAt(self._activeProfile()["columns"], "file"):
            name = field["name"]
            if field["fill"] == "carried" and name in previous:
                values[name] = previous[name]
            elif field["fill"] == "carried" and name in self._storedCarried("file"):
                values[name] = self._storedCarried("file")[name]
            else:
                values[name] = field["default"]
        return values

    def _columnWidths(self):
        ret = dict(self._settings.get("widths", {}).get(self._settings["profile"], {}))
        return ret

    def _setColumnWidth(self, key, width):
        # #13 (D8.2): the records table's column widths are kept per profile and column. None forgets one (double-click to fit).
        if not isinstance(key, str) or key == "":
            raise ValueError(f"not a column: {key!r}")
        if width is not None and not st.isColumnWidth(width):
            raise ValueError(f"not a column width: {width!r}")
        widths = self._columnWidths()
        if width is None:
            widths.pop(key, None)
        else:
            widths[key] = width
        allWidths = {**self._settings.get("widths", {}), self._settings["profile"]: widths}
        self._updateSettings(widths=allWidths)
        ret = self._state()
        return ret

    def _storedCarried(self, level):
        ret = self._settings.get("carried", {}).get(self._settings["profile"], {}).get(level, {})
        return ret

    def _rememberCarried(self):
        # #12 (D8.2): carried session and file values are kept between runs, per profile, in the settings.
        layout = self._activeProfile()["columns"]
        sessionValues = self._session.sessionValues()
        fileValues = self._session.meta["fileValues"]
        entry = {
            "session": dict(map(lambda x: (x["name"], sessionValues.get(x["name"])), filter(lambda x: x["fill"] == "carried", cl.fieldsAt(layout, "session")))),
            "file": dict(map(lambda x: (x["name"], fileValues.get(x["name"])), filter(lambda x: x["fill"] == "carried", cl.fieldsAt(layout, "file")))),
        }
        carried = self._settings.get("carried", {})
        if carried.get(self._settings["profile"]) == entry:
            return
        try:
            self._updateSettings(carried={**carried, self._settings["profile"]: entry})
        except OSError as e:
            logging.error(f"could not keep the carried values in the settings: {logText(e)}")

    def _startSession(self, previous=None, fresh=False, overrides=None, operator=None):
        if previous is None:
            previous = self._session.sessionValues()
        if operator is None:
            operator = self._settings["operator"]
        values = self._startSessionValues(previous, fresh, overrides or {})
        entry = self._sessionEntry(self._session.now(), operator, values)
        self._change("session", session=entry)
        logging.info(f"session {entry['id']} started: operator {operator!r}, profile {entry['profile']}, values {values}")

    def _changedSinceSave(self):
        path = Path(self._session.filePath)
        if not path.exists():
            return False
        # The quick answer: the same bytes Counter last wrote or read. Only when they differ is the file parsed (#32).
        if self._knownHash is not None and self._knownHash == (str(path), fileHash(path)):
            return False
        try:
            ret = md.changedOutside(path, self._session.meta) is not None
        except Exception as e:
            # Damaged, half-synced or replaced by something else: Counter can't tell what changed, so it never writes over it.
            logging.error(f"can't read {path} to see whether it changed outside Counter: {logText(e)}")
            raise FileUnreadable(errorDetail(e)) from e
        return ret

    def _endSession(self):
        wasDirty = self._session.dirty
        self._change("endSession")
        if wasDirty or not self._changedSinceSave():
            ret = self._save()
            return ret
        path = self._session.filePath
        if md.isWorkbook(path):
            self._journal.clear()
            self._session.dirty = False
            logging.info(f"{path} was changed outside Counter, so Counter didn't overwrite it when the session ended")
            return True
        try:
            md.saveMeta(md.metaPathFor(path), self._session.metadata(Path(path).name, VERSION))
        except (OSError, df.CheckFailed) as e:
            logging.error(f"could not save the metadata file of {path}: {logText(e)}")
            return False
        self._journal.clear()
        self._session.dirty = False
        logging.info(f"{path} was changed outside Counter, so only its metadata file was saved when the session ended")
        return True

    def _closeCurrent(self):
        if self._session.filePath is None:
            return
        try:
            ended = self._endSession()
        except FileUnreadable as e:
            raise SwitchBlocked("damaged") from e
        if not ended:
            raise SwitchBlocked()

    # ---------- saving ----------

    def _scheduleTimer(self, delay):
        self._cancelTimer()
        self._timer = threading.Timer(delay, self._timerFired)
        self._timer.daemon = True
        self._timer.start()

    def _cancelTimer(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _scheduleAfterChange(self):
        if self._session.filePath is None:
            if self._journal.lost and self._timer is None:
                self._scheduleTimer(self._retrySeconds)
            return
        if self._saveError is None:
            self._scheduleTimer(self._idleSeconds)
        elif self._timer is None:
            self._scheduleTimer(self._retrySeconds)

    def _timerFired(self):
        try:
            with self._lock:
                self._timer = None
                if self._closeApproved:
                    return
                if self._journal.lost:
                    self._journal.retry()
                if self._session.dirty or self._saveError is not None:
                    self._save()
                if self._journal.lost and self._timer is None:
                    self._scheduleTimer(self._retrySeconds)
                state = self._state()
        except Exception as e:
            state = self._errorState("save", e)
        self._push(state)

    def _writeTo(self, path, meta=None):
        session = self._session
        if meta is None:
            meta = session.meta
        saveNumber = next(self._saveNumbers)
        self._signalSaving(saveNumber, True)
        try:
            md.saveRecords(session.savedFrame(), path, session.layout, meta, VERSION)
            self._knownHash = (str(path), fileHash(path))
        except md.MetaNotSaved:
            self._recordsOnlySaved(path, meta)
            raise
        finally:
            self._signalSaving(saveNumber, False)
        session.meta = meta
        self._journal.clear()
        session.dirty = False
        self._saveError = None
        self._savedAt = datetime.now().strftime(SAVED_AT_FORMAT)
        self._cancelTimer()
        if md.isWorkbook(path):
            logging.info(f"saved {path}")
        else:
            logging.info(f"saved {path} and {md.metaPathFor(path).name}")
        self._removeMovedMeta(path)

    def _unsavedChanges(self):
        ops = list(map(lambda x: x["op"], self._journal.entries()))
        ret = len(list(filter(lambda x: x in jn.CHANGE_OPS and x not in jn.QUIET_OPS, ops)))
        return ret

    def _resolveOutside(self, choice):
        if choice == "saveAs":
            ret = self._saveAs(None, None)
            return ret
        with self._lock:
            path = self._session.filePath
            if path is None:
                raise ValueError("there is no file to resolve")
            logging.info(f"{path} was changed outside Counter: the user chose {choice}")
            if choice == "reload":
                # Detach the file first, so nothing is written to it on the way out; the session values carry over as with any Open.
                self._resetFileState()
                self._session.filePath = None
                self._session.dirty = False
                ret = self._openChosen(path)
                return ret
            if choice != "overwrite":
                raise ValueError(f"unknown choice: {choice}")
            outside = md.changedOutside(Path(path), self._session.meta)
            if outside is not None:
                self._change("outside", found=outside["found"], expected=outside["expected"])
            self._save()
            ret = self._state()
            return ret

    def _signalSaving(self, number, saving):
        # #32: a big save holds the lock for a moment and key presses wait. The page shows "Saving..." so it doesn't look frozen. Sent from its own thread: this thread holds the lock.
        if self._window is None or self._closeApproved:
            return
        threading.Thread(target=self._window.evaluate_js, args=(f"counterApp.saving({number}, {json.dumps(saving)})",), daemon=True).start()

    def _recordsOnlySaved(self, path, meta):
        # The CSV now holds the new records but its metadata file is old, so the journal's checkpoint no longer matches the CSV. Restart the journal from what is on disk now: the checkpoint carries the metadata itself, so recovery still has everything.
        session = self._session
        session.meta = meta
        session.filePath = str(path)
        session.fileFormat = md.formatOf(path)
        self._knownHash = (str(path), fileHash(path))
        self._journal.clear()
        self._journal.append({"op": "checkpoint", "time": session.now(), **session.checkpoint()})

    def _removeMovedMeta(self, path):
        # A metadata file found under another name moves to this CSV's own name, but only when this CSV is saved. Saved as another file, the old pair stays as it was.
        moved = self._movedMeta
        self._movedMeta = None
        if moved is None or Path(moved["meta"]) == md.metaPathFor(path):
            return
        if Path(moved["csv"]) != Path(path):
            logging.info(f"kept the metadata file {moved['meta']}: the records were saved as {path}, not to {moved['csv']}")
            return
        try:
            Path(moved["meta"]).unlink()
            logging.info(f"moved the metadata file {moved['meta']} to {md.metaPathFor(path)}")
        except OSError as e:
            logging.error(f"could not remove the old metadata file {moved['meta']}: {logText(e)}")

    def _save(self):
        path = self._session.filePath
        if path is None:
            return False
        try:
            if self._changedSinceSave():
                raise ChangedOutside()
            self._writeTo(path)
        except ChangedOutside:
            # Never write over a change made outside Counter (#9). Retrying can't help: the user chooses (resolveOutside).
            changes = self._unsavedChanges()
            logging.info(f"{path} was changed outside Counter, so Counter didn't save over it ({changes} unsaved changes)")
            self._saveError = {"kind": "outside", "detail": "", "file": Path(path).name, "changes": changes}
            return False
        except (OSError, df.CheckFailed, md.MetaNotSaved, FileUnreadable) as e:
            logging.error(f"could not save {path}: {logText(e)}")
            kind = saveErrorKind(e)
            self._saveError = saveErrorInfo(e)
            if kind != "check":
                self._scheduleTimer(self._retrySeconds)
            return False
        return True

    def _askSavePath(self, fileFormat):
        while True:
            path = self._chooseSavePath(fileFormat)
            if path is None or self._mayReplaceMeta(path):
                return path

    def _mayReplaceMeta(self, path):
        # The Save dialog asks before replacing a file that exists. A metadata file whose CSV is gone (renamed in Explorer, say) holds another file's history, and the dialog can't see it, so Counter asks the same way.
        metaPath = md.metaPathFor(path)
        if md.isWorkbook(path) or Path(path).exists() or not metaPath.exists():
            return True
        try:
            owner = md.readMeta(metaPath)["csv"]
        except Exception:
            owner = self._strings["app"]["unknownFile"]
        messages = self._strings["messages"]
        ret = bool(self._window.create_confirmation_dialog(messages["replaceMetaTitle"], messages["replaceMetaBody"].format(meta=metaPath.name, owner=owner, file=Path(path).name)))
        logging.info(f"{metaPath} belongs to {owner}: the user chose to {'replace it' if ret else 'pick another name'}")
        return ret

    def _saveFolder(self):
        # S10.11, S10.19: the first Save dialog starts in Documents, or in Counter files on a USB drive. After that it starts where the last one saved.
        remembered = self._settings.get("saveFolder")
        if remembered and ut.resolvedPath(remembered).is_dir():
            ret = ut.resolvedPath(remembered)
        else:
            ret = ut.firstSaveFolder()
        return ret

    def _rememberSaveFolder(self, path):
        folder = ut.storedPath(Path(path).parent)
        if folder == self._settings.get("saveFolder"):
            return
        try:
            self._updateSettings(saveFolder=folder)
        except OSError as e:
            logging.error(f"could not keep the Save folder in the settings: {logText(e)}")

    def _chooseSavePath(self, fileFormat):
        appStrings = self._strings["app"]
        folder = self._saveFolder()
        if folder is None:
            folder = ""
        result = self._window.create_file_dialog(
            webview.FileDialog.SAVE,
            directory=str(folder),
            save_filename=f"{appStrings['defaultFileName']}{md.SUFFIXES[fileFormat]}",
            file_types=(appStrings[f"{fileFormat}FileType"],),
        )
        path = firstPath(result)
        if path is None:
            return None
        self._rememberSaveFolder(path)
        ret = md.withSuffix(path, fileFormat)
        return ret

    def _askOpenPath(self):
        appStrings = self._strings["app"]
        result = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=(appStrings["openFileType"], appStrings["xlsxFileType"], appStrings["csvFileType"], appStrings["metaFileType"]))
        ret = firstPath(result)
        return ret

    def _askExportPath(self, fileName):
        result = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename=fileName, file_types=(self._strings["app"]["profileFileType"],))
        path = firstPath(result)
        if path is None:
            return None
        ret = sh.withFileSuffix(path)
        return ret

    def _askImportPath(self):
        result = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=(self._strings["app"]["profileFileType"], self._strings["app"]["anyFileType"]))
        ret = firstPath(result)
        return ret

    def _askMetaPath(self):
        result = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=(self._strings["app"]["metaFileType"],))
        ret = firstPath(result)
        return ret

    # ---------- recovery ----------

    def _entriesOnThisDrive(self, entries):
        # S10.18: a USB drive can get another letter on the next computer. A file the journal names that isn't there any more is looked for on Counter's drive as it is now.
        moved = jn.onDrive(entries, ut.programDir().drive)
        if moved != entries:
            logging.info(f"recovery: the journal's file was on another drive letter, now {ut.programDir().drive}")
            self._journal.replaceAll(moved)
        return moved

    def recover(self):
        with self._lock:
            try:
                entries = self._journal.entries()
                if not entries:
                    return None
                if ut.installKind() == "usb":
                    entries = self._entriesOnThisDrive(entries)
                summary = jn.replay(self._session, entries)
            except Exception as e:
                logging.exception("could not recover the journal")
                aside = self._journal.setAside(datetime.now().strftime(SET_ASIDE_STAMP))
                self._session = self._newSession()
                notice = {"kind": "recoveryFailed", "detail": errorDetail(e), "file": str(aside)}
                self._notices.append(notice)
                return notice
            if not summary["changes"]:
                # Nothing to report, but the journal may still hold session details the file lacks: it's cleared only by a save that works.
                if self._session.filePath is None:
                    self._journal.clear()
                    self._session.dirty = False
                elif not self._save():
                    logging.error("recovery: the journal held no counts, but the file couldn't be saved, so the journal is kept")
                return None
            report = self._followActiveColumns()
            saved = self._save()
            fileName = self._state()["fileName"]
            columns = None
            if report is not None and hasDifferences(report):
                columns = {"fileName": fileName, **report}
            notice = {"kind": "recovered", **summary, "fileName": fileName, "saved": saved, "columns": columns}
            logging.info(f"recovered from the journal: {notice}")
            self._notices.append(notice)
            return notice

    # ---------- closing ----------

    def _onClosing(self):
        # pywebview runs this on the window thread. It never waits for the lock: a thread holding the lock may be waiting for the window thread (setting the title does), and the two would wait for each other for ever.
        if self._closeApproved:
            return True
        logging.info("close requested")
        if not self._lock.acquire(blocking=False):
            if not self._closeWaiting:
                self._closeWaiting = True
                logging.info("close requested while Counter is busy: closing once it has finished")
                threading.Thread(target=self._closeWhenFree, daemon=True).start()
            return False
        try:
            kind = self._closeKind()
        finally:
            self._lock.release()
        if kind is None:
            return True
        self._askToClose(kind)
        return False

    def _closeWhenFree(self):
        with self._lock:
            self._closeWaiting = False
            kind = self._closeKind()
        if kind is None:
            self._window.destroy()
        else:
            self._askToClose(kind)

    def _closeKind(self):
        if self._session.filePath is not None:
            try:
                self._endSession()
            except FileUnreadable:
                # Counter's copy may now be the only good one: ask, as for unsaved counts.
                return "damaged"
        if self._journal.lost:
            self._journal.retry()
        if not self._session.dirty:
            logging.info("close: everything is saved, closing")
            self._finishClose()
            ret = None
        elif self._journal.lost:
            logging.info(f"close: the journal can't be written ({self._journal.lostError!r}), so the unsaved counts are only in memory")
            ret = "journalLost"
        elif self._session.filePath is None:
            ret = "untitled"
        else:
            logging.info(f"close: the save didn't work ({self._saveError})")
            ret = "notSaved"
        return ret

    def _askToClose(self, kind):
        logging.info(f"close: asking the user ({kind})")
        threading.Thread(target=self._window.evaluate_js, args=(f"counterApp.confirmClose({json.dumps(kind)})",)).start()

    def _finishClose(self):
        self._closeApproved = True
        self._cancelTimer()
        self._journal.close()
        # #52: nothing is written after this, so the claim on the folders goes now. The process takes a few seconds more to end while WebView2 shuts down.
        if self._onCloseApproved is not None:
            self._onCloseApproved()
            self._onCloseApproved = None

    def _closeWindow(self, choice):
        logging.info(f"close: the user chose {choice}")
        if choice == "save":
            path = self._askSavePath(self._session.fileFormat)
            if path is None:
                return False
            with self._lock:
                self._change("endSession")
                self._writeTo(path)
        elif choice == "retry":
            with self._lock:
                if not self._save():
                    ret = self._state(closed=False)
                    return ret
        elif choice == "retryJournal":
            with self._lock:
                kind = self._closeKind()
                if kind is not None:
                    ret = self._state(closed=False, closeKind=kind)
                    return ret
        elif choice == "loseCounts":
            logging.info("close: the user chose to close, losing the counts that were only in memory")
        elif choice == "dontSave":
            with self._lock:
                self._journal.clear()
            logging.info("close: the journal was cleared")
        elif choice != "closeAnyway":
            raise ValueError(f"unknown close choice: {choice}")
        else:
            logging.info(f"close: the journal is kept for the next start ({self._journal.path})")
        with self._lock:
            self._finishClose()
        self._window.destroy()
        return True

    # ---------- files ----------

    def _readyToSwitch(self, discard):
        if not self._session.dirty:
            return None
        if self._session.filePath is not None:
            if self._save():
                return None
            ret = self._state(switchBlocked="damaged" if self._saveError["kind"] == "damaged" else True)
            return ret
        if not discard:
            ret = self._state(needsChoice=True)
            return ret
        return None

    def _resetFileState(self):
        self._movedMeta = None
        self._journal.clear()
        self._cancelTimer()
        self._saveError = None
        self._savedAt = None
        self._pendingCheck = None

    def _lastKnownValues(self, meta):
        known = list(filter(lambda x: not x.get("unknown"), meta["sessions"]))
        if known:
            ret = known[-1]["values"]
        else:
            ret = {}
        return ret

    def _openPending(self, edits=None):
        pending = self._pendingOpen
        previous = self._session.sessionValues()
        previousFiles = dict(self._session.meta["fileValues"])
        self._closeCurrent()
        self._resetFileState()
        self._pendingOpen = None
        meta = pending["meta"]
        if meta is None:
            fileValues = self._startFileValues(previousFiles)
        else:
            fileValues = {}
            if not previous:
                previous = self._lastKnownValues(meta)
        unknownId = en.makeSessionId(self._session.now())
        renames = {**pending.get("autoRenames", {}), **pending.get("caseRenames", {})}
        report = self._change("open", file=pending["csv"], layout=self._activeProfile()["columns"], meta=meta, unknownId=unknownId, fileValues=fileValues, renames=renames)
        if renames:
            logging.info(f"{pending['csv']}: renamed {renames}, as the user said they're the same columns")
        self._startSession(previous=previous, fresh=True)
        if edits:
            self._change("cleanUp", edits=edits)
        outside = pending["outside"]
        if outside is not None:
            self._change("outside", found=outside["found"], expected=outside["expected"])
            logging.info(f"{pending['csv']} was changed outside Counter: {outside}")
        # Counter has just read the file as it is on disk now (after any Clean up), so that is what later saves compare with (#9).
        key, check = md.checkOf(pending["csv"])
        self._knownHash = (str(pending["csv"]), fileHash(pending["csv"]))
        self._session.meta[key] = check
        if pending["source"] is None:
            self._movedMeta = None
        else:
            self._movedMeta = {"csv": pending["csv"], "meta": pending["source"]}
        self._save()
        logging.info(f"opened {pending['csv']}: {report}")
        if hasDifferences(report):
            ret = {"fileName": Path(pending["csv"]).name, **report}
        else:
            ret = None
        return ret

    def _blockedState(self, blocked):
        ret = self._state(withRecords=True, opened=False, switchBlocked=blocked.reason)
        return ret

    def _checkPending(self):
        pending = self._pendingOpen
        csvPath = pending["csv"]
        if pending["meta"] is not None and pending["outside"] is None and not pending["outsideChecked"]:
            pending["outside"] = md.changedOutside(csvPath, pending["meta"])
        pending["outsideChecked"] = True
        try:
            table = md.readTable(csvPath, self._activeProfile()["columns"], pending["meta"])
            if "autoRenames" not in pending:
                pending["autoRenames"] = self._renamesFromProfile(pending, table.header)
            df.renameHeader(table, {**pending["autoRenames"], **pending.get("caseRenames", {})})
            problems = df.scanTable(table, self._activeProfile()["columns"], md.sessionIds(pending["meta"]))
            warnings = md.formulaWarnings(csvPath, table, pending["meta"])
        except (OSError, UnicodeDecodeError, ValueError) as e:
            logging.error(f"could not open {csvPath}: {logText(e)}")
            self._pendingOpen = None
            ret = self._state(opened=False, openFailed={"fileName": Path(csvPath).name, "detail": errorDetail(e)})
            return ret
        if "caseRenames" not in pending:
            matches = cl.caseMatches(self._activeProfile()["columns"], list(map(tr.cleanText, table.header)))
            if matches:
                pending["caseMatches"] = matches
                logging.info(f"{csvPath}: asking whether {matches} are the same columns")
                ret = self._state(opened=False, caseMatch={"fileName": Path(csvPath).name, "columns": matches})
                return ret
            pending["caseRenames"] = {}
        outside = None
        if pending["outside"] is not None:
            outside = {"fileName": Path(csvPath).name, "workbook": md.isWorkbook(csvPath)}
        formulaLike = None
        if len(warnings) > 0:
            formulaLike = {"fileName": Path(csvPath).name, "warnings": warnings.to_dict("records")}
        if len(problems) > 0:
            logging.info(f"file check found {len(problems)} problems in {csvPath}")
            self._pendingCheck = csvPath
            ret = self._state(opened=False, fileCheck=fileCheckInfo(csvPath, problems), outsideChange=outside, formulaLike=formulaLike)
            return ret
        try:
            notice = self._openPending()
        except SwitchBlocked as e:
            return self._blockedState(e)
        ret = self._state(withRecords=True, opened=True, columnsNotice=notice, outsideChange=outside, formulaLike=formulaLike)
        return ret

    def _pendingFrom(self, path):
        path = Path(path)
        if md.isWorkbook(path):
            meta = md.workbookMeta(path)
            ret = {"csv": str(path), "meta": meta, "source": None, "outside": None, "outsideChecked": False}
            return ret
        if md.isMetaPath(path):
            data = md.readMeta(path)
            csvPath = md.csvOf(path, data)
            if not csvPath.exists():
                raise FileNotFoundError(f"the CSV file it points to, {data['csv']}, isn't in {path.parent}")
            own = md.metaPathFor(csvPath)
            if own.exists() and not own.samefile(path):
                # A copy of a metadata file (Explorer's "run1 - Copy.counter.json") still points at the original CSV. Following it would open the original with older metadata and write that over the original's own.
                raise ValueError(self._strings["messages"]["metaOfAnotherCsv"].format(csv=csvPath.name, own=own.name, named=md.csvPathFor(path).name))
            source = path
        else:
            csvPath = path
            source = md.metaPathFor(path)
            data = None
            if source.exists():
                data = md.readMeta(source)
            else:
                source = None
        meta = None
        if data is not None:
            meta = md.engineMeta(data)
        ret = {"csv": str(csvPath), "meta": meta, "source": None if source is None else str(source), "outside": None, "outsideChecked": False}
        return ret

    def _openChosen(self, path):
        try:
            self._pendingOpen = self._pendingFrom(path)
        except (OSError, UnicodeDecodeError, ValueError) as e:
            logging.error(f"could not open {path}: {logText(e)}")
            ret = self._state(opened=False, openFailed={"fileName": Path(path).name, "detail": errorDetail(e)})
            return ret
        if self._pendingOpen["meta"] is None:
            logging.info(f"{self._pendingOpen['csv']} has no metadata")
            ret = self._state(opened=False, metaMissing=self._metaMissingInfo())
            return ret
        ret = self._checkPending()
        return ret

    def _newFile(self, discard, fileFormat, protected):
        profile = self._activeProfile()
        if fileFormat is None:
            fileFormat = profile["fileFormat"]
        if protected is None:
            protected = profile["csvProtected"]
        if fileFormat not in st.FILE_FORMATS:
            raise ValueError(f"unknown file format: {fileFormat}")
        with self._lock:
            blocked = self._readyToSwitch(discard)
            if blocked is not None:
                return blocked
        # New asks where to save first and writes the file at once, so the automatic saves cover it from the first count (S8.8). Cancelling the Save dialog cancels New, and the open file stays open.
        path = self._askSavePath(fileFormat)
        with self._lock:
            if path is None:
                ret = self._state(created=False)
                return ret
            blocked = self._readyToSwitch(discard)
            if blocked is not None:
                return blocked
            previous = self._session.sessionValues()
            previousFiles = dict(self._session.meta["fileValues"])
            try:
                self._closeCurrent()
            except SwitchBlocked as e:
                return self._blockedState(e)
            self._resetFileState()
            self._pendingOpen = None
            self._change("new", layout=profile["columns"], fileValues=self._startFileValues(previousFiles), fileFormat=md.formatOf(path), csvProtected=bool(protected) and md.formatOf(path) == "csv")
            self._startSession(previous=previous, fresh=True)
            try:
                self._writeTo(path)
            except md.MetaNotSaved as e:
                logging.error(f"created {path}, but not its metadata file: {logText(e)}")
                self._saveError = saveErrorInfo(e)
                self._scheduleTimer(self._retrySeconds)
            except (OSError, df.CheckFailed) as e:
                logging.error(f"could not create {path}: {logText(e)}")
                ret = self._state(withRecords=True, created=False, saveAsFailed={"fileName": Path(path).name, "kind": saveErrorKind(e), "detail": errorDetail(e)})
                return ret
            self._session.filePath = str(path)
            self._session.fileFormat = md.formatOf(path)
            logging.info(f"created {path}")
            ret = self._state(withRecords=True, created=True)
            return ret

    def _openFile(self, discard):
        with self._lock:
            blocked = self._readyToSwitch(discard)
            if blocked is not None:
                return blocked
        path = self._askOpenPath()
        with self._lock:
            if path is None:
                ret = self._state(opened=False)
                return ret
            ret = self._openChosen(path)
            return ret

    def _openPath(self, path):
        ret = self._openChosen(path)
        return ret

    def _metaMissingInfo(self):
        path = self._pendingOpen["csv"]
        ret = {"fileName": Path(path).name, "metaName": md.metaPathFor(path).name, "workbook": md.isWorkbook(path)}
        return ret

    def _locateMeta(self):
        pending = self._pendingOpen
        if pending is None:
            raise ValueError("there is no file waiting for its metadata file")
        if md.isWorkbook(pending["csv"]):
            raise ValueError("a workbook keeps its metadata on its own Metadata sheet")
        path = self._askMetaPath()
        with self._lock:
            if path is None:
                ret = self._state(opened=False, metaMissing=self._metaMissingInfo())
                return ret
            try:
                data = md.readMeta(path)
            except (OSError, UnicodeDecodeError, ValueError) as e:
                logging.error(f"could not read the metadata file {path}: {logText(e)}")
                ret = self._state(opened=False, locateFailed={"fileName": Path(path).name, "detail": errorDetail(e)}, metaMissing=self._metaMissingInfo())
                return ret
            pointed = md.csvOf(path, data)
            if pointed.exists() and not pointed.samefile(pending["csv"]):
                ret = self._state(opened=False, locateFailed={"fileName": Path(path).name, "other": pointed.name}, metaMissing=self._metaMissingInfo())
                return ret
            pending["meta"] = md.engineMeta(data)
            pending["source"] = str(path)
            logging.info(f"located the metadata file {path} for {pending['csv']}")
            ret = self._checkPending()
            return ret

    def _continueOpen(self):
        if self._pendingOpen is None:
            raise ValueError("there is no file waiting for its metadata file")
        logging.info(f"opening {self._pendingOpen['csv']} with a new metadata file")
        ret = self._checkPending()
        return ret

    def _renamesFromProfile(self, pending, header):
        # #21: a file with no metadata file comes from step 4. A column the profile renamed when it was read (#10, recorded in renamedFrom) is renamed in the file to match, so its counts aren't read as Counter's IDs.
        if pending["meta"] is not None:
            return {}
        profile = self._activeProfile()
        names = list(map(tr.cleanText, header))
        ret = {}
        known = cl.everyId(profile["columns"])
        for columnId, old in profile.get("renamedFrom", {}).items():
            if columnId not in known:
                continue
            column = cl.columnById(profile["columns"], columnId)
            if old in names and column["name"] not in names:
                ret[old] = column["name"]
        if ret:
            logging.info(f"{pending['csv']}: renaming {ret} to follow the profile {profile['name']}")
        return ret

    def _answerCase(self, same):
        pending = self._pendingOpen
        if pending is None or "caseMatches" not in pending:
            raise ValueError("there is no file waiting for an answer about its columns")
        if same:
            pending["caseRenames"] = dict(map(lambda x: (x["found"], x["profile"]), pending["caseMatches"]))
        else:
            pending["caseRenames"] = {}
        logging.info(f"{pending['csv']}: the user said the columns are {'the same' if same else 'different'}")
        ret = self._checkPending()
        return ret

    def _cancelOpen(self):
        self._pendingOpen = None
        self._pendingCheck = None
        ret = self._state()
        return ret

    def _cleanUpFile(self):
        pending = self._pendingOpen
        if pending is None or self._pendingCheck is None:
            raise ValueError("there is no file waiting for Clean up")
        path = pending["csv"]
        unknownId = en.makeSessionId(self._session.now())
        try:
            frame, edits, newSessions = md.cleanUp(path, self._activeProfile()["columns"], pending["meta"], unknownId, VERSION, {**pending.get("autoRenames", {}), **pending.get("caseRenames", {})})
        except (OSError, df.CheckFailed) as e:
            logging.error(f"could not clean up {path}: {logText(e)}")
            ret = self._state(cleanUpFailed={"fileName": Path(path).name, "kind": saveErrorKind(e), "detail": errorDetail(e)})
            return ret
        logging.info(f"cleaned up {path}: {len(edits)} changes, new unknown sessions {newSessions}")
        if pending["meta"] is not None:
            pending["meta"]["sessions"].extend(map(en.unknownSession, newSessions))
        try:
            notice = self._openPending(edits=edits)
        except SwitchBlocked as e:
            return self._blockedState(e)
        ret = self._state(withRecords=True, opened=True, cleaned=True, columnsNotice=notice)
        return ret

    def _cancelFileCheck(self):
        self._pendingCheck = None
        self._pendingOpen = None
        ret = self._state()
        return ret

    def _saveNow(self):
        saved = self._save()
        ret = self._state(saved=saved)
        return ret

    def _saveAsMeta(self, path, protected):
        session = self._session
        meta = copy.deepcopy(session.meta)
        meta["csvProtected"] = bool(protected) and md.formatOf(path) == "csv"
        if session.filePath is not None:
            meta["savedAs"].append({"time": session.now(), "session": session.sessionId, "from": Path(session.filePath).name, "fromFormat": session.fileFormat, "to": Path(path).name, "toFormat": md.formatOf(path)})
        return meta

    def _saveAs(self, fileFormat, protected):
        session = self._session
        if fileFormat is None:
            fileFormat = session.fileFormat
        if protected is None:
            protected = session.meta["csvProtected"]
        if fileFormat not in st.FILE_FORMATS:
            raise ValueError(f"unknown file format: {fileFormat}")
        path = self._askSavePath(fileFormat)
        with self._lock:
            if path is None:
                ret = self._state(saved=False)
                return ret
            try:
                self._writeTo(path, self._saveAsMeta(path, protected))
            except md.MetaNotSaved as e:
                logging.error(f"saved as {path}, but not its metadata file: {logText(e)}")
                self._saveError = saveErrorInfo(e)
                self._scheduleTimer(self._retrySeconds)
                ret = self._state(saved=True)
                return ret
            except (OSError, df.CheckFailed) as e:
                logging.error(f"could not save as {path}: {logText(e)}")
                ret = self._state(saved=False, saveAsFailed={"fileName": Path(path).name, "kind": saveErrorKind(e), "detail": errorDetail(e)})
                return ret
            if session.filePath is not None:
                logging.info(f"saved {session.filePath} as {path}")
            session.filePath = str(path)
            session.fileFormat = md.formatOf(path)
            ret = self._state(saved=True)
            return ret

    # ---------- counting ----------

    def _count(self, columnId):
        if not cl.isCounting(self._session.layout, columnId):
            raise ValueError(f"not a counting column: {columnId}")
        # D8.1 (#8, replacing D5.8): counting is never refused. Required fields are checked when the record is finished.
        reached = self._change("count", column=columnId)
        ret = self._state(targetAlert=reached)
        return ret

    def _undo(self):
        category = self._change("undo")
        ret = self._state(changed=category)
        return ret

    def _redo(self):
        category, reached = self._change("redo")
        ret = self._state(changed=category, targetAlert=reached)
        return ret

    def _finishRecord(self):
        missing = self._session.requiredMissing()
        if self._session.counted() > 0 and missing:
            ret = self._state(finished=False, requiredMissing={"names": missing, "action": "finish"})
            return ret
        finished = self._change("finish")
        if finished:
            self._save()
        ret = self._state(withRecords=True, finished=finished)
        return ret

    def _clearCounts(self):
        self._change("clear")
        ret = self._state()
        return ret

    def _fieldOf(self, fieldId):
        ret = cl.fieldById(self._session.layout, fieldId)
        return ret

    def _setFieldValue(self, fieldId, value):
        field = self._fieldOf(fieldId)
        try:
            parsed = fd.parseValue(field, value)
        except fd.ValueProblem as e:
            ret = self._state(fieldProblem=valueProblemView(field, e))
            return ret
        if field["level"] == "file":
            ret = self._setFileValue(field, parsed)
        elif field["level"] == "session":
            ret = self._setSessionValue(field, parsed)
        else:
            ret = self._setRecordValue(field, parsed)
        return ret

    def _setRecordValue(self, field, value):
        if cl.cellText(value) == cl.cellText(self._session.current.get(field["name"])):
            ret = self._state(fieldChanged=False)
            return ret
        hadCounts = self._session.counted() > 0
        finishes = hadCounts and len(cl.resetBy(self._session.layout, field["id"])) > 0
        missing = self._session.requiredMissing()
        if finishes and missing:
            ret = self._state(fieldChanged=False, requiredMissing={"names": missing, "action": "finish"})
            return ret
        self._change("field", field=field["id"], value=value)
        if finishes:
            self._save()
        ret = self._state(withRecords=True, fieldChanged={"name": field["name"], "value": cl.cellText(value), "finished": finishes, "resets": cl.resetBy(self._session.layout, field["id"])})
        return ret

    def _setSessionValue(self, field, value):
        old = self._session.sessionValues().get(field["name"])
        if cl.cellText(value) == cl.cellText(old):
            ret = self._state(fieldChanged=False)
            return ret
        if self._session.counted() > 0:
            ret = self._state(fieldChanged=False, sessionBlocked={"name": field["name"]})
            return ret
        self._startSession(overrides={field["name"]: value})
        self._rememberCarried()
        ret = self._state(fieldChanged={"name": field["name"], "value": cl.cellText(value), "session": True})
        return ret

    def _setFileValue(self, field, value):
        old = self._session.meta["fileValues"].get(field["name"])
        if cl.cellText(value) == cl.cellText(old):
            ret = self._state(fieldChanged=False)
            return ret
        self._change("fileValue", name=field["name"], value=value)
        self._rememberCarried()
        ret = self._state(fieldChanged={"name": field["name"], "value": cl.cellText(value), "file": True})
        return ret

    def _setOperator(self, value):
        operator = tr.cleanText(value)
        if operator == self._session.operator():
            ret = self._state(operatorChanged=False)
            return ret
        if self._session.counted() > 0:
            ret = self._state(operatorChanged=False, sessionBlocked={"name": self._strings["labels"]["operator"]})
            return ret
        self._updateSettings(operator=operator)
        self._startSession(operator=operator)
        ret = self._state(operatorChanged={"operator": operator})
        return ret

    def _setTarget(self, value, scope):
        try:
            target = en.parseTarget(value)
        except ValueError:
            ret = self._state(targetValid=False)
            return ret
        if scope is None:
            if len(self._session.records) > 0 and self._session.lowersBelowValue(target):
                ret = self._state(targetValid=True, targetChoice={"target": target})
                return ret
            scope = "all"
        reached = self._change("target", value=target, scope=scope)
        extra = {}
        kept = self._keepTarget(target)
        if kept is not None:
            extra["targetKept"] = kept
        ret = self._state(targetValid=True, targetAlert=reached, **extra)
        return ret

    def _keepTarget(self, target):
        # #3 (D8.2): the target typed in the main window is the profile's saved target. A profile that can't be saved keeps it for this run, and the page says so.
        profile = self._activeProfile()
        if target == profile["target"]:
            return None
        if profile["example"]:
            ret = {"profile": profile["name"], "reason": "example"}
            return ret
        try:
            self._profiles.update(profile["id"], target=target)
        except st.ReadOnly as e:
            ret = {"profile": profile["name"], "reason": "issued", "source": e.source}
            return ret
        except OSError as e:
            logging.error(f"could not save the target of {profile['name']}: {logText(e)}")
            ret = {"profile": profile["name"], "reason": "notSaved", "detail": errorDetail(e)}
            return ret
        logging.info(f"profile {profile['name']}: the target is now {target}")
        return None

    def _handEdit(self, recordId, column, value, confirmed):
        session = self._session
        kinds = cl.columnKinds(session.layout, session.fileColumns)
        if kinds.get(column) not in ("counting", "field"):
            raise ValueError(f"{column} can't be corrected by hand")
        try:
            if kinds[column] == "counting":
                parsed = countProblem(value)
            else:
                parsed = fd.parseValue(cl.fieldByName(session.layout, column), value)
        except fd.ValueProblem as e:
            ret = self._state(fieldProblem={"name": column, "kind": e.kind, **e.details})
            return ret
        index = session.rowOf(recordId)
        old = cl.cellText(session.records.iloc[index][column])
        if old == cl.cellText(parsed):
            ret = self._state(handEdited=False)
            return ret
        if not confirmed:
            ret = self._state(confirmHandEdit={"recordId": recordId, "column": column, "old": old, "new": cl.cellText(parsed), "row": index + 1})
            return ret
        self._change("handEdit", recordId=recordId, column=column, value=parsed)
        logging.info(f"hand edit: {column} of {recordId} from {old!r} to {cl.cellText(parsed)!r}")
        self._save()
        ret = self._state(withRecords=True, handEdited={"recordId": recordId, "column": column, "old": old, "new": cl.cellText(parsed)})
        return ret

    def _setZoom(self, factor):
        self._zoom = clampZoom(factor)
        if self._zoom != self._settings["zoom"]:
            self._updateSettings(zoom=self._zoom)
        if self._window is not None:
            from System import Action

            self._window.native.Invoke(Action(functools.partial(setZoomFactor, self._window, self._zoom)))
        ret = self._zoom
        return ret

    # ---------- profiles and keys ----------

    def _setLayout(self, layout):
        labels = km.normalLayout(layout)
        if labels != self._layout:
            logging.info(f"keyboard layout labels changed: {len(labels)} keys, KeyQ is {labels.get('KeyQ')!r}")
        self._layout = labels
        ret = self._profilesResult()
        return ret

    def _fileInUse(self):
        # A file with no records yet (a New file, say) holds nothing to protect: it simply takes the active profile's columns.
        ret = len(self._session.records) > 0 or self._session.counted() > 0
        return ret

    def _followActiveColumns(self):
        layout = self._activeProfile()["columns"]
        if layout == self._session.layout:
            return None
        before = self._session.records.copy()
        self._change("columns", layout=layout, renames={})
        ret = self._session.columnReport(before)
        logging.info(f"the records now use the columns of {self._activeProfile()['name']}: {ret}")
        return ret

    def _switchProfile(self, profileId, mode):
        profile = self._profiles.get(profileId)
        if profileId == self._settings["profile"]:
            ret = self._profilesResult(switched=False)
            return ret
        if self._session.counted() > 0:
            ret = self._profilesResult(switched=False, switchBlocked=True)
            return ret
        differs = cl.signature(profile["columns"]) != cl.signature(self._session.layout)
        if differs and self._fileInUse() and mode != "useHere":
            ret = self._profilesResult(switched=False, switchChoice={"profileId": profileId, "name": profile["name"]})
            return ret
        self._updateSettings(profile=profileId)
        report = self._followActiveColumns()
        if profile["target"] != self._session.target or profile["target"] != self._session.current[cl.TARGET]:
            self._change("target", value=profile["target"], scope="all")
        self._startSession()
        if self._session.filePath is not None:
            self._save()
        logging.info(f"switched to the profile {profile['name']}")
        notice = None
        if differs and self._fileInUse() and report is not None and hasDifferences(report):
            notice = {"fileName": self._state()["fileName"], **report}
        ret = self._profilesResult(withRecords=True, switched=True, rareKeys=km.rareLabels(profile["keyMap"], self._layout, self._strings), columnsNotice=notice)
        return ret

    # ---------- columns and fields ----------

    def _columnsTarget(self, profileId):
        profile = self._profiles.editable(profileId)
        active = profileId == self._settings["profile"]
        ret = (profile, active)
        return ret

    def _columnsBlocked(self, active):
        ret = active and self._session.counted() > 0
        return ret

    def _greyedNames(self, active):
        if not active:
            return []
        kinds = cl.columnKinds(self._session.layout, self._session.fileColumns)
        ret = list(filter(lambda x: kinds[x] == "other", self._session.fileColumns))
        return ret

    def _checkFileName(self, active, name, kind, field=None):
        matches = list(filter(lambda x: cl.nameKey(x) == cl.nameKey(name), self._greyedNames(active)))
        if not matches:
            return False
        found = matches[0]
        values = [*self._session.records[found], self._session.current.get(found)]
        recorded = self._session.columnKind(found)
        if kind == "counting":
            fits = all(map(wholeOrEmpty, values))
        elif kind == "field":
            fits = all(map(lambda x: fitsField(field, x), values))
        else:
            fits = False
        adoptable = recorded in ADOPTABLE_KINDS.get(kind, [])
        if found == name and adoptable and fits:
            return True
        if kind in ADOPTABLE_KINDS and not adoptable:
            raise cl.ColumnProblem("nameInFileKind", name=found, recordedName=self._strings["recordedKinds"][recorded])
        raise cl.ColumnProblem("nameInFile", name=found)

    def _fileInfo(self, active):
        inUse = active and self._fileInUse()
        ret = {"inUse": inUse, "fileName": self._state()["fileName"], "rows": len(self._session.records)}
        return ret

    def _applyColumns(self, profileId, layout, renames=None):
        self._profiles.setColumns(profileId, layout)
        if profileId == self._settings["profile"]:
            self._change("columns", layout=layout, renames=renames or {})
            if self._session.filePath is not None:
                self._save()

    def _columnsResult(self, **extra):
        ret = self._profilesResult(withRecords=True, **extra)
        return ret

    def _addColumn(self, profileId, name):
        profile, active = self._columnsTarget(profileId)
        if self._columnsBlocked(active):
            ret = self._columnsResult(columnsBlocked=True)
            return ret
        try:
            layout, columnId = cl.addCounting(profile["columns"], name)
            clean = cl.nameOf(layout, columnId)
            adopted = self._checkFileName(active, clean, "counting")
        except cl.ColumnProblem as e:
            ret = self._columnsResult(columnProblem=problemView(e))
            return ret
        self._applyColumns(profileId, layout)
        logging.info(f"profile {profile['name']}: added the counting column {clean} ({columnId}), reusing the file's column: {adopted}")
        ret = self._columnsResult(columnAdded={"name": clean, "adopted": adopted})
        return ret

    def _renameColumn(self, profileId, columnId, name, confirmed):
        profile, active = self._columnsTarget(profileId)
        if self._columnsBlocked(active):
            ret = self._columnsResult(columnsBlocked=True)
            return ret
        old = cl.nameOf(profile["columns"], columnId)
        try:
            layout = cl.renameColumn(profile["columns"], columnId, name)
            new = cl.nameOf(layout, columnId)
            self._checkFileName(active, new, "rename")
        except cl.ColumnProblem as e:
            ret = self._columnsResult(columnProblem=problemView(e))
            return ret
        level = None
        if cl.isField(layout, columnId):
            level = cl.fieldById(layout, columnId)["level"]
        if not confirmed:
            info = {"old": old, "new": new, "level": level, "dependents": [*cl.dependents(profile["columns"], columnId), *cl.resetBy(profile["columns"], columnId)], **self._fileInfo(active)}
            ret = self._columnsResult(confirmRename=info)
            return ret
        self._applyColumns(profileId, layout, {old: new})
        logging.info(f"profile {profile['name']}: renamed {old} to {new}, in the open file too: {active}")
        ret = self._columnsResult(columnRenamed={"old": old, "new": new})
        return ret

    def _removeColumn(self, profileId, columnId, confirmed):
        profile, active = self._columnsTarget(profileId)
        if self._columnsBlocked(active):
            ret = self._columnsResult(columnsBlocked=True)
            return ret
        try:
            if cl.isField(profile["columns"], columnId):
                layout, report = cl.removeField(profile["columns"], columnId)
            else:
                layout, report = cl.removeColumn(profile["columns"], columnId)
        except cl.ColumnProblem as e:
            ret = self._columnsResult(columnProblem=problemView(e))
            return ret
        if not confirmed:
            ret = self._columnsResult(confirmRemove={**report, **self._fileInfo(active)})
            return ret
        self._applyColumns(profileId, layout)
        logging.info(f"profile {profile['name']}: removed {report}")
        ret = self._columnsResult(columnRemoved=report)
        return ret

    def _moveColumn(self, profileId, columnId, step):
        profile, active = self._columnsTarget(profileId)
        if self._columnsBlocked(active):
            ret = self._columnsResult(columnsBlocked=True)
            return ret
        try:
            layout = cl.moveColumn(profile["columns"], columnId, int(step))
        except cl.ColumnProblem as e:
            ret = self._columnsResult(columnProblem=problemView(e))
            return ret
        if layout != profile["columns"]:
            self._applyColumns(profileId, layout)
            logging.info(f"profile {profile['name']}: moved {cl.nameOf(layout, columnId)} by {step}")
        ret = self._columnsResult()
        return ret

    def _saveCalculated(self, profileId, columnId, definition, confirmed):
        profile, active = self._columnsTarget(profileId)
        if self._columnsBlocked(active):
            ret = self._columnsResult(columnsBlocked=True)
            return ret
        old = profile["columns"]
        try:
            layout, savedId = cl.saveCalculated(old, columnId, definition)
            name = cl.nameOf(layout, savedId)
            if columnId is None or name != cl.nameOf(old, columnId):
                self._checkFileName(active, name, "calculated")
        except cl.ColumnProblem as e:
            ret = self._columnsResult(columnProblem=problemView(e))
            return ret
        info = self._fileInfo(active)
        if columnId is not None:
            before = cl.readableDefinition(old, cl.columnById(old, columnId))
            after = cl.readableDefinition(layout, cl.columnById(layout, columnId))
            renamed = before["name"] != after["name"]
            redefined = {**before, "name": ""} != {**after, "name": ""}
            if not confirmed and (renamed or (redefined and info["inUse"])):
                confirm = {"old": before["name"], "new": after["name"], "renamed": renamed, "redefined": redefined, "dependents": cl.dependents(old, columnId), **info}
                ret = self._columnsResult(confirmCalculated=confirm)
                return ret
        self._applyColumns(profileId, layout)
        logging.info(f"profile {profile['name']}: saved the calculated column {cl.readableDefinition(layout, cl.columnById(layout, savedId))}")
        ret = self._columnsResult(calculatedSaved={"name": name, "added": columnId is None})
        return ret

    def _saveField(self, profileId, fieldId, definition, confirmed):
        profile, active = self._columnsTarget(profileId)
        if self._columnsBlocked(active):
            ret = self._columnsResult(columnsBlocked=True)
            return ret
        old = profile["columns"]
        try:
            layout, savedId = cl.saveField(old, fieldId, definition)
            field = cl.fieldById(layout, savedId)
            if fieldId is None or field["level"] != cl.fieldById(old, fieldId)["level"]:
                self._checkFileName(active, field["name"], "field", field)
        except cl.ColumnProblem as e:
            ret = self._columnsResult(columnProblem=problemView(e))
            return ret
        info = self._fileInfo(active)
        if fieldId is not None and not confirmed and info["inUse"]:
            before = cl.readableField(old, cl.fieldById(old, fieldId))
            after = cl.readableField(layout, field)
            if before != after and (before["level"] == "record" or after["level"] == "record"):
                confirm = {"name": field["name"], "oldLevel": before["level"], "newLevel": after["level"], **info}
                ret = self._columnsResult(confirmField=confirm)
                return ret
        self._applyColumns(profileId, layout)
        logging.info(f"profile {profile['name']}: saved the field {cl.readableField(layout, field)}")
        ret = self._columnsResult(fieldSaved={"name": field["name"], "added": fieldId is None})
        return ret

    def _addPercentColumns(self, profileId, sumId):
        profile, active = self._columnsTarget(profileId)
        if self._columnsBlocked(active):
            ret = self._columnsResult(columnsBlocked=True)
            return ret
        nameFormat = self._strings["labels"]["percentName"]
        try:
            layout, added, skipped = cl.percentColumns(profile["columns"], sumId, nameFormat, self._greyedNames(active))
        except cl.ColumnProblem as e:
            ret = self._columnsResult(columnProblem=problemView(e))
            return ret
        if added:
            self._applyColumns(profileId, layout)
        logging.info(f"profile {profile['name']}: % columns against {cl.nameOf(layout, sumId)}: added {added}, skipped {skipped}")
        ret = self._columnsResult(percentAdded={"added": added, "skipped": skipped})
        return ret

    def _setTargetColumn(self, profileId, columnId):
        profile, active = self._columnsTarget(profileId)
        if self._columnsBlocked(active):
            ret = self._columnsResult(columnsBlocked=True)
            return ret
        try:
            layout = cl.setTarget(profile["columns"], columnId)
        except cl.ColumnProblem as e:
            ret = self._columnsResult(columnProblem=problemView(e))
            return ret
        if layout != profile["columns"]:
            self._applyColumns(profileId, layout)
            logging.info(f"profile {profile['name']}: the target now compares against {cl.nameOf(layout, columnId)}")
        ret = self._columnsResult()
        return ret

    def _editProfile(self, profileId):
        self._profiles.get(profileId)
        self._editId = profileId
        ret = self._profilesResult()
        return ret

    def _copyProfile(self, profileId, name):
        try:
            profile = self._profiles.copy(profileId, name)
        except st.NameProblem as e:
            ret = self._profilesResult(nameProblem=e.kind)
            return ret
        self._editId = profile["id"]
        ret = self._profilesResult(copied=profile["name"])
        return ret

    def _renameProfile(self, profileId, name):
        try:
            profile = self._profiles.rename(profileId, name)
        except st.NameProblem as e:
            ret = self._profilesResult(nameProblem=e.kind)
            return ret
        ret = self._profilesResult(renamed=profile["name"])
        return ret

    def _deleteProfile(self, profileId):
        if profileId == self._settings["profile"]:
            ret = self._profilesResult(deleteBlocked=True)
            return ret
        name = self._profiles.get(profileId)["name"]
        self._profiles.delete(profileId)
        ret = self._profilesResult(deleted=name)
        return ret

    def _setProfileHand(self, profileId, hand):
        if hand not in km.HANDS:
            raise ValueError(f"unknown hand: {hand}")
        self._profiles.update(profileId, hand=hand)
        ret = self._profilesResult()
        return ret

    def _setProfileFormat(self, profileId, fileFormat, protected):
        if fileFormat not in st.FILE_FORMATS:
            raise ValueError(f"unknown file format: {fileFormat}")
        self._profiles.update(profileId, fileFormat=fileFormat, csvProtected=bool(protected))
        logging.info(f"profile {self._profiles.get(profileId)['name']}: new files are {fileFormat}, CSV protected {bool(protected)}")
        ret = self._profilesResult()
        return ret

    def _setColumnColor(self, profileId, columnId, color):
        profile, active = self._columnsTarget(profileId)
        try:
            layout = cl.setColor(profile["columns"], columnId, color)
        except cl.ColumnProblem as e:
            ret = self._columnsResult(columnProblem=problemView(e))
            return ret
        if layout != profile["columns"]:
            self._applyColumns(profileId, layout)
            logging.info(f"profile {profile['name']}: {cl.nameOf(layout, columnId)} is now coloured {color}")
        ret = self._columnsResult(colorSet={"name": cl.nameOf(layout, columnId), "color": cl.columnById(layout, columnId).get("color")})
        return ret

    def _setProfileTarget(self, profileId, value):
        try:
            target = en.parseTarget(value)
        except ValueError:
            ret = self._profilesResult(profileTargetValid=False)
            return ret
        self._profiles.update(profileId, target=target)
        if profileId == self._settings["profile"] and target != self._session.target:
            if self._session.counted() == 0:
                scope = "all"
            else:
                scope = "new"
            self._change("target", value=target, scope=scope)
        ret = self._profilesResult(profileTargetValid=True)
        return ret

    def _checkKey(self, profileId, action, binding, mode):
        profile = self._profiles.get(profileId)
        names = cl.namesById(profile["columns"])
        ret = {"check": km.checkKey(profile["keyMap"], names, action, binding, mode, profile["hand"], self._layout, self._strings)}
        return ret

    def _assignKey(self, profileId, action, binding, mode):
        profile = self._profiles.editable(profileId)
        keyMap, removed = km.assignKey(profile["keyMap"], action, binding, mode)
        self._profiles.update(profileId, keyMap=keyMap)
        names = cl.namesById(profile["columns"])
        assigned = {
            "label": km.bindingLabel(km.normalBinding(binding), self._layout, self._strings),
            "name": km.actionName(action, names, self._strings),
            "removedFrom": list(map(lambda x: km.actionName(x, names, self._strings), removed)),
        }
        logging.info(f"profile {profile['name']}: {mode} {action} key {binding}, removed from {removed}")
        ret = self._profilesResult(assigned=assigned)
        return ret

    def _removeKey(self, profileId, action, index):
        profile = self._profiles.editable(profileId)
        self._profiles.update(profileId, keyMap=km.removeKey(profile["keyMap"], action, int(index)))
        ret = self._profilesResult()
        return ret

    # ---------- sharing profiles ----------

    def _exportProfile(self, profileId, sections, issue, source):
        profile = self._profiles.get(profileId)
        try:
            blocks, releases, report = sh.exportPlan(profile, self._profiles.issuedOf(profile), sections or [], bool(issue), source)
        except sh.ImportProblem as e:
            ret = self._profilesResult(exportProblem=problemView(e))
            return ret
        path = self._askExportPath(sh.exportFileName(profile["name"]))
        if path is None:
            ret = self._profilesResult(exported=None)
            return ret
        # #30: record the release first. If that fails nothing is exported; once recorded, a version is never issued again, even if the file then can't be written.
        if releases != profile["releases"]:
            try:
                self._profiles.update(profileId, releases=releases)
            except OSError as e:
                logging.error(f"could not record the release in the profile {profile['name']}: {logText(e)}")
                ret = self._profilesResult(exportFailed={"fileName": self._profiles.pathOf(profileId).name, "detail": errorDetail(e)})
                return ret
        try:
            ut.saveJson(path, sh.exportDocument(profile, blocks, datetime.now(), VERSION))
        except OSError as e:
            logging.error(f"could not write the export {path}: {logText(e)}")
            ret = self._profilesResult(exportFailed={"fileName": Path(path).name, "detail": errorDetail(e)})
            return ret
        logging.info(f"exported {list(blocks)} of the profile {profile['name']} to {path}: {report}")
        ret = self._profilesResult(exported={"fileName": Path(path).name, "sections": report})
        return ret

    def _chooseImport(self):
        path = self._askImportPath()
        if path is None:
            ret = self._profilesResult(importPreview=None)
            return ret
        try:
            data = sh.readFile(path)
        except sh.ImportProblem as e:
            logging.error(f"could not import {path}: {e}")
            ret = self._profilesResult(importProblem=problemView(e))
            return ret
        self._pendingImport = {"path": str(path), "data": data}
        logging.info(f"chose the profile file {path}: {list(data['sections'])}")
        ret = self._profilesResult(importPreview=sh.preview(self._profiles, data, Path(path).name))
        return ret

    def _checkActiveNames(self, old, new):
        oldIds = cl.everyId(old)
        for item in cl.allNamed(new):
            if item["id"] in oldIds and cl.nameOf(old, item["id"]) == item["name"]:
                continue
            if item["id"] in oldIds:
                kind = "rename"
            elif cl.isField(new, item["id"]):
                kind = "field"
            elif cl.isCounting(new, item["id"]):
                kind = "counting"
            else:
                kind = "calculated"
            if kind == "field" and item["level"] != "record":
                continue
            self._checkFileName(True, item["name"], kind, item)

    def _activeImport(self, plan):
        activeId = self._settings["profile"]
        found = list(filter(lambda x: x["id"] == activeId, [plan["profile"], *plan["others"]]))
        if not found:
            return None
        new = found[0]
        old = self._activeProfile()
        if st.changedSections(old, new) == [] and new["issued"] == old["issued"]:
            return None
        if self._session.counted() > 0:
            raise sh.ImportProblem("countsInRecord", profile=old["name"])
        columns = new["columns"] != old["columns"]
        if columns:
            try:
                self._checkActiveNames(old["columns"], new["columns"])
            except cl.ColumnProblem as e:
                raise sh.ImportProblem("column", profile=old["name"], section=None, name=None, problem=problemView(e))
        renames = {}
        for item in cl.allNamed(new["columns"]):
            if item["id"] in cl.everyId(old["columns"]) and cl.nameOf(old["columns"], item["id"]) != item["name"]:
                renames[cl.nameOf(old["columns"], item["id"])] = item["name"]
        info = self._fileInfo(True)
        changes = {"added": [], "removed": [], "renamed": [], "redefined": []}
        for part in ("fields", "counting", "calculated"):
            partChanges = sh.itemChanges(old["columns"][part], new["columns"][part])
            for key in changes:
                changes[key].extend(partChanges[key])
        ret = {"profile": new, "name": old["name"], "columns": columns, "renames": renames, "confirm": columns and info["inUse"], **info, **changes}
        return ret

    def _applyToSession(self, active):
        new = active["profile"]
        if active["columns"]:
            self._change("columns", layout=new["columns"], renames=active["renames"])
        if new["target"] != self._session.target:
            self._change("target", value=new["target"], scope="all")
        self._startSession()
        if self._session.filePath is not None:
            self._save()
        logging.info(f"the open file follows the imported changes to {new['name']}: renamed {active['renames']}")

    def _importSummary(self, plan):
        ret = {
            "name": plan["profile"]["name"],
            "isNew": plan["isNew"],
            "changed": plan["changes"],
            "upToDate": plan["upToDate"],
            "updates": plan["updates"],
            "dropped": list(filter(lambda x: x.get("change", "dropped") == "dropped", plan["dropped"])),
            "restored": list(filter(lambda x: x.get("change") == "restored", plan["dropped"])),
            "notRestored": list(filter(lambda x: x.get("change") == "notRestored", plan["dropped"])),
            "keyless": plan["keyless"],
        }
        return ret

    def _applyImport(self, sections, destination, confirmed, sameColumns=False):
        pending = self._pendingImport
        if pending is None:
            raise ValueError("no profile file has been chosen")
        context = {"labels": self._layout, "strings": self._strings}
        try:
            plan = sh.planImport(self._profiles, pending["data"], sections or [], destination or {}, context)
            active = self._activeImport(plan)
        except sh.ImportProblem as e:
            logging.info(f"refused to import {pending['path']}: {e}")
            ret = self._profilesResult(importProblem=problemView(e))
            return ret
        if not plan["changes"]:
            self._pendingImport = None
            ret = self._profilesResult(imported=self._importSummary(plan))
            return ret
        if plan["ambiguous"] and not sameColumns:
            ret = self._profilesResult(sameColumnQuestion={"columns": plan["ambiguous"], "name": plan["profile"]["name"]})
            return ret
        openFile = None
        if active is not None and active["confirm"]:
            openFile = dict(filter(lambda x: x[0] not in ("profile", "renames"), active.items()))
        if not confirmed and (plan["replaced"] or plan["replacedIssued"] or plan["readOnly"] or plan["warnings"] or openFile):
            ask = {"replaced": plan["replaced"], "replacedIssued": plan["replacedIssued"], "readOnly": plan["readOnly"], "warnings": plan["warnings"], "openFile": openFile, "name": plan["profile"]["name"]}
            ret = self._profilesResult(confirmImport=ask)
            return ret
        self._profiles.commit([plan["profile"], *plan["others"]], plan["records"])
        self._pendingImport = None
        if active is not None:
            self._applyToSession(active)
        if plan["isNew"]:
            self._editId = plan["profile"]["id"]
        summary = self._importSummary(plan)
        logging.info(f"imported {pending['path']} into {plan['profile']['name']}: {summary}")
        ret = self._profilesResult(withRecords=True, imported=summary)
        return ret

    def _cancelImport(self):
        self._pendingImport = None
        ret = self._profilesResult()
        return ret

    def _makePersonalCopy(self, profileId, section):
        self._profiles.makePersonal(profileId, section)
        if profileId == self._settings["profile"] and self._session.counted() == 0:
            self._startSession()
        ret = self._profilesResult(personalCopy={"section": section})
        return ret

    def _setSound(self, on):
        self._soundOn = bool(on)
        self._updateSettings(soundOn=self._soundOn)
        ret = self._soundOn
        return ret

    def _helpPage(self):
        markdown = hp.GUIDE_FILE.read_text(encoding="utf-8")
        page = hp.renderMarkdown(markdown)
        places = hp.loadPlaces()
        missing = hp.missingSections(places, markdown)
        if missing:
            logging.error(f"help places name sections the guide doesn't have: {', '.join(missing)}")
        ret = {
            "html": page,
            "contents": hp.contents(page),
            "places": hp.placeSections(places, markdown),
            "quickStart": hp.quickStartHtml(),
            "quickStartAtStart": self._userSettings["quickStartAtStart"],
        }
        return ret

    def _helpSearch(self, query):
        page, matches = hp.markMatches(hp.guideHtml(), str(query))
        ret = {"query": query, "html": page, "matches": matches}
        return ret

    def _setQuickStartAtStart(self, on):
        # D8.2: the choice is kept between runs; where it can't be saved it lasts the run and the page says so.
        self._userSettings = {**self._userSettings, "quickStartAtStart": bool(on)}
        kept = False
        if self._userSettingsWritable:
            try:
                st.saveUserSettings(self._dataDir, self._userSettings)
                kept = True
            except OSError as e:
                logging.error(f"could not save the user settings in {self._dataDir}: {e!r}")
        else:
            logging.info("Show this at start changed for this run only, the user settings file is a newer Counter's")
        ret = {"on": self._userSettings["quickStartAtStart"], "kept": kept}
        return ret

    # ---------- the page's API ----------

    def init(self):
        with self._lock:
            notices = self._notices
            self._notices = []
            ret = {
                "strings": self._strings,
                "commands": km.COMMANDS,
                "maxDecimals": cl.MAX_DECIMALS,
                "hands": km.HANDS,
                "rareCodes": km.RARE_CODES,
                "fieldTypes": fd.TYPES,
                "fieldLevels": fd.LEVELS,
                "fieldFills": fd.FILLS,
                "fillTypes": fd.FILL_TYPES,
                "palette": cl.PALETTE,
                "fileFormats": st.FILE_FORMATS,
                "sections": sc.SECTIONS,
                "soundOn": self._soundOn,
                "zoom": self._zoom,
                "profileState": self._profileState(),
                "version": VERSION,
                "logFile": str(ut.logPath()),
                "zoomLimits": list(ZOOM_LIMITS),
                "quickStartAtStart": self._userSettings["quickStartAtStart"],
                "notices": notices,
                "state": self._state(withRecords=True),
            }
            return ret

    def count(self, category):
        ret = self._call("count", self._count, category)
        return ret

    def undo(self):
        ret = self._call("undo", self._undo)
        return ret

    def redo(self):
        ret = self._call("redo", self._redo)
        return ret

    def finishRecord(self):
        ret = self._call("finish", self._finishRecord)
        return ret

    def clearCounts(self):
        ret = self._call("clear", self._clearCounts)
        return ret

    def setFieldValue(self, fieldId, value):
        ret = self._call("field", self._setFieldValue, fieldId, value)
        return ret

    def setOperator(self, value):
        ret = self._call("operator", self._setOperator, value)
        return ret

    def setTarget(self, value, scope=None):
        ret = self._call("target", self._setTarget, value, scope)
        return ret

    def handEdit(self, recordId, column, value, confirmed=False):
        ret = self._call("handEdit", self._handEdit, recordId, column, value, confirmed)
        return ret

    def setSound(self, on):
        ret = self._call("settings", self._setSound, on)
        return ret

    def setZoom(self, factor):
        ret = self._call("zoom", self._setZoom, factor, locked=False)
        return ret

    def save(self):
        if self._session.filePath is None:
            ret = self.saveAs()
            return ret
        ret = self._call("save", self._saveNow)
        return ret

    def saveAs(self, fileFormat=None, protected=None):
        ret = self._call("save", self._saveAs, fileFormat, protected, locked=False)
        return ret

    def newFile(self, discard=False, fileFormat=None, protected=None):
        ret = self._call("new", self._newFile, discard, fileFormat, protected, locked=False)
        return ret

    def openFile(self, discard=False):
        ret = self._call("open", self._openFile, discard, locked=False)
        return ret

    def locateMeta(self):
        ret = self._call("open", self._locateMeta, locked=False)
        return ret

    def continueOpen(self):
        ret = self._call("open", self._continueOpen)
        return ret

    def openDropped(self, path, discard=False):
        ret = self._call("open", self._openDropped, path, discard, locked=False)
        return ret

    def setColumnWidth(self, key, width):
        ret = self._call("width", self._setColumnWidth, key, width, locked=False)
        return ret

    def resolveOutside(self, choice):
        ret = self._call("save", self._resolveOutside, choice, locked=False)
        return ret

    def answerCase(self, same):
        ret = self._call("open", self._answerCase, bool(same))
        return ret

    def cancelOpen(self):
        ret = self._call("open", self._cancelOpen)
        return ret

    def cleanUpFile(self):
        ret = self._call("cleanUp", self._cleanUpFile)
        return ret

    def cancelFileCheck(self):
        ret = self._call("open", self._cancelFileCheck)
        return ret

    def closeWindow(self, choice):
        ret = self._call("close", self._closeWindow, choice, locked=False)
        return ret

    def setLayout(self, layout):
        ret = self._call("layout", self._setLayout, layout)
        return ret

    def switchProfile(self, profileId, mode=None):
        ret = self._call("profile", self._switchProfile, profileId, mode)
        return ret

    def addColumn(self, profileId, name):
        ret = self._call("columns", self._addColumn, profileId, name)
        return ret

    def renameColumn(self, profileId, columnId, name, confirmed=False):
        ret = self._call("columns", self._renameColumn, profileId, columnId, name, confirmed)
        return ret

    def removeColumn(self, profileId, columnId, confirmed=False):
        ret = self._call("columns", self._removeColumn, profileId, columnId, confirmed)
        return ret

    def moveColumn(self, profileId, columnId, step):
        ret = self._call("columns", self._moveColumn, profileId, columnId, step)
        return ret

    def saveCalculated(self, profileId, columnId, definition, confirmed=False):
        ret = self._call("columns", self._saveCalculated, profileId, columnId, definition, confirmed)
        return ret

    def saveField(self, profileId, fieldId, definition, confirmed=False):
        ret = self._call("columns", self._saveField, profileId, fieldId, definition, confirmed)
        return ret

    def addPercentColumns(self, profileId, sumId):
        ret = self._call("columns", self._addPercentColumns, profileId, sumId)
        return ret

    def setTargetColumn(self, profileId, columnId):
        ret = self._call("columns", self._setTargetColumn, profileId, columnId)
        return ret

    def editProfile(self, profileId):
        ret = self._call("profile", self._editProfile, profileId)
        return ret

    def copyProfile(self, profileId, name):
        ret = self._call("profile", self._copyProfile, profileId, name)
        return ret

    def renameProfile(self, profileId, name):
        ret = self._call("profile", self._renameProfile, profileId, name)
        return ret

    def deleteProfile(self, profileId):
        ret = self._call("profile", self._deleteProfile, profileId)
        return ret

    def setProfileHand(self, profileId, hand):
        ret = self._call("profile", self._setProfileHand, profileId, hand)
        return ret

    def setProfileTarget(self, profileId, value):
        ret = self._call("profile", self._setProfileTarget, profileId, value)
        return ret

    def setProfileFormat(self, profileId, fileFormat, protected=False):
        ret = self._call("profile", self._setProfileFormat, profileId, fileFormat, protected)
        return ret

    def setColumnColor(self, profileId, columnId, color):
        ret = self._call("columns", self._setColumnColor, profileId, columnId, color)
        return ret


    def checkKey(self, profileId, action, binding, mode):
        ret = self._call("keys", self._checkKey, profileId, action, binding, mode)
        return ret

    def assignKey(self, profileId, action, binding, mode):
        ret = self._call("keys", self._assignKey, profileId, action, binding, mode)
        return ret

    def removeKey(self, profileId, action, index):
        ret = self._call("keys", self._removeKey, profileId, action, index)
        return ret

    def exportProfile(self, profileId, sections, issue=False, source=""):
        ret = self._call("export", self._exportProfile, profileId, sections, issue, source)
        return ret

    def chooseImport(self):
        ret = self._call("import", self._chooseImport)
        return ret

    def applyImport(self, sections, destination, confirmed=False, sameColumns=False):
        ret = self._call("import", self._applyImport, sections, destination, confirmed, bool(sameColumns))
        return ret

    def cancelImport(self):
        ret = self._call("import", self._cancelImport)
        return ret

    def makePersonalCopy(self, profileId, section):
        ret = self._call("personalCopy", self._makePersonalCopy, profileId, section)
        return ret

    def helpPage(self):
        ret = self._call("help", self._helpPage, locked=False)
        return ret

    def helpSearch(self, query):
        ret = self._call("helpSearch", self._helpSearch, query, locked=False)
        return ret

    def setQuickStartAtStart(self, on):
        ret = self._call("quickStartAtStart", self._setQuickStartAtStart, on)
        return ret

    def logClose(self, message):
        logging.info(f"close: {message}")
        return True

    def logError(self, message, details):
        logging.error(f"page error: {message}\n{details}")
        return True


def appUserModelId():
    # A USB install has no shortcut to share an ID with, so Windows groups it by the program's path.
    kind = ut.installKind()
    if kind == "installed":
        ret = INSTALLED_APP_USER_MODEL_ID
    elif kind == "source":
        ret = APP_USER_MODEL_ID
    else:
        ret = None
    return ret


def setAppUserModelId():
    appId = appUserModelId()
    if appId is not None:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(appId)


def createWindow(api):
    window = webview.create_window(
        f"Counter {VERSION}",
        url=INDEX_FILE.as_uri(),
        js_api=api,
        width=WINDOW_SIZE[0],
        height=WINDOW_SIZE[1],
        min_size=MIN_WINDOW_SIZE,
        resizable=True,
        background_color="#F4F6F9",
    )
    api._attach(window)
    return window


def logThreadError(args):
    logging.error(f"unhandled error in thread {args.thread.name}", exc_info=(args.exc_type, args.exc_value, args.exc_traceback))


def showFatal(error):
    sp.close()
    strings = ut.loadStrings()
    text = strings["messages"]["fatal"].format(detail=errorDetail(error), log=ut.logPath())
    ctypes.windll.user32.MessageBoxW(None, text, strings["app"]["name"], MESSAGE_BOX_ERROR)


def startWebView():
    storage = ut.webViewDir()
    if storage is None:
        webview.start()
    else:
        webview.start(storage_path=str(storage))


def releaseClaims(instance, running):
    instance.release()
    if running is not None:
        ctypes.windll.kernel32.CloseHandle(running)
    logging.info("close: released the claim on the folders, so another Counter can start")


def logStopped():
    logging.info("Counter has stopped")


def bringForward(window):
    window.restore()
    window.on_top = True
    window.on_top = False


def main():
    ut.setUpLogging(toFile=True)
    threading.excepthook = logThreadError
    logging.info(f"Counter {VERSION} starting ({ut.installKind()} run from {ut.programDir()}), data folder {ut.dataDir()}, settings and profiles in {ut.configDir()}")
    try:
        instance = si.SingleInstance([ut.dataDir(), ut.configDir()])
        if not instance.claim():
            # #52: the other copy may be running, or still closing. A running one comes to the front; a closing one lets go of its claim within a few seconds.
            logging.info("another Counter has these folders: asking it to come to the front, and waiting in case it is closing")
            sp.close()
            instance.showFirst()
            if not instance.claimWithin(si.CLAIM_WAIT_SECONDS):
                logging.info("Counter is already running: its window was brought to the front, and this copy stops")
                return
            logging.info("the other Counter has closed: this copy starts")
        if not wv.isInstalled(wv.installedVersions()):
            # WebView2's message must not open behind the splash.
            sp.close()
        if not wv.ensure(ut.loadStrings()):
            logging.info("Counter stopped: WebView2 isn't installed")
            return
        setAppUserModelId()
        running = None
        if ut.installKind() != "source":
            running = si.newMutex(RUNNING_MUTEX)[0]
        atexit.register(logStopped)
        api = Api()
        api._onCloseApproved = functools.partial(releaseClaims, instance, running)
        api.recover()
        window = createWindow(api)
        instance.watch(functools.partial(bringForward, window))
        startWebView()
        logging.info("the window has closed")
    except Exception as e:
        logging.exception("Counter stopped because of an error")
        showFatal(e)
        sys.exit(1)


if __name__ == "__main__":
    main()
