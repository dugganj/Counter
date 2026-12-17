# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import itertools
import re
import unicodedata

MODIFIERS = ["ctrl", "alt", "shift"]
SIDES = ["either", "left", "right"]
HANDS = ["left", "right", "both"]
COMMANDS = ["undo", "redo", "finish", "save", "pause", "clear", "switchProfile", "zoomReset", "help"]
SECTIONS = ["counting", "commands"]
PRESS_STATES = {"left": "L", "right": "R"}
NOT_PRESSED = "-"
CODE_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9]{0,39}")
MODIFIER_CODES = {
    "ControlLeft": "ctrl",
    "ControlRight": "ctrl",
    "AltLeft": "alt",
    "AltRight": "alt",
    "ShiftLeft": "shift",
    "ShiftRight": "shift",
    "MetaLeft": "meta",
    "MetaRight": "meta",
    "OSLeft": "meta",
    "OSRight": "meta",
}
WINDOWS_CHORDS = [
    ("Tab", ["alt"]),
    ("F4", ["alt"]),
    ("Delete", ["ctrl", "alt"]),
    ("NumpadDecimal", ["ctrl", "alt"]),
    ("Escape", ["ctrl"]),
    ("Escape", ["alt"]),
    ("Space", ["alt"]),
]
RARE_CODES = ["IntlBackslash", "IntlRo", "IntlYen", "KanaMode", "Convert", "NonConvert", "Lang1", "Lang2", "NumpadComma", *map(lambda x: f"F{x}", range(13, 25))]
LEFT_CODES = [
    "Escape", "F1", "F2", "F3", "F4", "F5", "F6",
    "Backquote", "Digit1", "Digit2", "Digit3", "Digit4", "Digit5",
    "Tab", "KeyQ", "KeyW", "KeyE", "KeyR", "KeyT",
    "CapsLock", "KeyA", "KeyS", "KeyD", "KeyF", "KeyG",
    "ShiftLeft", "IntlBackslash", "KeyZ", "KeyX", "KeyC", "KeyV", "KeyB",
    "ControlLeft", "MetaLeft", "AltLeft", "NonConvert",
]
BOTH_HANDS_CODES = ["Space"]
US_CHARACTERS = {
    "Backquote": "`", "Minus": "-", "Equal": "=", "BracketLeft": "[", "BracketRight": "]", "Backslash": "\\",
    "Semicolon": ";", "Quote": "'", "Comma": ",", "Period": ".", "Slash": "/", "IntlBackslash": "\\",
}
DEAD_KEY = "Dead"
DOTTED_CIRCLE = "◌"
KEYBOARD_CODES = [
    "Escape", *map(lambda x: f"F{x}", range(1, 13)), "PrintScreen", "ScrollLock", "Pause",
    "Backquote", *map(lambda x: f"Digit{x}", range(10)), "Minus", "Equal", "IntlYen", "Backspace", "Insert", "Home", "PageUp",
    "NumLock", "NumpadDivide", "NumpadMultiply", "NumpadSubtract",
    "Tab", *map(lambda x: f"Key{x}", "QWERTYUIOP"), "BracketLeft", "BracketRight", "Backslash", "Delete", "End", "PageDown",
    "Numpad7", "Numpad8", "Numpad9", "NumpadAdd",
    "CapsLock", *map(lambda x: f"Key{x}", "ASDFGHJKL"), "Semicolon", "Quote", "Enter", "Numpad4", "Numpad5", "Numpad6",
    "ShiftLeft", "IntlBackslash", *map(lambda x: f"Key{x}", "ZXCVBNM"), "Comma", "Period", "Slash", "IntlRo", "ShiftRight", "ArrowUp",
    "Numpad1", "Numpad2", "Numpad3", "NumpadEnter",
    "ControlLeft", "MetaLeft", "AltLeft", "NonConvert", "Space", "Convert", "KanaMode", "AltRight", "ContextMenu", "ControlRight",
    "ArrowLeft", "ArrowDown", "ArrowRight", "Numpad0", "NumpadDecimal",
]
MAX_LAYOUT_KEYS = 200


def sectionOf(action):
    if action in COMMANDS:
        ret = "commands"
    else:
        ret = "counting"
    return ret


def actionsOf(keyMap):
    ret = [*keyMap["counting"], *COMMANDS]
    return ret


def checkAction(keyMap, action):
    if action not in actionsOf(keyMap):
        raise ValueError(f"unknown action: {action}")


def isCounting(action):
    ret = sectionOf(action) == "counting"
    return ret


def normalBinding(raw):
    if not isinstance(raw, dict):
        raise ValueError(f"a key must be an object: {raw!r}")
    unknown = list(filter(lambda x: x != "code" and x not in MODIFIERS, raw))
    if unknown:
        raise ValueError(f"unknown key settings: {', '.join(unknown)}")
    code = raw.get("code")
    if not isinstance(code, str) or not CODE_PATTERN.fullmatch(code) or code == "Unidentified":
        raise ValueError(f"not a key: {code!r}")
    ret = {"code": code}
    for modifier in MODIFIERS:
        if modifier in raw and raw[modifier] is not None:
            if raw[modifier] not in SIDES:
                raise ValueError(f"{modifier} must be one of {', '.join(SIDES)}: {raw[modifier]!r}")
            ret[modifier] = raw[modifier]
    return ret


def bindingProblem(binding):
    code = binding["code"]
    used = list(filter(lambda x: x in binding, MODIFIERS))
    if code in MODIFIER_CODES and MODIFIER_CODES[code] == "meta":
        ret = "windowsKey"
    elif code in MODIFIER_CODES:
        ret = "modifierAlone"
    elif any(map(lambda x: x[0] == code and all(map(lambda y: y in used, x[1])), WINDOWS_CHORDS)):
        ret = "windowsChord"
    else:
        ret = None
    return ret


def modifierStates(binding, modifier, counting):
    side = binding.get(modifier)
    if side is None:
        if counting and modifier == "shift":
            ret = [NOT_PRESSED, "L", "R"]
        else:
            ret = [NOT_PRESSED]
    elif side == "either":
        ret = ["L", "R"]
    else:
        ret = [PRESS_STATES[side]]
    return ret


def pressStrings(binding, counting):
    states = list(map(lambda x: modifierStates(binding, x, counting), MODIFIERS))
    ret = list(map(lambda x: f"{binding['code']}:{''.join(x)}", itertools.product(*states)))
    return ret


def overlaps(first, firstCounting, second, secondCounting):
    ret = bool(set(pressStrings(first, firstCounting)) & set(pressStrings(second, secondCounting)))
    return ret


def emptyKeyMap(countingIds):
    ret = {"counting": dict(map(lambda x: (x, []), countingIds)), "commands": dict(map(lambda x: (x, []), COMMANDS))}
    return ret


def bindingsOf(keyMap, action):
    ret = keyMap[sectionOf(action)][action]
    return ret


def allBindings(keyMap):
    ret = []
    for action in actionsOf(keyMap):
        for index, binding in enumerate(bindingsOf(keyMap, action)):
            ret.append((action, index, binding))
    return ret


def findOverlaps(keyMap, binding, counting, skipAction=None):
    ret = list(filter(lambda x: x[0] != skipAction and overlaps(binding, counting, x[2], isCounting(x[0])), allBindings(keyMap)))
    return ret


def normalKeyMap(raw, countingIds):
    if not isinstance(raw, dict):
        raise ValueError("the key map must be an object")
    unknown = list(filter(lambda x: x not in SECTIONS, raw))
    if unknown:
        raise ValueError(f"unknown key map sections: {', '.join(unknown)}")
    keyMap = emptyKeyMap(countingIds)
    for section in SECTIONS:
        actions = list(keyMap[section])
        given = raw.get(section, {})
        if not isinstance(given, dict):
            raise ValueError(f"{section} must be an object")
        extra = list(filter(lambda x: x not in actions, given))
        if extra:
            raise ValueError(f"unknown {section} entries: {', '.join(extra)}")
        for action in actions:
            bindings = given.get(action, [])
            if not isinstance(bindings, list):
                raise ValueError(f"the keys for {action} must be a list")
            for binding in map(normalBinding, bindings):
                addChecked(keyMap, action, binding)
    ret = keyMap
    return ret


def addChecked(keyMap, action, binding):
    problem = bindingProblem(binding)
    if problem is not None:
        raise ValueError(f"{action}: {binding} can't be used ({problem})")
    clashes = findOverlaps(keyMap, binding, isCounting(action))
    if clashes:
        raise ValueError(f"{action}: {binding} is already used by {clashes[0][0]}")
    bindingsOf(keyMap, action).append(binding)


def syncKeyMap(keyMap, countingIds):
    ret = copyKeyMap(keyMap)
    ret["counting"] = dict(map(lambda x: (x, list(map(dict, keyMap["counting"].get(x, [])))), countingIds))
    return ret


def copyKeyMap(keyMap):
    ret = dict(map(lambda x: (x[0], dict(map(lambda y: (y[0], list(map(dict, y[1]))), x[1].items()))), keyMap.items()))
    return ret


def assignKey(keyMap, action, binding, mode):
    if mode not in ("replace", "add"):
        raise ValueError(f"unknown assign mode: {mode}")
    checkAction(keyMap, action)
    binding = normalBinding(binding)
    problem = bindingProblem(binding)
    if problem is not None:
        raise ValueError(f"{binding} can't be used ({problem})")
    ret = copyKeyMap(keyMap)
    counting = isCounting(action)
    removed = []
    for other in actionsOf(keyMap):
        if other == action:
            continue
        kept = list(filter(lambda x: not overlaps(binding, counting, x, isCounting(other)), bindingsOf(ret, other)))
        if len(kept) != len(bindingsOf(ret, other)):
            removed.append(other)
            ret[sectionOf(other)][other] = kept
    if mode == "replace":
        own = []
    else:
        own = list(filter(lambda x: not overlaps(binding, counting, x, counting), bindingsOf(ret, action)))
    ret[sectionOf(action)][action] = [*own, binding]
    return ret, removed


def removeKey(keyMap, action, index):
    checkAction(keyMap, action)
    ret = copyKeyMap(keyMap)
    bindings = bindingsOf(ret, action)
    if not 0 <= index < len(bindings):
        raise ValueError(f"{action} has no key number {index}")
    del bindings[index]
    return ret


def pressMap(keyMap):
    ret = {}
    for action, index, binding in allBindings(keyMap):
        for press in pressStrings(binding, isCounting(action)):
            ret[press] = action
    return ret


def codeHand(code):
    if code in BOTH_HANDS_CODES:
        ret = None
    elif code in LEFT_CODES:
        ret = "left"
    elif code in KEYBOARD_CODES or code in MODIFIER_CODES:
        ret = "right"
    else:
        ret = None
    return ret


def outsideHand(binding, hand):
    if hand == "both":
        return False
    other = {"left": "right", "right": "left"}[hand]
    sides = list(map(lambda x: binding.get(x), MODIFIERS))
    ret = codeHand(binding["code"]) == other or other in sides
    return ret


def isRare(binding):
    ret = binding["code"] in RARE_CODES
    return ret


def altGrRisk(binding):
    ret = ("ctrl" in binding and "alt" in binding) or binding.get("alt") == "right"
    return ret


def bindingWarnings(binding, hand):
    ret = []
    if outsideHand(binding, hand):
        ret.append("outsideHand")
    if isRare(binding):
        ret.append("notOnAllKeyboards")
    if altGrRisk(binding):
        ret.append("altGr")
    return ret


def normalLayout(raw):
    if not isinstance(raw, dict) or len(raw) > MAX_LAYOUT_KEYS:
        raise ValueError("the keyboard layout must be an object of at most 200 keys")
    entries = list(filter(lambda x: isinstance(x[0], str) and CODE_PATTERN.fullmatch(x[0]) and isinstance(x[1], str) and 0 < len(x[1]) <= 4, raw.items()))
    ret = dict(entries)
    return ret


def characterLabel(text):
    if len(text) == 1 and unicodedata.category(text) == "Mn":
        ret = f"{DOTTED_CIRCLE}{text}"
    elif text.upper() != text and len(text.upper()) == len(text):
        ret = text.upper()
    else:
        ret = text
    return ret


def keyLabel(code, layout, strings):
    names = strings["keyNames"]
    if code in layout and layout[code] != DEAD_KEY and layout[code].strip():
        ret = characterLabel(layout[code])
    elif code in names:
        ret = names[code]
    elif code.startswith("Key") and len(code) == 4:
        ret = code[3:]
    elif code.startswith("Digit") and len(code) == 6:
        ret = code[5:]
    elif code in US_CHARACTERS:
        ret = US_CHARACTERS[code]
    else:
        ret = code
    return ret


def modifierLabel(modifier, side, strings):
    names = strings["keyNames"]
    if side == "either":
        ret = names[modifier]
    else:
        ret = names[f"{side}Modifier"].format(modifier=names[modifier])
    return ret


def modifiersLabel(binding, strings):
    used = list(filter(lambda x: x in binding, MODIFIERS))
    ret = "".join(map(lambda x: f"{modifierLabel(x, binding[x], strings)}+", used))
    return ret


def bindingLabel(binding, layout, strings):
    ret = f"{modifiersLabel(binding, strings)}{keyLabel(binding['code'], layout, strings)}"
    return ret


def actionName(action, names, strings):
    if isCounting(action):
        ret = names[action]
    else:
        ret = strings["commands"][action]
    return ret


def shortName(action, names, strings):
    if isCounting(action):
        ret = names[action]
    else:
        ret = strings["commandsShort"][action]
    return ret


def keyView(binding, hand, layout, strings):
    ret = {
        "binding": binding,
        "label": bindingLabel(binding, layout, strings),
        "warnings": bindingWarnings(binding, hand),
    }
    return ret


def actionView(keyMap, action, names, hand, layout, strings):
    keys = list(map(lambda x: keyView(x, hand, layout, strings), bindingsOf(keyMap, action)))
    ret = {"id": action, "section": sectionOf(action), "name": actionName(action, names, strings), "keys": keys}
    return ret


def keyboardView(keyMap, names, hand, layout, strings):
    ret = {}
    for action, index, binding in allBindings(keyMap):
        use = {
            "action": action,
            "section": sectionOf(action),
            "name": actionName(action, names, strings),
            "short": shortName(action, names, strings),
            "modifiers": modifiersLabel(binding, strings),
            "label": bindingLabel(binding, layout, strings),
            "warnings": bindingWarnings(binding, hand),
        }
        ret.setdefault(binding["code"], []).append(use)
    return ret


def rareLabels(keyMap, layout, strings):
    rare = list(filter(lambda x: isRare(x[2]), allBindings(keyMap)))
    ret = list(map(lambda x: bindingLabel(x[2], layout, strings), rare))
    return ret


def keyMapView(keyMap, names, hand, layout, strings):
    ret = {
        "actions": list(map(lambda x: actionView(keyMap, x, names, hand, layout, strings), actionsOf(keyMap))),
        "keyboard": keyboardView(keyMap, names, hand, layout, strings),
        "pressMap": pressMap(keyMap),
        "rareKeys": rareLabels(keyMap, layout, strings),
    }
    return ret


def keyLabels(layout, strings):
    ret = dict(map(lambda x: (x, keyLabel(x, layout, strings)), KEYBOARD_CODES))
    return ret


def checkKey(keyMap, names, action, binding, mode, hand, layout, strings):
    checkAction(keyMap, action)
    binding = normalBinding(binding)
    counting = isCounting(action)
    clashes = findOverlaps(keyMap, binding, counting, skipAction=action)
    own = list(filter(lambda x: x[0] == action, findOverlaps(keyMap, binding, counting)))
    ret = {
        "binding": binding,
        "label": bindingLabel(binding, layout, strings),
        "problem": bindingProblem(binding),
        "conflicts": list(map(lambda x: {"action": x[0], "name": actionName(x[0], names, strings), "label": bindingLabel(x[2], layout, strings)}, clashes)),
        "alreadyThis": mode == "add" and bool(own),
        "warnings": bindingWarnings(binding, hand),
    }
    return ret
