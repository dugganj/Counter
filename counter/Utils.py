# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import ctypes
import json
import logging
import logging.handlers
import os
import sys
from pathlib import Path

LOG_PREFIX_FMT = "%(asctime)s %(process)d %(thread)d"
LOG_DATEFMT = "%Y-%m-%dT%H:%M:%S%z"
APP_DIR = Path(__file__).resolve().parent
STRINGS_FILE = APP_DIR / "Strings.json"
DATA_DIR_VAR = "COUNTER_DATA_DIR"
APP_DATA_FOLDER = "Counter"
LOG_NAME = "Counter.log"
LOG_MAX_BYTES = 1_000_000
LOG_BACKUPS = 3
TEMP_SUFFIX = ".saving"
JSON_ENCODING = "utf-8"
JSON_READ_ENCODING = "utf-8-sig"
LINE_END = "\n"
# S10.17: a USB install is marked by this file in the program folder, and keeps its settings, profiles, journal and log in CounterData beside the program.
USB_MARKER = "Counter-USB.txt"
USB_DATA_FOLDER = "CounterData"
USB_FILES_FOLDER = "Counter files"
WEBVIEW_FOLDER = "WebView2"
FOLDERID_DOCUMENTS = "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}"


class Guid(ctypes.Structure):
    _fields_ = [("data1", ctypes.c_ulong), ("data2", ctypes.c_ushort), ("data3", ctypes.c_ushort), ("data4", ctypes.c_ubyte * 8)]


def programDir():
    # Running from source, the program folder is the step's folder. Built with PyInstaller, it's the folder of Counter.exe; APP_DIR is then its _internal folder.
    if getattr(sys, "frozen", False):
        ret = Path(sys.executable).resolve().parent
    else:
        ret = APP_DIR
    return ret


def installKind():
    if not getattr(sys, "frozen", False):
        ret = "source"
    elif (programDir() / USB_MARKER).exists():
        ret = "usb"
    else:
        ret = "installed"
    return ret


def appDataDir():
    ret = Path(os.environ["APPDATA"]) / APP_DATA_FOLDER
    return ret


def usbDataDir():
    ret = programDir() / USB_DATA_FOLDER
    return ret


def dataDir():
    # The log, the journal and the user settings. S10.11: per user in %APPDATA%\Counter, except on a USB install (S10.17).
    override = os.environ.get(DATA_DIR_VAR)
    if override:
        ret = Path(override)
    elif installKind() == "usb":
        ret = usbDataDir()
    else:
        ret = appDataDir()
    ret.mkdir(parents=True, exist_ok=True)
    return ret


def configDir():
    # The settings and the profiles. Running from source they stay in the start folder, as before step 10.
    override = os.environ.get(DATA_DIR_VAR)
    kind = installKind()
    if override:
        ret = Path(override)
    elif kind == "usb":
        ret = usbDataDir()
    elif kind == "installed":
        ret = appDataDir()
    else:
        ret = Path.cwd()
    ret.mkdir(parents=True, exist_ok=True)
    return ret


def webViewDir():
    # S10.17: on a USB install even WebView2's working folder stays on the drive. Elsewhere pywebview's own choice is kept: a temporary folder it removes at close.
    if installKind() == "usb":
        ret = usbDataDir() / WEBVIEW_FOLDER
    else:
        ret = None
    return ret


def documentsDir():
    path = ctypes.c_wchar_p()
    guid = Guid()
    ctypes.windll.ole32.CLSIDFromString(FOLDERID_DOCUMENTS, ctypes.byref(guid))
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(path)) == 0:
        ret = Path(path.value)
        ctypes.windll.ole32.CoTaskMemFree(path)
    else:
        ret = Path.home() / "Documents"
    return ret


def firstSaveFolder():
    # Where the Save dialog starts before the user has chosen a folder: Documents on an installed Counter (S10.11), Counter files on the drive on a USB install (S10.19). From source, Windows decides, as before.
    kind = installKind()
    if kind == "installed":
        ret = documentsDir()
    elif kind == "usb":
        ret = Path(programDir().anchor) / USB_FILES_FOLDER
        try:
            ret.mkdir(exist_ok=True)
        except OSError as e:
            logging.error(f"could not make {ret}: {e!r}")
            ret = None
    else:
        ret = None
    return ret


def onDrive(path, drive):
    ret = Path(drive + str(Path(path))[len(Path(path).drive):])
    return ret


def storedPath(path):
    # S10.18: on a USB install, a path on Counter's own drive is kept without its drive letter, which can change from one computer to the next.
    drive = programDir().drive
    if installKind() == "usb" and Path(path).drive.lower() == drive.lower():
        ret = str(Path(path))[len(drive):]
    else:
        ret = str(path)
    return ret


def resolvedPath(text):
    path = Path(text)
    if path.root and not path.drive:
        ret = onDrive(path, programDir().drive)
    else:
        ret = path
    return ret


def logPath():
    ret = dataDir() / LOG_NAME
    return ret


def setUpLogging(toFile=False):
    handlers = []
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    if toFile:
        handlers.append(logging.handlers.RotatingFileHandler(logPath(), maxBytes=LOG_MAX_BYTES, backupCount=LOG_BACKUPS, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, format=f"{LOG_PREFIX_FMT} %(levelname)s %(message)s", datefmt=LOG_DATEFMT, handlers=handlers, force=True)


def loadStrings():
    ret = json.loads(STRINGS_FILE.read_text(encoding="utf-8"))
    return ret


def saveJson(filePath, data):
    target = Path(filePath)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(f"{target.name}{TEMP_SUFFIX}")
    text = json.dumps(data, ensure_ascii=False, indent=2) + LINE_END
    try:
        with temp.open("w", encoding=JSON_ENCODING, newline=LINE_END) as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        if json.loads(temp.read_text(encoding=JSON_ENCODING)) != data:
            raise ValueError(f"{target.name}: the saved file doesn't match what was written")
        temp.replace(target)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def readJson(filePath):
    ret = json.loads(Path(filePath).read_text(encoding=JSON_READ_ENCODING))
    return ret
