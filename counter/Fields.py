# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
from datetime import datetime

import TextRules as tr

TYPES = ["text", "whole", "decimal", "datetime", "choice"]
NUMBER_TYPES = ["whole", "decimal"]
LEVELS = ["record", "session", "file"]
FILLS = ["typed", "carried", "countUp", "stamped"]
RECORD_ONLY_FILLS = ["countUp", "stamped"]
FILL_TYPES = {"countUp": "whole", "stamped": "datetime"}
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DATETIME_INPUTS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"]


class ValueProblem(ValueError):
    def __init__(self, kind, **details):
        super().__init__(f"{kind}: {details}")
        self.kind = kind
        self.details = details


def parseDatetime(text):
    for pattern in DATETIME_INPUTS:
        try:
            ret = datetime.strptime(text, pattern).strftime(DATETIME_FORMAT)
            return ret
        except ValueError:
            continue
    raise ValueProblem("badDatetime", value=text)


def parseChoice(field, text):
    found = list(filter(lambda x: x.casefold() == text.casefold(), field["choices"]))
    if not found:
        raise ValueProblem("badChoice", value=text, choices=list(field["choices"]))
    ret = found[0]
    return ret


def parseValue(field, value):
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueProblem(f"bad{field['type'].capitalize()}", value=str(value))
    text = tr.cleanText(value)
    if text == "":
        return None
    kind = field["type"]
    if kind == "whole":
        if not tr.WHOLE_NUMBER.fullmatch(text):
            raise ValueProblem("badWhole", value=text)
        ret = int(text)
    elif kind == "decimal":
        if not tr.DECIMAL_NUMBER.fullmatch(text):
            raise ValueProblem("badDecimal", value=text)
        ret = text
    elif kind == "datetime":
        ret = parseDatetime(text)
    elif kind == "choice":
        ret = parseChoice(field, text)
    else:
        ret = text
    return ret


def wholeOf(value):
    text = tr.cleanText("" if value is None else value)
    if tr.WHOLE_NUMBER.fullmatch(text):
        ret = int(text)
    else:
        ret = None
    return ret


def isEmpty(value):
    ret = value is None or tr.cleanText(value) == ""
    return ret
