# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import copy
import decimal
import re
import uuid

import Fields as fd
import TextRules as tr
import Utils as ut

TYPES = ["sum", "ratio"]
SCALES = {"percent": 100, "plain": 1}
DEFAULT_SCALE = "percent"
DEFAULT_DECIMALS = 2
MAX_DECIMALS = 6
ALL_COUNTING = "all"
LAYOUT_FIELDS = ["fields", "counting", "calculated", "target"]
COUNTING_FIELDS = ["id", "name", "color"]
CALCULATED_FIELDS = ["id", "name", "type", "inputs", "numerator", "denominator", "scale", "decimals", "color"]
FIELD_FIELDS = ["id", "name", "type", "level", "fill", "resetOn", "required", "default", "choices", "color"]
COLOR_PATTERN = re.compile(r"#[0-9A-Fa-f]{6}")
PALETTE = ["#FDE2E1", "#FCE5CD", "#FFF2CC", "#E2F0D9", "#D5F0E8", "#D4EDF4", "#DDEBF7", "#E4E1F5", "#F4DEF0", "#EDE6DA", "#E7E9ED"]
DARK_TEXT = "#000000"
LIGHT_TEXT = "#FFFFFF"
ID_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9]{0,39}")
NEW_ID = "col{number}"
NEW_ID_PATTERN = re.compile(r"col(\d+)")
UNIQUE_ID = "c{hex}"
UNIQUE_ID_LENGTH = 16
HEADERS = ut.loadStrings()["columns"]
SESSION_ID = HEADERS["sessionId"]
RECORD_ID = HEADERS["recordId"]
TIMESTAMP = HEADERS["timestamp"]
TARGET = HEADERS["target"]
HEAD_COLUMNS = [SESSION_ID, RECORD_ID, TIMESTAMP]
MANAGED_COLUMNS = [*HEAD_COLUMNS, TARGET]
DEFAULT_FIELDS = [
    {"id": "animalId", "name": "AnimalID", "type": "text", "level": "record", "fill": "carried", "required": False, "default": None},
    {"id": "runNumber", "name": "Run #", "type": "whole", "level": "record", "fill": "countUp", "resetOn": "animalId", "required": False, "default": None},
]
DEFAULT_LAYOUT = {
    "fields": DEFAULT_FIELDS,
    "counting": [
        {"id": "normal", "name": "Normal", "color": "#E2F0D9"},
        {"id": "freeHead", "name": "Free Head", "color": "#FDE2E1"},
        {"id": "abnormalHead", "name": "Abnormal Head", "color": "#FDE2E1"},
        {"id": "dmr", "name": "DMR", "color": "#FCE5CD"},
        {"id": "proximal", "name": "Proximal", "color": "#FFF2CC"},
        {"id": "distal", "name": "Distal", "color": "#FFF2CC"},
        {"id": "tailDefect", "name": "Tail Defect", "color": "#E4E1F5"},
        {"id": "midpiece", "name": "Midpiece Defect", "color": "#E4E1F5"},
        {"id": "tailCoil", "name": "Tail Coil", "color": "#D4EDF4"},
    ],
    "calculated": [
        {"id": "total", "name": "Total", "type": "sum", "inputs": "all", "color": "#E7E9ED"},
        {"id": "pctNormal", "name": "Pct Normal", "type": "ratio", "numerator": "normal", "denominator": "total", "scale": "percent", "decimals": 2, "color": "#DDEBF7"},
    ],
    "target": "total",
}


class ColumnProblem(ValueError):
    def __init__(self, kind, **details):
        super().__init__(f"{kind}: {details}")
        self.kind = kind
        self.details = details


def nameKey(name):
    ret = tr.nameKey(name)
    return ret


def allColumns(layout):
    ret = [*layout["counting"], *layout["calculated"]]
    return ret


def allNamed(layout):
    ret = [*layout["fields"], *layout["counting"], *layout["calculated"]]
    return ret


def everyId(layout):
    ret = list(map(lambda x: x["id"], allNamed(layout)))
    return ret


def fieldsAt(layout, level):
    ret = list(filter(lambda x: x["level"] == level, layout["fields"]))
    return ret


def recordFieldNames(layout):
    ret = list(map(lambda x: x["name"], fieldsAt(layout, "record")))
    return ret


def isField(layout, columnId):
    ret = any(map(lambda x: x["id"] == columnId, layout["fields"]))
    return ret


def fieldById(layout, fieldId):
    found = list(filter(lambda x: x["id"] == fieldId, layout["fields"]))
    if not found:
        raise ValueError(f"unknown field: {fieldId}")
    ret = found[0]
    return ret


def fieldByName(layout, name):
    found = list(filter(lambda x: x["name"] == name, layout["fields"]))
    if found:
        ret = found[0]
    else:
        ret = None
    return ret


def countingIds(layout):
    ret = list(map(lambda x: x["id"], layout["counting"]))
    return ret


def allIds(layout):
    ret = list(map(lambda x: x["id"], allColumns(layout)))
    return ret


def countingNames(layout):
    ret = list(map(lambda x: x["name"], layout["counting"]))
    return ret


def calculatedNames(layout):
    ret = list(map(lambda x: x["name"], layout["calculated"]))
    return ret


def namesById(layout):
    ret = dict(map(lambda x: (x["id"], x["name"]), allColumns(layout)))
    return ret


def columnById(layout, columnId):
    found = list(filter(lambda x: x["id"] == columnId, allNamed(layout)))
    if not found:
        raise ValueError(f"unknown column: {columnId}")
    ret = found[0]
    return ret


def nameOf(layout, columnId):
    ret = columnById(layout, columnId)["name"]
    return ret


def isCounting(layout, columnId):
    ret = columnId in countingIds(layout)
    return ret


def isSum(layout, columnId):
    ret = any(map(lambda x: x["id"] == columnId and x["type"] == "sum", layout["calculated"]))
    return ret


def inputIds(layout, column):
    if column["type"] == "ratio":
        ret = [column["numerator"], column["denominator"]]
    elif column["inputs"] == ALL_COUNTING:
        ret = countingIds(layout)
    else:
        ret = list(column["inputs"])
    return ret


def decimalsMap(layout):
    ret = dict(map(lambda x: (x, 0), countingIds(layout)))
    for column in layout["calculated"]:
        if column["type"] == "ratio":
            ret[column["id"]] = column["decimals"]
        else:
            ret[column["id"]] = max(map(lambda x: ret[x], inputIds(layout, column)), default=0)
    return ret


def fileOrder(layout, existing):
    own = [*HEAD_COLUMNS, *recordFieldNames(layout), *countingNames(layout), *calculatedNames(layout), TARGET]
    ret = [*own, *dict.fromkeys(filter(lambda x: x not in own, existing))]
    return ret


def caseMatches(layout, names):
    # A file header that matches one of the profile's own columns only when capitals are ignored (normal and Normal): Counter asks rather than guess (#5).
    own = [*recordFieldNames(layout), *countingNames(layout), *calculatedNames(layout)]
    ret = []
    for name in names:
        if name in own:
            continue
        same = list(filter(lambda x: nameKey(x) == nameKey(name) and x not in names, own))
        if same:
            ret.append({"found": name, "profile": same[0]})
    return ret


def columnKinds(layout, names):
    counting = countingNames(layout)
    calculated = calculatedNames(layout)
    fields = recordFieldNames(layout)
    ret = {}
    for name in names:
        if name in MANAGED_COLUMNS:
            ret[name] = "managed"
        elif name in fields:
            ret[name] = "field"
        elif name in counting:
            ret[name] = "counting"
        elif name in calculated:
            ret[name] = "calculated"
        else:
            ret[name] = "other"
    return ret


# ---------- checking names and definitions ----------


def checkName(layout, name, exceptId=None):
    if not isinstance(name, str):
        raise ColumnProblem("nameEmpty")
    clean = tr.cleanName(name)
    if clean == "":
        raise ColumnProblem("nameEmpty")
    if any(map(lambda x: nameKey(x) == nameKey(clean), MANAGED_COLUMNS)):
        raise ColumnProblem("nameManaged", name=clean)
    others = filter(lambda x: x["id"] != exceptId, allNamed(layout))
    if any(map(lambda x: nameKey(x["name"]) == nameKey(clean), others)):
        raise ColumnProblem("nameTaken", name=clean)
    ret = clean
    return ret


def checkId(layout, columnId):
    if not isinstance(columnId, str) or not ID_PATTERN.fullmatch(columnId):
        raise ValueError(f"not a column id: {columnId!r}")
    if columnId in everyId(layout):
        raise ValueError(f"two columns have the id {columnId}")


def checkKeys(item, allowed):
    if not isinstance(item, dict):
        raise ValueError(f"a column must be an object: {item!r}")
    unknown = list(filter(lambda x: x not in allowed, item))
    if unknown:
        raise ValueError(f"unknown column settings: {', '.join(unknown)}")


def earlierInput(layout, columnId):
    if columnId is None:
        raise ColumnProblem("inputMissing")
    if columnId not in allIds(layout):
        raise ColumnProblem("inputNotEarlier", input=columnId)
    ret = columnId
    return ret


def normalDecimals(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= MAX_DECIMALS:
        raise ColumnProblem("badDecimals", decimals=value)
    ret = value
    return ret


def normalDefinition(layout, item):
    kind = item.get("type")
    if kind == "sum":
        inputs = item.get("inputs", ALL_COUNTING)
        if inputs != ALL_COUNTING:
            if not isinstance(inputs, list) or not inputs:
                raise ColumnProblem("inputsEmpty")
            if len(set(inputs)) != len(inputs):
                raise ColumnProblem("inputsRepeated")
            inputs = list(map(lambda x: earlierInput(layout, x), inputs))
        ret = {"type": "sum", "inputs": inputs}
    elif kind == "ratio":
        scale = item.get("scale", DEFAULT_SCALE)
        if scale not in SCALES:
            raise ColumnProblem("badScale", scale=scale)
        ret = {
            "type": "ratio",
            "numerator": earlierInput(layout, item.get("numerator")),
            "denominator": earlierInput(layout, item.get("denominator")),
            "scale": scale,
            "decimals": normalDecimals(item.get("decimals", DEFAULT_DECIMALS)),
        }
    else:
        raise ColumnProblem("badType", type=kind)
    return ret


def normalTarget(layout, value):
    if value is None:
        sums = list(filter(lambda x: x["type"] == "sum", layout["calculated"]))
        if sums:
            ret = sums[0]["id"]
        else:
            ret = layout["counting"][0]["id"]
        return ret
    if value not in allIds(layout) or not (isCounting(layout, value) or isSum(layout, value)):
        raise ColumnProblem("badTarget", target=value)
    ret = value
    return ret


def normalChoices(raw):
    if not isinstance(raw, list):
        raise ColumnProblem("choicesEmpty")
    texts = map(lambda x: tr.cleanText(x) if isinstance(x, str) else "", raw)
    choices = list(filter(lambda x: x != "", texts))
    if not choices:
        raise ColumnProblem("choicesEmpty")
    keys = list(map(str.casefold, choices))
    if len(set(keys)) != len(keys):
        raise ColumnProblem("choicesRepeated")
    ret = choices
    return ret


def normalField(layout, item, fieldId, exceptId=None):
    name = checkName(layout, item.get("name"), exceptId=exceptId)
    kind = item.get("type")
    level = item.get("level")
    fill = item.get("fill")
    required = item.get("required", False)
    if kind not in fd.TYPES:
        raise ColumnProblem("badFieldType", type=kind)
    if level not in fd.LEVELS:
        raise ColumnProblem("badLevel", level=level)
    if fill not in fd.FILLS:
        raise ColumnProblem("badFill", fill=fill)
    if fill in fd.RECORD_ONLY_FILLS and level != "record":
        raise ColumnProblem("fillNeedsRecord", name=name)
    if fill in fd.FILL_TYPES and kind != fd.FILL_TYPES[fill]:
        raise ColumnProblem(f"{fill}NeedsType", name=name)
    if not isinstance(required, bool):
        raise ColumnProblem("badRequired", required=required)
    field = {"id": fieldId, "name": name, "type": kind, "level": level, "fill": fill, "required": required}
    if kind == "choice":
        field["choices"] = normalChoices(item.get("choices"))
    if fill == "countUp":
        field["resetOn"] = item.get("resetOn")
    default = item.get("default")
    if fill in fd.RECORD_ONLY_FILLS or fd.isEmpty(default):
        field["default"] = None
    else:
        try:
            field["default"] = fd.parseValue(field, default)
        except fd.ValueProblem as e:
            raise ColumnProblem("badDefault", name=name, problem=e.kind)
    ret = field
    return ret


def checkResets(layout):
    for field in filter(lambda x: x["fill"] == "countUp" and x.get("resetOn") is not None, layout["fields"]):
        reset = list(filter(lambda x: x["id"] == field["resetOn"], layout["fields"]))
        if not reset or reset[0]["level"] != "record" or reset[0]["id"] == field["id"]:
            raise ColumnProblem("badReset", name=field["name"])


def normalLayout(raw):
    if not isinstance(raw, dict):
        raise ValueError("the columns must be an object")
    unknown = list(filter(lambda x: x not in LAYOUT_FIELDS, raw))
    if unknown:
        raise ValueError(f"unknown column sections: {', '.join(unknown)}")
    counting = raw.get("counting")
    calculated = raw.get("calculated", [])
    fields = raw.get("fields")
    if fields is None:
        fields = copy.deepcopy(DEFAULT_FIELDS)
    if not isinstance(counting, list) or not counting:
        raise ValueError("a profile needs at least one counting column")
    if not isinstance(calculated, list):
        raise ValueError("the calculated columns must be a list")
    if not isinstance(fields, list):
        raise ValueError("the metadata fields must be a list")
    layout = {"fields": [], "counting": [], "calculated": [], "target": None}
    for item in counting:
        try:
            checkKeys(item, COUNTING_FIELDS)
            checkId(layout, item.get("id"))
            layout["counting"].append(withColor({"id": item["id"], "name": checkName(layout, item.get("name"))}, item))
        except ValueError as e:
            raise located(e, "counting", item)
    for item in calculated:
        try:
            checkKeys(item, CALCULATED_FIELDS)
            checkId(layout, item.get("id"))
            name = checkName(layout, item.get("name"))
            layout["calculated"].append(withColor({"id": item["id"], "name": name, **normalDefinition(layout, item)}, item))
        except ValueError as e:
            raise located(e, "calculated", item)
    for item in fields:
        try:
            checkKeys(item, FIELD_FIELDS)
            checkId(layout, item.get("id"))
            layout["fields"].append(withColor(normalField(layout, item, item["id"]), item))
        except ValueError as e:
            raise located(e, "fields", item)
    try:
        checkResets(layout)
    except ValueError as e:
        raise located(e, "fields", {})
    try:
        layout["target"] = normalTarget(layout, raw.get("target"))
    except ValueError as e:
        raise located(e, "calculated", {})
    ret = layout
    return ret


def located(error, section, item):
    if getattr(error, "where", None) is None:
        if isinstance(item, dict):
            name = item.get("name")
        else:
            name = None
        error.where = {"section": section, "name": name if isinstance(name, str) else None}
    ret = error
    return ret


def defaultLayout():
    ret = normalLayout(copy.deepcopy(DEFAULT_LAYOUT))
    return ret


# ---------- what uses what ----------


def dependents(layout, columnId):
    used = [columnId]
    ret = []
    for column in layout["calculated"]:
        if any(map(lambda x: x in used, inputIds(layout, column))):
            used.append(column["id"])
            ret.append(column["name"])
    return ret


def resetBy(layout, fieldId):
    ret = list(map(lambda x: x["name"], filter(lambda x: x.get("resetOn") == fieldId, layout["fields"])))
    return ret


def readableDefinition(layout, column):
    names = namesById(layout)
    if "type" not in column:
        ret = {"name": column["name"], "type": "counting"}
    elif column["type"] == "sum" and column["inputs"] == ALL_COUNTING:
        ret = {"name": column["name"], "type": "sum", "inputs": ALL_COUNTING}
    elif column["type"] == "sum":
        ret = {"name": column["name"], "type": "sum", "inputs": list(map(lambda x: names[x], column["inputs"]))}
    else:
        ret = {
            "name": column["name"],
            "type": "ratio",
            "numerator": names[column["numerator"]],
            "denominator": names[column["denominator"]],
            "scale": column["scale"],
            "decimals": column["decimals"],
        }
    return ret


def readableField(layout, field):
    ret = dict(filter(lambda x: x[0] not in ("id", "resetOn", "color"), field.items()))
    if field["fill"] == "countUp":
        reset = list(filter(lambda x: x["id"] == field.get("resetOn"), layout["fields"]))
        if reset:
            ret["resetOn"] = reset[0]["name"]
        else:
            ret["resetOn"] = None
    return ret


def signature(layout):
    ret = [*map(lambda x: readableField(layout, x), layout["fields"]), *map(lambda x: readableDefinition(layout, x), allColumns(layout))]
    return ret


# ---------- changing a layout ----------


def nextId(layout):
    # #18: an ID unique across profiles and laptops, so a matching ID in an import is always the same column. Old col1-style IDs are still read.
    taken = set(everyId(layout))
    ret = UNIQUE_ID.format(hex=uuid.uuid4().hex[:UNIQUE_ID_LENGTH])
    while ret in taken:
        ret = UNIQUE_ID.format(hex=uuid.uuid4().hex[:UNIQUE_ID_LENGTH])
    return ret


def oldStyleId(columnId):
    ret = bool(NEW_ID_PATTERN.fullmatch(columnId))
    return ret


def addCounting(layout, name):
    clean = checkName(layout, name)
    newId = nextId(layout)
    ret = copy.deepcopy(layout)
    ret["counting"].append({"id": newId, "name": clean})
    return ret, newId


def renameColumn(layout, columnId, name):
    column = columnById(layout, columnId)
    clean = checkName(layout, name, exceptId=columnId)
    if clean == column["name"]:
        raise ColumnProblem("nameSame", name=clean)
    ret = copy.deepcopy(layout)
    columnById(ret, columnId)["name"] = clean
    return ret


def affectedBy(layout, changed):
    affected = list(changed)
    for column in layout["calculated"]:
        if column["id"] not in affected and any(map(lambda x: x in affected, inputIds(layout, column))):
            affected.append(column["id"])
    ret = affected
    return ret


def removeColumn(layout, columnId):
    removedColumn = columnById(layout, columnId)
    countingRemoved = isCounting(layout, columnId)
    if countingRemoved and len(layout["counting"]) == 1:
        raise ColumnProblem("lastCounting", name=removedColumn["name"])
    removed = [columnId]
    changed = []
    calculated = []
    for column in layout["calculated"]:
        if column["id"] in removed:
            continue
        if column["type"] == "ratio":
            if column["numerator"] in removed or column["denominator"] in removed:
                removed.append(column["id"])
                continue
            calculated.append(copy.deepcopy(column))
        elif column["inputs"] == ALL_COUNTING:
            if countingRemoved:
                changed.append(column["id"])
            calculated.append(copy.deepcopy(column))
        else:
            kept = list(filter(lambda x: x not in removed, column["inputs"]))
            if not kept:
                removed.append(column["id"])
                continue
            if len(kept) != len(column["inputs"]):
                changed.append(column["id"])
            calculated.append({**copy.deepcopy(column), "inputs": kept})
    ret = {
        "fields": copy.deepcopy(layout["fields"]),
        "counting": copy.deepcopy(list(filter(lambda x: x["id"] != columnId, layout["counting"]))),
        "calculated": calculated,
        "target": layout["target"],
    }
    newTarget = None
    if layout["target"] in removed:
        ret["target"] = normalTarget(ret, None)
        newTarget = nameOf(ret, ret["target"])
    names = namesById(layout)
    report = {
        "removed": list(map(lambda x: names[x], removed)),
        "changed": list(map(lambda x: names[x], affectedBy(ret, changed))),
        "target": newTarget,
    }
    return ret, report


def moveColumn(layout, columnId, step):
    if step not in (-1, 1):
        raise ValueError(f"a column moves one place at a time: {step}")
    if isField(layout, columnId):
        section = "fields"
    elif isCounting(layout, columnId):
        section = "counting"
    else:
        section = "calculated"
    items = layout[section]
    index = list(map(lambda x: x["id"], items)).index(columnId)
    other = index + step
    if not 0 <= other < len(items):
        return copy.deepcopy(layout)
    if section == "calculated":
        first, second = sorted([index, other])
        if items[first]["id"] in inputIds(layout, items[second]):
            raise ColumnProblem("moveBlocked", name=items[second]["name"], other=items[first]["name"])
    ret = copy.deepcopy(layout)
    ret[section][index], ret[section][other] = ret[section][other], ret[section][index]
    return ret


def calculatedIndex(layout, columnId):
    ret = list(map(lambda x: x["id"], layout["calculated"])).index(columnId)
    return ret


def saveCalculated(layout, columnId, definition):
    if not isinstance(definition, dict):
        raise ValueError(f"a definition must be an object: {definition!r}")
    ret = copy.deepcopy(layout)
    if columnId is None:
        name = checkName(layout, definition.get("name"))
        columnId = nextId(layout)
        ret["calculated"].append({"id": columnId, "name": name, **normalDefinition(layout, definition)})
        return ret, columnId
    index = calculatedIndex(layout, columnId)
    name = checkName(layout, definition.get("name"), exceptId=columnId)
    earlier = {"fields": layout["fields"], "counting": layout["counting"], "calculated": layout["calculated"][:index], "target": None}
    column = withColor({"id": columnId, "name": name, **normalDefinition(earlier, definition)}, layout["calculated"][index])
    if layout["target"] == columnId and column["type"] != "sum":
        raise ColumnProblem("targetMustBeSum", name=name)
    ret["calculated"][index] = column
    return ret, columnId


def percentColumns(layout, sumId, nameFormat, blockedNames):
    if not isSum(layout, sumId):
        raise ColumnProblem("notASum", column=sumId)
    blocked = list(map(nameKey, blockedNames))
    ret = copy.deepcopy(layout)
    added = []
    skipped = []
    for counting in layout["counting"]:
        name = nameFormat.format(name=counting["name"])
        try:
            clean = checkName(ret, name)
        except ColumnProblem:
            skipped.append(tr.cleanText(name))
            continue
        if nameKey(clean) in blocked:
            skipped.append(clean)
            continue
        column = {"id": nextId(ret), "name": clean, "type": "ratio", "numerator": counting["id"], "denominator": sumId, "scale": DEFAULT_SCALE, "decimals": DEFAULT_DECIMALS}
        ret["calculated"].append(column)
        added.append(clean)
    return ret, added, skipped


def setTarget(layout, columnId):
    ret = copy.deepcopy(layout)
    ret["target"] = normalTarget(layout, columnId)
    return ret


# ---------- metadata fields ----------


def fieldIndex(layout, fieldId):
    ret = list(map(lambda x: x["id"], layout["fields"])).index(fieldId)
    return ret


def saveField(layout, fieldId, definition):
    if not isinstance(definition, dict):
        raise ValueError(f"a definition must be an object: {definition!r}")
    ret = copy.deepcopy(layout)
    if fieldId is None:
        fieldId = nextId(layout)
        ret["fields"].append(normalField(layout, definition, fieldId))
    else:
        index = fieldIndex(layout, fieldId)
        ret["fields"][index] = withColor(normalField(layout, {**definition, "name": layout["fields"][index]["name"]}, fieldId, exceptId=fieldId), layout["fields"][index])
    saved = fieldById(ret, fieldId)
    users = resetBy(ret, fieldId)
    if users and saved["level"] != "record":
        raise ColumnProblem("resetUsed", name=saved["name"], others=", ".join(users))
    try:
        checkResets(ret)
    except ColumnProblem:
        raise ColumnProblem("badReset", name=saved["name"])
    return ret, fieldId


def removeField(layout, fieldId):
    removed = fieldById(layout, fieldId)
    ret = copy.deepcopy(layout)
    ret["fields"] = list(filter(lambda x: x["id"] != fieldId, ret["fields"]))
    changed = []
    for field in filter(lambda x: x.get("resetOn") == fieldId, ret["fields"]):
        field["resetOn"] = None
        changed.append(field["name"])
    report = {"removed": [removed["name"]], "changed": changed, "target": None, "level": removed["level"]}
    return ret, report


# ---------- colours ----------


def normalColor(value):
    if value is None:
        return None
    if not isinstance(value, str) or not COLOR_PATTERN.fullmatch(value.strip()):
        raise ColumnProblem("badColor", color=value)
    ret = value.strip().upper()
    return ret


def withColor(column, source):
    color = normalColor(source.get("color"))
    if color is None:
        ret = column
    else:
        ret = {**column, "color": color}
    return ret


def setColor(layout, columnId, color):
    columnById(layout, columnId)
    clean = normalColor(color)
    ret = copy.deepcopy(layout)
    column = columnById(ret, columnId)
    column.pop("color", None)
    if clean is not None:
        column["color"] = clean
    return ret


def linearChannel(value):
    channel = value / 255
    if channel <= 0.04045:
        ret = channel / 12.92
    else:
        ret = ((channel + 0.055) / 1.055) ** 2.4
    return ret


def luminance(color):
    red, green, blue = map(lambda x: linearChannel(int(color[x : x + 2], 16)), (1, 3, 5))
    ret = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    return ret


def textColor(color):
    if color is None:
        return None
    light = luminance(color)
    if (light + 0.05) / 0.05 >= 1.05 / (light + 0.05):
        ret = DARK_TEXT
    else:
        ret = LIGHT_TEXT
    return ret


def colorsByName(layout):
    ret = dict(map(lambda x: (x["name"], x.get("color")), filter(lambda x: x.get("color") is not None, [*fieldsAt(layout, "record"), *allColumns(layout)])))
    return ret


# ---------- calculating ----------


def numberOf(value):
    if value is None or value == "":
        ret = None
    elif isinstance(value, str):
        ret = float(value)
    else:
        ret = value
    return ret


def countValue(value):
    if value is None or value == "":
        ret = None
    else:
        ret = int(value)
    return ret


def roundedText(value, decimals):
    # Halves round away from zero, as Excel rounds (#35). Decimal of the shortest text form, so 2.675 rounds as written.
    step = decimal.Decimal(1).scaleb(-decimals)
    ret = str(decimal.Decimal(repr(float(value))).quantize(step, rounding=decimal.ROUND_HALF_UP))
    return ret


def calculate(layout, record):
    # Each calculated column works from the exact values before it, as the workbook's formulas do; only the text shown and written is rounded (#35).
    ret = dict(record)
    decimals = decimalsMap(layout)
    exact = calculateExact(layout, record)
    for column in layout["calculated"]:
        value = exact[column["name"]]
        if value is None:
            text = ""
        elif column["type"] == "sum":
            text = roundedText(value, decimals[column["id"]])
        else:
            text = roundedText(value, column["decimals"])
        ret[column["name"]] = text
    return ret


def calculateExact(layout, record):
    values = dict(map(lambda x: (x["id"], numberOf(record.get(x["name"]))), layout["counting"]))
    ret = {}
    for column in layout["calculated"]:
        if column["type"] == "sum":
            value = sum(map(lambda x: values[x] or 0, inputIds(layout, column)))
        else:
            numerator = values[column["numerator"]]
            denominator = values[column["denominator"]]
            if numerator is None or denominator is None or denominator == 0:
                value = None
            elif column["scale"] == "percent":
                value = numerator / denominator * SCALES["percent"]
            else:
                value = numerator / denominator
        values[column["id"]] = value
        ret[column["name"]] = value
    return ret


def targetValue(layout, record):
    ret = numberOf(record.get(nameOf(layout, layout["target"]))) or 0
    return ret


def cellText(value):
    if value is None:
        ret = ""
    else:
        ret = tr.cleanText(value)
    return ret
