# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import copy
import re
import stat
from pathlib import Path

import TextRules as tr
import Utils as ut

SECTIONS = ["fields", "counting", "calculated", "keyMap", "settings"]
COLUMN_SECTIONS = ["fields", "counting", "calculated"]
SETTING_KEYS = ["target", "hand", "fileFormat", "csvProtected"]
ISSUED_FORMAT = 1
ISSUED_FOLDER = "issued"
ISSUED_SUFFIX = ".json"
SECTION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,63}")
SOURCE_MAX = 100
ISSUED_KEYS = ["format", "app", "id", "section", "version", "source", "content"]


def sectionContent(data, section):
    columns = data.get("columns", {})
    if section == "fields":
        ret = copy.deepcopy(columns.get("fields"))
    elif section == "counting":
        ret = copy.deepcopy(columns.get("counting"))
    elif section == "calculated":
        ret = {"columns": copy.deepcopy(columns.get("calculated", [])), "target": columns.get("target")}
    elif section == "keyMap":
        ret = keyMapContent(data.get("keyMap"))
    else:
        ret = dict(map(lambda x: (x, data.get(x)), SETTING_KEYS))
    return ret


def keyMapContent(keyMap):
    if not isinstance(keyMap, dict):
        return copy.deepcopy(keyMap)
    ret = copy.deepcopy(keyMap)
    if isinstance(ret.get("counting"), dict):
        ret["counting"] = dict(filter(lambda x: x[1] != [], ret["counting"].items()))
    return ret


def withSection(data, section, content):
    ret = copy.deepcopy(data)
    columns = ret.setdefault("columns", {})
    if section == "fields":
        columns["fields"] = copy.deepcopy(content)
    elif section == "counting":
        columns["counting"] = copy.deepcopy(content)
    elif section == "calculated":
        columns["calculated"] = copy.deepcopy(content["columns"])
        columns["target"] = content["target"]
    elif section == "keyMap":
        ret["keyMap"] = copy.deepcopy(content)
    else:
        ret.update(copy.deepcopy(content))
    return ret


def withoutSection(data, section):
    ret = copy.deepcopy(data)
    columns = ret.get("columns", {})
    if section == "fields":
        columns.pop("fields", None)
    elif section == "counting":
        columns.pop("counting", None)
    elif section == "calculated":
        columns.pop("calculated", None)
        columns.pop("target", None)
    elif section == "keyMap":
        ret.pop("keyMap", None)
    else:
        for key in SETTING_KEYS:
            ret.pop(key, None)
    return ret


def checkShape(section, content):
    if section in ("fields", "counting"):
        good = isinstance(content, list)
    elif section == "calculated":
        good = isinstance(content, dict) and sorted(content) == ["columns", "target"] and isinstance(content["columns"], list)
    elif section == "keyMap":
        good = isinstance(content, dict)
    elif section == "settings":
        good = isinstance(content, dict) and sorted(content) == sorted(SETTING_KEYS)
    else:
        raise ValueError(f"unknown section: {section!r}")
    if not good:
        raise ValueError(f"the {section} section isn't laid out as Counter expects")


def checkSectionId(value):
    if not isinstance(value, str) or not SECTION_ID.fullmatch(value):
        raise ValueError(f"the issued section id isn't one Counter makes: {value!r}")
    ret = value
    return ret


def checkVersion(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"the version must be a whole number from 1: {value!r}")
    ret = value
    return ret


def cleanSource(value):
    if not isinstance(value, str):
        raise ValueError(f"the source name must be text: {value!r}")
    ret = tr.cleanText(value)[:SOURCE_MAX]
    if ret == "":
        raise ValueError("the source name is empty")
    return ret


def issuedInfo(record):
    ret = {"id": record["id"], "version": record["version"], "source": record["source"]}
    return ret


def checkIssuedInfo(info):
    if not isinstance(info, dict):
        raise ValueError("the issued details must be an object")
    ret = {"id": checkSectionId(info.get("id")), "version": checkVersion(info.get("version")), "source": cleanSource(info.get("source"))}
    return ret


# ---------- issued section files ----------


def issuedData(record):
    ret = {
        "format": ISSUED_FORMAT,
        "app": "Counter",
        "id": record["id"],
        "section": record["section"],
        "version": record["version"],
        "source": record["source"],
        "content": record["content"],
    }
    return ret


def issuedFromData(data):
    if not isinstance(data, dict):
        raise ValueError("the file doesn't hold a JSON object")
    version = data.get("format")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise ValueError(f"its format number, {version!r}, isn't one Counter knows")
    if version > ISSUED_FORMAT:
        raise ValueError(f"made by a newer version of Counter (format {version})")
    unknown = list(filter(lambda x: x not in ISSUED_KEYS, data))
    if unknown:
        raise ValueError(f"unknown settings: {', '.join(unknown)}")
    section = data.get("section")
    if section not in SECTIONS:
        raise ValueError(f"unknown section: {section!r}")
    if "content" not in data:
        raise ValueError("it has no content")
    checkShape(section, data["content"])
    ret = {**checkIssuedInfo(data), "section": section, "content": data["content"]}
    return ret


def issuedPath(folder, sectionId):
    ret = Path(folder) / f"{sectionId}{ISSUED_SUFFIX}"
    return ret


def isReadOnly(path):
    ret = not Path(path).stat().st_mode & stat.S_IWRITE
    return ret


def setReadOnly(path, readOnly):
    if readOnly:
        Path(path).chmod(stat.S_IREAD)
    else:
        Path(path).chmod(stat.S_IREAD | stat.S_IWRITE)


def saveIssued(path, record):
    path = Path(path)
    if path.exists():
        setReadOnly(path, False)
    try:
        ut.saveJson(path, issuedData(record))
    finally:
        if path.exists():
            setReadOnly(path, True)


def removeFile(path):
    path = Path(path)
    if path.exists():
        setReadOnly(path, False)
        path.unlink()
