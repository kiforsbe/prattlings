"""Something an avatar pushes off the edge: it stands beside him, slides, tumbles down the screen and breaks."""
import ctypes
import time
import tkinter as tk

TURNS = 8  # pictures of each thing, turned one step further each
STANDS, SLIDES, FALLS = 0.35, 0.75, 2600  # seconds, seconds, pixels per second per second


def height_fallen(seconds):
    return FALLS * seconds * seconds / 2


class Thing:
    """`place` is the middle of its foot on the screen; `way` 1 pushes it to the right, -1 to the left."""

    def __init__(self, root, sheet, row, size, place, way, floor, backdrop, clear, on_slide, on_broken):
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        if not backdrop:
            self.window.attributes("-transparentcolor", clear)
        side = sheet.width() // TURNS
        self.side, self.size, self.way, self.floor = side * size, size, way, floor
        self.pictures = []
        for turn in range(TURNS):
            picture = tk.PhotoImage(width=self.side, height=self.side)
            root.tk.call(
                picture, "copy", sheet, "-from", turn * side, row * side, (turn + 1) * side, (row + 1) * side,
                "-to", 0, 0, "-zoom", size,
            )
            self.pictures.append(picture)
        self.label = tk.Label(self.window, image=self.pictures[0], bg=backdrop or clear, bd=0)
        self.label.pack()
        self.x, self.y = place[0] - self.side // 2, place[1] - self.side
        self.on_slide, self.on_broken, self.began = on_slide, on_broken, time.time()
        self.move(0, 0, 0)
        self.window.deiconify()
        self.window.attributes("-topmost", True)
        user32 = ctypes.windll.user32
        window = user32.GetParent(self.window.winfo_id()) or self.window.winfo_id()
        # Never takes the keyboard, is not in the task bar, and lets clicks through.
        user32.SetWindowLongW(window, -20, user32.GetWindowLongW(window, -20) | 0x08000000 | 0x80 | 0x20)

    def move(self, across, down, turn):
        self.label.configure(image=self.pictures[turn % TURNS])
        self.window.geometry("{}x{}{:+d}{:+d}".format(self.side, self.side, self.x + round(across), self.y + round(down)))

    def live(self, now):
        """Moves it on; False when it is gone."""
        age, edge = now - self.began - STANDS, 46 * self.size
        if age < 0:
            return True
        if self.on_slide:
            self.on_slide()
            self.on_slide = None
        if age < SLIDES:
            self.move(self.way * edge * age / SLIDES, 0, 0)
            return True
        fall = age - SLIDES
        down = height_fallen(fall) * self.size
        if self.y + down < self.floor:
            self.move(self.way * (edge + 90 * self.size * fall), down, self.way * int(fall / 0.07))
            return True
        self.window.destroy()
        self.on_broken()
        return False
