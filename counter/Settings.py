# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import copy
import logging
import re
from pathlib import Path

import Columns as cl
import Engine as en
import KeyMap as km
import Sections as sc
import TextRules as tr
import Utils as ut

PROFILE_FORMAT = 6
SETTINGS_FORMAT = 3
USER_SETTINGS_FORMAT = 1
FIRST_COLUMNS_FORMAT = 2
FIRST_SESSIONS_FORMAT = 3
EXAMPLES_FILE = ut.APP_DIR / "ExampleProfiles.json"
PROFILES_FOLDER = "profiles"
PROFILE_ID = "profile-{number}"
PROFILE_NUMBER = re.compile(r"profile-(\d+)")
PROFILE_SUFFIX = ".json"
FILE_NAME_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
FILE_NAME_STAND_IN = "_"
FILE_NAME_MAX = 100
FILE_NAME_TWIN = "{stem} ({number})"
RESERVED_FILE_NAMES = {"CON", "PRN", "AUX", "NUL", *map(lambda x: f"COM{x}", range(1, 10)), *map(lambda x: f"LPT{x}", range(1, 10))}
SETTINGS_NAME = "settings.json"
SET_ASIDE_SETTINGS = "settings-unreadable-{stamp}.json"
USER_SETTINGS_NAME = "user-settings.json"
SET_ASIDE_USER_SETTINGS = "user-settings-unreadable-{stamp}.json"
DEFAULT_PROFILE = "leftHand"
# Format 2 (step 8) adds carried, the carried session and file values of each profile (#12), and widths, the records table's column widths of each profile (#13).
# Format 3 (step 10) adds saveFolder, the folder the last Save dialog chose (S10.11, S10.19). On a USB install a folder on Counter's own drive is kept without its drive letter (S10.18).
DEFAULT_SETTINGS = {"profile": DEFAULT_PROFILE, "soundOn": True, "zoom": 1.0, "operator": "", "carried": {}, "widths": {}, "saveFolder": None}
# The user settings (step 9, D9.1) are kept per Windows user in the data folder, beside the log and the journal; settings.json is shared by everyone who starts Counter in the same folder. Format 1 holds quickStartAtStart, the Quick start's Show this at start box (S9.10).
DEFAULT_USER_SETTINGS = {"quickStartAtStart": True}
MIN_COLUMN_WIDTH = 24
MAX_COLUMN_WIDTH = 2000
PROFILE_FIELDS = ["format", "id", "name", "version", "hand", "target", "fileFormat", "csvProtected", "columns", "keyMap", "issued", "releases", "renamedFrom", "rememberedKeys"]
FILE_FORMATS = ["xlsx", "csv"]
DEFAULT_FILE_FORMAT = "xlsx"
READ_ERRORS = (OSError, ValueError, UnicodeDecodeError, TypeError)


class NameProblem(Exception):
    def __init__(self, kind):
        super().__init__(kind)
        self.kind = kind


class ReadOnly(ValueError):
    def __init__(self, profileName, section, source):
        super().__init__(f"the {section} section of {profileName} was issued by {source} and is read-only")
        self.section = section
        self.source = source


def isNewerFormat(data, newest):
    version = data.get("format") if isinstance(data, dict) else None
    ret = isinstance(version, int) and not isinstance(version, bool) and version > newest
    return ret


def checkFormat(data, newest):
    if not isinstance(data, dict):
        raise ValueError("the file doesn't hold a JSON object")
    version = data.get("format")
    if version is None:
        raise ValueError("it has no format number, so it may come from another program or a very early test version of Counter")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ValueError(f"its format number, {version!r}, isn't one Counter knows")
    if version > newest:
        raise ValueError(f"made by a newer version of Counter (format {version})")


def profileColumns(data):
    if "columns" in data:
        layout = cl.normalLayout(data["columns"])
    elif data["format"] >= FIRST_COLUMNS_FORMAT:
        raise ValueError("the profile has no columns")
    else:
        layout = cl.defaultLayout()
    clashes = list(filter(lambda x: x in km.COMMANDS, cl.everyId(layout)))
    if clashes:
        raise ValueError(f"column ids can't be command names: {', '.join(clashes)}")
    ret = layout
    return ret


def freeColumnName(name, taken):
    """The name a column of an older profile gets when Counter has since taken its name for itself."""
    strings = ut.loadStrings()["app"]
    ret = strings["renamedColumn"].format(name=name)
    number = 2
    while nameKey(ret) in taken:
        ret = strings["renamedColumnNumbered"].format(name=name, number=number)
        number += 1
    return ret


def renamedManaged(data):
    # A profile written before SessionID and RecordID were Counter's own (format 3), with any column of those names renamed. Returns the profile data and a list of (old name, new name); the data's renamedFrom remembers each rename by column ID, for data files from the same step (#21).
    if not isinstance(data, dict) or not isinstance(data.get("format"), int) or data["format"] >= FIRST_SESSIONS_FORMAT:
        return data, []
    columns = data.get("columns")
    if not isinstance(columns, dict):
        return data, []
    sections = ["counting", "calculated"]
    items = list(filter(lambda x: isinstance(x, dict) and isinstance(x.get("name"), str), [*columns.get("counting", []), *columns.get("calculated", [])]))
    taken = set(map(lambda x: nameKey(x["name"]), items))
    managed = set(map(nameKey, cl.MANAGED_COLUMNS))
    renames = []
    renamedFrom = {}
    newColumns = copy.deepcopy(columns)
    for section in sections:
        for item in newColumns.get(section, []):
            if not isinstance(item, dict) or not isinstance(item.get("name"), str) or nameKey(item["name"]) not in managed:
                continue
            new = freeColumnName(item["name"], taken)
            taken.add(nameKey(new))
            renames.append((item["name"], new))
            if isinstance(item.get("id"), str):
                renamedFrom[item["id"]] = item["name"]
            item["name"] = new
    ret = ({**data, "columns": newColumns, "renamedFrom": renamedFrom}, renames)
    return ret


def fileStem(name):
    stem = FILE_NAME_BAD.sub(FILE_NAME_STAND_IN, name)[:FILE_NAME_MAX].rstrip(" .")
    if stem == "":
        stem = FILE_NAME_STAND_IN
    base, dot, rest = stem.partition(".")
    if base.rstrip(" ").upper() in RESERVED_FILE_NAMES:
        stem = f"{base}{FILE_NAME_STAND_IN}{dot}{rest}"
    ret = stem
    return ret


def storedId(data, fallback):
    profileId = data.get("id", fallback) if isinstance(data, dict) else fallback
    if not isinstance(profileId, str) or profileId.strip() == "":
        raise ValueError(f"the profile id must be text: {profileId!r}")
    ret = profileId
    return ret


def profileFromData(data, profileId, example):
    checkFormat(data, PROFILE_FORMAT)
    if not isinstance(data.get("name"), str):
        raise ValueError("the profile has no name")
    name = tr.cleanText(data["name"])
    if name == "":
        raise ValueError("the profile name is empty")
    if data.get("hand") not in km.HANDS:
        raise ValueError(f"hand must be one of {', '.join(km.HANDS)}: {data.get('hand')!r}")
    if isinstance(data.get("target"), bool) or not isinstance(data.get("target"), int):
        raise ValueError(f"the target must be a whole number: {data.get('target')!r}")
    layout = profileColumns(data)
    fileFormat = data.get("fileFormat", DEFAULT_FILE_FORMAT)
    if fileFormat not in FILE_FORMATS:
        raise ValueError(f"fileFormat must be one of {', '.join(FILE_FORMATS)}: {fileFormat!r}")
    if not isinstance(data.get("csvProtected", False), bool):
        raise ValueError(f"csvProtected must be true or false: {data.get('csvProtected')!r}")
    version = data.get("version", 0)
    if isinstance(version, bool) or not isinstance(version, int) or version < 0:
        raise ValueError(f"the version must be a whole number: {version!r}")
    ret = {
        "id": profileId,
        "name": name,
        "version": version,
        "hand": data["hand"],
        "target": en.parseTarget(data["target"]),
        "fileFormat": fileFormat,
        "csvProtected": data.get("csvProtected", False),
        "columns": layout,
        "keyMap": km.normalKeyMap(data.get("keyMap"), cl.countingIds(layout)),
        "example": example,
        "issued": issuedRefs(data.get("issued", {})),
        "releases": releaseRecords(data.get("releases", {})),
        "renamedFrom": renamedFromOf(data.get("renamedFrom", {})),
        "rememberedKeys": rememberedKeysOf(data.get("rememberedKeys", {})),
        "extra": dict(filter(lambda x: x[0] not in PROFILE_FIELDS, data.items())),
    }
    return ret


def rememberedKeysOf(raw):
    if not isinstance(raw, dict) or not all(map(lambda x: isinstance(x[0], str) and isinstance(x[1], list), raw.items())):
        raise ValueError("rememberedKeys must map column IDs to lists of keys")
    ret = dict(map(lambda x: (x[0], list(map(km.normalBinding, x[1]))), raw.items()))
    return ret


def renamedFromOf(raw):
    if not isinstance(raw, dict) or not all(map(lambda x: isinstance(x[0], str) and isinstance(x[1], str), raw.items())):
        raise ValueError("renamedFrom must map column IDs to their old names")
    ret = dict(raw)
    return ret


def issuedRefs(raw):
    if not isinstance(raw, dict):
        raise ValueError("the issued sections must be an object")
    unknown = list(filter(lambda x: x not in sc.SECTIONS, raw))
    if unknown:
        raise ValueError(f"unknown issued sections: {', '.join(unknown)}")
    ret = dict(map(lambda x: (x[0], sc.checkSectionId(x[1])), raw.items()))
    return ret


def releaseRecord(section, raw):
    info = sc.checkIssuedInfo(raw)
    if "content" not in raw:
        raise ValueError(f"the release of the {section} section has no content")
    sc.checkShape(section, raw["content"])
    ret = {**info, "content": raw["content"]}
    return ret


def releaseRecords(raw):
    if not isinstance(raw, dict):
        raise ValueError("the released sections must be an object")
    unknown = list(filter(lambda x: x not in sc.SECTIONS, raw))
    if unknown:
        raise ValueError(f"unknown released sections: {', '.join(unknown)}")
    ret = dict(map(lambda x: (x[0], releaseRecord(x[0], x[1])), raw.items()))
    return ret


def profileData(profile):
    ret = {
        "format": PROFILE_FORMAT,
        "id": profile["id"],
        "name": profile["name"],
        "version": profile["version"],
        "hand": profile["hand"],
        "target": profile["target"],
        "fileFormat": profile["fileFormat"],
        "csvProtected": profile["csvProtected"],
        "columns": profile["columns"],
        "keyMap": profile["keyMap"],
        **profile["extra"],
    }
    if profile.get("issued"):
        ret["issued"] = dict(profile["issued"])
    if profile.get("releases"):
        ret["releases"] = profile["releases"]
    if profile.get("renamedFrom"):
        ret["renamedFrom"] = dict(profile["renamedFrom"])
    if profile.get("rememberedKeys"):
        ret["rememberedKeys"] = copy.deepcopy(profile["rememberedKeys"])
    return ret


def storedData(profile):
    ret = {**profileData(profile), "keyMap": sc.keyMapContent(profile["keyMap"])}
    for section in profile.get("issued", {}):
        ret = sc.withoutSection(ret, section)
    return ret


def changedSections(old, new):
    ret = list(filter(lambda x: sc.sectionContent(old, x) != sc.sectionContent(new, x), sc.SECTIONS))
    return ret


def snapshot(path):
    path = Path(path)
    if path.exists():
        ret = (path, path.read_bytes(), sc.isReadOnly(path))
    else:
        ret = (path, None, False)
    return ret


def restore(item):
    path, content, readOnly = item
    try:
        if content is None:
            sc.removeFile(path)
            return
        if path.exists():
            sc.setReadOnly(path, False)
        path.write_bytes(content)
        if readOnly:
            sc.setReadOnly(path, True)
    except OSError:
        logging.exception(f"could not put {path} back as it was")


def loadExamples():
    data = ut.readJson(EXAMPLES_FILE)
    ret = list(map(lambda x: profileFromData(x[1], x[0], True), data["profiles"].items()))
    return ret


def profileSummary(profile):
    ret = {"id": profile["id"], "name": profile["name"], "example": profile["example"]}
    return ret


def nameKey(name):
    ret = tr.nameKey(name)
    return ret


class ProfileStore:
    def __init__(self, dataDir):
        self.folder = Path(dataDir) / PROFILES_FOLDER
        self.folder.mkdir(parents=True, exist_ok=True)
        self.issuedFolder = self.folder / sc.ISSUED_FOLDER
        self.examples = loadExamples()
        self.user = {}
        self.paths = {}
        self.issued = {}
        self.issuedPaths = {}
        self.unreadable = set()
        self.unreadableUses = set()
        # #28: what files Counter can't read still claim, so nothing new takes it and no import writes over it.
        self.unreadableIds = set()
        self.unreadableNames = set()
        self.unreadableIssued = {}
        self.problems = []
        self.loadIssued()
        self.load()
        self.matchFileNames()

    def loadIssued(self):
        for path in sorted(self.issuedFolder.glob(f"*{sc.ISSUED_SUFFIX}")):
            data = None
            try:
                data = ut.readJson(path)
                record = sc.issuedFromData(data)
                if record["id"] in self.issued:
                    raise ValueError(f"another issued section file, {self.issuedPaths[record['id']].name}, has the same id, {record['id']}")
            except READ_ERRORS as e:
                logging.error(f"could not read the issued section {path}: {e!r}")
                self.problems.append({"kind": "issuedUnreadable", "file": str(path), "detail": str(e)})
                if isinstance(data, dict) and isinstance(data.get("id"), str):
                    self.unreadableIssued[data["id"]] = path
                continue
            self.issued[record["id"]] = record
            self.issuedPaths[record["id"]] = path
            logging.info(f"loaded the issued section {record['section']} {record['id']} version {record['version']} from {record['source']}")

    def withIssued(self, data):
        if not isinstance(data, dict):
            return data
        ret = data
        for section, sectionId in issuedRefs(data.get("issued", {})).items():
            record = self.issued.get(sectionId)
            if record is None:
                raise ValueError(f"its {section} section was issued, but the file of that issued section ({sectionId}) is missing or can't be read")
            if record["section"] != section:
                raise ValueError(f"the issued section {sectionId} holds {record['section']}, not {section}")
            ret = sc.withSection(ret, section, record["content"])
        return ret

    def unreadableDetail(self, data, error):
        try:
            refs = issuedRefs(data.get("issued", {}))
        except (AttributeError, ValueError):
            refs = {}
        files = list(map(lambda x: self.issuedPaths[x].name, filter(lambda x: x in self.issuedPaths, refs.values())))
        if files:
            ret = f"{error} (it uses the issued sections in {', '.join(files)})"
        else:
            ret = str(error)
        return ret

    def rememberUses(self, data):
        try:
            self.unreadableUses |= set(issuedRefs(data.get("issued", {})).values())
        except (AttributeError, ValueError):
            pass

    def rememberClaims(self, data, path):
        if not isinstance(data, dict):
            return
        if isinstance(data.get("id"), str):
            self.unreadableIds.add(data["id"])
        else:
            self.unreadableIds.add(path.stem)
        if isinstance(data.get("name"), str) and tr.cleanText(data["name"]) != "":
            self.unreadableNames.add(nameKey(tr.cleanText(data["name"])))

    def load(self):
        for path in sorted(self.folder.glob(f"*{PROFILE_SUFFIX}")):
            data = None
            try:
                data = ut.readJson(path)
                converted, renames = renamedManaged(data)
                profile = profileFromData(self.withIssued(converted), storedId(data, path.stem), False)
                self.checkLoaded(profile)
            except READ_ERRORS as e:
                logging.error(f"could not read the profile {path}: {e!r}")
                self.problems.append({"kind": "profileUnreadable", "file": str(path), "detail": self.unreadableDetail(data, e)})
                self.unreadable.add(path.name.casefold())
                self.rememberUses(data)
                self.rememberClaims(data, path)
                continue
            self.user[profile["id"]] = profile
            self.paths[profile["id"]] = path
            logging.info(f"loaded the profile {profile['name']} from {path}")
            if renames:
                self.keepRenames(profile, renames)

    def keepRenames(self, profile, renames):
        for old, new in renames:
            logging.info(f"profile {profile['name']}: renamed the column {old} to {new}, a name Counter now keeps for itself")
            self.problems.append({"kind": "columnRenamed", "profile": profile["name"], "old": old, "new": new})
        try:
            self.write(profile)
        except OSError as e:
            logging.error(f"could not save the profile {profile['name']} with its renamed columns: {e!r}")

    def matchFileNames(self):
        for profile in list(self.user.values()):
            if self.paths[profile["id"]].name != self.fileNameFor(profile).name:
                try:
                    self.write(profile)
                except OSError as e:
                    logging.error(f"could not rename the file of the profile {profile['name']}: {e!r}")

    def checkLoaded(self, profile):
        if any(map(lambda x: x["id"] == profile["id"], self.examples)):
            raise ValueError(f"the id {profile['id']} belongs to an example profile")
        if profile["id"] in self.user:
            raise ValueError(f"another profile file, {self.paths[profile['id']].name}, has the same id, {profile['id']}")
        if any(map(lambda x: nameKey(x["name"]) == nameKey(profile["name"]), self.all())):
            raise ValueError(f"another profile is already called {profile['name']}")

    def all(self):
        users = sorted(self.user.values(), key=lambda x: nameKey(x["name"]))
        ret = [*self.examples, *users]
        return ret

    def summaries(self):
        ret = list(map(profileSummary, self.all()))
        return ret

    def has(self, profileId):
        ret = any(map(lambda x: x["id"] == profileId, self.all()))
        return ret

    def get(self, profileId):
        found = list(filter(lambda x: x["id"] == profileId, self.all()))
        if not found:
            raise ValueError(f"unknown profile: {profileId}")
        ret = found[0]
        return ret

    def editable(self, profileId, section=None):
        profile = self.get(profileId)
        if profile["example"]:
            raise ValueError(f"{profile['name']} is an example profile and can't be changed")
        if section is not None:
            self.checkOwn(profile, [section])
        ret = profile
        return ret

    def checkOwn(self, profile, sections):
        issued = list(filter(lambda x: x in profile["issued"], sections))
        if issued:
            raise ReadOnly(profile["name"], issued[0], self.issued[profile["issued"][issued[0]]]["source"])

    def issuedOf(self, profile):
        ret = dict(map(lambda x: (x[0], sc.issuedInfo(self.issued[x[1]])), profile["issued"].items()))
        return ret

    def users(self, sectionId):
        ret = list(filter(lambda x: sectionId in x["issued"].values(), self.user.values()))
        return ret

    def cleanName(self, name, exceptId=None):
        clean = tr.cleanName(name)
        if clean == "":
            raise NameProblem("nameEmpty")
        others = filter(lambda x: x["id"] != exceptId, self.all())
        if any(map(lambda x: nameKey(x["name"]) == nameKey(clean), others)) or nameKey(clean) in self.unreadableNames:
            raise NameProblem("nameTaken")
        ret = clean
        return ret

    def nextId(self):
        names = [*self.user.keys(), *self.unreadableIds, *map(lambda x: x.stem, self.folder.iterdir())]
        numbers = list(map(lambda x: int(x.group(1)), filter(None, map(PROFILE_NUMBER.fullmatch, names))))
        ret = PROFILE_ID.format(number=max(numbers, default=0) + 1)
        return ret

    def pathOf(self, profileId):
        ret = self.paths[profileId]
        return ret

    def fileNameFor(self, profile):
        own = self.paths.get(profile["id"])
        taken = set(map(lambda x: x.name.casefold(), filter(lambda x: x != own, self.paths.values())))
        taken |= self.unreadable
        taken |= set(map(lambda x: x.name.casefold(), filter(lambda x: x != own and x.suffix == PROFILE_SUFFIX, self.folder.iterdir())))
        stem = fileStem(profile["name"])
        number = 1
        candidate = f"{stem}{PROFILE_SUFFIX}"
        while candidate.casefold() in taken:
            number += 1
            candidate = f"{FILE_NAME_TWIN.format(stem=stem, number=number)}{PROFILE_SUFFIX}"
        ret = self.folder / candidate
        return ret

    def write(self, profile):
        profile = {**profile, "version": profile["version"] + 1}
        old = self.paths.get(profile["id"])
        path = self.fileNameFor(profile)
        if old is not None and old.name != path.name and old.name.casefold() == path.name.casefold():
            # Only the capitals change, and Windows sees one file: save it in place, then change the name's case.
            ut.saveJson(old, storedData(profile))
            try:
                old.replace(path)
            except OSError as e:
                logging.error(f"could not change the case of the profile file {old.name}: {e!r}")
                path = old
        else:
            # #29: write the new file first and remove the old one after. If either step fails, one file with this ID is left, as it was.
            ut.saveJson(path, storedData(profile))
            if old is not None and old.name != path.name:
                try:
                    old.unlink()
                except OSError:
                    path.unlink(missing_ok=True)
                    raise
                logging.info(f"renamed the profile file {old.name} to {path.name}")
        self.user[profile["id"]] = profile
        self.paths[profile["id"]] = path
        logging.info(f"saved the profile {profile['name']} to {path}")

    def update(self, profileId, **changes):
        old = self.editable(profileId)
        new = {**old, **changes}
        self.checkOwn(old, changedSections(old, new))
        self.write(new)
        ret = self.user[profileId]
        return ret

    def orphans(self, candidates, profiles):
        used = set(self.unreadableUses)
        for profile in profiles:
            used |= set(profile["issued"].values())
        ret = list(filter(lambda x: x not in used and x in self.issuedPaths, dict.fromkeys(candidates)))
        return ret

    def newProfilePath(self, profile, taken):
        path = self.fileNameFor(profile)
        number = 1
        while path.name.casefold() in taken:
            number += 1
            path = self.folder / f"{FILE_NAME_TWIN.format(stem=fileStem(profile['name']), number=number)}{PROFILE_SUFFIX}"
        ret = path
        return ret

    def commit(self, profiles, records):
        changed = dict(map(lambda x: (x["id"], x), profiles))
        after = [*map(lambda x: changed.get(x["id"], x), self.user.values()), *filter(lambda x: x["id"] not in self.user, profiles)]
        candidates = []
        for profile in profiles:
            if profile["id"] in self.user:
                candidates.extend(self.user[profile["id"]]["issued"].values())
        dropped = self.orphans(candidates, after)
        written = []
        undo = []
        try:
            for record in records:
                path = self.issuedPaths.get(record["id"], sc.issuedPath(self.issuedFolder, record["id"]))
                undo.append(snapshot(path))
                sc.saveIssued(path, record)
                logging.info(f"saved the issued section {record['section']} {record['id']} version {record['version']} from {record['source']} to {path}")
            for profile in profiles:
                saved = {**profile, "version": profile["version"] + 1}
                path = self.paths.get(saved["id"])
                if path is None:
                    path = self.newProfilePath(saved, set(map(lambda x: x[1].name.casefold(), written)))
                undo.append(snapshot(path))
                ut.saveJson(path, storedData(saved))
                written.append((saved, path))
            for sectionId in dropped:
                undo.append(snapshot(self.issuedPaths[sectionId]))
                sc.removeFile(self.issuedPaths[sectionId])
        except BaseException:
            for item in reversed(undo):
                restore(item)
            raise
        for record in records:
            self.issued[record["id"]] = record
            self.issuedPaths.setdefault(record["id"], sc.issuedPath(self.issuedFolder, record["id"]))
        for saved, path in written:
            self.user[saved["id"]] = saved
            self.paths[saved["id"]] = path
            logging.info(f"saved the profile {saved['name']} to {path}")
        for sectionId in dropped:
            del self.issued[sectionId]
            del self.issuedPaths[sectionId]
            logging.info(f"removed the issued section {sectionId}: no profile uses it now")

    def makePersonal(self, profileId, section):
        profile = self.editable(profileId)
        if section not in profile["issued"]:
            raise ValueError(f"the {section} section of {profile['name']} isn't issued")
        issued = dict(filter(lambda x: x[0] != section, profile["issued"].items()))
        self.commit([{**profile, "issued": issued}], [])
        logging.info(f"profile {profile['name']}: the {section} section is now a personal copy")
        ret = self.user[profileId]
        return ret

    def copy(self, profileId, name):
        source = self.get(profileId)
        clean = self.cleanName(name)
        newId = self.nextId()
        profile = {
            **source,
            "id": newId,
            "name": clean,
            "version": 0,
            "example": False,
            "columns": copy.deepcopy(source["columns"]),
            "keyMap": km.copyKeyMap(source["keyMap"]),
            "issued": dict(source["issued"]),
            "releases": {},
            "extra": dict(source["extra"]),
        }
        self.write(profile)
        ret = self.user[newId]
        return ret

    def setColumns(self, profileId, layout):
        profile = self.editable(profileId)
        ret = self.update(profileId, columns=layout, keyMap=km.syncKeyMap(profile["keyMap"], cl.countingIds(layout)))
        return ret

    def rename(self, profileId, name):
        self.editable(profileId)
        ret = self.update(profileId, name=self.cleanName(name, exceptId=profileId))
        return ret

    def delete(self, profileId):
        profile = self.editable(profileId)
        self.pathOf(profileId).unlink()
        del self.user[profileId]
        del self.paths[profileId]
        logging.info(f"deleted the profile {profile['name']}")
        for sectionId in self.orphans(profile["issued"].values(), self.user.values()):
            try:
                sc.removeFile(self.issuedPaths[sectionId])
            except OSError as e:
                logging.error(f"could not remove the unused issued section {sectionId}: {e!r}")
                continue
            del self.issued[sectionId]
            del self.issuedPaths[sectionId]
            logging.info(f"removed the issued section {sectionId}: no profile uses it now")


def settingsPath(dataDir):
    ret = Path(dataDir) / SETTINGS_NAME
    return ret


def isColumnWidth(value):
    ret = isinstance(value, int) and not isinstance(value, bool) and MIN_COLUMN_WIDTH <= value <= MAX_COLUMN_WIDTH
    return ret


def settingsFromData(data):
    checkFormat(data, SETTINGS_FORMAT)
    ret = copy.deepcopy(DEFAULT_SETTINGS)
    ret.update(data)
    if not isinstance(ret["profile"], str):
        raise ValueError(f"profile must be text: {ret['profile']!r}")
    if not isinstance(ret["soundOn"], bool):
        raise ValueError(f"soundOn must be true or false: {ret['soundOn']!r}")
    if isinstance(ret["zoom"], bool) or not isinstance(ret["zoom"], (int, float)):
        raise ValueError(f"zoom must be a number: {ret['zoom']!r}")
    if not isinstance(ret["operator"], str):
        raise ValueError(f"operator must be text: {ret['operator']!r}")
    if not isinstance(ret["carried"], dict) or not all(map(lambda x: isinstance(x, dict) and isinstance(x.get("session", {}), dict) and isinstance(x.get("file", {}), dict), ret["carried"].values())):
        raise ValueError("carried must hold each profile's session and file values")
    if not isinstance(ret["widths"], dict) or not all(map(lambda x: isinstance(x, dict) and all(map(isColumnWidth, x.values())), ret["widths"].values())):
        raise ValueError("widths must hold each profile's column widths")
    if ret["saveFolder"] is not None and not isinstance(ret["saveFolder"], str):
        raise ValueError(f"saveFolder must be text: {ret['saveFolder']!r}")
    del ret["format"]
    return ret


def loadSettingsFile(path, newest, defaults, fromData, kind, asideName, stamp):
    if not path.exists():
        ret = (copy.deepcopy(defaults), None)
        return ret
    try:
        data = ut.readJson(path)
        if isNewerFormat(data, newest):
            # #43 (D8.9): a newer Counter's settings are refused and left exactly as they are; this run uses the defaults and doesn't write them.
            logging.error(f"the settings {path} were written by a newer Counter (format {data['format']}): using the defaults for this run, and leaving the file alone")
            ret = (copy.deepcopy(defaults), {"kind": f"{kind}Newer", "file": str(path), "detail": str(data["format"])})
            return ret
        settings = fromData(data)
    except READ_ERRORS as e:
        logging.error(f"could not read the settings {path}: {e!r}")
        aside = path.with_name(asideName.format(stamp=stamp))
        try:
            path.replace(aside)
        except OSError:
            logging.exception(f"could not set {path} aside")
            aside = path
        ret = (copy.deepcopy(defaults), {"kind": f"{kind}Unreadable", "file": str(aside), "detail": str(e)})
        return ret
    ret = (settings, None)
    return ret


def loadSettings(dataDir, stamp):
    ret = loadSettingsFile(settingsPath(dataDir), SETTINGS_FORMAT, DEFAULT_SETTINGS, settingsFromData, "settings", SET_ASIDE_SETTINGS, stamp)
    return ret


def saveSettings(dataDir, settings):
    ut.saveJson(settingsPath(dataDir), {"format": SETTINGS_FORMAT, **settings})


def userSettingsPath(dataDir):
    ret = Path(dataDir) / USER_SETTINGS_NAME
    return ret


def userSettingsFromData(data):
    checkFormat(data, USER_SETTINGS_FORMAT)
    ret = copy.deepcopy(DEFAULT_USER_SETTINGS)
    ret.update(data)
    if not isinstance(ret["quickStartAtStart"], bool):
        raise ValueError(f"quickStartAtStart must be true or false: {ret['quickStartAtStart']!r}")
    del ret["format"]
    return ret


def loadUserSettings(dataDir, stamp):
    ret = loadSettingsFile(userSettingsPath(dataDir), USER_SETTINGS_FORMAT, DEFAULT_USER_SETTINGS, userSettingsFromData, "userSettings", SET_ASIDE_USER_SETTINGS, stamp)
    return ret


def saveUserSettings(dataDir, settings):
    ut.saveJson(userSettingsPath(dataDir), {"format": USER_SETTINGS_FORMAT, **settings})
