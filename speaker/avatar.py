"""A talking head on the desktop, shared by all sessions.

    python avatar.py <speech folder>            shows him, until he is switched off
    python avatar.py <speech folder> --start    starts that as a program of its own, and returns

What Claude is doing, and which avatar that session uses: avatar-state.json in the speech folder,
from the plugin. What is being said, and by which avatar: shared memory (stage.py). So the head
changes with the session that is talking. He leaves by himself when he is switched off
("doing": "gone"), hidden, or when no Claude program is running any more.
"""
import ctypes
import json
import math
import msvcrt
import os
import random
import subprocess
import sys
import textwrap
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path

import voices
from stage import Stage

CLEAR = "#ff00ff"  # this colour is see-through, and clicks go through it
PAPER, CLOUD, INK, EDGE = "#f8ecd0", "#e6f0f6", "#2a1712", "#2a1712"
COLUMNS, LINES, LINGER = 34, 4, 2.5
SLEEPY_AFTER, WORK_ENDS = 600, 1800
FORMAT = 1


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_avatar(folder):
    """The checked avatar.json of a folder; raises ValueError saying what is wrong."""
    folder = Path(folder)
    look = read_json(folder / "avatar.json")
    if not isinstance(look, dict):
        raise ValueError("avatar.json is missing or not JSON")
    if look.get("format") != FORMAT:
        raise ValueError(f"format must be {FORMAT}")
    image = (folder / str(look.get("image", ""))).resolve()
    if folder.resolve() not in image.parents or not image.is_file():
        raise ValueError("image must name a picture in the avatar's folder")
    cell = look.get("cell")
    if not (isinstance(cell, list) and len(cell) == 2 and all(isinstance(n, int) and 16 <= n <= 1024 for n in cell)):
        raise ValueError("cell must be [width, height] in pixels")
    poses = look.get("poses")
    if not isinstance(poses, dict) or "idle" not in poses:
        raise ValueError('poses must have at least "idle"')
    for name, pose in poses.items():
        rows = pose.get("rows") if isinstance(pose, dict) else None
        if not rows or not all(isinstance(row, int) and row >= 0 for row in rows):
            raise ValueError(f'pose "{name}" needs rows, like [0]')
    return {**look, "image": str(image)}


def motion(kind, age):
    """How far the whole figure is moved, in pixels: (across, down), `age` seconds into a pose."""
    if kind == "hop" and age < 0.45:
        return 0, -round(9 * math.sin(math.pi * age / 0.45))
    if kind == "cheer" and age < 1.2:
        return 0, -round(6 * abs(math.sin(math.pi * age / 0.4)))
    if kind == "shake" and age < 0.5:
        return round(3 * math.sin(age * 40)), 0
    if kind == "droop":
        return 0, round(5 * min(1, age / 0.6))
    if kind == "sway":
        return round(2 * math.sin(age * 2.2)), 0
    if kind == "nod" and age < 0.7:
        return 0, round(4 * abs(math.sin(math.pi * age / 0.35)))
    return 0, 0


def pose_for(now, poses, speech, state):
    """(name of the pose, since when). `speech`: (mood, start, end) of the latest sentence, or None."""
    if speech and now < speech[2] + LINGER:
        name, since = speech[0] or "idle", speech[1]
        return (name if name in poses else "idle"), since
    doing, since = (state or {}).get("doing", "idle"), float((state or {}).get("at", 0))
    if doing == "working" and now - since > WORK_ENDS:
        doing = "idle"
    if doing == "idle" and now - max(since, speech[2] if speech else 0) > SLEEPY_AFTER:
        doing = "asleep"
    return (doing if doing in poses else "idle"), since


def bubble_lines(text, letters_said):
    """(the last lines as far as they have been said, how many rows and columns the bubble needs)"""
    lines, said, count = textwrap.wrap(text, COLUMNS) or [""], [], 0
    for width in range(COLUMNS - 12, COLUMNS):  # even lines, rather than one word alone on the last
        closer = textwrap.wrap(text, width)
        if 1 < len(lines) == len(closer):
            lines = closer
            break
    for line in lines:
        if count >= letters_said:
            break
        said.append(line[:letters_said - count])
        count += len(line) + 1
    return said[-LINES:], min(LINES, len(lines)), max(map(len, lines))


def full_screen_program():
    """True while a game, film or presentation fills the screen: then he stays out of the way."""
    state = ctypes.c_int()
    return ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value in (2, 3, 4)


class ProcessEntry(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t),
        ("module", wintypes.DWORD), ("threads", wintypes.DWORD), ("parent", wintypes.DWORD), ("priority", wintypes.LONG),
        ("flags", wintypes.DWORD), ("name", wintypes.WCHAR * 260),
    ]


def claude_runs():
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snapshot = wintypes.HANDLE(kernel32.CreateToolhelp32Snapshot(2, 0))
    entry = ProcessEntry(size=ctypes.sizeof(ProcessEntry))
    try:
        more = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            if entry.name.lower() == "claude.exe":
                return True
            more = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
        return False
    finally:
        kernel32.CloseHandle(snapshot)


class Avatar:
    def __init__(self, home):
        self.home = Path(home)
        self.stage, self.seen = Stage(), 0
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.overrideredirect(True)
        backdrop = os.environ.get("SPOKEN_REPLIES_BACKDROP")  # only for taking test pictures
        if not backdrop:
            self.root.attributes("-transparentcolor", CLEAR)
        self.canvas = tk.Canvas(self.root, bg=backdrop or CLEAR, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        place = read_json(self.home / "avatar-place.json") or {}
        self.size = place.get("size") if place.get("size") in (1, 2) else max(1, round(self.root.winfo_fpixels("1i") / 144))
        self.place = place.get("x"), place.get("y")
        self.on_top, self.through, self.mirrored, self.hanging = (
            place.get(name, usual) is True for name, usual in (("on_top", True), ("through", False), ("mirrored", False), ("hanging", False))
        )
        self.reachable = True
        self.folder = self.look = self.speech = self.content = self.state = None
        self.drawn, self.checked, self.missed, self.hidden = None, {}, 0, True
        self.pose, self.pose_since, self.blink_at = None, 0, time.time() + 2
        self.grabbed, self.speaker, self.refused = None, None, set()
        self.shows, self.lingers = voices.show(self.home), 0
        self.canvas.bind("<Button-1>", self.grab)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Button-3>", self.menu)

    # --- pictures and place

    def wear(self, folder):
        look = load_avatar(folder)
        sheet = tk.PhotoImage(file=look["image"])
        width, height = look["cell"]
        self.columns = max(1, sheet.width() // width)
        rows = sheet.height() // height
        for name, pose in look["poses"].items():
            if max([*pose["rows"], *pose.get("blink", [])]) >= rows:
                raise ValueError(f'pose "{name}" uses a row the picture does not have')
        self.folder, self.look, self.sheet, self.cells, self.drawn = folder, look, sheet, {}, None
        self.settle()
        if not self.hidden:
            self.appear()

    def cell(self, row, column, part):
        """The part of a cell that breathes, or the still part below it."""
        key = row, column, part
        if key not in self.cells:
            width, height = self.look["cell"]
            still = min(height - 1, max(0, int(self.look.get("still", 0))))
            top, bottom = (0, height - still) if part == "upper" else (height - still, height)
            image = tk.PhotoImage(width=width * self.size, height=max(1, bottom - top) * self.size)
            if bottom > top:
                self.root.tk.call(
                    image, "copy", self.sheet, "-from", column * width, row * height + top, (column + 1) * width,
                    row * height + bottom, "-to", 0, 0, "-zoom", self.size,
                    "-subsample", -1 if self.mirrored else 1, -1 if self.hanging else 1,
                )
            self.cells[key] = image
        return self.cells[key]

    def settle(self):
        """Puts the window where he stands, with room for the bubble above him, or below at the top."""
        wide, high = (n * self.size for n in self.look["cell"])
        left, top = self.root.winfo_vrootx(), self.root.winfo_vrooty()
        user32 = ctypes.windll.user32
        left, top, across, down = (user32.GetSystemMetrics(n) for n in (76, 77, 78, 79))
        x, y = self.place
        if x is None or y is None:  # the lower right corner of the main screen, above the task bar
            x, y = self.root.winfo_screenwidth() - wide - 40, self.root.winfo_screenheight() - high - 60
        self.place = min(max(x, left), left + across - wide), min(max(y, top), top + down - high)
        self.font = ("Consolas", -14 * self.size, "bold")
        self.line = 18 * self.size
        self.letter = math.ceil(self.root.tk.call("font", "measure", self.font, "m" * 40) / 40)
        self.bubble_wide = COLUMNS * self.letter + 24 * self.size
        self.bubble_high = LINES * self.line + 50 * self.size
        room_above = self.place[1] - self.bubble_high >= top
        room_below = self.place[1] + high + self.bubble_high <= top + down
        self.above = (not room_below) if self.hanging else room_above
        self.on_left = self.place[0] + self.bubble_wide > left + across  # then it grows to the left
        self.margin = 12 * self.size  # room for hops
        shift = max(0, self.bubble_wide - wide) if self.on_left else 0
        self.x = shift + self.margin
        self.y = (self.bubble_high if self.above else 0) + self.margin
        window = max(self.bubble_wide, wide) + 2 * self.margin, self.bubble_high + high + 2 * self.margin
        self.root.geometry("{}x{}{:+d}{:+d}".format(*window, self.place[0] - self.x, self.place[1] - self.y))
        self.drawn = None

    def keep_place(self):
        (self.home / "avatar-place.json").write_text(json.dumps({
            "x": self.place[0], "y": self.place[1], "size": self.size, "on_top": self.on_top, "through": self.through,
            "mirrored": self.mirrored, "hanging": self.hanging,
        }))

    def grab(self, event):
        self.grabbed = event.x_root, event.y_root, *self.place, False

    def drag(self, event):
        if self.grabbed:
            x, y, from_x, from_y, moved = self.grabbed
            if moved or abs(event.x_root - x) + abs(event.y_root - y) > 5:
                self.grabbed = x, y, from_x, from_y, True
                self.place = from_x + event.x_root - x, from_y + event.y_root - y
                self.root.geometry("{:+d}{:+d}".format(self.place[0] - self.x, self.place[1] - self.y))

    def release(self, _):
        if self.grabbed and self.grabbed[4]:
            self.settle()
            self.keep_place()
        elif self.grabbed:
            self.stage.click()
        self.grabbed = None

    def menu(self, event):
        menu, corners = tk.Menu(self.root, tearoff=0), tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Stop talking", command=self.stage.click)
        menu.add_separator()
        for name, right, low in (("Top left", 0, 0), ("Top right", 1, 0), ("Bottom left", 0, 1), ("Bottom right", 1, 1)):
            corners.add_command(label=name, command=lambda right=right, low=low: self.go_to(right, low))
        menu.add_cascade(label="Move to", menu=corners)
        menu.add_command(label="Smaller" if self.size == 2 else "Larger", command=lambda: self.change("size", 3 - self.size))
        menu.add_cascade(label="Voice", menu=self.voice_menu())
        shows = tk.Menu(self.root, tearoff=0)
        self.show = tk.StringVar(self.root, voices.show(self.home))
        for label, value in (
            ("Voice and bubbles", "both"), ("Voice only", "voice"), ("Bubbles only", "bubbles"),
            ("Voice for answers, silent thoughts", "silent thoughts"),
        ):
            shows.add_radiobutton(label=label, variable=self.show, value=value, command=self.keep_show)
        menu.add_cascade(label="Show", menu=shows)
        self.ticks = {}
        for label, name in (
            ("Mirror", "mirrored"), ("Hang upside down", "hanging"), ("Always on top", "on_top"),
            ("Click through (hold Ctrl to reach him)", "through"),
        ):
            self.ticks[name] = tk.BooleanVar(self.root, getattr(self, name))
            menu.add_checkbutton(
                label=label, variable=self.ticks[name], command=lambda name=name: self.change(name, not getattr(self, name)),
            )
        menu.add_separator()
        menu.add_command(label="Hide", command=self.hide)
        menu.tk_popup(event.x_root, event.y_root)

    def voice_menu(self):
        own = self.look.get("voice", voices.BLEEP)
        named = lambda voice: "Bleep" if voice == voices.BLEEP else voice.partition("_")[2].capitalize()
        self.voice = tk.StringVar(self.root, voices.chosen(self.home, self.folder, ""))
        menu = tk.Menu(self.root, tearoff=0)

        def add(place, label, voice):
            place.add_radiobutton(label=label, variable=self.voice, value=voice, command=lambda: self.speak_as(voice))

        add(menu, f"His own ({named(own)})", "")
        if own != voices.BLEEP:
            add(menu, "Bleep", voices.BLEEP)
        for kind, names in voices.english_voices(self.home).items():
            group = tk.Menu(menu, tearoff=0)
            for name in names:
                add(group, named(name), name)
            menu.add_cascade(label=kind, menu=group)
        return menu

    def keep_show(self):
        (self.home / "avatar-show.json").write_text(json.dumps(self.show.get()))
        self.shows = self.show.get()

    def speak_as(self, voice):
        """Remembers the voice for this avatar, and lets him try it."""
        voices.choose(self.home, self.folder, voice)
        self.stage.click()
        line = {
            "cmd": "say", "text": "This is how I sound now.", "voice": self.look.get("voice", voices.BLEEP), "mood": "happy",
            "avatar": self.folder, "bleep": self.look.get("bleep"),
        }
        # A speech program for this one line; it leaves by itself two seconds later.
        self.trial = subprocess.Popen(
            [sys.executable, str(Path(__file__).with_name("speaker.py")), str(self.home), "2"], stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.trial.stdin.write(json.dumps(line).encode() + b"\n")
        self.trial.stdin.flush()

    def change(self, name, value):
        setattr(self, name, value)
        self.cells = {}
        if name == "hanging":  # from the upper edge of the screen, or back on his feet
            self.go_to(None, 0 if value else 1)
        else:
            self.settle()
            self.keep_place()
        self.dress()

    def go_to(self, right, low):
        """A corner of the screen he is on, above the task bar; `right` None keeps him where he is across."""
        x0, y0, x1, y1 = self.work_area()
        wide, high = (n * self.size for n in self.look["cell"])
        x = self.place[0] if right is None else x1 - wide - 20 if right else x0 + 20
        self.place = x, y1 - high if low else y0 + (0 if self.hanging else 20)
        self.settle()
        self.keep_place()

    def work_area(self):
        class Monitor(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("all", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD)]

        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.argtypes, user32.MonitorFromPoint.restype = [wintypes.POINT, wintypes.DWORD], wintypes.HANDLE
        middle = wintypes.POINT(*(int(at + n * self.size / 2) for at, n in zip(self.place, self.look["cell"])))
        monitor = Monitor(size=ctypes.sizeof(Monitor))
        user32.GetMonitorInfoW(wintypes.HANDLE(user32.MonitorFromPoint(middle, 2)), ctypes.byref(monitor))
        return monitor.work.left, monitor.work.top, monitor.work.right, monitor.work.bottom

    def hide(self):
        (self.home / "avatar-hidden.json").write_text("true")
        self.root.destroy()

    # --- life

    def due(self, what, every):
        now = time.time()
        if now - self.checked.get(what, 0) < every:
            return False
        self.checked[what] = now
        return True

    def tick(self):
        try:
            if not self.live():
                self.root.destroy()
                return
        except tk.TclError:
            return
        except Exception as error:  # a bad file must not freeze him on the screen
            log(self.home, f"avatar: {type(error).__name__}: {error}")
        self.root.after(33, self.tick)

    def live(self):
        now = time.time()
        if self.due("state", 0.2):
            self.state = read_json(self.home / "avatar-state.json") or self.state or {}
            if self.state.get("doing") == "gone" or read_json(self.home / "avatar-hidden.json"):
                return False
        if self.due("claude", 10):
            self.missed = 0 if claude_runs() else self.missed + 1
            if self.missed >= 3:
                return False
        if self.due("screen", 1):
            hidden = full_screen_program()
            if hidden != self.hidden:
                self.hidden = hidden
                self.root.withdraw() if hidden or not self.look else self.appear()
        if self.through and not self.hidden:
            if self.reachable != bool(ctypes.windll.user32.GetAsyncKeyState(0x11) & 0x8000):
                self.dress()
        news = self.stage.read(self.seen)
        if news:
            self.seen, content = news
            finished = self.speech and now >= self.speech[2] - 0.3
            if content or not finished:
                self.content = content
            else:
                self.lingers = now + 1.5  # time to read the last words
            if content:
                self.lingers = 0
                end = self.content["at"] + (self.content["letters"] or [0])[-1]
                is_thought = self.content.get("kind") == "thought"
                mood = self.content.get("mood") or ("working" if is_thought else None)
                self.speaker = self.content.get("avatar")
                same = self.speech and self.speech[0] == mood and now < self.speech[2] + LINGER
                self.speech = mood, self.speech[1] if same else self.content["at"], end
            elif self.speech and not finished:
                self.speech = *self.speech[:2], now  # cut off
        if self.lingers and now > self.lingers:
            self.content, self.lingers = None, 0
        speaking = self.content or (self.speech and now < self.speech[2] + LINGER)
        folder = (self.speaker if speaking else None) or self.state.get("folder")
        if folder and folder != self.folder and folder not in self.refused:
            try:
                self.wear(folder)
            except (ValueError, TypeError, tk.TclError) as error:
                self.refused.add(folder)
                log(self.home, f"avatar {Path(folder).name}: {error}")
        if self.look and not self.hidden:
            self.draw(now)
        return True

    def appear(self):
        self.root.deiconify()
        self.dress()

    def dress(self):
        """On top or not; never takes the keyboard; not in the task bar or Alt+Tab; clicks may go through him."""
        self.root.attributes("-topmost", self.on_top)
        user32 = ctypes.windll.user32
        window = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        style = user32.GetWindowLongW(window, -20) | 0x08000000 | 0x00000080
        self.reachable = not self.through or bool(user32.GetAsyncKeyState(0x11) & 0x8000)  # Ctrl
        user32.SetWindowLongW(window, -20, style & ~0x20 if self.reachable else style | 0x20)

    def draw(self, now):
        poses = self.look["poses"]
        name, since = pose_for(now, poses, self.speech, self.state)
        if (name, since) != self.pose:
            self.pose, self.pose_since = (name, since), now
        pose, age = poses[name], now - self.pose_since
        row = pose["rows"][int(age / float(pose.get("seconds", 0.6))) % len(pose["rows"])]
        if pose.get("blink") and now >= self.blink_at:
            row = pose["blink"][0]
            if now > self.blink_at + 0.13:
                self.blink_at = now + random.choice((0.25, 2, 3, 4, 5))
        said, talking = None, False
        if self.content:
            into = now - self.content["at"]
            talking = self.columns > 1 and any(a <= into < b for a, b in self.content["mouth"])
            said = sum(at <= into for at in self.content["letters"])
        breath = 1 if name != "asleep" and now % 3.4 < 1.5 or name == "asleep" and now % 5 < 2.4 else 0
        across, down = motion(pose.get("move"), age)
        text = bubble_lines(self.content["text"], said) if self.content and said and self.shows != "voice" else None
        frame = row, int(talking), breath, across, down, repr(text)
        if frame == self.drawn:
            return
        self.drawn = frame
        self.canvas.delete("all")
        still = int(self.look.get("still", 0)) * self.size
        way = -1 if self.hanging else 1  # upside down, up is down
        x, y = self.x + across * self.size, self.y + way * down * self.size
        high = self.look["cell"][1] * self.size
        lower, upper = (y, y + still) if self.hanging else (y + high - still, y)
        self.canvas.create_image(x, lower, image=self.cell(row, int(talking), "lower"), anchor="nw")
        self.canvas.create_image(x, upper + way * breath * 2 * self.size, image=self.cell(row, int(talking), "upper"), anchor="nw")
        if text:
            self.bubble(*text, self.content.get("kind") == "thought")

    def bubble(self, said, rows, columns, is_thought):
        """A bubble that fits its text, with a tail for words and small puffs for thoughts."""
        s, box, oval = self.size, self.canvas.create_rectangle, self.canvas.create_oval
        cell_wide, cell_high = self.look["cell"]
        head_x, head_y = self.look.get("head", [cell_wide // 2, 0])
        head_x = cell_wide - int(head_x) if self.mirrored else head_x
        # Upwards and downwards from him, where he ends: at his head, or at his feet.
        head_y, end = (0, cell_high - int(head_y)) if self.hanging else (head_y, cell_high)
        head_x, head_y = self.x + int(head_x) * s, self.y + int(head_y) * s
        wide = max(columns * self.letter + 24 * s, 60 * s)
        high = rows * self.line + 18 * s
        left = min(max(head_x - wide // 3, self.margin), self.margin + self.bubble_wide - wide)
        gap = (30 if is_thought else 10) * s
        top = max(2 * s, head_y - gap - high) if self.above else self.y + end * s + gap
        paper = CLOUD if is_thought else PAPER
        # Corners cut in steps of two pixels; a thought is rounder.
        cuts = (12, 8, 6, 4, 2, 2, 0) if is_thought else (4, 2, 0)
        for inset, colour in ((0, EDGE), (2 * s, paper)):
            a, b, c, d = left + inset, top + inset, left + wide - inset, top + high - inset
            for step, cut in enumerate(cuts):
                box(a + cut * s, b + 2 * step * s, c - cut * s, d - 2 * step * s, fill=colour, width=0)
        tip, way = (top + high, 1) if self.above else (top, -1)
        x = min(max(head_x, left + 20 * s), left + wide - 20 * s)
        if is_thought:
            for across, down, size in ((8, 7, 6), (3, 20, 3)):
                for r, colour in (((size + 2) * s, EDGE), (size * s, paper)):
                    oval(x + across * s - r, tip + way * down * s - r, x + across * s + r, tip + way * down * s + r, fill=colour, width=0)
        else:
            for step in range(4):
                half, y = (8 - 2 * step) * s, tip + way * (2 * step - 2) * s
                box(x - half - 2 * s, y, x + half + 2 * s, y + way * 2 * s, fill=EDGE, width=0)
                box(x - half, y, x + half, y + way * 2 * s, fill=paper, width=0)
        for i, line in enumerate(said):
            self.canvas.create_text(left + 12 * s, top + 9 * s + i * self.line, text=line, anchor="nw", fill=INK, font=self.font)

    def run(self):
        self.tick()
        self.root.mainloop()


def log(home, text):
    with open(Path(home) / "speech.log", "a", encoding="utf8") as file:
        file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")


def main():
    home = Path(sys.argv[1])
    if "--start" in sys.argv:
        command = [sys.executable, __file__, str(home)]
        quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True}
        # A hidden console, not none at all: the pythonw.exe of uv starts python.exe, which would open its own.
        alone = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        try:
            subprocess.Popen(command, creationflags=alone | subprocess.CREATE_BREAKAWAY_FROM_JOB, **quiet)
        except OSError:  # not allowed to leave the job of the app that started us
            subprocess.Popen(command, creationflags=alone, **quiet)
        return
    lock = open(home / "avatar.lock", "a+b")
    try:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        return  # he is there already
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    try:
        Avatar(home).run()
    except Exception as error:
        log(home, f"avatar: {type(error).__name__}: {error}")
        raise


if __name__ == "__main__":
    main()
