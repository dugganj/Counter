# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import functools
import hashlib
from pathlib import Path

import DataFiles as df
import Engine as en
import TextRules as tr
import Utils as ut
import Workbooks as wb

META_FORMAT = 4
META_SUFFIX = ".counter.json"
CSV_SUFFIX = ".csv"
XLSX_SUFFIX = ".xlsx"
SUFFIXES = {"xlsx": XLSX_SUFFIX, "csv": CSV_SUFFIX}
CSV_KEYS = {"csv": str, "sessions": list}
WORKBOOK_KEYS = {"savedAt": str, "dataCheck": str, "sessions": list}


def isMetaPath(path):
    ret = str(path).casefold().endswith(META_SUFFIX)
    return ret


def isWorkbook(path):
    ret = Path(path).suffix.casefold() == XLSX_SUFFIX
    return ret


def formatOf(path):
    if isWorkbook(path):
        ret = "xlsx"
    else:
        ret = "csv"
    return ret


def withSuffix(path, fileFormat):
    path = Path(path)
    if path.suffix.casefold() in (CSV_SUFFIX, XLSX_SUFFIX):
        ret = path
    else:
        ret = path.with_name(f"{path.name}{SUFFIXES[fileFormat]}")
    return ret


def metaPathFor(csvPath):
    path = Path(csvPath)
    ret = path.with_name(f"{path.stem}{META_SUFFIX}")
    return ret


def csvPathFor(metaPath):
    path = Path(metaPath)
    ret = path.with_name(f"{path.name[:-len(META_SUFFIX)]}.csv")
    return ret


def csvCheck(csvPath):
    # The hash (format 4, #41) tells a real change from a copy that only lost the exact time: zips, USB sticks and some sync tools keep times to 2 seconds.
    path = Path(csvPath)
    stat = path.stat()
    ret = {"size": stat.st_size, "modified": stat.st_mtime_ns, "hash": hashlib.sha256(path.read_bytes()).hexdigest()}
    return ret


def sameCsv(found, expected):
    if "hash" in expected:
        ret = found["size"] == expected["size"] and found["hash"] == expected["hash"]
    else:
        ret = found["size"] == expected["size"] and found["modified"] == expected["modified"]
    return ret


def checkData(data, keys=None):
    if keys is None:
        keys = CSV_KEYS
    if not isinstance(data, dict):
        raise ValueError("the metadata file doesn't hold a JSON object")
    version = data.get("format")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ValueError(f"it isn't a Counter metadata file (format {version!r})")
    if version > META_FORMAT:
        raise ValueError(f"made by a newer version of Counter (format {version})")
    for key, kind in keys.items():
        if not isinstance(data.get(key), kind):
            raise ValueError(f"it has no {key}")
    if "csv" in keys and (data["csv"].strip() == "" or Path(data["csv"]).is_absolute()):
        raise ValueError(f"its CSV pointer isn't a file name: {data['csv']!r}")
    # #42: check every session and column, so a hand-damaged file is refused here, with a message, rather than failing half-way through opening.
    for number, session in enumerate(data["sessions"], start=1):
        if not isinstance(session, dict) or not isinstance(session.get("id"), str) or not isinstance(session.get("values"), dict):
            raise ValueError(f"it has a damaged session (session {number} has no id or no values)")
    columns = data.get("columns", [])
    if not isinstance(columns, list):
        raise ValueError("it has a damaged column list")
    for number, column in enumerate(columns, start=1):
        if not isinstance(column, dict) or not isinstance(column.get("name"), str):
            raise ValueError(f"it has a damaged column (column {number} has no name)")


def readMeta(metaPath):
    data = ut.readJson(metaPath)
    checkData(data)
    ret = data
    return ret


def csvOf(metaPath, data):
    ret = Path(metaPath).parent / data["csv"]
    return ret


def engineMeta(data):
    ret = {**en.emptyMeta(), **dict(filter(lambda x: x[0] in en.emptyMeta(), data.items()))}
    if "savedAt" in data:
        ret["workbookCheck"] = {"modified": data["savedAt"], "data": data.get("dataCheck")}
    return ret


def workbookMeta(path):
    book = wb.Book(path)
    if book.dataName is None:
        raise wb.SheetMissing(f"it has no sheet called {wb.DATA_SHEET}, so it isn't a Counter workbook")
    data = wb.readMetaSheet(book)
    if data is None:
        return None

    try:
        checkData(data, WORKBOOK_KEYS)
    except ValueError as e:
        raise ValueError(f"its {wb.META_SHEET} sheet can't be read: {e}")
    ret = engineMeta(data)
    return ret


def sessionIds(meta):
    if meta is None:
        return None
    ret = set(map(lambda x: x["id"], meta["sessions"]))
    return ret


def isProtected(meta):
    ret = meta is not None and bool(meta.get("csvProtected"))
    return ret


def checkOf(path):
    if isWorkbook(path):
        ret = ("workbookCheck", wb.workbookCheck(path))
    else:
        ret = ("csvCheck", csvCheck(path))
    return ret


def changedOutside(path, meta):
    if isWorkbook(path):
        expected = meta.get("workbookCheck")
        if expected is None:
            return None
        found = wb.workbookCheck(path)
    else:
        expected = meta.get("csvCheck")
        if expected is None:
            return None
        found = csvCheck(path)
        if sameCsv(found, expected):
            return None
    if found == expected:
        return None
    ret = {"found": found, "expected": expected}
    return ret


def invisibleIn(value, where):
    if isinstance(value, str):
        if tr.textProblems(value):
            ret = [where]
        else:
            ret = []
    elif isinstance(value, dict):
        ret = []
        for key, item in value.items():
            ret.extend(invisibleIn(key, where))
            ret.extend(invisibleIn(item, f"{where}.{key}"))
    elif isinstance(value, list):
        ret = []
        for index, item in enumerate(value):
            ret.extend(invisibleIn(item, f"{where}[{index}]"))
    else:
        ret = []
    return ret


def checkVisible(data, what):
    problems = invisibleIn(data, "")
    if problems:
        raise df.CheckFailed(f"the {what} would hold invisible content at {', '.join(problems)}")


def saveMeta(metaPath, document):
    data = {"format": META_FORMAT, **document}
    checkVisible(data, "metadata file")
    ut.saveJson(metaPath, data)


def workbookDocument(meta, appVersion, savedAt, dataCheck):
    ret = {"format": META_FORMAT, "app": "Counter", "appVersion": appVersion, "savedAt": savedAt.strftime(wb.SAVED_AT_FORMAT), "dataCheck": dataCheck}
    ret.update(dict(filter(lambda x: x[0] not in ("app", "appVersion"), en.document(meta, appVersion).items())))
    checkVisible(ret, f"{wb.META_SHEET} sheet")
    return ret


# ---------- reading and writing either format ----------


def readTable(path, layout, meta, renames=None):
    if isWorkbook(path):
        ret = df.renameHeader(wb.readTable(path, layout), renames)
    else:
        ret = df.readTable(path, isProtected(meta), renames)
    return ret


def readRecords(path, layout, meta, renames=None):
    table = readTable(path, layout, meta, renames)
    problems = df.scanTable(table, layout, sessionIds(meta))
    if len(problems) > 0:
        raise df.FileProblems(problems)
    ret = df.cleanTable(table, layout)
    return ret


def formulaWarnings(path, table, meta):
    if isWorkbook(path) or isProtected(meta):
        ret = df.formulaWarnings(table).iloc[0:0]
    else:
        ret = df.formulaWarnings(table)
    return ret


class MetaNotSaved(Exception):
    def __init__(self, path, error):
        super().__init__(f"the records were saved, but the metadata file {Path(path).name} wasn't: {error!r}")
        self.path = Path(path)
        self.error = error


def saveRecords(frame, path, layout, meta, appVersion):
    if isWorkbook(path):
        savedAt = wb.saveStamp()
        document = workbookDocument(meta, appVersion, savedAt, wb.plannedCheck(frame, layout))
        wb.saveWorkbook(frame, path, layout, document, sessionIds(meta), savedAt)
        meta["workbookCheck"] = {"modified": document["savedAt"], "data": document["dataCheck"]}
        return
    df.saveCsv(frame, path, layout, sessionIds(meta), isProtected(meta))
    meta["csvCheck"] = csvCheck(path)
    try:
        saveMeta(metaPathFor(path), en.csvDocument(meta, Path(path).name, appVersion))
    except OSError as e:
        raise MetaNotSaved(metaPathFor(path), e) from e


def cleanUp(path, layout, meta, unknownId, appVersion, renames=None):
    if not isWorkbook(path):
        ret = df.cleanUp(path, layout, sessionIds(meta), unknownId, isProtected(meta), renames)
        return ret
    savedAt = wb.saveStamp()
    known = sessionIds(meta)
    if meta is None:
        meta = en.emptyMeta()
    documentFor = functools.partial(cleanedDocument, meta, appVersion, savedAt)
    ret = wb.cleanUp(path, layout, known, unknownId, documentFor, savedAt)
    return ret


def cleanedDocument(meta, appVersion, savedAt, newSessions, dataCheck):
    sessions = [*meta["sessions"], *map(en.unknownSession, newSessions)]
    ret = workbookDocument({**meta, "sessions": sessions}, appVersion, savedAt, dataCheck)
    return ret

