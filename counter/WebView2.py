# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import ctypes
import itertools
import logging
import os
import winreg

# S10.4: Counter checks for the WebView2 runtime before opening its window, the way pywebview does: a version of at least 86.0.622.0 in EdgeUpdate's registry keys, per user or per machine.
# #54 (10.0.2): Counter no longer carries Microsoft's WebView2 installer. When WebView2 is missing it offers to open Microsoft's download page in the browser, and checks again when the user says it's installed.
DOWNLOAD_PAGE = "https://developer.microsoft.com/microsoft-edge/webview2/#download"
MIN_VERSION = (86, 0, 622, 0)
CLIENT_KEYS = [
    "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
    "{2CD8A007-E189-409D-A2C8-9AF4EF3C72AA}",
    "{0D50BFEC-CD6A-4F9A-964C-C7416E3ACB10}",
    "{65C35B14-6C1D-4122-AC46-7148CC9D6497}",
]
REGISTRY_PLACES = [
    (winreg.HKEY_CURRENT_USER, "SOFTWARE\\Microsoft\\EdgeUpdate\\Clients\\{key}"),
    (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\WOW6432Node\\Microsoft\\EdgeUpdate\\Clients\\{key}"),
    (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\Microsoft\\EdgeUpdate\\Clients\\{key}"),
]
MB_OK = 0x0
MB_YESNO = 0x4
MB_RETRYCANCEL = 0x5
MB_ICONERROR = 0x10
MB_ICONWARNING = 0x30
MB_ICONINFORMATION = 0x40
IDYES = 6
IDRETRY = 4


def registryVersion(root, path):
    try:
        with winreg.OpenKey(root, path) as key:
            value, _ = winreg.QueryValueEx(key, "pv")
            ret = str(value)
    except OSError:
        ret = None
    return ret


def installedVersions():
    places = map(lambda x: (x[0][0], x[0][1].format(key=x[1])), itertools.product(REGISTRY_PLACES, CLIENT_KEYS))
    ret = list(filter(None, map(lambda x: registryVersion(x[0], x[1]), places)))
    return ret


def parseVersion(text):
    try:
        ret = tuple(map(int, str(text).strip().split(".")))
    except ValueError:
        ret = None
    return ret


def isInstalled(versions):
    parsed = list(filter(None, map(parseVersion, versions)))
    ret = any(map(lambda x: x >= MIN_VERSION, parsed))
    return ret


def showMessage(text, title, flags):
    ret = ctypes.windll.user32.MessageBoxW(None, text, title, flags)
    return ret


def openDownloadPage():
    # The browser opens Microsoft's page only because the user said yes. Counter itself makes no network connection.
    try:
        os.startfile(DOWNLOAD_PAGE)
        ret = True
    except OSError as e:
        logging.error(f"could not open {DOWNLOAD_PAGE}: {e!r}")
        ret = False
    return ret


def ensure(strings):
    # True when Counter can open its window. Never fails silently: when WebView2 is missing, Counter says so before stopping.
    versions = installedVersions()
    if isInstalled(versions):
        logging.info(f"WebView2 found: {versions}")
        return True
    logging.error(f"WebView2 isn't installed (versions found: {versions})")
    messages = strings["messages"]
    title = messages["webView2Title"]
    if showMessage(messages["webView2Offer"], title, MB_YESNO | MB_ICONWARNING) != IDYES:
        logging.info("the user chose not to open Microsoft's WebView2 page")
        showMessage(messages["webView2Declined"], title, MB_OK | MB_ICONERROR)
        return False
    if not openDownloadPage():
        showMessage(messages["webView2NoBrowser"].format(page=DOWNLOAD_PAGE), title, MB_OK | MB_ICONERROR)
        return False
    while showMessage(messages["webView2Waiting"], title, MB_RETRYCANCEL | MB_ICONINFORMATION) == IDRETRY:
        versions = installedVersions()
        if isInstalled(versions):
            logging.info(f"WebView2 installed from Microsoft's page: {versions}")
            return True
        logging.info("WebView2 still isn't installed")
    logging.info("the user stopped waiting for WebView2")
    showMessage(messages["webView2Declined"], title, MB_OK | MB_ICONERROR)
    return False
