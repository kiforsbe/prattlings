"""The table that the person's avatar and the other one sit at: a small window in front of both."""
import ctypes
import tkinter as tk
from pathlib import Path

from pictures import Sheet
from window import come_forward, outer

PROPS, SCALE = Path(__file__).parent / "props", 2  # drawn twice as large as the smallest size


class Table:
    def __init__(self, root, backdrop, clear):
        self.root, self.shown, self.laid = root, None, None
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        if not backdrop:
            self.window.attributes("-transparentcolor", clear)
        self.canvas = tk.Canvas(self.window, bg=backdrop or clear, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.item = self.picture = None

    def show(self, name, middle, feet, size, gone, on_top):
        """Its middle and lower edge on the screen; `gone` sinks it, 1 is out of sight."""
        if self.laid != (name, size):
            sheet = Sheet(self.root, PROPS / f"{name}.png", SCALE)
            self.picture = sheet.part(0, 0, sheet.wide, sheet.high, size)
            self.laid, self.shown = (name, size), None
            self.canvas.delete("all")
            self.item = self.canvas.create_image(0, 0, image=self.picture, anchor="nw")
        wide, high = self.picture.width(), self.picture.height()
        wanted = round(middle - wide / 2), feet - high, round(gone ** 2 * high), on_top
        if wanted == self.shown:
            return
        is_new, self.shown = self.shown is None, wanted
        self.canvas.coords(self.item, 0, wanted[2])
        self.window.geometry("{}x{}+{}+{}".format(wide, high, *wanted[:2]))
        if is_new:
            self.window.deiconify()
            self.window.attributes("-topmost", on_top)
            # Never takes the keyboard, is not in the task bar, and lets clicks through.
            user32, handle = ctypes.windll.user32, outer(self.window)
            user32.SetWindowLongW(handle, -20, user32.GetWindowLongW(handle, -20) | 0x08000000 | 0x80 | 0x20)
            come_forward(self.window)

    def lift(self):
        """In front of the two again, after one of them came forward."""
        if self.shown:
            come_forward(self.window)

    def hide(self):
        if self.shown:
            self.shown = None
            self.window.withdraw()
