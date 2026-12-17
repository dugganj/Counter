# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import copy
import uuid
from pathlib import Path

import Columns as cl
import KeyMap as km
import Sections as sc
import Settings as st
import Utils as ut

FILE_FORMAT = 1
FILE_KIND = "Counter profile"
FILE_SUFFIX = ".counterprofile.json"
WRITTEN_FORMAT = "%Y-%m-%dT%H:%M:%S"
KEYS_BY = "position"
BLOCK_KEYS = ["issued", "content"]
READ_ERRORS = (OSError, ValueError, UnicodeDecodeError)


class ImportProblem(Exception):
    def __init__(self, kind, **details):
        super().__init__(f"{kind}: {details}")
        self.kind = kind
        self.details = details


# ---------- exporting ----------


def exportFileName(profileName):
    ret = f"{st.fileStem(profileName)}{FILE_SUFFIX}"
    return ret


def withFileSuffix(path):
    path = Path(path)
    if path.name.casefold().endswith(FILE_SUFFIX):
        ret = path
    elif path.suffix.casefold() == ".json":
        ret = path.with_name(f"{path.name[: -len('.json')]}{FILE_SUFFIX}")
    else:
        ret = path.with_name(f"{path.name}{FILE_SUFFIX}")
    return ret


def newSectionId():
    ret = uuid.uuid4().hex
    return ret


def released(profile, section, source):
    content = sc.sectionContent(profile, section)
    old = profile["releases"].get(section)
    if old is None:
        ret = ({"id": newSectionId(), "version": 1, "source": source, "content": content}, "new")
    elif old["content"] == content:
        ret = ({**old, "source": source}, "same")
    else:
        ret = ({"id": old["id"], "version": old["version"] + 1, "source": source, "content": content}, "changed")
    return ret


def exportPlan(profile, issuedInfo, sections, issue, source):
    chosen = list(filter(lambda x: x in sections, sc.SECTIONS))
    if not chosen:
        raise ImportProblem("noSections")
    if issue and profile["example"]:
        raise ImportProblem("issueExample")
    if issue:
        try:
            source = sc.cleanSource(source)
        except ValueError:
            raise ImportProblem("sourceEmpty")
    releases = copy.deepcopy(profile["releases"])
    blocks = {}
    report = []
    for section in chosen:
        if section in issuedInfo:
            info = issuedInfo[section]
            report.append({"section": section, **info, "status": "passedOn"})
        elif issue:
            record, status = released(profile, section, source)
            releases[section] = record
            info = sc.issuedInfo(record)
            report.append({"section": section, **info, "status": status})
        else:
            info = None
            report.append({"section": section, "status": "plain"})
        blocks[section] = {"issued": info, "content": sc.sectionContent(profile, section)}
    ret = (blocks, releases, report)
    return ret


def exportDocument(profile, blocks, written, appVersion):
    ret = {"format": FILE_FORMAT, "kind": FILE_KIND, "app": "Counter", "appVersion": appVersion, "written": written.strftime(WRITTEN_FORMAT), "keysBy": KEYS_BY}
    if set(blocks) == set(sc.SECTIONS):
        ret["profile"] = profile["name"]
    ret["sections"] = blocks
    return ret


# ---------- reading a profile file ----------


def readBlock(section, block):
    if not isinstance(block, dict) or "content" not in block:
        raise ImportProblem("badFile", detail=f"the {section} section has no content")
    unknown = list(filter(lambda x: x not in BLOCK_KEYS, block))
    if unknown:
        raise ImportProblem("badFile", detail=f"the {section} section has unknown settings: {', '.join(unknown)}")
    try:
        sc.checkShape(section, block["content"])
        if block.get("issued") is None:
            info = None
        else:
            info = sc.checkIssuedInfo(block["issued"])
    except ValueError as e:
        raise ImportProblem("badFile", detail=str(e))
    ret = {"issued": info, "content": block["content"]}
    return ret


def readFile(path):
    try:
        data = ut.readJson(path)
    except READ_ERRORS as e:
        raise ImportProblem("unreadable", detail=str(e))
    if not isinstance(data, dict) or data.get("kind") != FILE_KIND:
        raise ImportProblem("notProfileFile")
    version = data.get("format")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise ImportProblem("unknownFormat", format=version)
    if version > FILE_FORMAT:
        raise ImportProblem("newerFormat", format=version, appVersion=data.get("appVersion"))
    sections = data.get("sections")
    if not isinstance(sections, dict) or not sections:
        raise ImportProblem("badFile", detail="it has no sections")
    unknown = list(filter(lambda x: x not in sc.SECTIONS, sections))
    if unknown:
        raise ImportProblem("badFile", detail=f"unknown sections: {', '.join(unknown)}")
    blocks = dict(map(lambda x: (x, readBlock(x, sections[x])), filter(lambda x: x in sections, sc.SECTIONS)))
    ids = list(map(lambda x: x["issued"]["id"], filter(lambda x: x["issued"] is not None, blocks.values())))
    if len(set(ids)) != len(ids):
        raise ImportProblem("badFile", detail="two sections have the same issued id")
    name = data.get("profile")
    if not isinstance(name, str):
        name = None
    ret = {"profile": name, "appVersion": data.get("appVersion"), "written": data.get("written"), "sections": blocks}
    return ret


def blockStatus(store, block):
    info = block["issued"]
    if info is None:
        return "plain"
    if info["id"] in store.unreadableIssued:
        return "unreadable"
    stored = store.issued.get(info["id"])
    if stored is None:
        ret = "new"
    elif info["version"] > stored["version"]:
        ret = "newer"
    elif info["version"] == stored["version"]:
        ret = "same"
    else:
        ret = "older"
    return ret


def preview(store, data, fileName):
    sections = []
    for section, block in data["sections"].items():
        info = block["issued"]
        entry = {"section": section, "issued": info, "status": blockStatus(store, block)}
        if info is not None and info["id"] in store.issued:
            entry["have"] = store.issued[info["id"]]["version"]
            entry["users"] = list(map(lambda x: x["name"], store.users(info["id"])))
        sections.append(entry)
    ret = {"fileName": fileName, "profile": data["profile"], "appVersion": data["appVersion"], "written": data["written"], "sections": sections}
    return ret


# ---------- checking a profile before it changes ----------


def knownNames(*layouts):
    ret = {}
    for layout in layouts:
        if not isinstance(layout, dict):
            continue
        for part in ("fields", "counting", "calculated"):
            items = layout.get(part)
            if isinstance(items, list):
                for item in filter(lambda x: isinstance(x, dict) and isinstance(x.get("id"), str) and isinstance(x.get("name"), str), items):
                    ret.setdefault(item["id"], item["name"])
    return ret


def idsOf(items):
    if not isinstance(items, list):
        return []
    ret = list(map(lambda x: x["id"], filter(lambda x: isinstance(x, dict) and isinstance(x.get("id"), str), items)))
    return ret


def checkReferences(raw, names, profileName):
    columns = raw.get("columns", {})
    counting = idsOf(columns.get("counting"))
    calculated = columns.get("calculated", [])
    known = set(counting) | set(idsOf(calculated))
    if isinstance(calculated, list):
        for column in filter(lambda x: isinstance(x, dict), calculated):
            refs = []
            if isinstance(column.get("inputs"), list):
                refs.extend(column["inputs"])
            refs.extend(filter(lambda x: x is not None, [column.get("numerator"), column.get("denominator")]))
            missing = list(filter(lambda x: isinstance(x, str) and x not in known, refs))
            if missing:
                raise ImportProblem("missingInput", profile=profileName, name=column.get("name"), missing=names.get(missing[0], missing[0]))
    target = columns.get("target")
    if target is not None and target not in known:
        raise ImportProblem("missingTarget", profile=profileName, missing=names.get(target, target))
    keyMap = raw.get("keyMap")
    if isinstance(keyMap, dict) and isinstance(keyMap.get("counting"), dict):
        missing = list(filter(lambda x: x not in counting, keyMap["counting"]))
        if missing:
            raise ImportProblem("missingKeyColumn", profile=profileName, missing=names.get(missing[0], missing[0]))


def checkKeys(raw, names, profileName, labels, strings):
    keyMap = raw.get("keyMap")
    if not isinstance(keyMap, dict):
        raise ImportProblem("invalid", profile=profileName, detail="the key map must be an object")
    countingIds = idsOf(raw.get("columns", {}).get("counting"))
    accepted = km.emptyKeyMap(countingIds)
    for section in km.SECTIONS:
        given = keyMap.get(section, {})
        if not isinstance(given, dict):
            raise ImportProblem("invalid", profile=profileName, detail=f"{section} keys must be an object")
        for action, bindings in given.items():
            if action not in accepted[section]:
                raise ImportProblem("invalid", profile=profileName, detail=f"unknown {section} entry: {action}")
            if not isinstance(bindings, list):
                raise ImportProblem("invalid", profile=profileName, detail=f"the keys for {action} must be a list")
            actionName = km.actionName(action, names, strings)
            for raw in bindings:
                try:
                    binding = km.normalBinding(raw)
                except ValueError as e:
                    raise ImportProblem("badKey", profile=profileName, action=actionName, detail=str(e))
                label = km.bindingLabel(binding, labels, strings)
                problem = km.bindingProblem(binding)
                if problem is not None:
                    raise ImportProblem("keyNotAllowed", profile=profileName, action=actionName, key=label, why=problem)
                clashes = km.findOverlaps(accepted, binding, km.isCounting(action))
                if clashes:
                    raise ImportProblem("keyTwice", profile=profileName, key=label, first=km.actionName(clashes[0][0], names, strings), second=actionName)
                km.bindingsOf(accepted, action).append(binding)


def checkSettings(raw, profileName):
    if raw.get("hand") not in km.HANDS:
        raise ImportProblem("badSetting", profile=profileName, setting="hand", value=str(raw.get("hand")))
    target = raw.get("target")
    if isinstance(target, bool) or not isinstance(target, int) or target < 1:
        raise ImportProblem("badSetting", profile=profileName, setting="target", value=str(raw.get("target")))
    if raw.get("fileFormat") not in st.FILE_FORMATS:
        raise ImportProblem("badSetting", profile=profileName, setting="fileFormat", value=str(raw.get("fileFormat")))
    if not isinstance(raw.get("csvProtected"), bool):
        raise ImportProblem("badSetting", profile=profileName, setting="csvProtected", value=str(raw.get("csvProtected")))


def checkedProfile(raw, profileId, names, context):
    profileName = raw.get("name")
    checkReferences(raw, names, profileName)
    try:
        layout = cl.normalLayout(raw.get("columns"))
    except ValueError as e:
        where = getattr(e, "where", None) or {}
        if isinstance(e, cl.ColumnProblem):
            raise ImportProblem("column", profile=profileName, section=where.get("section"), name=where.get("name"), problem={"kind": e.kind, **e.details})
        raise ImportProblem("badItem", profile=profileName, section=where.get("section"), name=where.get("name"), detail=str(e))
    clashes = list(filter(lambda x: x in km.COMMANDS, cl.everyId(layout)))
    if clashes:
        raise ImportProblem("badItem", profile=profileName, section="counting", name=names.get(clashes[0], clashes[0]), detail=f"a column id can't be a command name: {clashes[0]}")
    checkKeys(raw, cl.namesById(layout), profileName, context["labels"], context["strings"])
    checkSettings(raw, profileName)
    try:
        ret = st.profileFromData(raw, profileId, False)
    except ValueError as e:
        raise ImportProblem("invalid", profile=profileName, detail=str(e))
    return ret


# ---------- keys that follow the counting columns ----------


def bindingLabels(bindings, context):
    ret = list(map(lambda x: km.bindingLabel(x, context["labels"], context["strings"]), filter(lambda x: isinstance(x, dict) and isinstance(x.get("code"), str), bindings)))
    return ret


def followCounting(raw, keyMapIssued, names, context):
    columns = raw.get("columns", {})
    counting = idsOf(columns.get("counting"))
    keyMap = copy.deepcopy(raw.get("keyMap"))
    # #17 (D8.3): a key whose column goes is remembered, and comes back if a later version brings that column ID back, unless it has been bound to something else meanwhile.
    remembered = copy.deepcopy(raw.get("rememberedKeys") or {})
    dropped = []
    if isinstance(keyMap, dict) and isinstance(keyMap.get("counting"), dict):
        for columnId in list(keyMap["counting"]):
            if columnId in counting:
                continue
            keys = keyMap["counting"].pop(columnId)
            if keys:
                if keyMapIssued is not None:
                    raise ImportProblem("issuedKeys", profile=raw.get("name"), name=names.get(columnId, columnId), source=keyMapIssued)
                remembered[columnId] = keys
                dropped.append({"change": "dropped", "profile": raw.get("name"), "name": names.get(columnId, columnId), "keys": bindingLabels(keys, context)})
        for columnId in list(remembered):
            if columnId not in counting:
                continue
            keys = remembered.pop(columnId)
            if keyMap["counting"].get(columnId):
                continue
            entry = {"profile": raw.get("name"), "name": names.get(columnId, columnId), "keys": bindingLabels(keys, context)}
            if any(map(lambda x: km.findOverlaps(keyMap, x, True), keys)):
                dropped.append({**entry, "change": "notRestored"})
            else:
                keyMap["counting"][columnId] = keys
                dropped.append({**entry, "change": "restored"})
    ret = ({**raw, "keyMap": keyMap, "rememberedKeys": remembered}, dropped)
    return ret


def keyless(profile, before):
    names = cl.namesById(profile["columns"])
    missing = filter(lambda x: x not in before and not profile["keyMap"]["counting"].get(x), cl.countingIds(profile["columns"]))
    ret = list(map(lambda x: {"profile": profile["name"], "name": names[x]}, missing))
    return ret


def keyWarnings(profile, context):
    names = cl.namesById(profile["columns"])
    ret = []
    for action, index, binding in km.allBindings(profile["keyMap"]):
        what = list(filter(lambda x: x in ("notOnAllKeyboards", "altGr"), km.bindingWarnings(binding, profile["hand"])))
        for warning in what:
            ret.append({"profile": profile["name"], "action": km.actionName(action, names, context["strings"]), "key": km.bindingLabel(binding, context["labels"], context["strings"]), "warning": warning})
    return ret


# ---------- what a new version changes ----------


def itemsById(items):
    ret = dict(map(lambda x: (x["id"], x), items))
    return ret


def itemChanges(old, new):
    before = itemsById(old)
    after = itemsById(new)
    ret = {
        "added": list(map(lambda x: after[x]["name"], filter(lambda x: x not in before, after))),
        "removed": list(map(lambda x: before[x]["name"], filter(lambda x: x not in after, before))),
        "renamed": list(map(lambda x: {"old": before[x]["name"], "new": after[x]["name"]}, filter(lambda x: x in before and before[x]["name"] != after[x]["name"], after))),
        "redefined": list(map(lambda x: after[x]["name"], filter(lambda x: x in before and {**before[x], "name": ""} != {**after[x], "name": ""}, after))),
    }
    return ret


def sectionChanges(section, old, new, names, strings):
    if section in ("fields", "counting"):
        ret = itemChanges(old, new)
    elif section == "calculated":
        ret = itemChanges(old["columns"], new["columns"])
        if old["target"] != new["target"]:
            ret["target"] = names.get(new["target"], new["target"])
    elif section == "keyMap":
        actions = [*dict.fromkeys([*old.get("counting", {}), *new.get("counting", {})]), *km.COMMANDS]
        changed = filter(lambda x: km.bindingsOf(withEmpty(old, x), x) != km.bindingsOf(withEmpty(new, x), x), actions)
        ret = {"added": [], "removed": [], "renamed": [], "redefined": list(map(lambda x: actionTitle(x, names, strings), changed))}
    else:
        ret = {"added": [], "removed": [], "renamed": [], "redefined": list(filter(lambda x: old.get(x) != new.get(x), sc.SETTING_KEYS))}
    return ret


def actionTitle(action, names, strings):
    if km.isCounting(action) and action not in names:
        ret = action
    else:
        ret = km.actionName(action, names, strings)
    return ret


def withEmpty(keyMap, action):
    ret = {"counting": {}, "commands": {}, **copy.deepcopy(keyMap)}
    ret[km.sectionOf(action)].setdefault(action, [])
    return ret


# ---------- planning an import ----------


def destinationBase(store, destination):
    if destination.get("kind") == "new":
        source = store.get(destination.get("baseId"))
        try:
            name = store.cleanName(destination.get("name") or "")
        except st.NameProblem as e:
            raise ImportProblem("profileName", problem=e.kind)
        base = {**source, "id": store.nextId(), "name": name, "version": 0, "example": False, "issued": dict(source["issued"]), "releases": {}, "extra": dict(source["extra"])}
        ret = (base, True)
    elif destination.get("kind") == "existing":
        try:
            base = store.editable(destination.get("profileId"))
        except ValueError:
            raise ImportProblem("notEditable")
        ret = (base, False)
    else:
        raise ImportProblem("noDestination")
    return ret


def sectionsToImport(store, data, chosen):
    picked = list(filter(lambda x: x in chosen, data["sections"]))
    if not picked:
        raise ImportProblem("noSections")
    ret = {}
    for section in picked:
        block = data["sections"][section]
        status = blockStatus(store, block)
        info = block["issued"]
        if status == "unreadable":
            raise ImportProblem("issuedUnreadable", section=section, file=store.unreadableIssued[info["id"]].name)
        if status == "older":
            stored = store.issued[info["id"]]
            raise ImportProblem("olderVersion", section=section, source=stored["source"], have=stored["version"], version=info["version"])
        if status in ("newer", "same") and store.issued[info["id"]]["section"] != section:
            raise ImportProblem("badFile", detail=f"the issued section {info['id']} holds {store.issued[info['id']]['section']} here, not {section}")
        if status == "same":
            content = store.issued[info["id"]]["content"]
        else:
            content = block["content"]
        ret[section] = {"status": status, "issued": info, "content": content}
    return ret


def applySections(base, sections, names, context, keyMapIssuedBy):
    raw = st.profileData(base)
    refs = dict(base["issued"])
    for section, item in sections.items():
        raw = sc.withSection(raw, section, item["content"])
        if item["issued"] is None:
            refs.pop(section, None)
        else:
            refs[section] = item["issued"]["id"]
    raw["issued"] = refs
    dropped = []
    if "counting" in sections and "keyMap" not in sections:
        source = keyMapIssuedBy if "keyMap" in refs else None
        raw, dropped = followCounting(raw, source, names, context)
    ret = (raw, dropped)
    return ret


def ambiguousIds(baseColumns, sections):
    # #18 (D8.6): an old col1-style ID that names another column here may or may not be the same column, renamed. The user is asked.
    ours = dict(map(lambda x: (x["id"], x["name"]), cl.allNamed(baseColumns)))
    ret = []
    for section in filter(lambda x: x in sc.COLUMN_SECTIONS, sections):
        layout = sc.withSection({}, section, sections[section]["content"]).get("columns", {})
        items = [*layout.get("fields", []), *layout.get("counting", []), *layout.get("calculated", [])]
        for item in items:
            mine = ours.get(item["id"])
            if mine is not None and cl.oldStyleId(item["id"]) and cl.nameKey(mine) != cl.nameKey(item["name"]):
                ret.append({"id": item["id"], "file": item["name"], "profile": mine})
    return ret


def planImport(store, data, chosen, destination, context):
    sections = sectionsToImport(store, data, chosen)
    base, isNew = destinationBase(store, destination)
    if not isNew:
        # #38: a release imported back into the profile that issued it would only make that profile's own section read-only.
        for section, item in sections.items():
            released = base.get("releases", {}).get(section)
            if item["issued"] is not None and released is not None and released.get("id") == item["issued"]["id"]:
                raise ImportProblem("ownRelease", section=section)
    blockLayouts = list(map(lambda x: sc.withSection({}, x[0], x[1]["content"]).get("columns"), filter(lambda x: x[0] in sc.COLUMN_SECTIONS, sections.items())))
    names = knownNames(base["columns"], *blockLayouts, *map(lambda x: sc.withSection({}, x["section"], x["content"]).get("columns"), filter(lambda x: x["section"] in sc.COLUMN_SECTIONS, store.issued.values())))
    upToDate = list(filter(lambda x: sections[x]["status"] == "same" and base["issued"].get(x) == sections[x]["issued"]["id"], sections))
    changing = dict(filter(lambda x: x[0] not in upToDate, sections.items()))
    keyMapSource = None
    if "keyMap" in base["issued"] and base["issued"]["keyMap"] in store.issued:
        keyMapSource = store.issued[base["issued"]["keyMap"]]["source"]
    raw, dropped = applySections(base, changing, names, context, keyMapSource)
    profile = checkedProfile(raw, base["id"], names, context)
    replaced = []
    if not isNew:
        own = filter(lambda x: x not in base["issued"] and sc.sectionContent(base, x) != sc.sectionContent(profile, x), changing)
        replaced = list(own)
    ambiguous = []
    if not isNew:
        ambiguous = ambiguousIds(base["columns"], sections)
    readOnly = []
    if not isNew:
        # #38: a section of the profile's own that becomes issued is asked about even when its content doesn't change.
        becoming = filter(lambda x: x not in base["issued"] and changing[x]["issued"] is not None and x not in replaced, changing)
        readOnly = list(map(lambda x: {"section": x, "source": changing[x]["issued"]["source"]}, becoming))
    leaving = filter(lambda x: x in base["issued"] and (changing[x]["issued"] is None or changing[x]["issued"]["id"] != base["issued"][x]), changing)
    replacedIssued = list(map(lambda x: {"section": x, "source": store.issued[base["issued"][x]]["source"]}, filter(lambda x: base["issued"][x] in store.issued, leaving)))
    newer = list(filter(lambda x: changing[x]["status"] == "newer", changing))
    records = []
    for section in filter(lambda x: changing[x]["status"] in ("new", "newer"), changing):
        records.append({**changing[section]["issued"], "section": section, "content": sc.sectionContent(profile, section)})
    others = []
    updates = []
    for section in newer:
        sectionId = changing[section]["issued"]["id"]
        old = store.issued[sectionId]
        users = list(filter(lambda x: x["id"] != base["id"], store.users(sectionId)))
        names.update(knownNames(*map(lambda x: x["columns"], users)))
        affected = [*map(lambda x: x["name"], users), profile["name"]]
        updates.append({"section": section, "source": changing[section]["issued"]["source"], "from": old["version"], "to": changing[section]["issued"]["version"], "profiles": affected, **sectionChanges(section, old["content"], sc.sectionContent(profile, section), {**names, **cl.namesById(profile["columns"])}, context["strings"])})
    newerContent = dict(map(lambda x: (changing[x]["issued"]["id"], {"section": x, "status": "newer", "issued": changing[x]["issued"], "content": sc.sectionContent(profile, x)}), newer))
    for user in store.user.values():
        if user["id"] == base["id"]:
            continue
        used = dict(map(lambda x: (newerContent[x[1]]["section"], newerContent[x[1]]), filter(lambda x: x[1] in newerContent, user["issued"].items())))
        if not used:
            continue
        userKeySource = None
        if "keyMap" in user["issued"] and user["issued"]["keyMap"] in store.issued and "keyMap" not in used:
            userKeySource = store.issued[user["issued"]["keyMap"]]["source"]
        userRaw, userDropped = applySections(user, used, names, context, userKeySource)
        updated = checkedProfile(userRaw, user["id"], names, context)
        dropped.extend(userDropped)
        others.append(updated)
    lacking = keyless(profile, cl.countingIds(base["columns"]))
    for updated in others:
        lacking.extend(keyless(updated, cl.countingIds(store.get(updated["id"])["columns"])))
    warnings = []
    if "keyMap" in changing:
        warnings.extend(keyWarnings(profile, context))
        for updated in filter(lambda x: "keyMap" in x["issued"] and x["issued"]["keyMap"] in newerContent, others):
            warnings.extend(keyWarnings(updated, context))
    ret = {
        "profile": profile,
        "isNew": isNew,
        "others": others,
        "records": records,
        "replaced": replaced,
        "replacedIssued": replacedIssued,
        "readOnly": readOnly,
        "ambiguous": ambiguous,
        "upToDate": upToDate,
        "updates": updates,
        "dropped": dropped,
        "keyless": lacking,
        "warnings": warnings,
        "changes": isNew or bool(changing),
    }
    return ret
