# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import ctypes
import hashlib
import logging
import threading
import time
from ctypes import wintypes
from pathlib import Path

# Only one Counter runs on a data folder or a settings folder: two copies would share the journal and write over each other's profiles (#23).
# A named mutex marks the folders as taken. Windows releases it when the process ends, so a crashed Counter never leaves it behind.
MUTEX_NAME = "Local\\Counter-{key}"
SHOW_EVENT_NAME = "Local\\Counter-show-{key}"
ERROR_ALREADY_EXISTS = 183
WAIT_OBJECT_0 = 0
WATCH_MILLISECONDS = 500
ASFW_ANY = -1
# #52: a Counter that is closing holds its claim for a few seconds more while WebView2 shuts down. A new copy waits this long for the claim before deciding another Counter is really running.
CLAIM_WAIT_SECONDS = 6
CLAIM_POLL_SECONDS = 0.2

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.CreateEventW.restype = wintypes.HANDLE
kernel32.CreateEventW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.SetEvent.argtypes = (wintypes.HANDLE,)
kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
kernel32.WaitForSingleObject.restype = wintypes.DWORD
kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)


def folderKey(folder):
    text = str(Path(folder).resolve()).lower()
    ret = hashlib.sha256(text.encode("utf-8")).hexdigest()[:24]
    return ret


def newMutex(name):
    handle = kernel32.CreateMutexW(None, False, name)
    error = ctypes.get_last_error()
    if not handle:
        raise ctypes.WinError(error)
    ret = (handle, error == ERROR_ALREADY_EXISTS)
    return ret


def newEvent(name):
    handle = kernel32.CreateEventW(None, False, False, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    ret = handle
    return ret


class SingleInstance:
    def __init__(self, folders):
        # From step 10 an installed or USB Counter keeps its data and its settings in one folder: each folder is claimed once, or Counter would take its own claim for another copy.
        self.keys = list(dict.fromkeys(map(folderKey, folders)))
        self.mutexes = []
        self.event = None
        self.stopped = threading.Event()

    def claim(self):
        taken = False
        for key in self.keys:
            handle, exists = newMutex(MUTEX_NAME.format(key=key))
            self.mutexes.append(handle)
            taken = taken or exists
        if taken:
            # A failed claim keeps no handle, or it would hold the mutex itself and every later try would fail.
            self.closeMutexes()
        ret = not taken
        return ret

    def claimWithin(self, seconds):
        deadline = time.monotonic() + seconds
        ret = self.claim()
        while not ret and time.monotonic() < deadline:
            time.sleep(CLAIM_POLL_SECONDS)
            ret = self.claim()
        return ret

    def watch(self, onShow):
        self.event = newEvent(SHOW_EVENT_NAME.format(key=self.keys[0]))
        threading.Thread(target=self.waitForShow, args=(onShow,), name="SingleInstance", daemon=True).start()

    def waitForShow(self, onShow):
        while not self.stopped.is_set():
            if kernel32.WaitForSingleObject(self.event, WATCH_MILLISECONDS) == WAIT_OBJECT_0 and not self.stopped.is_set():
                logging.info("another copy of Counter was started: bringing this window to the front")
                try:
                    onShow()
                except Exception:
                    logging.exception("could not bring the window to the front")
        kernel32.CloseHandle(self.event)

    def showFirst(self):
        ctypes.windll.user32.AllowSetForegroundWindow(ASFW_ANY)
        for key in self.keys:
            event = newEvent(SHOW_EVENT_NAME.format(key=key))
            kernel32.SetEvent(event)
            kernel32.CloseHandle(event)

    def closeMutexes(self):
        for handle in self.mutexes:
            kernel32.CloseHandle(handle)
        self.mutexes = []

    def release(self):
        # #52: called as soon as a close is approved, not when the process ends, so a Counter started straight after can run.
        self.stopped.set()
        self.closeMutexes()
