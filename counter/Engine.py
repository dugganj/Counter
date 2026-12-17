# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import copy
import secrets
from datetime import datetime

import pandas as pd

import Columns as cl
import Fields as fd
import TextRules as tr

DEFAULT_TARGET = 100
TIMESTAMP_FORMAT = fd.DATETIME_FORMAT
SESSION_STAMP = "%Y%m%d-%H%M%S"
SESSION_ID = "{stamp}-{hex}"
RECORD_ID = "{session}-{number:04d}"
HEX_BYTES = 2
TARGET_SCOPES = ["all", "new", "current"]
UNKNOWN_NOTE = "unknown (created before this metadata file)"
CHANGE_KINDS = ["added", "removed", "renamed", "reordered", "redefined"]
DEFAULT_FORMAT = "xlsx"
DOCUMENT_KEYS = ["fileValues", "fields", "columns", "sessions", "columnChanges", "handEdits", "outsideChanges", "savedAs"]


def parseTarget(value):
    target = int(str(value).strip())
    if target < 1:
        raise ValueError(f"target must be 1 or more: {value}")
    return target


def makeSessionId(time):
    stamp = datetime.strptime(time, TIMESTAMP_FORMAT).strftime(SESSION_STAMP)
    ret = SESSION_ID.format(stamp=stamp, hex=secrets.token_hex(HEX_BYTES).upper())
    return ret


def recordIdOf(sessionId, number):
    ret = RECORD_ID.format(session=sessionId, number=number)
    return ret


def emptyMeta():
    ret = {"fileValues": {}, "fields": [], "columns": [], "sessions": [], "columnChanges": [], "handEdits": [], "outsideChanges": [], "savedAs": [], "csvCheck": None, "workbookCheck": None, "csvProtected": False}
    return ret


def unknownSession(sessionId):
    ret = {"id": sessionId, "unknown": True, "note": UNKNOWN_NOTE, "start": None, "end": None, "operator": None, "profile": None, "appVersion": None, "values": {}}
    return ret


def document(meta, appVersion):
    ret = {"app": "Counter", "appVersion": appVersion, **dict(map(lambda x: (x, meta[x]), DOCUMENT_KEYS))}
    return ret


def csvDocument(meta, csvName, appVersion):
    ret = {"app": "Counter", "appVersion": appVersion, "csv": csvName, "csvCheck": meta["csvCheck"], "csvProtected": meta["csvProtected"], **dict(map(lambda x: (x, meta[x]), DOCUMENT_KEYS))}
    return ret


def recordsFrame(rows, columns):
    ret = pd.DataFrame(rows, columns=columns, dtype=object)
    return ret


def appendRow(frame, row, columns):
    added = recordsFrame([row], columns)
    if len(frame) == 0:
        ret = added
    else:
        ret = pd.concat([frame[columns], added], ignore_index=True)
    return ret


def sameValue(old, new):
    if tr.cleanText(cl.cellText(old)) == cl.cellText(new):
        return True
    try:
        ret = float(cl.cellText(old)) == float(new)
    except ValueError:
        ret = False
    return ret


def changedRows(before, after, name):
    ret = sum(map(lambda x: not sameValue(x[0], x[1]), zip(before[name], after[name])))
    return ret


def columnDefinition(layout, name, kind):
    if kind == "field":
        ret = cl.readableField(layout, cl.fieldByName(layout, name))
    elif kind == "calculated":
        found = list(filter(lambda x: x["name"] == name, layout["calculated"]))
        ret = cl.readableDefinition(layout, found[0])
    else:
        ret = None
    return ret


def columnEntry(layout, name, kind):
    ret = {"name": name, "kind": kind}
    definition = columnDefinition(layout, name, kind)
    if definition is not None:
        ret["definition"] = definition
    return ret


def unknownColumn(name):
    ret = {"name": name, "kind": "unknown"}
    return ret


def fillIds(frame, unknownId):
    sessions = list(map(cl.cellText, frame[cl.SESSION_ID]))
    sessions = list(map(lambda x: x if x != "" else unknownId, sessions))
    existing = set(map(cl.cellText, frame[cl.RECORD_ID]))
    used = set()
    numbers = {}
    records = []
    for sessionId, recordId in zip(sessions, map(cl.cellText, frame[cl.RECORD_ID])):
        if recordId == "" or recordId in used:
            number = numbers.get(sessionId, 0) + 1
            while recordIdOf(sessionId, number) in used or recordIdOf(sessionId, number) in existing:
                number += 1
            numbers[sessionId] = number
            recordId = recordIdOf(sessionId, number)
        used.add(recordId)
        records.append(recordId)
    ret = frame.assign(**{cl.SESSION_ID: sessions, cl.RECORD_ID: records})
    return ret


class Session:
    def __init__(self, layout=None, target=DEFAULT_TARGET, fileFormat=DEFAULT_FORMAT):
        if layout is None:
            layout = cl.defaultLayout()
        self.layout = layout
        self.target = target
        self.fileFormat = fileFormat
        self.filePath = None
        self.fixedTime = None
        self.reset()

    def now(self):
        if self.fixedTime is None:
            ret = datetime.now().strftime(TIMESTAMP_FORMAT)
        else:
            ret = self.fixedTime
        return ret

    def reset(self):
        self.meta = emptyMeta()
        self.sessionId = None
        self.sequence = 1
        self.fileColumns = cl.fileOrder(self.layout, [])
        self.records = recordsFrame([], self.fileColumns)
        self.refreshColumns()
        self.current = self.newRecord(None)
        self.undoStack = []
        self.redoStack = []
        self.alerted = False
        self.dirty = False
        self.pendingRenames = {}

    # ---------- records ----------

    def recordId(self):
        if self.sessionId is None:
            ret = None
        else:
            ret = recordIdOf(self.sessionId, self.sequence)
        return ret

    def fieldValue(self, field, previous, resetIds, time):
        name = field["name"]
        fill = field["fill"]
        if fill == "stamped":
            ret = time
        elif fill == "countUp":
            last = None
            if previous is not None:
                last = fd.wholeOf(previous.get(name))
            if last is None or field["id"] in resetIds:
                ret = 1
            else:
                ret = last + 1
        elif fill == "carried" and previous is not None and name in previous:
            ret = previous[name]
        else:
            ret = field["default"]
        return ret

    def newRecord(self, previous, resetIds=()):
        time = self.now()
        record = dict(map(lambda x: (x, None), self.fileColumns))
        record.update(map(lambda x: (x, 0), cl.countingNames(self.layout)))
        record.update({cl.SESSION_ID: self.sessionId, cl.RECORD_ID: self.recordId(), cl.TIMESTAMP: time, cl.TARGET: self.target})
        for field in cl.fieldsAt(self.layout, "record"):
            record[field["name"]] = self.fieldValue(field, previous, resetIds, time)
        ret = cl.calculate(self.layout, record)
        return ret

    def counted(self):
        ret = sum(map(lambda x: self.current[x] or 0, cl.countingNames(self.layout)))
        return ret

    def targetValue(self):
        ret = cl.targetValue(self.layout, self.current)
        return ret

    def startRecord(self, previous, resetIds=()):
        self.current = self.newRecord(previous, resetIds)
        self.undoStack = []
        self.redoStack = []
        self.alerted = False

    def addToColumn(self, columnId, amount):
        name = cl.nameOf(self.layout, columnId)
        self.current[name] += amount
        self.current = cl.calculate(self.layout, self.current)
        self.dirty = True

    def checkTarget(self):
        reached = (not self.alerted) and self.targetValue() >= self.current[cl.TARGET]
        if reached:
            self.alerted = True
        return reached

    def count(self, columnId):
        if not cl.isCounting(self.layout, columnId):
            raise ValueError(f"not a counting column: {columnId}")
        self.addToColumn(columnId, 1)
        self.undoStack.append(columnId)
        self.redoStack = []
        ret = self.checkTarget()
        return ret

    def undo(self):
        if not self.undoStack:
            return None
        columnId = self.undoStack.pop()
        self.addToColumn(columnId, -1)
        self.redoStack.append(columnId)
        return columnId

    def redo(self):
        if not self.redoStack:
            return None, False
        columnId = self.redoStack.pop()
        self.addToColumn(columnId, 1)
        self.undoStack.append(columnId)
        ret = (columnId, self.checkTarget())
        return ret

    def clearCounts(self):
        if self.counted() > 0:
            self.dirty = True
        for name in cl.countingNames(self.layout):
            self.current[name] = 0
        self.current = cl.calculate(self.layout, self.current)
        self.undoStack = []
        self.redoStack = []
        self.alerted = False

    def appendCurrent(self):
        previous = dict(self.current)
        self.records = appendRow(self.records, self.current, self.fileColumns)
        self.sequence += 1
        return previous

    def finishRecord(self):
        if self.counted() == 0:
            return False
        self.startRecord(self.appendCurrent())
        self.dirty = True
        return True

    def setField(self, fieldId, value):
        field = cl.fieldById(self.layout, fieldId)
        if field["level"] != "record":
            raise ValueError(f"{field['name']} isn't a record-level field")
        value = fd.parseValue(field, value)
        name = field["name"]
        if cl.cellText(value) == cl.cellText(self.current.get(name)):
            return False
        resets = list(map(lambda x: x["id"], filter(lambda x: x.get("resetOn") == fieldId, self.layout["fields"])))
        if resets and self.counted() > 0:
            self.startRecord(self.appendCurrent(), resets)
            self.dirty = True
        elif resets:
            time = self.now()
            self.current[cl.TIMESTAMP] = time
            for other in cl.fieldsAt(self.layout, "record"):
                if other["id"] in resets:
                    self.current[other["name"]] = 1
                elif other["fill"] == "stamped":
                    self.current[other["name"]] = time
            self.undoStack = []
            self.redoStack = []
            self.alerted = False
        self.current[name] = value
        return True

    def lowersBelowValue(self, value):
        ret = parseTarget(value) <= self.targetValue()
        return ret

    def setTarget(self, value, scope="all"):
        if scope not in TARGET_SCOPES:
            raise ValueError(f"unknown target scope: {scope}")
        self.target = parseTarget(value)
        reached = False
        if scope == "current":
            reached = not self.alerted
            self.alerted = True
        if scope != "new":
            self.current[cl.TARGET] = self.target
        if scope == "all":
            self.alerted = self.targetValue() >= self.target
        return reached

    def requiredMissing(self):
        values = {**self.sessionValues(), **self.meta["fileValues"]}
        missing = []
        for field in filter(lambda x: x["required"], self.layout["fields"]):
            if field["level"] == "record":
                value = self.current.get(field["name"])
            else:
                value = values.get(field["name"])
            if fd.isEmpty(value):
                missing.append(field["name"])
        return missing

    # ---------- sessions ----------

    def currentSession(self):
        found = list(filter(lambda x: x["id"] == self.sessionId, self.meta["sessions"]))
        if found:
            ret = found[0]
        else:
            ret = None
        return ret

    def sessionValues(self):
        session = self.currentSession()
        if session is None:
            ret = {}
        else:
            ret = session["values"]
        return ret

    def operator(self):
        session = self.currentSession()
        if session is None:
            ret = ""
        else:
            ret = session["operator"] or ""
        return ret

    def endSession(self, time):
        session = self.currentSession()
        if session is not None:
            session["end"] = time

    def startSession(self, entry):
        if self.counted() > 0:
            raise ValueError("a session can't start while the record has counts")
        self.endSession(entry["start"])
        self.meta["sessions"].append({**copy.deepcopy(entry), "end": None})
        self.sessionId = entry["id"]
        self.sequence = 1
        self.current[cl.SESSION_ID] = self.sessionId
        self.current[cl.RECORD_ID] = self.recordId()
        # Columns renamed as the file was opened (#5) are recorded under the session that opened it.
        for old, new in self.pendingRenames.items():
            self.meta["columnChanges"].append({"time": entry["start"], "session": self.sessionId, "change": "renamed", "column": new, "old": old, "new": new})
        self.pendingRenames = {}

    def setFileValue(self, name, value):
        self.meta["fileValues"][name] = value
        self.dirty = True

    def addUnknownSessions(self, sessionIds):
        known = set(map(lambda x: x["id"], self.meta["sessions"]))
        for sessionId in sessionIds:
            if sessionId not in known:
                self.meta["sessions"].append(unknownSession(sessionId))
                known.add(sessionId)

    def recordOutsideChange(self, time, found, expected):
        self.meta["outsideChanges"].append({"time": time, "session": self.sessionId, "found": found, "expected": expected})
        # What's on disk now is what Counter knows: either it has just read it, or the user chose to write over it. Later saves compare with this (#9).
        if self.fileFormat == "xlsx":
            self.meta["workbookCheck"] = found
        else:
            self.meta["csvCheck"] = found
        self.dirty = True

    # ---------- hand edits ----------

    def rowOf(self, recordId):
        matches = list(filter(lambda x: cl.cellText(x[1]) == recordId, enumerate(self.records[cl.RECORD_ID])))
        if len(matches) != 1:
            raise ValueError(f"{len(matches)} records have the RecordID {recordId}")
        ret = matches[0][0]
        return ret

    def handEdit(self, recordId, column, value, time):
        index = self.rowOf(recordId)
        row = self.records.iloc[index].to_dict()
        old = row[column]
        row[column] = value
        rows = self.records.to_dict("records")
        rows[index] = self.calculatedRow(row)
        self.records = recordsFrame(rows, self.fileColumns)
        self.meta["handEdits"].append({"time": time, "session": self.sessionId, "recordId": recordId, "column": column, "old": cl.cellText(old), "new": cl.cellText(value), "by": "hand"})
        self.dirty = True

    def addCleanUpEdits(self, edits, time):
        for edit in edits:
            self.meta["handEdits"].append({"time": time, "session": self.sessionId, **edit, "by": "cleanUp"})
        self.dirty = True

    def handEdited(self):
        ret = list(map(lambda x: (x["recordId"], x["column"], x["old"]), filter(lambda x: x["by"] == "hand", self.meta["handEdits"])))
        return ret

    # ---------- columns ----------

    def calculatedRow(self, record):
        row = dict(record)
        for name in cl.countingNames(self.layout):
            row[name] = cl.countValue(row[name])
        ret = cl.calculate(self.layout, row)
        return ret

    def refreshColumns(self):
        old = dict(map(lambda x: (x["name"], x), self.meta["columns"]))
        kinds = cl.columnKinds(self.layout, self.fileColumns)
        entries = []
        for name in self.fileColumns:
            if kinds[name] == "other":
                entries.append(old.get(name, unknownColumn(name)))
            else:
                entries.append(columnEntry(self.layout, name, kinds[name]))
        self.meta["columns"] = entries
        fields = list(map(lambda x: cl.readableField(self.layout, x), filter(lambda x: x["level"] != "record", self.layout["fields"])))
        names = set(map(lambda x: x["name"], fields))
        kept = list(filter(lambda x: x["name"] not in names, self.meta["fields"]))
        self.meta["fields"] = [*fields, *kept]

    def columnKind(self, name):
        found = list(filter(lambda x: x["name"] == name, self.meta["columns"]))
        if found:
            ret = found[0]["kind"]
        else:
            ret = "unknown"
        return ret

    def conform(self, frame, existing=()):
        frame = frame.reset_index(drop=True)
        columns = cl.fileOrder(self.layout, [*existing, *frame.columns])
        missing = dict(map(lambda x: (x, [None] * len(frame)), filter(lambda x: x not in frame.columns, columns)))
        full = frame.assign(**missing)[columns]
        rows = list(map(self.calculatedRow, full.to_dict("records")))
        self.records = recordsFrame(rows, columns)
        self.fileColumns = columns
        self.refreshColumns()

    def definitions(self):
        ret = dict(map(lambda x: (x["name"], x.get("definition")), self.meta["columns"]))
        return ret

    def columnChanges(self, oldColumns, oldDefinitions, oldOwn, renames, time):
        changes = []
        renamed = list(map(lambda x: renames.get(x, x), oldColumns))
        definitions = self.definitions()
        kinds = cl.columnKinds(self.layout, self.fileColumns)
        for old, new in renames.items():
            changes.append({"change": "renamed", "column": new, "old": old, "new": new})
        for name in filter(lambda x: x not in renamed, self.fileColumns):
            changes.append({"change": "added", "column": name, "kind": kinds[name], "new": definitions.get(name)})
        for old in oldOwn:
            name = renames.get(old, old)
            if kinds.get(name) == "other":
                changes.append({"change": "removed", "column": name, "old": oldDefinitions.get(old)})
        for old in oldOwn:
            name = renames.get(old, old)
            before = oldDefinitions.get(old)
            after = definitions.get(name)
            if kinds.get(name) != "other" and before is not None and after is not None and {**before, "name": ""} != {**after, "name": ""}:
                changes.append({"change": "redefined", "column": name, "old": before, "new": after})
        kept = list(filter(lambda x: x in self.fileColumns and kinds[x] != "other", renamed))
        common = list(filter(lambda x: x in kept, renamed))
        order = list(filter(lambda x: x in kept, self.fileColumns))
        if common != order:
            changes.append({"change": "reordered", "old": common, "new": order})
        for change in changes:
            self.meta["columnChanges"].append({"time": time, "session": self.sessionId, **change})

    def setLayout(self, layout, renames, time=None):
        if time is None:
            time = self.now()
        inUse = self.filePath is not None or len(self.records) > 0
        oldColumns = list(self.fileColumns)
        oldDefinitions = self.definitions()
        oldKinds = cl.columnKinds(self.layout, oldColumns)
        oldOwn = list(filter(lambda x: oldKinds[x] in ("field", "counting", "calculated"), oldColumns))
        current = dict(map(lambda x: (renames.get(x[0], x[0]), x[1]), self.current.items()))
        existing = list(map(lambda x: renames.get(x, x), self.fileColumns))
        self.layout = layout
        self.meta["columns"] = list(map(lambda x: {**x, "name": renames.get(x["name"], x["name"])}, self.meta["columns"]))
        self.meta["fileValues"] = dict(map(lambda x: (renames.get(x[0], x[0]), x[1]), self.meta["fileValues"].items()))
        session = self.currentSession()
        if session is not None:
            session["values"] = dict(map(lambda x: (renames.get(x[0], x[0]), x[1]), session["values"].items()))
        self.conform(self.records.rename(columns=renames), existing)
        if inUse:
            self.columnChanges(oldColumns, oldDefinitions, oldOwn, renames, time)
        record = self.newRecord(None)
        for name in cl.MANAGED_COLUMNS:
            record[name] = current.get(name)
        kinds = cl.columnKinds(layout, self.fileColumns)
        for name in filter(lambda x: x in current, self.fileColumns):
            value = current[name]
            if kinds[name] == "counting":
                record[name] = cl.countValue(value) or 0
            elif kinds[name] == "field":
                record[name] = value
            elif kinds[name] == "other" and isinstance(value, int) and value > 0:
                record[name] = value
        self.current = cl.calculate(layout, record)
        keep = cl.countingIds(layout)
        self.undoStack = list(filter(lambda x: x in keep, self.undoStack))
        self.redoStack = list(filter(lambda x: x in keep, self.redoStack))
        self.alerted = self.targetValue() >= self.current[cl.TARGET]

    def columnReport(self, before):
        kinds = cl.columnKinds(self.layout, list(before.columns))
        own = [*cl.HEAD_COLUMNS, *cl.recordFieldNames(self.layout), *cl.countingNames(self.layout), *cl.calculatedNames(self.layout)]
        known = list(filter(lambda x: kinds[x] == "calculated", before.columns))
        changed = list(filter(lambda x: x[1] > 0, map(lambda x: (x, changedRows(before.reset_index(drop=True), self.records, x)), known)))
        ret = {
            "added": list(filter(lambda x: x not in before.columns, own)),
            "greyed": list(filter(lambda x: kinds[x] == "other", before.columns)),
            "recalculated": list(map(lambda x: {"name": x[0], "rows": x[1]}, changed)),
            "rows": len(before),
        }
        return ret

    # ---------- files and the journal ----------

    def checkpoint(self):
        ret = {
            "file": self.filePath,
            "layout": self.layout,
            "fileColumns": list(self.fileColumns),
            "records": len(self.records),
            "current": dict(self.current),
            "target": self.target,
            "undo": list(self.undoStack),
            "redo": list(self.redoStack),
            "alerted": self.alerted,
            "meta": copy.deepcopy(self.meta),
            "fileFormat": self.fileFormat,
            "sessionId": self.sessionId,
            "sequence": self.sequence,
        }
        return ret

    def restore(self, checkpoint, frame):
        self.layout = checkpoint["layout"]
        self.reset()
        self.filePath = checkpoint["file"]
        self.fileFormat = checkpoint["fileFormat"]
        self.meta = {**emptyMeta(), **copy.deepcopy(checkpoint["meta"])}
        self.sessionId = checkpoint["sessionId"]
        self.sequence = checkpoint["sequence"]
        if frame is None:
            frame = recordsFrame([], checkpoint["fileColumns"])
        self.conform(frame.iloc[: checkpoint["records"]], checkpoint["fileColumns"])
        self.current = dict(checkpoint["current"])
        self.target = checkpoint["target"]
        self.undoStack = list(checkpoint["undo"])
        self.redoStack = list(checkpoint["redo"])
        self.alerted = checkpoint["alerted"]

    def load(self, frame, meta, unknownId, fileValues, renames=None):
        self.reset()
        renames = renames or {}
        frame = frame.rename(columns=renames)
        before = frame
        if meta is None:
            self.meta["fileValues"] = dict(fileValues)
            for name in filter(lambda x: x not in frame.columns, [cl.SESSION_ID, cl.RECORD_ID]):
                frame = frame.assign(**{name: [None] * len(frame)})
            frame = fillIds(frame, unknownId)
            self.addUnknownSessions(list(dict.fromkeys(frame[cl.SESSION_ID])))
        else:
            self.meta = {**emptyMeta(), **copy.deepcopy(meta)}
            self.meta["columns"] = list(map(lambda x: {**x, "name": renames.get(x["name"], x["name"])}, self.meta["columns"]))
        self.pendingRenames = dict(renames)
        self.conform(frame)
        if len(self.records) > 0:
            self.startRecord(self.records.iloc[-1].to_dict())
        ret = self.columnReport(before)
        if renames:
            ret["renamed"] = list(map(lambda x: {"old": x[0], "new": x[1]}, renames.items()))
        return ret

    def metadata(self, csvName, appVersion):
        ret = csvDocument(self.meta, csvName, appVersion)
        return ret

    def textFrame(self, frame):
        ret = frame[self.fileColumns].reset_index(drop=True).map(cl.cellText)
        return ret

    def savedFrame(self):
        if self.counted() > 0:
            frame = appendRow(self.records, self.current, self.fileColumns)
        else:
            frame = self.records
        ret = self.textFrame(frame)
        return ret

    def hasData(self):
        ret = len(self.records) > 0 or self.counted() > 0
        return ret

    def fieldTexts(self, level, values):
        ret = dict(map(lambda x: (x["id"], cl.cellText(values.get(x["name"]))), cl.fieldsAt(self.layout, level)))
        return ret

    def editMarks(self):
        ids = list(map(cl.cellText, self.records[cl.RECORD_ID]))
        rows = dict(map(lambda x: (x[1], x[0]), enumerate(ids)))
        marks = {}
        for recordId, column, old in self.handEdited():
            if recordId in rows and column in self.fileColumns:
                marks.setdefault((rows[recordId], self.fileColumns.index(column)), old)
        ret = list(map(lambda x: [x[0][0], x[0][1], x[1]], marks.items()))
        return ret

    def snapshot(self, withRecords):
        kinds = cl.columnKinds(self.layout, self.fileColumns)
        ids = dict(map(lambda x: (x["name"], x["id"]), cl.allNamed(self.layout)))
        colors = cl.colorsByName(self.layout)
        current = {
            "sessionId": cl.cellText(self.current[cl.SESSION_ID]),
            "recordId": cl.cellText(self.current[cl.RECORD_ID]),
            "target": self.current[cl.TARGET],
            "timestamp": self.current[cl.TIMESTAMP],
            "fields": self.fieldTexts("record", self.current),
            "counts": dict(map(lambda x: (x["id"], self.current[x["name"]]), self.layout["counting"])),
            "values": dict(map(lambda x: (x["id"], self.current[x["name"]]), self.layout["calculated"])),
            "cells": list(map(lambda x: cl.cellText(self.current[x]), self.fileColumns)),
            "counted": self.counted(),
            "targetValue": self.targetValue(),
            "targetName": cl.nameOf(self.layout, self.layout["target"]),
        }
        session = {
            "id": self.sessionId,
            "operator": self.operator(),
            "values": self.fieldTexts("session", self.sessionValues()),
            "fileValues": self.fieldTexts("file", self.meta["fileValues"]),
            "count": len(self.meta["sessions"]),
        }
        state = {
            "columns": list(map(lambda x: {"name": x, "kind": kinds[x], "id": ids.get(x), "color": colors.get(x), "textColor": cl.textColor(colors.get(x))}, self.fileColumns)),

            "current": current,
            "session": session,
            "canUndo": len(self.undoStack) > 0,
            "canRedo": len(self.redoStack) > 0,
            "target": self.target,
            "targetReached": self.targetValue() >= self.current[cl.TARGET],
            "dirty": self.dirty,
            "recordCount": len(self.records),
        }
        if withRecords:
            state["records"] = self.textFrame(self.records).values.tolist()
            state["edits"] = self.editMarks()
        return state
