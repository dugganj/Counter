# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import hashlib
import io
import json
import os
import re
import warnings
import zipfile
from datetime import date, datetime, time, timezone
from pathlib import Path

import openpyxl
import xlsxwriter
import xlsxwriter.exceptions

import Columns as cl
import DataFiles as df
import Fields as fd
import TextRules as tr

DATA_SHEET = "Data"
META_SHEET = "Metadata"
SHEETS = [META_SHEET, DATA_SHEET]
META_TITLE = "Counter metadata"
META_NOTE = "Counter writes this sheet at every save and reads it back when it opens the workbook, so changes made here are lost. The records are on the Data sheet."
FIRST_SECTION_ROW = 4
SECTION_TITLES = {
    "counter": "Counter",
    "fileValues": "File values",
    "sessions": "Sessions",
    "fields": "Session and file fields",
    "columns": "Columns",
    "columnChanges": "Column changes",
    "handEdits": "Hand edits and Clean up changes",
    "outsideChanges": "Changes made outside Counter",
    "savedAs": "Saved as",
}
DICT_SECTIONS = ["counter", "fileValues"]
DICT_HEADERS = ["name", "value"]
COUNT_FORMAT = '0 "entries"'
NULL_TEXT = "null"
SAVED_AT_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
CORE_PATH = "docProps/core.xml"
MODIFIED_PATTERN = re.compile(r"<dcterms:modified[^>]*>([^<]*)</dcterms:modified>")
TEMP_SUFFIX = ".saving"
WORKBOOK_OPTIONS = {"strings_to_numbers": False, "strings_to_formulas": False, "strings_to_urls": False}
HATCH_PATTERN = 14
HATCH_COLOR = "#BFBFBF"
PLAIN_FILL = "#FFFFFF"
HEADER_FILL = "#F2F2F2"
HEADER_BORDER = "#7F7F7F"
WIDTH_LIMITS = (6, 40)
META_WIDTHS = (34, 24)
WHOLE_FORMAT = "0"
NUMBER_DIGITS = "%.16G"
SAFE_DIGITS = 15
RATIO_FORMULA = '=IF(OR({n}="",{d}="",{d}=0),"",{n}/{d}{scale})'
SUM_FORMULA = "=SUM({parts})"
PERCENT_SCALE = "*100"
MISSING = object()


class SheetMissing(ValueError):
    pass


class Book:
    def __init__(self, path):
        content = Path(path).read_bytes()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                self.formulas = openpyxl.load_workbook(io.BytesIO(content))
                self.values = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
            except (zipfile.BadZipFile, KeyError) as e:
                raise ValueError(f"it isn't an Excel workbook ({e})")
        self.modified = modifiedIn(content)
        self.problems = []
        self.dataName = findSheet(self, DATA_SHEET, looksLikeData)
        self.metaName = findSheet(self, META_SHEET, looksLikeMeta)


def modifiedIn(content):
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            core = archive.read(CORE_PATH).decode("utf-8")
    except KeyError:
        return None
    found = MODIFIED_PATTERN.search(core)
    if found is None:
        ret = None
    else:
        ret = found.group(1).strip()
    return ret


def saveStamp():
    ret = datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)
    return ret


# ---------- finding the sheets ----------


def looksLikeData(sheet):
    header = set(map(lambda x: tr.cleanText(x.value) if isinstance(x.value, str) else "", next(sheet.iter_rows(min_row=1, max_row=1), [])))
    ret = {cl.TIMESTAMP, cl.TARGET} <= header or {cl.SESSION_ID, cl.RECORD_ID} <= header
    return ret


def looksLikeMeta(sheet):
    ret = sheet.cell(row=1, column=1).value == META_TITLE
    return ret


def findSheet(book, name, looksRight):
    names = book.formulas.sheetnames
    if name in names:
        return name
    similar = list(filter(lambda x: tr.cleanText(x).casefold() == name.casefold(), names))
    others = list(filter(lambda x: x not in SHEETS, names))
    if len(similar) != 1:
        similar = list(filter(lambda x: looksRight(book.formulas[x]), others))
    if len(similar) != 1:
        return None
    book.problems.append(df.problem(0, "", ["renamedSheet"], f"{tr.showInvisible(similar[0])} → {name}", cell=similar[0]))
    ret = similar[0]
    return ret


def sheetHasValues(sheet):
    ret = any(map(lambda x: x.value is not None, sheet._cells.values()))
    return ret


def extraSheetProblems(book):
    used = [book.dataName, book.metaName]
    problems = []
    for name in filter(lambda x: x not in used, book.formulas.sheetnames):
        problems.append(df.problem(0, "", ["extraSheet"], "", dropsData=sheetHasValues(book.formulas[name]), cell=name))
    return problems


# ---------- cell values ----------


def numberText(value):
    if isinstance(value, float) and value.is_integer() and abs(value) < 10**SAFE_DIGITS:
        ret = str(int(value))
    else:
        ret = repr(value)
    return ret


def cellText(value):
    if value is None:
        ret = ("", False)
    elif isinstance(value, bool):
        ret = (str(value).upper(), False)
    elif isinstance(value, (int, float)):
        ret = (numberText(value), False)
    elif isinstance(value, datetime):
        ret = (value.strftime(fd.DATETIME_FORMAT), False)
    elif isinstance(value, date):
        ret = (datetime(value.year, value.month, value.day).strftime(fd.DATETIME_FORMAT), False)
    elif isinstance(value, time):
        ret = (value.isoformat(), False)
    else:
        text = str(value)
        ret = (text, text == "" or bool(tr.DECIMAL_NUMBER.fullmatch(tr.cleanText(text))))
    return ret


def isFormula(cell):
    ret = cell.data_type == "f" or (isinstance(cell.value, str) and cell.value.startswith("=") and cell.data_type != "s")
    return ret


def formulaText(cell):
    value = cell.value
    if not isinstance(value, str):
        value = getattr(value, "text", str(value))
    if value.startswith("="):
        ret = value
    else:
        ret = f"={value}"
    return ret


def lastColumns(sheet):
    # Each row's last filled column, found in one pass over the cells (#32: once per row made reading quadratic).
    ret = {}
    for (row, column), cell in sheet._cells.items():
        if cell.value is not None and column > ret.get(row, 0):
            ret[row] = column
    return ret


def lastRow(sheet):
    filled = list(filter(lambda x: sheet._cells[x].value is not None, sheet._cells))
    ret = max(map(lambda x: x[0], filled), default=0)
    return ret


# ---------- formulas ----------


def positionsOf(table, layout):
    plan, missing = df.columnPlan(table, layout)
    ret = {}
    for position in df.keptPositions(plan):
        ret.setdefault(tr.cleanText(table.header[position]), position)
    return ret


def refOf(layout, columnId, positions, row):
    name = cl.nameOf(layout, columnId)
    if name not in positions:
        ret = None
    else:
        ret = f"{df.columnLetter(positions[name])}{row}"
    return ret


def sumParts(numbers, row):
    parts = []
    start = None
    previous = None
    for number in [*numbers, None]:
        if number is not None and previous is not None and number == previous + 1:
            previous = number
            continue
        if start is not None:
            if start == previous:
                parts.append(f"{df.columnLetter(start)}{row}")
            else:
                parts.append(f"{df.columnLetter(start)}{row}:{df.columnLetter(previous)}{row}")
        start = number
        previous = number
    ret = parts
    return ret


def formulaFor(layout, column, positions, row):
    if column["type"] == "sum":
        names = list(map(lambda x: cl.nameOf(layout, x), cl.inputIds(layout, column)))
        if not all(map(lambda x: x in positions, names)):
            return None
        ret = SUM_FORMULA.format(parts=",".join(sumParts(list(map(lambda x: positions[x], names)), row)))
        return ret
    numerator = refOf(layout, column["numerator"], positions, row)
    denominator = refOf(layout, column["denominator"], positions, row)
    if numerator is None or denominator is None:
        return None
    if column["scale"] == "percent":
        scale = PERCENT_SCALE
    else:
        scale = ""
    ret = RATIO_FORMULA.format(n=numerator, d=denominator, scale=scale)
    return ret


def calculatedByName(layout):
    ret = dict(map(lambda x: (x["name"], x), layout["calculated"]))
    return ret


# ---------- reading the Data sheet ----------


def rowCells(book, row, width):
    sheet = book.formulas[book.dataName]
    values = book.values[book.dataName]
    cells = []
    formulas = {}
    for column in range(1, width + 1):
        cell = sheet._cells.get((row, column))
        if cell is not None and isFormula(cell):
            formulas[column - 1] = formulaText(cell)
            cells.append(cellText(values.cell(row=row, column=column).value))
        elif cell is None:
            cells.append(("", False))
        else:
            cells.append(cellText(cell.value))
    ret = (cells, formulas)
    return ret


def styledPastData(sheet, rows, columns):
    found = []
    for (row, column), cell in sheet._cells.items():
        if (row > rows or column > columns) and cell.value is None and cell.has_style:
            found.append((row, column))
    if not found:
        return []
    top = min(map(lambda x: x[0], found))
    bottom = max(map(lambda x: x[0], found))
    left = min(map(lambda x: x[1], found))
    right = max(map(lambda x: x[1], found))
    ret = [f"{df.columnLetter(left - 1)}{top}:{df.columnLetter(right - 1)}{bottom}"]
    return ret


def formattingProblems(sheet, rows, columns):
    places = styledPastData(sheet, rows, columns)
    for letter, dimension in sheet.column_dimensions.items():
        if dimension.has_style:
            places.append(f"{letter}:{letter}")
    for number, dimension in sheet.row_dimensions.items():
        if dimension.has_style and number > rows:
            places.append(f"{number}:{number}")
    for rule in sheet.conditional_formatting:
        for bounds in rule.sqref.ranges:
            if bounds.max_row > rows or bounds.max_col > columns or bounds.min_row < 2:
                places.append(bounds.coord)
    ret = list(map(lambda x: df.problem(0, "", ["formatPastData"], "", cell=f"{DATA_SHEET}!{x}"), dict.fromkeys(places)))
    return ret


def formulaProblems(table, layout, formulas):
    positions = positionsOf(table, layout)
    calculated = calculatedByName(layout)
    blankRows = df.blankRowMask(table)
    problems = []
    for index in range(len(table.values)):
        if blankRows.iloc[index]:
            continue
        row = index + 2
        found = formulas.get(row, {})
        for name, position in positions.items():
            if name in calculated:
                expected = formulaFor(layout, calculated[name], positions, row)
                if expected is not None and found.get(position) != expected:
                    shown = found.get(position, table.values.iloc[index, position])
                    problems.append(df.problem(row, name, ["formulaChanged"], tr.showInvisible(shown), cell=df.cellRef(table, row, position)))
            elif position in found:
                problems.append(df.problem(row, name, ["inputFormula"], found[position], cell=df.cellRef(table, row, position)))
    return problems


def dataTable(book, layout):
    if book.dataName is None:
        raise SheetMissing(f"it has no sheet called {DATA_SHEET}")
    sheet = book.formulas[book.dataName]
    lasts = lastColumns(sheet)
    width = lasts.get(1, 0)
    rows = max(lastRow(sheet), 1)
    header, headerFormulas = rowCells(book, 1, width)
    lines = [list(map(lambda x: (x[0], False), header))]
    formulas = {}
    for row in range(2, rows + 1):
        cells, found = rowCells(book, row, max(width, lasts.get(row, 0)))
        lines.append(cells)
        if found:
            formulas[row] = found
    table = df.Table(lines, sheet=DATA_SHEET)
    table.extraProblems = [*book.problems, *extraSheetProblems(book), *formattingProblems(sheet, rows, width), *formulaProblems(table, layout, formulas)]
    ret = table
    return ret


def readTable(path, layout):
    ret = dataTable(Book(path), layout)
    return ret


# ---------- the Metadata sheet ----------


def parsedJson(text):
    try:
        ret = (True, json.loads(text))
    except ValueError:
        ret = (False, None)
    return ret


def needsQuotes(text):
    ok, value = parsedJson(text)
    ret = text in ("", NULL_TEXT) or (ok and isinstance(value, (dict, list, str)))
    return ret


def encodeValue(value):
    if value is None:
        ret = NULL_TEXT
    elif isinstance(value, (bool, int, float)):
        ret = value
    elif isinstance(value, str):
        if needsQuotes(value):
            ret = json.dumps(value, ensure_ascii=False)
        else:
            ret = value
    else:
        ret = json.dumps(value, ensure_ascii=False)
    return ret


def decodeValue(value):
    if value is None:
        return MISSING
    if not isinstance(value, str):
        return value
    if value == NULL_TEXT:
        return None
    ok, parsed = parsedJson(value)
    if ok and isinstance(parsed, (dict, list, str)):
        ret = parsed
    else:
        ret = value
    return ret


def documentSections(document):
    scalars = dict(filter(lambda x: not isinstance(x[1], (dict, list)), document.items()))
    ret = [("counter", scalars), *filter(lambda x: isinstance(x[1], (dict, list)), document.items())]
    return ret


def tableKeys(entries):
    keys = []
    for entry in entries:
        for key in entry:
            if key not in keys:
                keys.append(key)
    ret = keys
    return ret


def writeValue(sheet, row, column, value, formats):
    encoded = encodeValue(value)
    if isinstance(encoded, bool):
        sheet.write_boolean(row, column, encoded, formats["cell"])
    elif isinstance(encoded, (int, float)):
        sheet.write_number(row, column, encoded, formats["cell"])
    else:
        sheet.write_string(row, column, encoded, formats["cell"])


def writeSection(sheet, row, key, value, formats):
    sheet.write_string(row, 0, SECTION_TITLES.get(key, key), formats["section"])
    sheet.write_number(row, 1, len(value), formats["count"])
    if len(value) == 0:
        return row + 2
    if key in DICT_SECTIONS:
        keys = DICT_HEADERS
        rows = list(map(lambda x: [x[0], x[1]], value.items()))
    else:
        keys = tableKeys(value)
        rows = list(map(lambda x: list(map(lambda y: x.get(y, MISSING), keys)), value))
    for column, name in enumerate(keys):
        sheet.write_string(row + 1, column, name, formats["header"])
    for offset, values in enumerate(rows):
        for column, item in enumerate(values):
            if item is not MISSING:
                writeValue(sheet, row + 2 + offset, column, item, formats)
    ret = row + len(rows) + 3
    return ret


def metaFormats(book):
    ret = {
        "title": book.add_format({"bold": True, "font_size": 14}),
        "note": book.add_format({"italic": True, "font_color": "#595959"}),
        "section": book.add_format({"bold": True, "font_size": 12}),
        "count": book.add_format({"num_format": COUNT_FORMAT, "font_color": "#595959", "align": "left"}),
        "header": book.add_format({"bold": True, "bg_color": HEADER_FILL, "bottom": 1, "bottom_color": HEADER_BORDER}),
        "cell": book.add_format({"valign": "top"}),
    }
    return ret


def writeMetaSheet(book, sheet, document):
    formats = metaFormats(book)
    sheet.write_string(0, 0, META_TITLE, formats["title"])
    sheet.write_string(1, 0, META_NOTE, formats["note"])
    row = FIRST_SECTION_ROW - 1
    widest = 1
    for key, value in documentSections(document):
        row = writeSection(sheet, row, key, value, formats)
        if key not in DICT_SECTIONS:
            widest = max(widest, len(tableKeys(value)))
    sheet.set_column(0, 0, META_WIDTHS[0])
    sheet.set_column(1, max(widest, 2) - 1, META_WIDTHS[1])


def readSection(sheet, row, key, count):
    headers = []
    column = 1
    while sheet.cell(row=row + 1, column=column).value is not None:
        headers.append(sheet.cell(row=row + 1, column=column).value)
        column += 1
    entries = []
    for offset in range(count):
        entry = {}
        for index, name in enumerate(headers):
            value = decodeValue(sheet.cell(row=row + 2 + offset, column=index + 1).value)
            if value is not MISSING:
                entry[name] = value
        entries.append(entry)
    if key in DICT_SECTIONS:
        if count > 0 and headers != DICT_HEADERS:
            raise ValueError(f"the {SECTION_TITLES[key]} section has the wrong headers: {headers}")
        ret = dict(map(lambda x: (x["name"], x.get("value")), entries))
    else:
        ret = entries
    return ret


def sectionKey(title):
    found = list(filter(lambda x: x[1] == title, SECTION_TITLES.items()))
    if found:
        ret = found[0][0]
    else:
        ret = title
    return ret


def readMetaSheet(book):
    if book.metaName is None:
        return None
    sheet = book.formulas[book.metaName]
    document = {}
    row = FIRST_SECTION_ROW
    last = sheet.max_row
    while row <= last:
        title = sheet.cell(row=row, column=1).value
        if title is None:
            row += 1
            continue
        count = sheet.cell(row=row, column=2).value
        if not isinstance(title, str) or isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError(f"the {META_SHEET} sheet can't be read at row {row}")
        key = sectionKey(title)
        if key in document or (key == "counter" and set(document) & {"format", "app"}):
            raise ValueError(f"the {META_SHEET} sheet has the {title} section twice")
        value = readSection(sheet, row, key, count)
        if key == "counter":
            document.update(value)
        else:
            document[key] = value
        if count == 0:
            row += 2
        else:
            row += count + 3
    ret = document
    return ret


def readMeta(path):
    ret = readMetaSheet(Book(path))
    return ret


# ---------- writing the Data sheet ----------


def fitsDigits(number):
    ret = float(NUMBER_DIGITS % number) == number
    return ret


def numberOrText(text, exact):
    clean = tr.cleanText(text)
    if not tr.DECIMAL_NUMBER.fullmatch(clean):
        return clean
    if tr.WHOLE_NUMBER.fullmatch(clean) and abs(int(clean)) < 10**SAFE_DIGITS:
        number = int(clean)
    else:
        number = float(clean)
    if not fitsDigits(float(number)):
        return clean
    if exact and numberText(float(number)) != clean:
        return clean
    ret = number
    return ret


def writtenValue(kind, field, name, text):
    if text == "":
        ret = None
    elif kind == "counting" or name == cl.TARGET:
        ret = numberOrText(text, True)
    elif kind == "field" and field is not None and field["type"] in fd.NUMBER_TYPES:
        ret = numberOrText(text, False)
    elif kind == "other":
        ret = numberOrText(text, True)
    else:
        ret = text
    return ret


def columnPlanFor(frame, layout):
    kinds = cl.columnKinds(layout, list(frame.columns))
    fields = dict(map(lambda x: (x["name"], x), cl.fieldsAt(layout, "record")))
    decimals = cl.decimalsMap(layout)
    ids = dict(map(lambda x: (x["name"], x["id"]), cl.allColumns(layout)))
    positions = dict(map(lambda x: (x[1], x[0]), enumerate(frame.columns)))
    calculated = calculatedByName(layout)
    plan = []
    for name in frame.columns:
        kind = kinds[name]
        numberFormat = None
        if kind == "counting" or name == cl.TARGET or (kind == "field" and fields[name]["type"] == "whole"):
            numberFormat = WHOLE_FORMAT
        elif kind == "calculated":
            places = decimals[ids[name]]
            if places == 0:
                numberFormat = WHOLE_FORMAT
            else:
                numberFormat = f"0.{'0' * places}"
        formula = kind == "calculated" and formulaFor(layout, calculated[name], positions, 2) is not None
        plan.append({"name": name, "kind": kind, "field": fields.get(name), "format": numberFormat, "formula": formula})
    ret = (plan, positions, calculated)
    return ret


def dataFormats(book, plan, colors):
    formats = []
    for column in plan:
        color = colors.get(column["name"]) if column["kind"] != "other" else None
        cell = {}
        header = {"bold": True, "bottom": 1, "bottom_color": HEADER_BORDER, "bg_color": HEADER_FILL}
        if color is not None:
            cell.update({"bg_color": color, "font_color": cl.textColor(color)})
            header.update({"bg_color": color, "font_color": cl.textColor(color)})
        if column["format"] is not None:
            cell["num_format"] = column["format"]
        hatch = {"pattern": HATCH_PATTERN, "fg_color": HATCH_COLOR, "bg_color": color or PLAIN_FILL}
        formats.append({"cell": book.add_format(cell), "header": book.add_format(header), "hatch": book.add_format(hatch)})
    ret = formats
    return ret


def exactRows(frame, layout):
    ret = list(map(lambda x: cl.calculateExact(layout, x), frame.to_dict("records")))
    return ret


def widthOf(texts):
    longest = max(map(len, texts), default=0)
    ret = min(WIDTH_LIMITS[1], max(WIDTH_LIMITS[0], longest + 2))
    return ret


def plannedRow(row, values, plan, positions, calculated, layout, exact):
    cells = []
    for column, item in enumerate(plan):
        name = item["name"]
        if item["formula"]:
            result = exact[name]
            cells.append((column, "f", formulaFor(layout, calculated[name], positions, row + 1), "" if result is None else result))
            continue
        value = writtenValue(item["kind"], item["field"], name, values[column])
        if value is None:
            continue
        if isinstance(value, str):
            cells.append((column, "s", value, None))
        else:
            cells.append((column, "n", value, None))
    ret = cells
    return ret


def plannedCells(frame, layout):
    plan, positions, calculated = columnPlanFor(frame, layout)
    exact = exactRows(frame, layout)
    texts = frame.values.tolist()
    rows = [list(map(lambda x: (x[0], "s", x[1]["name"], None), enumerate(plan)))]
    for index in range(len(frame)):
        rows.append(plannedRow(index + 1, texts[index], plan, positions, calculated, layout, exact[index]))
    ret = rows
    return ret


def token(kind, value):
    if kind == "n":
        ret = f"n:{'%.15G' % value}"
    else:
        ret = f"{kind}:{value}"
    return ret


def fingerprint(lines):
    ret = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    return ret


def plannedCheck(frame, layout):
    lines = []
    for row, cells in enumerate(plannedCells(frame, layout)):
        lines.extend(map(lambda x: f"{row + 1},{x[0] + 1},{token(x[1], x[2])}", cells))
    ret = fingerprint(lines)
    return ret


def cellToken(cell):
    value = cell.value
    if isFormula(cell):
        ret = token("f", formulaText(cell))
    elif isinstance(value, bool):
        ret = token("b", value)
    elif isinstance(value, (int, float)):
        ret = token("n", value)
    else:
        ret = token("s", cellText(value)[0])
    return ret


def sheetCheck(sheet):
    filled = sorted(filter(lambda x: sheet._cells[x].value is not None, sheet._cells))
    ret = fingerprint(list(map(lambda x: f"{x[0]},{x[1]},{cellToken(sheet._cells[x])}", filled)))
    return ret


def workbookCheck(path):
    book = Book(path)
    if book.dataName is None:
        data = None
    else:
        data = sheetCheck(book.formulas[book.dataName])
    ret = {"modified": book.modified, "data": data}
    return ret


def writeDataSheet(book, sheet, frame, layout):
    plan, positions, calculated = columnPlanFor(frame, layout)
    formats = dataFormats(book, plan, cl.colorsByName(layout))
    rows = len(frame)
    texts = frame.values.tolist()
    for row, cells in enumerate(plannedCells(frame, layout)):
        for column, kind, value, cached in cells:
            if row == 0:
                sheet.write_string(row, column, value, formats[column]["header"])
            elif kind == "f":
                sheet.write_formula(row, column, value, formats[column]["cell"], cached)
            elif kind == "s":
                sheet.write_string(row, column, value, formats[column]["cell"])
            else:
                sheet.write_number(row, column, value, formats[column]["cell"])
    for column, item in enumerate(plan):
        sheet.set_column(column, column, widthOf([item["name"], *map(lambda x: x[column], texts)]))
        if rows > 0:
            sheet.conditional_format(1, column, rows, column, {"type": "blanks", "format": formats[column]["hatch"]})
    if rows > 0 and len(plan) > 0:
        sheet.ignore_errors({"number_stored_as_text": f"A2:{df.columnLetter(len(plan) - 1)}{rows + 1}"})
    sheet.freeze_panes(1, 0)


def writeWorkbook(path, frame, layout, document, savedAt):
    book = xlsxwriter.Workbook(str(path), WORKBOOK_OPTIONS)
    book.set_properties({"created": savedAt})
    meta = book.add_worksheet(META_SHEET)
    data = book.add_worksheet(DATA_SHEET)
    writeMetaSheet(book, meta, document)
    writeDataSheet(book, data, frame, layout)
    data.activate()
    try:
        book.close()
    except xlsxwriter.exceptions.FileCreateError as e:
        if e.args and isinstance(e.args[0], OSError):
            raise e.args[0]
        raise OSError(str(e))


# ---------- checking what was written ----------


def sameNumber(found, expected):
    try:
        ret = float(found) == float(expected)
    except (TypeError, ValueError):
        ret = False
    return ret


def checkCell(found, item, text, exact):
    name = item["name"]
    if item["formula"]:
        result = exact[name]
        if result is None:
            ret = found in (None, "")
        else:
            ret = sameNumber(found, result)
        return ret
    expected = writtenValue(item["kind"], item["field"], name, text)
    if expected is None:
        ret = found is None
    elif isinstance(expected, str):
        ret = found == expected
    else:
        ret = isinstance(found, (int, float)) and not isinstance(found, bool) and sameNumber(found, expected)
    return ret


def checkData(book, frame, layout):
    plan, positions, calculated = columnPlanFor(frame, layout)
    exact = exactRows(frame, layout)
    sheet = book.values[book.dataName]
    texts = frame.values.tolist()
    for index in range(len(frame)):
        for column, item in enumerate(plan):
            found = sheet.cell(row=index + 2, column=column + 1).value
            if not checkCell(found, item, texts[index][column], exact[index]):
                raise df.CheckFailed(f"the saved workbook has {found!r} at {DATA_SHEET}!{df.columnLetter(column)}{index + 2}, not {texts[index][column]!r}")


def checkWritten(filePath, frame, layout, document, sessionIds, savedAt):
    book = Book(filePath)
    if book.formulas.sheetnames != SHEETS:
        raise df.CheckFailed(f"the saved workbook has the sheets {book.formulas.sheetnames}")
    if book.formulas.active.title != DATA_SHEET:
        raise df.CheckFailed(f"the saved workbook opens on {book.formulas.active.title}")
    table = dataTable(book, layout)
    problems = df.scanTable(table, layout, sessionIds)
    if len(problems) > 0:
        raise df.CheckFailed(f"the saved workbook has {len(problems)} problems: {problems.to_dict('records')}")
    if table.header != list(frame.columns):
        raise df.CheckFailed(f"the saved headers are wrong: {table.header}")
    if len(table.values) != len(frame):
        raise df.CheckFailed(f"the saved rows don't match the records: wrote {len(frame)}, read back {len(table.values)}")
    checkData(book, frame, layout)
    if sheetCheck(book.formulas[book.dataName]) != document["dataCheck"]:
        raise df.CheckFailed("the saved Data sheet doesn't match its fingerprint")
    if readMetaSheet(book) != document:
        raise df.CheckFailed("the saved Metadata sheet doesn't match what was written")
    if book.modified != savedAt.strftime(SAVED_AT_FORMAT):
        raise df.CheckFailed(f"the saved workbook's modified time is {book.modified}, not {savedAt.strftime(SAVED_AT_FORMAT)}")


def saveWorkbook(frame, filePath, layout, document, sessionIds, savedAt):
    target = Path(filePath)
    temp = target.with_name(f"{target.name}{TEMP_SUFFIX}")
    try:
        writeWorkbook(temp, frame, layout, document, savedAt)
        with temp.open("r+b") as handle:
            os.fsync(handle.fileno())
        checkWritten(temp, frame, layout, document, sessionIds, savedAt)
        temp.replace(target)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


# ---------- Clean up ----------


def bookEdits(table):
    edits = []
    for item in table.extraProblems:
        kind = item["kinds"][0]
        if kind == "renamedSheet":
            edits.append({"recordId": None, "row": None, "column": "", "old": item["shown"], "new": "renamed"})
        elif kind in ("extraSheet", "formatPastData"):
            edits.append({"recordId": None, "row": None, "column": item["cell"], "old": kind, "new": None})
        elif kind in ("formulaChanged", "inputFormula"):
            edits.append({"recordId": None, "row": item["row"], "column": item["column"], "old": item["shown"], "new": kind})
    ret = edits
    return ret


def cleanUp(filePath, layout, sessionIds, unknownId, document, savedAt):
    table = readTable(filePath, layout)
    frame, edits, newSessions = df.cleanFrame(table, layout, sessionIds, unknownId, filePath)
    texts = frame.map(cl.cellText)
    saveWorkbook(texts, filePath, layout, document(newSessions, plannedCheck(texts, layout)), None, savedAt)

    ret = (frame, [*bookEdits(table), *edits], newSessions)
    return ret
