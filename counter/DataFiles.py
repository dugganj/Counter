# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import os
import re
from pathlib import Path

import pandas as pd

import Columns as cl
import Engine as en
import Fields as fd
import TextRules as tr

CSV_ENCODING = "utf-8-sig"
LINE_END = "\r\n"
TEMP_SUFFIX = ".saving"
MANAGED_NUMBERS = [cl.TARGET]
NUMBER_KINDS = ["counting", "calculated"]
DROPPED_KINDS = ["blank", "duplicate"]
ID_COLUMNS = [cl.SESSION_ID, cl.RECORD_ID]
REQUIRED_COLUMNS = [cl.TIMESTAMP, cl.TARGET]
HEADER_ROW = 1
PROBLEM_COLUMNS = ["row", "column", "kinds", "shown", "fixable", "dropsData", "cell"]
QUOTE_SHOWN_LENGTH = 40
FORMULA_LIKE = re.compile(r"'*[=+\-@]")
PROTECTED = re.compile(r"'+[=+\-@]")
PROTECT_MARK = "'"


class FileProblems(Exception):
    def __init__(self, problems):
        super().__init__(f"{len(problems)} problems found")
        self.problems = problems


class CheckFailed(Exception):
    pass


class Table:
    def __init__(self, rows, sheet=None):
        if not rows:
            raise ValueError("the file is empty")
        self.sheet = sheet
        self.extraProblems = []
        width = max(map(len, rows))
        padded = list(map(lambda x: x + [("", False)] * (width - len(x)), rows))
        self.header = list(map(lambda x: x[0], padded[0]))[: len(rows[0])]
        self.headerQuoted = list(map(lambda x: x[1], padded[0]))[: len(rows[0])]
        self.values = pd.DataFrame(list(map(lambda x: list(map(lambda y: y[0], x)), padded[1:])), columns=range(width), dtype=object)
        self.quoted = pd.DataFrame(list(map(lambda x: list(map(lambda y: y[1], x)), padded[1:])), columns=range(width), dtype=bool)
        self.widths = pd.Series(list(map(len, rows[1:])), dtype="int64")


def splitCsv(text, quoteProblems=None):
    # quoteProblems collects (kind, row, position) for quote marks the CSV rules don't allow: rows count from 1 (the header), positions from 0.
    if quoteProblems is None:
        quoteProblems = []
    rows = []
    row = []
    field = []
    quoted = False
    inQuotes = False
    stray = False
    fieldStart = 0
    index = 0

    def endField(end):
        if stray:
            # Text after a closing quote ("big" cells): keep exactly what the file says rather than drop the quote marks.
            ret = (text[fieldStart:end], False)
        else:
            ret = ("".join(field), quoted)
        return ret

    while index < len(text):
        char = text[index]
        if inQuotes:
            if char == '"' and text[index + 1 : index + 2] == '"':
                field.append('"')
                index += 1
            elif char == '"':
                inQuotes = False
            else:
                field.append(char)
        elif char == '"' and not field and not quoted:
            inQuotes = True
            quoted = True
        elif char == ",":
            row.append(endField(index))
            field = []
            quoted = False
            stray = False
            fieldStart = index + 1
        elif char in "\r\n":
            end = index
            if char == "\r" and text[index + 1 : index + 2] == "\n":
                index += 1
            row.append(endField(end))
            rows.append(row)
            row = []
            field = []
            quoted = False
            stray = False
            fieldStart = index + 1
        else:
            if quoted and not stray:
                stray = True
                quoteProblems.append(("strayQuote", len(rows) + 1, len(row)))
            field.append(char)
        index += 1
    if inQuotes:
        quoteProblems.append(("unclosedQuote", len(rows) + 1, len(row)))
    if field or quoted or row:
        row.append(endField(len(text)))
        rows.append(row)
    return rows


def isFormulaLike(value):
    ret = bool(FORMULA_LIKE.match(value)) and not tr.DECIMAL_NUMBER.fullmatch(value)
    return ret


def protect(value):
    if isFormulaLike(value):
        ret = f"{PROTECT_MARK}{value}"
    else:
        ret = value
    return ret


def unprotect(value):
    if PROTECTED.match(value):
        ret = value[len(PROTECT_MARK):]
    else:
        ret = value
    return ret


def unprotectRows(rows):
    ret = list(map(lambda x: list(map(lambda y: (unprotect(y[0]), y[1]), x)), rows))
    return ret


def renameHeader(table, renames):
    if renames:
        table.header = list(map(lambda x: renames.get(tr.cleanText(x), x), table.header))
    return table


def readTable(filePath, protected=False, renames=None):
    quoteProblems = []
    rows = splitCsv(Path(filePath).read_text(encoding=CSV_ENCODING), quoteProblems)
    if protected:
        rows = unprotectRows(rows)
    ret = renameHeader(Table(rows), renames)
    ret.extraProblems = list(map(lambda x: quoteProblem(rows, *x), quoteProblems))
    return ret


def quoteProblem(rows, kind, row, position):
    header = rows[0]
    if position < len(header):
        column = tr.cleanText(header[position][0])
    else:
        column = ""
    value = rows[row - 1][position][0]
    shown = tr.showInvisible(value[:QUOTE_SHOWN_LENGTH])
    ret = problem(row, column, [kind], shown, fixable=kind != "unclosedQuote")
    return ret


def problem(row, column, kinds, shown, fixable=True, dropsData=False, cell=None):
    ret = {"row": row, "column": column, "kinds": kinds, "shown": shown, "fixable": fixable, "dropsData": dropsData, "cell": cell}
    return ret


def columnLetter(position):
    number = position + 1
    letters = ""
    while number > 0:
        number, rest = divmod(number - 1, 26)
        letters = chr(ord("A") + rest) + letters
    ret = letters
    return ret


def cellRef(table, row, position):
    if table.sheet is None:
        ret = None
    else:
        ret = f"{table.sheet}!{columnLetter(position)}{row}"
    return ret


def rowRef(table, row):
    if table.sheet is None:
        ret = None
    else:
        ret = f"{table.sheet}!{row}:{row}"
    return ret


def numberFields(layout):
    ret = list(map(lambda x: x["name"], filter(lambda x: x["type"] in fd.NUMBER_TYPES, cl.fieldsAt(layout, "record"))))
    return ret


def columnPlan(table, layout):
    names = list(map(tr.cleanText, table.header))
    kinds = cl.columnKinds(layout, names)
    seen = set()
    plan = []
    for clean in names:
        if clean == "":
            plan.append("blank")
        elif clean in seen:
            plan.append("duplicate")
        else:
            plan.append(kinds[clean])
            seen.add(clean)
    missing = list(filter(lambda x: x not in seen, cl.MANAGED_COLUMNS))
    ret = (plan, missing)
    return ret


def hasData(series):
    ret = bool((series.map(tr.cleanText) != "").any())
    return ret


def headerProblems(table, plan, missing, blankRows, sessionIds):
    problems = []
    kept = table.values[~blankRows]
    for position, name in enumerate(table.header):
        kinds = tr.textProblems(name)
        if plan[position] in DROPPED_KINDS:
            dropsData = hasData(kept[position])
            problems.append(problem(HEADER_ROW, tr.cleanText(name), [f"{plan[position]}Column", *kinds], tr.showInvisible(name), dropsData=dropsData, cell=cellRef(table, HEADER_ROW, position)))
        elif kinds:
            problems.append(problem(HEADER_ROW, tr.cleanText(name), kinds, tr.showInvisible(name), cell=cellRef(table, HEADER_ROW, position)))
    for name in missing:
        if name in ID_COLUMNS:
            if sessionIds is not None:
                problems.append(problem(HEADER_ROW, name, ["missingIdColumn"], ""))
        else:
            problems.append(problem(HEADER_ROW, name, ["missingColumn"], "", fixable=False))
    return problems


def cellProblems(value, quoted, kind, name, numbers):
    kinds = tr.textProblems(value)
    clean = tr.cleanText(value)
    fixable = True
    if quoted and value == "":
        kinds.append("emptyString")
    isNumber = name in MANAGED_NUMBERS or kind in NUMBER_KINDS or name in numbers
    if isNumber and quoted and tr.DECIMAL_NUMBER.fullmatch(clean):
        kinds.append("numberAsText")
    mustBeWhole = name in MANAGED_NUMBERS or (kind == "counting" and clean != "")
    if mustBeWhole and not tr.WHOLE_NUMBER.fullmatch(clean):
        kinds.append("notANumber")
        fixable = False
    ret = (kinds, fixable)
    return ret


def valueProblems(clean, kind, name, fields):
    # #34: values Counter would never write. None of them can be cleaned up: Counter can't know what was meant.
    kinds = []
    if clean == "":
        return kinds
    whole = bool(tr.WHOLE_NUMBER.fullmatch(clean))
    if kind == "counting" and whole and int(clean) < 0:
        kinds.append("negativeCount")
    if name == cl.TARGET and whole and int(clean) < 1:
        kinds.append("targetBelowOne")
    if kind == "field" and name in fields:
        try:
            fd.parseValue(fields[name], clean)
        except fd.ValueProblem:
            kinds.append("badFieldValue")
    ret = kinds
    return ret


def idProblems(table, plan, blankRows, sessionIds):
    problems = []
    if sessionIds is None:
        return problems
    positions = dict(map(lambda x: (tr.cleanText(table.header[x]), x), filter(lambda x: plan[x] == "managed", range(len(plan)))))
    seen = set()
    for index in range(len(table.values)):
        if blankRows.iloc[index]:
            continue
        rowNumber = index + 2
        if cl.SESSION_ID in positions:
            sessionId = tr.cleanText(table.values.iloc[index, positions[cl.SESSION_ID]])
            cell = cellRef(table, rowNumber, positions[cl.SESSION_ID])
            if sessionId == "":
                problems.append(problem(rowNumber, cl.SESSION_ID, ["noSessionId"], "", cell=cell))
            elif sessionId not in sessionIds:
                problems.append(problem(rowNumber, cl.SESSION_ID, ["unknownSessionId"], sessionId, cell=cell))
        if cl.RECORD_ID in positions:
            recordId = tr.cleanText(table.values.iloc[index, positions[cl.RECORD_ID]])
            cell = cellRef(table, rowNumber, positions[cl.RECORD_ID])
            if recordId == "":
                problems.append(problem(rowNumber, cl.RECORD_ID, ["noRecordId"], "", cell=cell))
            elif recordId in seen:
                problems.append(problem(rowNumber, cl.RECORD_ID, ["duplicateRecordId"], recordId, cell=cell))
            seen.add(recordId)
    return problems


def tableLists(table):
    # Plain lists, read once: going through pandas one cell at a time made the file check slow on big files (#32).
    ret = {
        "values": table.values.values.tolist(),
        "quoted": table.quoted.values.tolist(),
        "widths": table.widths.tolist(),
        "names": list(map(tr.cleanText, table.header)),
    }
    return ret


def rowProblems(table, plan, index, headerWidth, numbers, fields=None, lists=None):
    if lists is None:
        lists = tableLists(table)
    problems = []
    rowNumber = index + 2
    values = lists["values"][index]
    quoted = lists["quoted"][index]
    width = int(lists["widths"][index])
    if width > headerWidth:
        extra = values[headerWidth:width]
        problems.append(problem(rowNumber, "", ["extraCells"], tr.showInvisible(",".join(extra)), dropsData=any(map(lambda x: tr.cleanText(x) != "", extra)), cell=cellRef(table, rowNumber, headerWidth)))
    elif width < headerWidth:
        problems.append(problem(rowNumber, "", ["shortRow"], tr.showInvisible(",".join(values[:width])), fixable=False, cell=rowRef(table, rowNumber)))
        return problems
    for position, kind in enumerate(plan):
        if kind in DROPPED_KINDS:
            continue
        name = lists["names"][position]
        kinds, fixable = cellProblems(values[position], bool(quoted[position]), kind, name, numbers)
        wrong = valueProblems(tr.cleanText(values[position]), kind, name, fields or {})
        if wrong:
            kinds = [*kinds, *wrong]
            fixable = False
        if kinds:
            problems.append(problem(rowNumber, name, kinds, tr.showInvisible(values[position]), fixable=fixable, cell=cellRef(table, rowNumber, position)))
    return problems


def blankRowMask(table):
    clean = table.values.map(tr.cleanText)
    ret = (clean == "").all(axis=1)
    return ret


def blankRowProblem(table, index):
    raw = table.values.iloc[index]
    if (raw == "").all() and not table.quoted.iloc[index].any():
        kind = "blankRow"
    else:
        kind = "looksEmptyRow"
    ret = problem(index + 2, "", [kind], tr.showInvisible(",".join(raw.iloc[: int(table.widths.iloc[index])])), cell=rowRef(table, index + 2))
    return ret


def scanTable(table, layout, sessionIds=None):
    plan, missing = columnPlan(table, layout)
    blankRows = blankRowMask(table)
    numbers = numberFields(layout)
    fields = dict(map(lambda x: (x["name"], x), cl.fieldsAt(layout, "record")))
    lists = tableLists(table)
    problems = headerProblems(table, plan, missing, blankRows, sessionIds)
    for index in range(len(table.values)):
        if blankRows.iloc[index]:
            problems.append(blankRowProblem(table, index))
        else:
            problems.extend(rowProblems(table, plan, index, len(table.header), numbers, fields, lists))
    problems.extend(idProblems(table, plan, blankRows, sessionIds))
    problems.extend(table.extraProblems)
    ret = pd.DataFrame(problems, columns=PROBLEM_COLUMNS)
    return ret


def formulaWarnings(table):
    warnings = []
    for name in table.header:
        if isFormulaLike(tr.cleanText(name)):
            warnings.append(problem(HEADER_ROW, tr.cleanText(name), ["formulaLike"], tr.cleanText(name)))
    for index in range(len(table.values)):
        for position in range(len(table.header)):
            value = tr.cleanText(table.values.iloc[index, position])
            if isFormulaLike(value):
                warnings.append(problem(index + 2, tr.cleanText(table.header[position]), ["formulaLike"], value))
    ret = pd.DataFrame(warnings, columns=PROBLEM_COLUMNS)
    return ret


def typedColumn(values, kind, name):
    texts = list(map(tr.cleanText, values))
    if name in MANAGED_NUMBERS:
        ret = list(map(int, texts))
    elif kind == "counting":
        ret = list(map(cl.countValue, texts))
    else:
        ret = texts
    return ret


def keptPositions(plan):
    ret = list(filter(lambda x: plan[x] not in DROPPED_KINDS, range(len(plan))))
    return ret


def cleanTable(table, layout):
    plan, missing = columnPlan(table, layout)
    required = list(filter(lambda x: x in REQUIRED_COLUMNS, missing))
    if required:
        raise ValueError(f"missing columns: {', '.join(required)}")
    kept = table.values[~blankRowMask(table)].reset_index(drop=True)
    columns = dict(map(lambda x: (tr.cleanText(table.header[x]), typedColumn(kept[x], plan[x], tr.cleanText(table.header[x]))), keptPositions(plan)))
    ret = pd.DataFrame(columns, columns=list(columns), dtype=object)
    return ret


def readCsv(filePath, layout, sessionIds=None, protected=False):
    table = readTable(filePath, protected)
    problems = scanTable(table, layout, sessionIds)
    if len(problems) > 0:
        raise FileProblems(problems)
    ret = cleanTable(table, layout)
    return ret


def shownCell(value, quoted):
    shown = tr.showInvisible(value)
    if quoted:
        ret = f'"{shown}"'
    else:
        ret = shown
    return ret


def headerEdits(table, plan):
    edits = []
    for position, name in enumerate(table.header):
        clean = tr.cleanText(name)
        if plan[position] in DROPPED_KINDS:
            edits.append({"recordId": None, "row": HEADER_ROW, "column": clean, "old": tr.showInvisible(name), "new": None})
        elif name != clean or table.headerQuoted[position]:
            edits.append({"recordId": None, "row": HEADER_ROW, "column": clean, "old": shownCell(name, table.headerQuoted[position]), "new": clean})
    return edits


def quoteMatters(table, kind, name, numbers):
    ret = table.sheet is None or name in MANAGED_NUMBERS or kind in NUMBER_KINDS or name in numbers
    return ret


def rowEdits(table, plan, frame, index, rowIndex, numbers):
    edits = []
    recordId = cl.cellText(frame.at[rowIndex, cl.RECORD_ID])
    rowNumber = index + 2
    width = int(table.widths.iloc[index])
    if width > len(table.header):
        extra = table.values.iloc[index, len(table.header) : width]
        edits.append({"recordId": recordId, "row": rowNumber, "column": "", "old": tr.showInvisible(",".join(extra)), "new": None})
    names = {}
    for position in keptPositions(plan):
        names[tr.cleanText(table.header[position])] = position
    for name in frame.columns:
        new = cl.cellText(frame.at[rowIndex, name])
        if name in names:
            old = table.values.iloc[index, names[name]]
            quoted = bool(table.quoted.iloc[index, names[name]]) and quoteMatters(table, plan[names[name]], name, numbers)
        else:
            old = ""
            quoted = False
        if old != new or quoted:
            edits.append({"recordId": recordId, "row": rowNumber, "column": name, "old": shownCell(old, quoted), "new": new})
    return edits


def cleanUpEdits(table, plan, frame, numbers):
    edits = headerEdits(table, plan)
    blankRows = blankRowMask(table)
    rowIndex = 0
    for index in range(len(table.values)):
        if blankRows.iloc[index]:
            raw = table.values.iloc[index, : int(table.widths.iloc[index])]
            edits.append({"recordId": None, "row": index + 2, "column": "", "old": tr.showInvisible(",".join(raw)), "new": None})
            continue
        edits.extend(rowEdits(table, plan, frame, index, rowIndex, numbers))
        rowIndex += 1
    return edits


def cleanFrame(table, layout, sessionIds, unknownId, name):
    problems = scanTable(table, layout, sessionIds)
    if not problems["fixable"].all():
        raise ValueError(f"{name} has problems Clean up can't fix")
    plan, missing = columnPlan(table, layout)
    frame = cleanTable(table, layout)
    known = sessionIds or set()
    for column in filter(lambda x: x not in frame.columns, ID_COLUMNS):
        frame = frame.assign(**{column: [None] * len(frame)})
    frame = en.fillIds(frame, unknownId)
    newSessions = list(filter(lambda x: x not in known, dict.fromkeys(frame[cl.SESSION_ID])))
    frame = frame[[*ID_COLUMNS, *filter(lambda x: x not in ID_COLUMNS, frame.columns)]]
    edits = cleanUpEdits(table, plan, frame, numberFields(layout))
    ret = (frame, edits, newSessions)
    return ret


def cleanUp(filePath, layout, sessionIds, unknownId, protected=False, renames=None):
    table = readTable(filePath, protected, renames)
    frame, edits, newSessions = cleanFrame(table, layout, sessionIds, unknownId, filePath)
    saveCsv(frame.map(cl.cellText), filePath, layout, None, protected)
    ret = (frame, edits, newSessions)
    return ret


def protectedFrame(frame):
    ret = frame.map(protect).set_axis(list(map(protect, frame.columns)), axis=1)
    return ret


def writeCsv(frame, handle, protected=False):
    if protected:
        frame = protectedFrame(frame)
    frame.to_csv(handle, index=False, lineterminator=LINE_END)


def checkWritten(filePath, frame, layout, sessionIds=None, protected=False):
    table = readTable(filePath, protected)
    problems = scanTable(table, layout, sessionIds)
    if len(problems) > 0:
        raise CheckFailed(f"the saved file has {len(problems)} problems: {problems.to_dict('records')}")
    if table.header != list(frame.columns):
        raise CheckFailed(f"the saved headers are wrong: {table.header}")
    written = table.values.iloc[:, : len(frame.columns)].set_axis(list(frame.columns), axis=1).reset_index(drop=True)
    expected = frame.astype(object).reset_index(drop=True)
    if written.shape != expected.shape or not (written == expected).all().all():
        raise CheckFailed(f"the saved rows don't match the records: wrote {len(expected)}, read back {len(written)}")


def saveCsv(frame, filePath, layout, sessionIds=None, protected=False):
    target = Path(filePath)
    temp = target.with_name(f"{target.name}{TEMP_SUFFIX}")
    try:
        with temp.open("w", encoding=CSV_ENCODING, newline="") as handle:
            writeCsv(frame, handle, protected)
            handle.flush()
            os.fsync(handle.fileno())
        checkWritten(temp, frame, layout, sessionIds, protected)

        temp.replace(target)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
