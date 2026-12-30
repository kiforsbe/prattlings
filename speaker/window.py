"""Prints where the Claude app's window is: front, visible, background or minimized.

"visible": another window is in use, but at least half of Claude's can still be seen.
"""
import ctypes
from ctypes import wintypes

user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
user32.GetForegroundWindow.restype = wintypes.HWND
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
QUERY_LIMITED_INFORMATION = 0x1000
ROOT = 2
GRID = 12


def is_claude(window):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(pid))
    process = kernel32.OpenProcess(QUERY_LIMITED_INFORMATION, False, pid.value)
    if not process:
        return False
    try:
        path, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        found = kernel32.QueryFullProcessImageNameW(wintypes.HANDLE(process), 0, path, ctypes.byref(size))
        return bool(found) and path.value.lower().endswith("\\claude.exe")
    finally:
        kernel32.CloseHandle(process)


def seen_part(window):
    """How much of the window is uncovered and on a screen, from 0 to 1, by a grid of points."""
    box = wintypes.RECT()
    if not user32.GetWindowRect(wintypes.HWND(window), ctypes.byref(box)):
        return 0
    wide, high = box.right - box.left, box.bottom - box.top
    hits = 0
    for row in range(GRID):
        for column in range(GRID):
            x = box.left + int(wide * (column + 0.5) / GRID)
            y = box.top + int(high * (row + 0.5) / GRID)
            hits += user32.GetAncestor(user32.WindowFromPoint(wintypes.POINT(x, y)), ROOT) == window
    return hits / GRID**2


def state():
    front = user32.GetForegroundWindow()
    if front and is_claude(front):
        return "front"
    shown = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(window, _):
        if user32.IsWindowVisible(window) and user32.GetWindowTextLengthW(window) and is_claude(window):
            shown.append(0 if user32.IsIconic(window) else max(0.001, seen_part(window)))
        return True

    user32.EnumWindows(look, 0)
    best = max(shown, default=0)
    return "visible" if best >= 0.5 else "background" if best else "minimized"


if __name__ == "__main__":
    # Real pixels on every screen, whatever its scaling.
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    print(state())
