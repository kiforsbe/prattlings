"""In front of all other windows, but behind the task bar: that one cuts off what reaches down to it."""
import ctypes
from ctypes import wintypes

TOPMOST, STAY = 0x8, 0x1 | 0x2 | 0x10  # style of windows on top; keep size and place, and do not take the keyboard
user32 = ctypes.WinDLL("user32")
user32.FindWindowExW.argtypes, user32.FindWindowExW.restype = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR], wintypes.HWND
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT]
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindow.argtypes, user32.GetWindow.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
user32.GetParent.argtypes, user32.GetParent.restype = [wintypes.HWND], wintypes.HWND


def outer(window):
    """The window that Windows knows, around the one of tkinter."""
    return user32.GetParent(window.winfo_id()) or window.winfo_id()


def is_on_top(handle):
    return bool(user32.GetWindowLongW(handle, -20) & TOPMOST)


def task_bars():
    """Those of all screens that are on top: while a game fills the screen they are not."""
    for kind in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        bar = None
        while bar := user32.FindWindowExW(None, bar, kind, None):
            if is_on_top(bar):
                yield bar


def is_before(one, other):
    """Whether `one` lies in front of `other`."""
    while other := user32.GetWindow(other, 3):  # the next one in front
        if other == one:
            return True
    return False


def come_forward(window):
    """In front of the others of its kind: of those on top, right behind the task bars; of the rest, first."""
    window.update_idletasks()
    handle, lowest = outer(window), None
    if is_on_top(handle):
        for bar in task_bars():
            if lowest is None or is_before(lowest, bar):
                lowest = bar
    if lowest:
        user32.SetWindowPos(handle, lowest, 0, 0, 0, 0, STAY)
    else:
        window.lift()
