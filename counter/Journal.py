# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import functools
import json
import logging
import os
from pathlib import Path

import pandas as pd

import Columns as cl
import Engine as en
import Metadata as md
import Utils as ut


JOURNAL_NAME = "journal.jsonl"
SET_ASIDE_NAME = "journal-unrecovered-{stamp}.jsonl"
BASE_OPS = ["checkpoint", "new", "open"]
CHANGE_OPS = ["count", "undo", "redo", "clear", "finish", "field", "fileValue", "target", "columns", "handEdit", "cleanUp", "outside", "session", "endSession"]
QUIET_OPS = ["session", "endSession"]
FILE_OPS = ["columns", "session", "endSession"]


class Journal:
    # S10.20: the journal can be on a USB drive that goes away. A write that fails never blocks counting: the entries are kept in memory too (held), the file is marked as behind (lost), and the next write, or retry(), writes the whole journal again from memory. The held entries are bounded: every save clears them.
    def __init__(self, filePath):
        self.path = Path(filePath)
        self.handle = None
        self.held = None
        self.lost = False
        self.lostError = None

    def isEmpty(self):
        if self.lost:
            ret = not self.held
        else:
            ret = not self.path.exists() or self.path.stat().st_size == 0
        return ret

    def entries(self):
        if self.lost:
            ret = list(self.held)
            return ret
        ret = self.fileEntries()
        self.held = list(ret)
        return ret

    def fileEntries(self):
        if not self.path.exists() or self.path.stat().st_size == 0:
            return []
        lines = list(filter(lambda x: x.strip(), self.path.read_text(encoding="utf-8").splitlines()))
        ret = []
        for number, line in enumerate(lines, start=1):
            try:
                ret.append(json.loads(line))
            except json.JSONDecodeError:
                if number < len(lines):
                    raise
                logging.error(f"journal: ignoring an incomplete last line: {line!r}")
        return ret

    def append(self, entry):
        if self.held is None:
            self.loadHeld()
        self.held.append(entry)
        if self.lost:
            self.retry()
            return
        try:
            self.writeEntry(entry)
        except OSError as e:
            self.lose(e)

    def loadHeld(self):
        try:
            self.held = self.fileEntries()
        except (OSError, ValueError) as e:
            logging.error(f"journal: could not read {self.path} before writing: {e!r}")
            self.held = []

    def writeEntry(self, entry):
        # Unbuffered, so a write that fails leaves nothing waiting to be written with the next entry.
        if self.handle is None:
            self.handle = self.path.open("ab", buffering=0)
            self.dropIncompleteLine()
        data = (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")
        start = os.fstat(self.handle.fileno()).st_size
        try:
            written = 0
            while written < len(data):
                written += self.handle.write(data[written:])
            os.fsync(self.handle.fileno())
        except OSError:
            self.undoWrite(start)
            raise

    def lose(self, error):
        if not self.lost:
            logging.error(f"journal: can't write {self.path}, keeping its entries in memory until it can be written again: {error!r}")
        self.lost = True
        self.lostError = error
        self.close()

    def retry(self):
        # Writes the whole journal again from memory, through a temporary file, so a failure part way leaves the old journal as it was.
        if not self.lost:
            return True
        temp = self.path.with_name(f"{self.path.name}{ut.TEMP_SUFFIX}")
        text = "".join(map(lambda x: json.dumps(x, ensure_ascii=False) + "\n", self.held))
        try:
            with temp.open("wb") as handle:
                handle.write(text.encode("utf-8"))
                handle.flush()
                os.fsync(handle.fileno())
            temp.replace(self.path)
        except OSError as e:
            self.lostError = e
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
            return False
        logging.info(f"journal: {self.path} can be written again, and holds all {len(self.held)} entries")
        self.lost = False
        self.lostError = None
        return True

    def dropIncompleteLine(self):
        # A crash can leave half a line at the end. A new entry written after it would join it, and a broken line in the middle makes the whole journal unreadable.
        size = os.fstat(self.handle.fileno()).st_size
        if size == 0:
            return
        with self.path.open("rb") as reader:
            text = reader.read()
        if text.endswith(b"\n"):
            return
        keep = text.rfind(b"\n") + 1
        logging.error(f"journal: dropping an incomplete last line before writing: {text[keep:]!r}")
        os.ftruncate(self.handle.fileno(), keep)
        os.fsync(self.handle.fileno())

    def undoWrite(self, start):
        try:
            os.ftruncate(self.handle.fileno(), start)
            os.fsync(self.handle.fileno())
        except OSError:
            logging.exception("journal: could not remove a failed entry")
        self.close()

    def mark(self):
        if self.held is None:
            self.loadHeld()
        ret = len(self.held)
        return ret

    def rollBack(self, mark):
        # Takes the entries after mark() back out, in memory and in the file.
        self.held = self.held[:mark]
        self.close()
        if self.lost:
            return
        self.lost = True
        if not self.retry():
            logging.error(f"journal: could not take back a change in {self.path}, keeping its entries in memory")

    def size(self):
        if not self.path.exists():
            return 0
        ret = self.path.stat().st_size
        return ret

    def truncate(self, size):
        self.close()
        self.held = None
        with self.path.open("r+b") as handle:
            handle.truncate(size)
            handle.flush()
            os.fsync(handle.fileno())

    def close(self):
        if self.handle is not None:
            try:
                self.handle.close()
            except OSError as e:
                logging.error(f"journal: could not close {self.path}: {e!r}")
            self.handle = None

    def clear(self):
        self.close()
        self.held = []
        try:
            with self.path.open("w", encoding="utf-8") as handle:
                handle.flush()
                os.fsync(handle.fileno())
        except OSError as e:
            self.lose(e)
            return
        self.lost = False
        self.lostError = None

    def replaceAll(self, entries):
        self.close()
        self.held = list(entries)
        self.lost = True
        if not self.retry():
            logging.error(f"journal: could not write the moved entries to {self.path}, keeping them in memory")

    def setAside(self, stamp):
        self.close()
        self.held = None
        ret = self.path.with_name(SET_ASIDE_NAME.format(stamp=stamp))
        self.path.replace(ret)
        return ret


def entryOnDrive(drive, entry):
    path = entry.get("file")
    if not path:
        return entry
    moved = ut.onDrive(path, drive)
    if Path(path).exists() or not moved.exists():
        return entry
    ret = {**entry, "file": str(moved)}
    return ret


def onDrive(entries, drive):
    ret = list(map(functools.partial(entryOnDrive, drive), entries))
    return ret


def checkpointFrame(entry):
    if entry["file"] is None:
        return None
    frame = md.readRecords(entry["file"], entry["layout"], entry["meta"])
    expected = entry["records"]
    if sum(map(lambda x: entry["current"][x] or 0, cl.countingNames(entry["layout"]))) > 0:
        expected += 1
    if len(frame) != expected:
        raise ValueError(f"{entry['file']} has {len(frame)} rows; the journal expected {expected}")
    ret = frame
    return ret


def applyChange(session, entry):
    op = entry["op"]
    ret = None
    if op == "checkpoint":
        session.restore(entry, checkpointFrame(entry))
    elif op == "new":
        session.layout = entry["layout"]
        session.reset()
        session.meta["fileValues"] = dict(entry["fileValues"])
        session.meta["csvProtected"] = entry.get("csvProtected", False)
        session.fileFormat = entry.get("fileFormat", en.DEFAULT_FORMAT)
        session.filePath = None
    elif op == "open":
        session.layout = entry["layout"]
        frame = md.readRecords(entry["file"], entry["layout"], entry["meta"], entry.get("renames", {}))
        ret = session.load(frame, entry["meta"], entry["unknownId"], entry["fileValues"], entry.get("renames", {}))
        session.filePath = entry["file"]
        session.fileFormat = md.formatOf(entry["file"])
    elif op == "columns":
        session.setLayout(entry["layout"], entry["renames"], entry["time"])
    elif op == "session":
        session.startSession(entry["session"])
    elif op == "endSession":
        session.endSession(entry["time"])
    elif op == "count":
        ret = session.count(entry["column"])
    elif op == "undo":
        ret = session.undo()
    elif op == "redo":
        ret = session.redo()
    elif op == "clear":
        session.clearCounts()
    elif op == "finish":
        ret = session.finishRecord()
    elif op == "field":
        ret = session.setField(entry["field"], entry["value"])
    elif op == "fileValue":
        session.setFileValue(entry["name"], entry["value"])
    elif op == "handEdit":
        session.handEdit(entry["recordId"], entry["column"], entry["value"], entry["time"])
    elif op == "cleanUp":
        session.addCleanUpEdits(entry["edits"], entry["time"])
    elif op == "outside":
        session.recordOutsideChange(entry["time"], entry["found"], entry["expected"])
    elif op == "target":
        ret = session.setTarget(entry["value"], entry["scope"])
    else:
        raise ValueError(f"unknown journal entry: {op}")
    return ret


def changesFile(session):
    ret = session.filePath is not None or len(session.records) > 0
    return ret


def applyEntry(session, entry):
    session.fixedTime = entry["time"]
    wasDirty = session.dirty
    try:
        ret = applyChange(session, entry)
    finally:
        session.fixedTime = None
    if entry["op"] in FILE_OPS:
        session.dirty = wasDirty or changesFile(session)
    else:
        session.dirty = entry["op"] not in ("new", "open")
    return ret


def replay(session, entries):
    if entries[0]["op"] not in BASE_OPS:
        raise ValueError(f"the journal doesn't start with a base entry: {entries[0]['op']}")
    for entry in entries:
        applyEntry(session, entry)
    ops = pd.Series(list(map(lambda x: x["op"], entries)), dtype=object)
    changes = ops[ops.isin(CHANGE_OPS) & ~ops.isin(QUIET_OPS)].value_counts()
    ret = {
        "changes": dict(map(lambda x: (x[0], int(x[1])), changes.items())),
        "first": entries[0]["time"],
        "last": entries[-1]["time"],
    }
    return ret
