# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import atexit
import ctypes
import logging
import sys
import threading
from ctypes import wintypes

import Utils as ut

# The small "Starting…" window, shown while Counter loads. main.py shows it before it imports pandas, pywebview and the rest, which is most of the wait, so this module imports nothing heavy.
# It's a plain Windows window on its own thread. A splash that fails never stops Counter.
WINDOW_CLASS = "CounterSplash"
WIDTH, HEIGHT = 340, 120
ICON_SIZE = 64
MARGIN = 28
TEXT_LEFT = MARGIN + ICON_SIZE + 20
NAME_BOX = (TEXT_LEFT, 28, WIDTH - 12, 64)
STARTING_BOX = (TEXT_LEFT, 66, WIDTH - 12, 94)
NAME_HEIGHT, STARTING_HEIGHT = 28, 17
FONT = "Segoe UI"
# Windows colours are 0x00BBGGRR. These are the page's panel, text, muted and accent colours.
BACKGROUND, TEXT, MUTED, EDGE = 0xFFFFFF, 0x33271D, 0x73675B, 0x746E0F
ICON_FILE = ut.APP_DIR / "installer" / "Counter.ico"
SHOWN_SECONDS = 2
STANDARD_DPI = 96
WS_POPUP, WS_VISIBLE = 0x80000000, 0x10000000
WS_EX_TOPMOST, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x8, 0x80, 0x08000000
WM_DESTROY, WM_PAINT, WM_CLOSE, WM_LBUTTONDOWN = 0x2, 0xF, 0x10, 0x201
SM_CXSCREEN, SM_CYSCREEN, LOGPIXELSX = 0, 1, 88
TRANSPARENT, DT_SINGLELINE, DT_NOPREFIX, DT_VCENTER = 1, 0x20, 0x800, 0x4
DI_NORMAL, IDC_APPSTARTING = 3, 32650
CLEARTYPE, NORMAL, SEMIBOLD = 5, 400, 600
WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t)


class WindowClass(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("proc", WNDPROC), ("classExtra", ctypes.c_int), ("windowExtra", ctypes.c_int), ("instance", wintypes.HINSTANCE), ("icon", wintypes.HANDLE), ("cursor", wintypes.HANDLE), ("background", wintypes.HANDLE), ("menuName", wintypes.LPCWSTR), ("className", wintypes.LPCWSTR)]


class PaintInfo(ctypes.Structure):
    _fields_ = [("hdc", wintypes.HDC), ("erase", wintypes.BOOL), ("rect", wintypes.RECT), ("restore", wintypes.BOOL), ("update", wintypes.BOOL), ("reserved", ctypes.c_byte * 32)]


def library(name, functions):
    # A private copy of the library, so these argument types never reach another module's calls.
    ret = ctypes.WinDLL(name, use_last_error=True)
    for function, (result, arguments) in functions.items():
        getattr(ret, function).restype = result
        getattr(ret, function).argtypes = arguments
    return ret


HANDLE, INT, UINT, TEXT_POINTER, RECT_POINTER = wintypes.HANDLE, ctypes.c_int, wintypes.UINT, wintypes.LPCWSTR, ctypes.POINTER(wintypes.RECT)
user32 = library("user32", {
    "SetProcessDPIAware": (wintypes.BOOL, ()),
    "GetSystemMetrics": (INT, (INT,)),
    "LoadCursorW": (HANDLE, (HANDLE, ctypes.c_void_p)),
    "RegisterClassW": (wintypes.ATOM, (ctypes.POINTER(WindowClass),)),
    "UnregisterClassW": (wintypes.BOOL, (TEXT_POINTER, HANDLE)),
    "CreateWindowExW": (HANDLE, (wintypes.DWORD, TEXT_POINTER, TEXT_POINTER, wintypes.DWORD, INT, INT, INT, INT, HANDLE, HANDLE, HANDLE, ctypes.c_void_p)),
    "DestroyWindow": (wintypes.BOOL, (HANDLE,)),
    "DefWindowProcW": (ctypes.c_ssize_t, (HANDLE, UINT, ctypes.c_size_t, ctypes.c_ssize_t)),
    "PostMessageW": (wintypes.BOOL, (HANDLE, UINT, ctypes.c_size_t, ctypes.c_ssize_t)),
    "PostQuitMessage": (None, (INT,)),
    "GetMessageW": (INT, (ctypes.POINTER(wintypes.MSG), HANDLE, UINT, UINT)),
    "DispatchMessageW": (ctypes.c_ssize_t, (ctypes.POINTER(wintypes.MSG),)),
    "UpdateWindow": (wintypes.BOOL, (HANDLE,)),
    "BeginPaint": (HANDLE, (HANDLE, ctypes.POINTER(PaintInfo))),
    "EndPaint": (wintypes.BOOL, (HANDLE, ctypes.POINTER(PaintInfo))),
    "GetDC": (HANDLE, (HANDLE,)),
    "ReleaseDC": (INT, (HANDLE, HANDLE)),
    "FillRect": (INT, (HANDLE, RECT_POINTER, HANDLE)),
    "FrameRect": (INT, (HANDLE, RECT_POINTER, HANDLE)),
    "DrawTextW": (INT, (HANDLE, TEXT_POINTER, INT, RECT_POINTER, UINT)),
    "DrawIconEx": (wintypes.BOOL, (HANDLE, INT, INT, HANDLE, INT, INT, UINT, HANDLE, UINT)),
    "DestroyIcon": (wintypes.BOOL, (HANDLE,)),
    "PrivateExtractIconsW": (UINT, (TEXT_POINTER, INT, INT, INT, ctypes.POINTER(HANDLE), ctypes.POINTER(UINT), UINT, UINT)),
})
gdi32 = library("gdi32", {
    "GetDeviceCaps": (INT, (HANDLE, INT)),
    "CreateSolidBrush": (HANDLE, (wintypes.DWORD,)),
    "CreateFontW": (HANDLE, (INT,) * 5 + (wintypes.DWORD,) * 8 + (TEXT_POINTER,)),
    "SelectObject": (HANDLE, (HANDLE, HANDLE)),
    "DeleteObject": (wintypes.BOOL, (HANDLE,)),
    "SetBkMode": (INT, (HANDLE, INT)),
    "SetTextColor": (wintypes.DWORD, (HANDLE, wintypes.DWORD)),
})
kernel32 = library("kernel32", {"GetModuleHandleW": (HANDLE, (TEXT_POINTER,))})


def screenScale():
    hdc = user32.GetDC(None)
    ret = gdi32.GetDeviceCaps(hdc, LOGPIXELSX) / STANDARD_DPI
    user32.ReleaseDC(None, hdc)
    return ret


def loadIcon(size):
    # Built, the icon is in Counter.exe itself; from source it's the installer's icon file.
    source = sys.executable if getattr(sys, "frozen", False) else str(ICON_FILE)
    icon = HANDLE()
    found = user32.PrivateExtractIconsW(source, 0, size, size, ctypes.byref(icon), None, 1, 0)
    ret = icon.value if found == 1 else None
    return ret


class Splash:
    def __init__(self, name, starting, position=None):
        self.name = name
        self.starting = starting
        self.position = position
        self.window = None
        self.closing = False
        self.lock = threading.Lock()
        self.shown = threading.Event()
        # Kept for the window's whole life: Windows calls it, and Python must not collect it.
        self.proc = WNDPROC(self._onMessage)
        self.thread = threading.Thread(target=self._run, name="Splash", daemon=True)

    def show(self):
        self.thread.start()
        self.shown.wait(SHOWN_SECONDS)

    def close(self):
        # From any thread, any number of times, and also before the window exists.
        with self.lock:
            self.closing = True
            if self.window is not None:
                user32.PostMessageW(self.window, WM_CLOSE, 0, 0)

    def _run(self):
        try:
            self._showUntilClosed()
        except Exception as e:
            logging.error(f"the splash window failed: {e!r}")
        finally:
            self.shown.set()

    def _showUntilClosed(self):
        # The same setting as pywebview makes. Windows fixes it at a program's first window, so without this Counter's own window would be blurred on a scaled screen.
        user32.SetProcessDPIAware()
        self.scale = screenScale()
        self.icon = loadIcon(self._scaled(ICON_SIZE))
        instance = kernel32.GetModuleHandleW(None)
        windowClass = WindowClass(proc=self.proc, instance=instance, cursor=user32.LoadCursorW(None, IDC_APPSTARTING), className=WINDOW_CLASS)
        if not user32.RegisterClassW(ctypes.byref(windowClass)):
            raise ctypes.WinError(ctypes.get_last_error())
        width, height = self._scaled(WIDTH), self._scaled(HEIGHT)
        left, top = self.position or ((user32.GetSystemMetrics(SM_CXSCREEN) - width) // 2, (user32.GetSystemMetrics(SM_CYSCREEN) - height) // 2)
        try:
            window = user32.CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, WINDOW_CLASS, self.name, WS_POPUP | WS_VISIBLE, left, top, width, height, None, None, instance, None)
            if not window:
                raise ctypes.WinError(ctypes.get_last_error())
            user32.UpdateWindow(window)
            with self.lock:
                self.window = window
                if self.closing:
                    user32.PostMessageW(window, WM_CLOSE, 0, 0)
            self.shown.set()
            message = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                user32.DispatchMessageW(ctypes.byref(message))
        finally:
            user32.UnregisterClassW(WINDOW_CLASS, instance)
            if self.icon is not None:
                user32.DestroyIcon(self.icon)

    def _onMessage(self, window, message, wParam, lParam):
        if message == WM_PAINT:
            info = PaintInfo()
            hdc = user32.BeginPaint(window, ctypes.byref(info))
            self._paint(hdc)
            user32.EndPaint(window, ctypes.byref(info))
            return 0
        if message in (WM_CLOSE, WM_LBUTTONDOWN):
            # A click puts it away too, so it's never in the user's way.
            with self.lock:
                self.window = None
            user32.DestroyWindow(window)
            return 0
        if message == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(window, message, wParam, lParam)

    def _scaled(self, length):
        ret = round(length * self.scale)
        return ret

    def _paint(self, hdc):
        whole = wintypes.RECT(0, 0, self._scaled(WIDTH), self._scaled(HEIGHT))
        for color, draw in [(BACKGROUND, user32.FillRect), (EDGE, user32.FrameRect)]:
            brush = gdi32.CreateSolidBrush(color)
            draw(hdc, ctypes.byref(whole), brush)
            gdi32.DeleteObject(brush)
        if self.icon is not None:
            size = self._scaled(ICON_SIZE)
            user32.DrawIconEx(hdc, self._scaled(MARGIN), self._scaled(MARGIN), self.icon, size, size, 0, None, DI_NORMAL)
        gdi32.SetBkMode(hdc, TRANSPARENT)
        self._text(hdc, self.name, NAME_BOX, NAME_HEIGHT, SEMIBOLD, TEXT)
        self._text(hdc, self.starting, STARTING_BOX, STARTING_HEIGHT, NORMAL, MUTED)

    def _text(self, hdc, text, box, height, weight, color):
        font = gdi32.CreateFontW(-self._scaled(height), 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, CLEARTYPE, 0, FONT)
        previous = gdi32.SelectObject(hdc, font)
        gdi32.SetTextColor(hdc, color)
        rect = wintypes.RECT(*map(self._scaled, box))
        user32.DrawTextW(hdc, text, -1, ctypes.byref(rect), DT_SINGLELINE | DT_NOPREFIX | DT_VCENTER)
        gdi32.SelectObject(hdc, previous)
        gdi32.DeleteObject(font)


current = None


def show():
    global current
    try:
        strings = ut.loadStrings()
        current = Splash(strings["app"]["name"], strings["messages"]["starting"])
        # If Counter stops while it loads, the splash must not cover the message saying so.
        atexit.register(close)
        current.show()
    except Exception as e:
        logging.error(f"the splash window couldn't be shown: {e!r}")


def close():
    # Safe when no splash was shown, as in the tests.
    if current is not None:
        current.close()
