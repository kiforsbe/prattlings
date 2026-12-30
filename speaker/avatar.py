"""The talking heads on the desktop: one for each session that has an avatar.

    python avatar.py <speech folder>            shows them, until none is left
    python avatar.py <speech folder> --start    starts that as a program of its own, and returns

What Claude is doing in a session, and which avatar it uses: avatar-now-<session>.json in the
speech folder, from the plugin. What is being said, and in which session: shared memory
(stage.py). The heads stand in one stack, with whoever speaks in front, or each in a place of his
own. A head leaves when his session switches him off ("doing": "gone") or ends. A click stops the
talking; when nobody talks it is a poke, and he answers with the next of his "pokes".
"""
import ctypes
import json
import math
import msvcrt
import os
import random
import re
import subprocess
import sys
import textwrap
import time
import tkinter as tk
import wave
import winsound
from ctypes import wintypes
from pathlib import Path

import voices
from stage import Stage
from thing import TURNS, Thing

CLEAR = "#ff00ff"  # this colour is see-through, and clicks go through it
PAPER, CLOUD, INK, EDGE = "#f8ecd0", "#e6f0f6", "#2a1712", "#2a1712"
COLUMNS, LINES, LINGER = 34, 4, 2.5
SLEEPY_AFTER = 600
# Seconds he believes the plugin that something goes on, without hearing it again.
BUSY = {"working": 7200, "background": 7200, "curious": 1800}
HIDE_AFTER = 15  # minutes without anything happening until he goes, unless the settings say otherwise
LEAVES = {"sink": 0.9, "fly": 1.7, "stroll": 2.8, "bounce": 2.2}  # how he can go, and come, and how many seconds that takes
STEP, SHOWN = 46, 5  # how far each head in a stack looks out behind the one before him, and how many do
USUAL = {"x": None, "y": None, "size": None, "on_top": True, "through": False, "mirrored": False, "hanging": False}
FORMAT = 1
FORGETS, SQUIRMS, SHOW_LASTS = 9, 0.7, 2.6  # seconds: pokes are forgiven, he squirms, a special reaction goes on
POKES = [[{"say": "Hey!", "mood": "surprised"}, {"say": "Hee hee!", "mood": "happy"}, {"say": "Whoa!", "mood": "surprised", "show": "tumble"}]]
# What flies off him in a special reaction: small pictures, their colours, and whether they rise or fall.
BITS = {
    "hearts": ((".#.#.", "#####", "#####", ".###.", "..#.."), ("#e0526a", "#f08a9a"), -1),
    "stars": (("..#..", ".###.", "#####", ".###.", "..#.."), ("#f6c945", "#fbe59a"), -1),
    "sparks": (("..#..", "..#..", "##.##", "..#..", "..#.."), ("#ffe14a", "#ffffff", "#7fe3ff"), 1),
    "feathers": (("....##", "..####", ".####.", "####..", ".##...", "#....."), ("#fff4dc", "#f0a35c", "#ffd9a0"), 1),
}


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
    pokes = look.get("pokes") or POKES
    if not isinstance(pokes, list) or not all(
        isinstance(lines, list) and lines and all(isinstance(line, dict) and isinstance(line.get("say"), str) for line in lines)
        for lines in pokes
    ):
        raise ValueError('pokes must be a list of rounds, like [[{"say": "Hey!", "mood": "surprised"}]]')
    lines = look.get("lines") if isinstance(look.get("lines"), dict) else {}
    lines = {
        when: [line for line in some if isinstance(line, dict) and isinstance(line.get("say"), str)]
        for when, some in lines.items() if isinstance(some, list)
    }
    leaves = look.get("leaves") if isinstance(look.get("leaves"), dict) else {}
    leaves = {**leaves, "by": leaves.get("by") if leaves.get("by") in LEAVES else "sink"}
    return {**look, "image": str(image), "pokes": pokes, "lines": lines, "leaves": leaves}


def next_poke(poked, now, pokes, pick=random.choice):
    """(round, line, when) for a poke after the one before; None while a special reaction goes on.

    A round is one temper, ticklish or grumpy say, never the same twice in a row.
    """
    if poked:
        temper, line, at = poked
        lines = pokes[temper]
        if lines[line].get("show") and now - at < SHOW_LASTS:
            return None
        if line + 1 < len(lines) and now - at < FORGETS:
            return temper, line + 1, now
    others = [index for index in range(len(pokes)) if len(pokes) == 1 or not poked or index != poked[0]]
    return pick(others), 0, now


def sound_file(folder, name):
    """The avatar's own <name>.wav, or the one that comes with the plugin; None when there is neither."""
    if isinstance(name, str) and re.fullmatch(r"[\w-]+", name):
        for place in (Path(folder), Path(__file__).parent / "sounds"):
            if (place / f"{name}.wav").is_file():
                return place / f"{name}.wav"
    return None


def play(path):
    """Starts a sound and returns how long it lasts, in seconds; None is silence."""
    if not path:
        return 0
    try:
        with wave.open(str(path)) as file:
            seconds = file.getnframes() / file.getframerate()
        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return seconds
    except (OSError, EOFError, wave.Error, RuntimeError, ZeroDivisionError):
        return 0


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


def way_out(by, gone, out):
    """How far from his place he is, (across, down), when he is `gone` from 0 to 1 and the edge is `out` away."""
    if by == "fly":
        return round(out * gone ** 1.6), round(-230 * gone - 13 * math.sin(gone * math.pi * 10))
    if by == "stroll":
        return round(out * gone), -round(3 * abs(math.sin(gone * math.pi * 12)))
    if by == "bounce":
        return round(out * gone), -round(48 * abs(math.sin(gone * math.pi * 6)))
    return 0, 0


def minutes_until_hidden(state):
    """0 is never."""
    minutes = (state or {}).get("hideAfter", HIDE_AFTER)
    return minutes if isinstance(minutes, (int, float)) and minutes >= 0 else HIDE_AFTER


def should_hide(now, state, active):
    """Whether nothing happened in his session for so long that he goes. `active`: when he last spoke or was touched."""
    doing, since = (state or {}).get("doing", "idle"), float((state or {}).get("at", 0))
    if now - since < BUSY.get(doing, 0):
        return False
    minutes = minutes_until_hidden(state)
    return minutes > 0 and now - max(since, active) > minutes * 60


def pose_for(now, poses, speech, state):
    """(name of the pose, since when). `speech`: (mood, start, end) of the latest sentence, or None."""
    if speech and now < speech[2] + LINGER:
        name, since = speech[0] or "idle", speech[1]
        return (name if name in poses else "idle"), since
    doing, since = (state or {}).get("doing", "idle"), float((state or {}).get("at", 0))
    if doing in BUSY and now - since > BUSY[doing] or doing in ("hello", "worried") and now - since > 60:
        doing = "idle"
    hides = minutes_until_hidden(state) * 60
    if doing == "idle" and now - max(since, speech[2] if speech else 0) > min(SLEEPY_AFTER, hides / 3 or SLEEPY_AFTER):
        doing = "asleep"
    if doing == "background":  # Claude is done talking, but something it started still runs
        doing = "working"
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


def process_lives(pid):
    process = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
    if not process:
        return False
    code = wintypes.DWORD()
    ctypes.windll.kernel32.GetExitCodeProcess(wintypes.HANDLE(process), ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(wintypes.HANDLE(process))
    return code.value == 259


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


def checked_spot(found, usual):
    """A place with its options, from what a file holds."""
    spot = {**usual, **{k: v for k, v in (found if isinstance(found, dict) else {}).items() if k in USUAL}}
    for name in ("x", "y"):
        spot[name] = spot[name] if isinstance(spot[name], int) else None
    spot["size"] = spot["size"] if spot["size"] in (1, 2) else usual["size"]
    return spot


class Crowd:
    """All heads together: who is there, who is in front, and where they stand."""

    def __init__(self, home):
        self.home, self.stage, self.seen = Path(home), Stage(), 0
        self.root = tk.Tk()
        self.root.withdraw()
        self.heads, self.order = {}, []  # by session; the order begins with the one in front
        self.checked, self.missed, self.hidden, self.lonely = {}, 0, True, time.time()
        self.talker = None
        voices.forget_old(self.home)
        self.saying = self.speaker = None  # what anybody says, and a speech program for what heads say themselves
        found = read_json(self.home / "avatar-place.json") or {}
        usual = {**USUAL, "size": max(1, round(self.root.winfo_fpixels("1i") / 144))}
        self.stacked = found.get("stacked") is not False
        self.stack = checked_spot(found.get("stack") or found, usual)  # before there were stacks it was all one place
        own = found.get("own")
        self.own = {key: checked_spot(spot, usual) for key, spot in own.items()} if isinstance(own, dict) else {}

    # --- places

    def spot(self, head):
        if self.stacked:
            return self.stack
        if head.session not in self.own:  # a new one stands beside the others
            row = sum(other.session in self.own for other in self.heads.values())
            side = self.side(self.stack, head)
            wide = head.look["cell"][0] * self.stack["size"] if head.look else 240
            spot = {**self.stack}
            if spot["x"] is not None:
                spot["x"] += side * row * (wide - 10)
            self.own[head.session] = spot
        return self.own[head.session]

    def side(self, spot, head):
        """-1 when a row of heads should grow to the left, because he stands on the right half."""
        if spot["x"] is None:
            return -1
        x0, _, x1, _ = head.work_area(spot)
        return -1 if spot["x"] + head.look["cell"][0] * spot["size"] / 2 > (x0 + x1) / 2 else 1

    def together(self, head):
        """The heads that share his place."""
        return [h for h in self.heads.values() if h.look] if self.stacked else [head]

    def rank(self, head):
        """How far back in the stack he stands; those who sleep out of sight take no place."""
        return [s for s in self.order if s == head.session or not self.heads[s].away].index(head.session)

    def arrange(self, heads=None):
        """Puts them where they belong, those in front last so that they cover the others."""
        for session in reversed(self.order):
            head = self.heads.get(session)
            if head and head.look and not head.away and (heads is None or head in heads):
                head.settle()
                if not self.hidden:
                    head.appear()

    def to_front(self, head):
        if self.order[0] != head.session:
            self.order.remove(head.session)
            self.order.insert(0, head.session)
            if self.stacked:
                self.arrange()
            else:
                head.window.lift()

    def restack(self, stacked):
        if not stacked:
            front = self.heads[self.order[0]]
            if front.look:
                front.settle()  # so that the stack has a real place to spread out from
            for session in self.order:
                self.own.pop(session, None)
        self.stacked = stacked
        for head in self.heads.values():
            head.cells = {}
            if head.look:
                self.spot(head)
        self.arrange()
        self.keep()

    def keep(self):
        own = dict(list(self.own.items())[-100:])
        (self.home / "avatar-place.json").write_text(json.dumps({"stacked": self.stacked, "stack": self.stack, "own": own}))

    # --- life

    def due(self, what, every):
        now = time.time()
        if now - self.checked.get(what, 0) < every:
            return False
        self.checked[what] = now
        return True

    def tick(self):
        try:
            if not self.live(time.time()):
                self.root.destroy()
                return
        except Exception as error:  # a bad file must not freeze them on the screen
            log(self.home, f"avatar: {type(error).__name__}: {error}")
        self.root.after(33, self.tick)

    def live(self, now):
        if self.due("states", 0.2):
            if read_json(self.home / "avatar-hidden.json") is True:
                return False
            self.gather(now)
        if self.due("claude", 10):
            self.missed = 0 if claude_runs() else self.missed + 1
            if self.missed >= 3:
                return False
        if self.heads:
            self.lonely = now
        elif now - self.lonely > 5:
            return False
        if self.due("screen", 1):
            hidden = full_screen_program()
            if hidden != self.hidden:
                self.hidden = hidden
                if hidden:
                    for head in self.heads.values():
                        head.window.withdraw()
                else:
                    self.arrange()
        news = self.stage.read(self.seen)
        if news:
            self.seen, content = news
            self.saying = content
            if content:
                self.talker = self.who_says(content)
            if self.talker:
                self.talker.hear(content, now)
                if content:
                    self.to_front(self.talker)
        for head in list(self.heads.values()):
            head.live(now)
        return True

    def gather(self, now):
        found = {}
        for path in self.home.glob("avatar-now-*.json"):
            state = read_json(path)
            if not isinstance(state, dict):
                continue  # half written: the next look gets it
            gone = state.get("doing") == "gone" or not state.get("folder")
            if not gone and state.get("pid") and self.due(path.name, 10):
                gone = not process_lives(state["pid"])
            if gone:
                path.unlink(missing_ok=True)
            else:
                found[path.stem.removeprefix("avatar-now-")] = state
        for session in [s for s in self.heads if s not in found]:
            self.heads.pop(session).leave()
            self.order.remove(session)
            if self.talker and self.talker.session == session:
                self.talker = None
            self.arrange()
        for session, state in found.items():
            if session not in self.heads:
                self.heads[session] = Head(self, session)
                self.order.append(session)
            head = self.heads[session]
            head.state = state
            if head.folder != state["folder"] and state["folder"] not in head.refused:
                try:
                    head.wear(state["folder"])
                    self.arrange()
                except (ValueError, TypeError, tk.TclError) as error:
                    head.refused.add(state["folder"])
                    log(self.home, f"avatar {Path(state['folder']).name}: {error}")

    def who_says(self, content):
        head = self.heads.get(content.get("session"))
        if not head:
            head = next((h for h in self.heads.values() if h.folder == content.get("avatar")), None)
        return head if head and head.look else None

    def is_talking(self, now):
        """Whether Claude is being heard; what a poked head says does not count."""
        said = self.saying
        return bool(said and said.get("kind") != "poke" and now < said["at"] + (said["letters"] or [0])[-1] + 0.3)

    def speak(self, line):
        """Says a line of a head's own, in place of the one before. The program leaves after a while of silence."""
        data = b'{"cmd": "stop"}\n' + json.dumps(line).encode() + b"\n"
        for _ in range(2):
            if not self.speaker or self.speaker.poll() is not None:
                self.speaker = subprocess.Popen(
                    [sys.executable, str(Path(__file__).with_name("speaker.py")), str(self.home), "15"], stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
                )
            try:
                self.speaker.stdin.write(data)
                self.speaker.stdin.flush()
                return
            except OSError:  # it was just leaving
                self.speaker = None

    play = staticmethod(play)

    def hide(self):
        (self.home / "avatar-hidden.json").write_text("true")

    def run(self):
        self.tick()
        self.root.mainloop()


class Head:
    def __init__(self, crowd, session):
        self.crowd, self.session, self.home, self.stage = crowd, session, crowd.home, crowd.stage
        self.window = self.root = tk.Toplevel(crowd.root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        backdrop = os.environ.get("SPOKEN_REPLIES_BACKDROP")  # only for taking test pictures
        if not backdrop:
            self.window.attributes("-transparentcolor", CLEAR)
        self.canvas = tk.Canvas(self.window, bg=backdrop or CLEAR, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.reachable, self.refused, self.cells = True, set(), {}
        self.folder = self.look = self.speech = self.content = self.state = self.drawn = self.grabbed = None
        self.pose, self.pose_since, self.blink_at, self.lingers = None, 0, time.time() + random.uniform(1, 4), 0
        self.shows = voices.show(self.home, session)
        self.poked = self.later = None  # (round, line, when), and the words still to come
        self.recent, self.lifted_at, self.things, self.thing = {}, 0, None, None
        # gone: 1 is out of sight, as he is at first, so that he makes an entrance; 0 is in his place.
        self.gone, self.goes, self.out, self.shift = 1, False, 0, (0, 0)
        self.away, self.dismissed, self.touched, self.lived = False, None, time.time(), time.time()
        self.breath_from = random.uniform(0, 3)  # so that a stack does not breathe in step
        self.canvas.bind("<Button-1>", self.grab)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Button-3>", self.menu)

    spot = property(lambda self: self.crowd.spot(self))
    size, on_top, through, mirrored, hanging = (
        property(lambda self, name=name: self.spot[name]) for name in ("size", "on_top", "through", "mirrored", "hanging")
    )

    def leave(self):
        if self.later:
            self.window.after_cancel(self.later)
        if self.thing:
            self.thing.window.destroy()
        self.window.destroy()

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
        things = Path(folder) / str(look.get("things", ""))
        self.things = tk.PhotoImage(file=str(things)) if things.suffix == ".png" and things.is_file() else None
        self.folder, self.look, self.sheet, self.cells, self.drawn, self.poked, self.recent = folder, look, sheet, {}, None, None, {}
        self.gone = 1

    def cell(self, row, column, part, hanging, mirrored):
        """The part of a cell that breathes, or the still part below it."""
        key = row, column, part, hanging, mirrored
        if key not in self.cells:
            width, height = self.look["cell"]
            still = min(height - 1, max(0, int(self.look.get("still", 0))))
            top, bottom = (0, height - still) if part == "upper" else (height - still, height)
            image = tk.PhotoImage(width=width * self.size, height=max(1, bottom - top) * self.size)
            if bottom > top:
                self.root.tk.call(
                    image, "copy", self.sheet, "-from", column * width, row * height + top, (column + 1) * width,
                    row * height + bottom, "-to", 0, 0, "-zoom", self.size,
                    "-subsample", -1 if mirrored else 1, -1 if hanging else 1,
                )
            self.cells[key] = image
        return self.cells[key]

    def settle(self):
        """Puts the window where he stands, with room for the bubble above him, or below at the top."""
        wide, high = (n * self.size for n in self.look["cell"])
        user32 = ctypes.windll.user32
        left, top, across, down = (user32.GetSystemMetrics(n) for n in (76, 77, 78, 79))
        spot = self.spot
        x, y = spot["x"], spot["y"]
        if x is None or y is None:  # the lower right corner of the main screen, above the task bar
            x, y = self.root.winfo_screenwidth() - wide - 40, self.root.winfo_screenheight() - high - 60
        spot["x"], spot["y"] = min(max(x, left), left + across - wide), min(max(y, top), top + down - high)
        # Those behind the first in a stack look out from behind him, towards the middle of the screen.
        rank = min(self.crowd.rank(self), SHOWN) if self.crowd.stacked else 0
        self.place = (
            spot["x"] + self.crowd.side(spot, self) * rank * STEP * self.size,
            spot["y"] + (1 if self.hanging else -1) * rank * 6 * self.size,
        )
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
        self.out = self.way_to_edge(wide)
        self.root.geometry("{}x{}".format(*window))
        self.put()
        self.drawn = None

    def way_to_edge(self, wide):
        """How far he must go to be off the screen, to the nearer side with no other screen behind it; 0 without one."""
        x0, _, x1, _ = self.work_area({**self.spot, "x": self.place[0], "y": self.place[1]})
        user32 = ctypes.windll.user32
        left, across = user32.GetSystemMetrics(76), user32.GetSystemMetrics(78)
        ways = [x0 - self.place[0] - wide - self.margin] if x0 - left < 200 else []
        ways += [x1 - self.place[0] + self.margin] if left + across - x1 < 200 else []
        return min(ways, key=abs) if ways else 0

    def leaves_by(self):
        return self.look["leaves"]["by"] if self.out else "sink"

    def put(self):
        """The window where he stands, or as far from there as he has gone."""
        across, down = way_out(self.leaves_by(), self.gone, self.out)
        self.shift = across, down * self.size
        self.root.geometry("{:+d}{:+d}".format(self.place[0] - self.x + self.shift[0], self.place[1] - self.y + self.shift[1]))

    def grab(self, event):
        self.grabbed = event.x_root, event.y_root, self.spot["x"], self.spot["y"], False
        self.may_move = bool(event.state & 0x4)  # Ctrl, so that a poke never shifts him

    def drag(self, event):
        if self.grabbed and self.may_move:
            x, y, from_x, from_y, moved = self.grabbed
            if moved or abs(event.x_root - x) + abs(event.y_root - y) > 5:
                now = time.time()
                if not moved and now - self.lifted_at > FORGETS and self.remark("lifted", now):
                    self.lifted_at = now
                self.grabbed = x, y, from_x, from_y, True
                across, down = from_x + event.x_root - x - self.spot["x"], from_y + event.y_root - y - self.spot["y"]
                self.spot["x"] += across
                self.spot["y"] += down
                for head in self.crowd.together(self):
                    head.place = head.place[0] + across, head.place[1] + down
                    head.put()

    def release(self, _):
        if self.grabbed and self.grabbed[4]:
            self.crowd.arrange(self.crowd.together(self))
            self.crowd.keep()
        elif self.grabbed and self.crowd.is_talking(time.time()):
            self.stage.click()
        elif self.grabbed:
            self.poke(time.time())
        self.grabbed = None

    def poke(self, now):
        """He feels it at once, with a sound; then come the words."""
        self.dismissed, self.touched = None, now
        if self.pose and self.pose[0] == "asleep" and self.remark("woken", now):
            return
        poked = next_poke(self.poked, now, self.look["pokes"], lambda rounds: self.pick("poke", rounds))
        if poked:
            self.poked = poked
            self.utter(self.look["pokes"][poked[0]][poked[1]], now)

    def remark(self, when, now, usual=None):
        """One of his own lines for this occasion, unless Claude is talking. Returns whether he had one."""
        lines = self.look["lines"].get(when) or usual
        if not lines or self.crowd.is_talking(now):
            return False
        self.utter(lines[self.pick(when, range(len(lines)))], now)
        return True

    def pick(self, what, choices):
        """One by chance, but none of those that came up lately."""
        choices, recent = list(choices), self.recent.setdefault(what, [])
        chosen = random.choice([choice for choice in choices if choice not in recent] or choices)
        recent.append(chosen)
        del recent[:-max(1, len(choices) * 2 // 3)]
        return chosen

    def utter(self, line, now):
        mood = line.get("mood", "surprised")
        self.content, self.speech = None, (mood, now, now + 1)
        self.crowd.to_front(self)
        words = {**self.line_of_his(line["say"][:200], mood), "kind": "poke"}
        silent = self.shows == "bubbles"
        if self.later:
            self.root.after_cancel(self.later)
            self.later = None
        if line.get("show") == "knock" and self.things and not self.thing:
            self.knock(words, silent, line.get("push", "curious"))
            return
        sound = 0 if silent else self.crowd.play(sound_file(self.folder, line.get("sound")))
        # The words come when the sound is over; a long one goes on under them.
        self.later = self.root.after(int(1000 * min(sound, 1.0)), lambda: self.crowd.speak(words))

    def knock(self, words, silent, face):
        """Pushes something off the edge, looks after it, and only then says something."""
        noise = lambda name: 0 if silent else self.crowd.play(sound_file(self.folder, name))
        side = self.things.width() // TURNS
        wide, high = (n * self.size for n in self.look["cell"])
        way = -1 if self.mirrored else 1
        now = time.time()
        self.speech = face, now, now + 3

        def broken():
            noise("smash")
            self.thing = None
            self.later = self.root.after(650, lambda: self.crowd.speak(words))

        self.thing = Thing(
            self.crowd.root, self.things, self.pick("thing", range(self.things.height() // side)), self.size,
            (self.place[0] + wide // 2 + way * (wide // 2 - 6 * self.size), self.place[1] + high), way,
            sum(ctypes.windll.user32.GetSystemMetrics(n) for n in (77, 79)),
            os.environ.get("SPOKEN_REPLIES_BACKDROP"), CLEAR, lambda: noise("scrape"), broken,
        )

    def line_of_his(self, text, mood):
        return {
            "cmd": "say", "text": text, "voice": self.look.get("voice", voices.BLEEP), "mood": mood,
            "avatar": self.folder, "session": self.session, "bleep": self.look.get("bleep"),
        }

    def menu(self, event):
        menu, corners = tk.Menu(self.root, tearoff=0), tk.Menu(self.root, tearoff=0)
        label = str((self.state or {}).get("label") or "")[:40]
        menu.add_command(label=" · ".join(filter(None, (self.look["name"], label))), state="disabled")
        menu.add_separator()
        menu.add_command(label="Stop talking", command=self.stage.click)
        menu.add_command(label="Send to sleep", command=self.dismiss)
        self.stacked = tk.BooleanVar(self.root, self.crowd.stacked)
        menu.add_checkbutton(
            label="Stack the avatars", variable=self.stacked, command=lambda: self.crowd.restack(not self.crowd.stacked),
        )
        menu.add_separator()
        for name, right, low in (("Top left", 0, 0), ("Top right", 1, 0), ("Bottom left", 0, 1), ("Bottom right", 1, 1)):
            corners.add_command(label=name, command=lambda right=right, low=low: self.go_to(right, low))
        corners.add_separator()
        corners.add_command(label="Or hold Ctrl and drag", state="disabled")
        menu.add_cascade(label="Move to", menu=corners)
        menu.add_command(label="Smaller" if self.size == 2 else "Larger", command=lambda: self.change("size", 3 - self.size))
        menu.add_cascade(label="Voice", menu=self.voice_menu())
        shows = tk.Menu(self.root, tearoff=0)
        self.show = tk.StringVar(self.root, voices.show(self.home, self.session))
        for label, value in (
            ("Voice and bubbles", "both"), ("Voice only", "voice"), ("Bubbles only", "bubbles"),
            ("Voice for answers, silent thoughts", "silent thoughts"),
        ):
            shows.add_radiobutton(label=label, variable=self.show, value=value, command=self.keep_show)
        menu.add_cascade(label="Show", menu=shows)
        self.ticks = {}
        for label, name in (
            ("Mirror", "mirrored"), ("Hang upside down", "hanging"), ("Always on top", "on_top"),
            ("Click through (Ctrl reaches him)", "through"),
        ):
            self.ticks[name] = tk.BooleanVar(self.root, getattr(self, name))
            menu.add_checkbutton(
                label=label, variable=self.ticks[name], command=lambda name=name: self.change(name, not getattr(self, name)),
            )
        menu.add_separator()
        usual = self.home / "avatar-usual.json"
        self.is_usual = tk.BooleanVar(self.root, read_json(usual) == Path(self.folder).name)
        menu.add_checkbutton(
            label="Make him the default", variable=self.is_usual,
            command=lambda: usual.write_text(json.dumps(Path(self.folder).name if self.is_usual.get() else "none")),
        )
        menu.add_command(label="Hide all avatars", command=self.crowd.hide)
        menu.tk_popup(event.x_root, event.y_root)

    def voice_menu(self):
        """First the two of his own, his mumbling and a human one, then all others."""
        own, human = self.look.get("voice", voices.BLEEP), self.look.get("human")
        mumble = str(self.look.get("mumble") or "Mumbling")[:30]
        named = lambda voice: mumble if voice == voices.BLEEP else voice.partition("_")[2].capitalize()
        self.voice = tk.StringVar(self.root, voices.chosen(self.home, self.folder, "", self.session))
        menu = tk.Menu(self.root, tearoff=0)

        def add(place, label, voice):
            place.add_radiobutton(label=label, variable=self.voice, value=voice, command=lambda: self.speak_as(voice))

        add(menu, named(own), "")
        if own != voices.BLEEP:
            add(menu, mumble, voices.BLEEP)
        if isinstance(human, str) and voices.VOICE.fullmatch(human) and human != own:
            add(menu, f"Human ({named(human)})", human)
        menu.add_separator()
        others = tk.Menu(menu, tearoff=0)
        for kind, names in voices.english_voices(self.home).items():
            group = tk.Menu(others, tearoff=0)
            for name in names:
                add(group, named(name), name)
            others.add_cascade(label=kind, menu=group)
        menu.add_cascade(label="Other voices", menu=others)
        return menu

    def keep_show(self):
        voices.choose_show(self.home, self.show.get(), self.session)
        self.shows = self.show.get()

    def speak_as(self, voice):
        """Remembers the voice for this avatar in this session, and lets him try it."""
        voices.choose(self.home, self.folder, voice, self.session)
        self.stage.click()
        self.crowd.saying = None
        self.remark("voice", time.time(), [{"say": "This is how I sound now.", "mood": "happy"}])

    def change(self, name, value):
        self.spot[name] = value
        for head in self.crowd.together(self):
            head.cells = {}
        if name == "hanging":  # from the upper edge of the screen, or back on his feet
            self.go_to(None, 0 if value else 1)
            if value:
                self.remark("hanging", time.time())
        else:
            self.crowd.arrange(self.crowd.together(self))
            self.crowd.keep()

    def go_to(self, right, low):
        """A corner of the screen he is on, above the task bar; `right` None keeps him where he is across."""
        x0, y0, x1, y1 = self.work_area(self.spot)
        wide, high = (n * self.size for n in self.look["cell"])
        if right is not None:
            self.spot["x"] = x1 - wide - 20 if right else x0 + 20
        self.spot["y"] = y1 - high if low else y0 + (0 if self.hanging else 20)
        self.crowd.arrange(self.crowd.together(self))
        self.crowd.keep()

    def work_area(self, spot):
        class Monitor(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("all", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD)]

        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.argtypes, user32.MonitorFromPoint.restype = [wintypes.POINT, wintypes.DWORD], wintypes.HANDLE
        middle = wintypes.POINT(*(int(at + n * spot["size"] / 2) for at, n in zip((spot["x"], spot["y"]), self.look["cell"])))
        monitor = Monitor(size=ctypes.sizeof(Monitor))
        user32.GetMonitorInfoW(wintypes.HANDLE(user32.MonitorFromPoint(middle, 2)), ctypes.byref(monitor))
        return monitor.work.left, monitor.work.top, monitor.work.right, monitor.work.bottom

    # --- life

    def hear(self, content, now):
        """A sentence of his begins, or (None) the talking stops."""
        if content and content.get("kind") != "poke":
            self.dismissed = None
        if content:
            self.touched = max(now, content["at"])
        finished = self.speech and now >= self.speech[2] - 0.3
        if content or not finished:
            self.content = content
        else:
            self.lingers = now + 1.5  # time to read the last words
        if content:
            self.lingers = 0
            end = content["at"] + (content["letters"] or [0])[-1]
            mood = content.get("mood") or ("working" if content.get("kind") == "thought" else None)
            same = self.speech and self.speech[0] == mood and now < self.speech[2] + LINGER
            self.speech = mood, self.speech[1] if same else content["at"], end
        elif self.speech and not finished:
            self.speech = *self.speech[:2], now  # cut off

    def live(self, now):
        if self.crowd.due(f"show {self.session}", 1):  # the settings panel can change it as well
            self.shows = voices.show(self.home, self.session)
        if self.thing and not self.thing.live(now):
            self.thing = None
        if self.lingers and now > self.lingers:
            self.content, self.lingers = None, 0
        if not self.look or self.crowd.hidden or not self.rest(now):
            return
        if self.through and self.reachable != bool(ctypes.windll.user32.GetAsyncKeyState(0x11) & 0x8000):
            self.dress()
        self.draw(now)

    def rest(self, now):
        """Goes when nothing happens, and comes again when something does. False while he is away."""
        passed, self.lived = min(0.1, max(0, now - self.lived)), max(now, self.lived)
        if self.dismissed and float((self.state or {}).get("at", 0)) > self.dismissed:
            self.dismissed = None
        said_until = self.speech[2] if self.speech else 0
        goes = now > max(self.dismissed + 3, said_until + 0.8) if self.dismissed else should_hide(now, self.state, max(self.touched, said_until))
        if goes and self.away:
            return False
        self.goes, before = goes, self.gone
        self.gone = min(1, max(0, self.gone + (passed if goes else -passed) / LEAVES[self.leaves_by()]))
        if goes and self.gone == 1:
            self.away = True
            self.window.withdraw()
            self.crowd.arrange()  # the others close up
            return False
        if self.away:
            self.away, self.drawn = False, None
            self.crowd.arrange()
        if self.gone != before:
            self.put()
        return True

    def dismiss(self):
        """Says good night and goes, until something happens in his session."""
        self.stage.click()
        self.crowd.saying = None
        self.remark("goodnight", time.time())
        self.dismissed = time.time()

    def appear(self):
        self.root.deiconify()
        self.dress()
        self.root.lift()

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
        if self.dismissed and "asleep" in poses and now > max(self.dismissed + 2.2, self.speech[2] if self.speech else 0):
            name, since = "asleep", self.dismissed
        moves = 0 < self.gone < 1
        if moves and not (self.speech and now < self.speech[2]):  # on his way
            face = self.look["leaves"].get("face", "asleep") if self.goes else "hello"
            name, since = face if face in poses else "idle", 0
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
        breath = 1 if name != "asleep" and (now + self.breath_from) % 3.4 < 1.5 or name == "asleep" and (now + self.breath_from) % 5 < 2.4 else 0
        across, down = motion(pose.get("move"), age)
        temper, line, at = self.poked or (0, 0, 0)
        since_poke, poke = now - at, self.look["pokes"][temper][line]
        if since_poke < SQUIRMS:
            across += (0, 3, 1, -2, -3, -1)[int(since_poke / 0.05) % 6]
        show = poke.get("show") if since_poke < SHOW_LASTS else None
        hanging = self.hanging != (show == "tumble" and since_poke > 0.3)
        mirrored = self.mirrored != (show == "spin" and int(since_poke / 0.13) % 2 == 1)
        bits = poke.get("bits") if show and poke.get("bits") in BITS else None
        text = bubble_lines(self.content["text"], said) if self.content and said and self.shows != "voice" else None
        if self.leaves_by() == "sink":
            down += round(self.gone ** 2 * (self.look["cell"][1] + 14))
        elif moves:  # he looks where he goes
            mirrored = (self.out < 0) == self.goes
        sign = None
        if not text and not moves and self.gone == 0:
            if name == "asleep":
                sign = "asleep", int(now * 8)
            elif name == "working" and not self.content and self.shows != "voice":
                sign = (self.state or {}).get("doing"), int(now * 2.5)
        frame = sign, row, int(talking), breath, across, down, hanging, mirrored, bits and int(since_poke * 20), repr(text)
        if frame == self.drawn:
            return
        self.drawn = frame
        self.canvas.delete("all")
        still = int(self.look.get("still", 0)) * self.size
        way = -1 if hanging else 1  # upside down, up is down
        x, y = self.x + across * self.size, self.y + way * down * self.size
        high = self.look["cell"][1] * self.size
        lower, upper = (y, y + still) if hanging else (y + high - still, y)
        self.canvas.create_image(x, lower, image=self.cell(row, int(talking), "lower", hanging, mirrored), anchor="nw")
        self.canvas.create_image(x, upper + way * breath * 2 * self.size, image=self.cell(row, int(talking), "upper", hanging, mirrored), anchor="nw")
        if bits:
            self.fly(bits, since_poke)
        if text:
            self.bubble(*text, self.content.get("kind") == "thought")
        elif sign and sign[0] == "asleep":
            self.snore(now)
        elif sign:
            self.busy(sign[0] == "background", sign[1])

    def fly(self, bits, age):
        """Hearts, feathers and the like come off him and rise, or fall."""
        picture, colours, way = BITS[bits]
        wide, high = self.look["cell"]
        dot = 3 * self.size
        for n in range(9):
            t = age - n * 0.17
            if not 0 < t < 1.2:
                continue
            across = wide * (0.5 + (0.12 + 0.3 * t) * math.cos(n * 2.4)) + 5 * math.sin(6 * t + n)
            down = high * (0.4 + way * 0.32 * t) + 14 * math.sin(n * 1.7)
            left, top = self.x + round(across) * self.size, self.y + round(down) * self.size
            self.dots(picture, left, top, dot, colours[n % len(colours)])

    def busy(self, is_background, step):
        """A small cloud while Claude works: dots that come and go, or an hourglass for work in the background."""
        s, box = self.size, self.canvas.create_rectangle
        left, top, wide, high = self.bubble([], 1, 0, True)
        x, y = left + wide // 2, top + high // 2
        if not is_background:
            for n in (0, 1, 2):
                r = (4 if step % 4 == n else 3) * s
                dot = x + (n - 1) * 13 * s
                self.canvas.create_oval(dot - r, y - r, dot + r, y + r, fill=INK if step % 4 >= n else "#a9b9c4", width=0)
            return
        for row, half in enumerate((6, 5, 4, 2, 1, 2, 4, 5, 6)):  # two rows of pixels to a step
            line = y + (2 * row - 9) * s
            box(x - half * s, line, x + half * s, line + 2 * s, fill=INK, width=0)
            sand = row < 4 and row > step % 5 or row > 4 and 8 - row < step % 5
            if 0 < row < 8 and half > 1:
                box(x - (half - 1) * s, line, x + (half - 1) * s, line + 2 * s, fill="#f0b43c" if sand else PAPER, width=0)

    def snore(self, now):
        """Small Zs drift up from his head."""
        x, y, end = self.head_point()
        x, y, way = (x, y, -1) if self.above else (x, self.y + end * self.size, 1)
        for n in range(3):
            t = (now / 3 + n / 3) % 1
            across = round((14 + 34 * t + 4 * math.sin(5 * t + n)) * self.size)
            down = way * round((14 + 54 * t) * self.size)
            self.dots(("#####", "...#.", "..#..", ".#...", "#####"), x + across, y + down, (2 if t < 0.5 else 3) * self.size, CLOUD)

    def dots(self, picture, left, top, dot, colour):
        """A small picture of square dots with a dark edge. Never smooth: that would mix with the see-through colour."""
        for edge, fill in ((2 * self.size, EDGE), (0, colour)):  # the edge lies below
            for row, signs in enumerate(picture):
                for column, sign in enumerate(signs):
                    if sign == "#":
                        x, y = left + column * dot, top + row * dot
                        self.canvas.create_rectangle(x - edge, y - edge, x + dot + edge, y + dot + edge, fill=fill, width=0)

    def head_point(self):
        """Where bubbles point, on the canvas; and how far below his top he ends, on their other side."""
        cell_wide, cell_high = self.look["cell"]
        head_x, head_y = self.look.get("head", [cell_wide // 2, 0])
        head_x = cell_wide - int(head_x) if self.mirrored else head_x
        # Upwards and downwards from him, where he ends: at his head, or at his feet.
        head_y, end = (0, cell_high - int(head_y)) if self.hanging else (head_y, cell_high)
        return self.x + int(head_x) * self.size, self.y + int(head_y) * self.size, end

    def bubble(self, said, rows, columns, is_thought):
        """A bubble that fits its text, with a tail for words and small puffs for thoughts. Returns where it is."""
        s, box, oval = self.size, self.canvas.create_rectangle, self.canvas.create_oval
        head_x, head_y, end = self.head_point()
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
        return left, top, wide, high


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
        Crowd(home).run()
    except Exception as error:
        log(home, f"avatar: {type(error).__name__}: {error}")
        raise


if __name__ == "__main__":
    main()
