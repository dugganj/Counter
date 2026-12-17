# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import re
import unicodedata

SPACE = " "
TAB = "\t"
NBSP = " "
VISIBLE_MARKS = {SPACE: "·", TAB: "→", NBSP: "°"}
WHITESPACE_RUN = re.compile(r"\s+")
WHOLE_NUMBER = re.compile(r"-?\d+")
DECIMAL_NUMBER = re.compile(r"-?\d+(\.\d+)?")


def isHidden(char):
    ret = unicodedata.category(char) in ("Cc", "Cf") and not char.isspace()
    return ret


def isZeroWidth(char):
    ret = unicodedata.category(char) == "Cf"
    return ret


def cleanText(value):
    text = str(value)
    # Printable ASCII can't hold a hidden character, and is most of what Counter reads (#32).
    if not (text.isascii() and text.isprintable()):
        text = "".join(filter(lambda x: not isHidden(x), text))
    ret = WHITESPACE_RUN.sub(SPACE, text).strip()
    return ret


def cleanName(value):
    # #44: a name is kept in one Unicode form (NFC), so "Café" typed as one character or as e and a combining accent is the same name. Cell values are left as they are.
    ret = unicodedata.normalize("NFC", cleanText(value))
    return ret


def nameKey(value):
    ret = unicodedata.normalize("NFC", cleanName(value).casefold())
    return ret


def showChar(char):
    if char in VISIBLE_MARKS:
        ret = VISIBLE_MARKS[char]
    elif char.isspace() or isHidden(char):
        ret = f"⟨U+{ord(char):04X}⟩"
    else:
        ret = char
    return ret


def showInvisible(value):
    ret = "".join(map(showChar, value))
    return ret


def edgeKind(chars, side):
    found = set(chars)
    if found == {SPACE}:
        ret = f"{side}Space"
    elif found == {TAB}:
        ret = f"{side}Tab"
    elif found == {NBSP}:
        ret = f"{side}Nbsp"
    else:
        ret = f"{side}Whitespace"
    return ret


def textProblems(value):
    kinds = []
    visible = "".join(filter(lambda x: not isHidden(x), value))
    if any(map(isZeroWidth, value)):
        kinds.append("zeroWidth")
    if any(map(lambda x: isHidden(x) and not isZeroWidth(x), value)):
        kinds.append("control")
    if value and visible.strip() == "":
        kinds.append("looksEmpty")
        return kinds
    stripped = visible.strip()
    leading = visible[: len(visible) - len(visible.lstrip())]
    trailing = visible[len(visible.rstrip()):]
    if leading:
        kinds.append(edgeKind(leading, "leading"))
    if trailing:
        kinds.append(edgeKind(trailing, "trailing"))
    if WHITESPACE_RUN.sub(SPACE, stripped) != stripped:
        kinds.append("innerWhitespace")
    return kinds
