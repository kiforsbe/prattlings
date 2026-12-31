"""One talking head: his window, his picture, his bubble and his menu."""
import ctypes
import math
import os
import random
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path

import voices
from figure import (
    BOX, COLUMNS, FORGETS, LEAVES, LINES, LINGER, SHOW_LASTS, SIZES, SQUIRMS, bubble_lines, load_avatar, motion, next_poke,
    pose_for, should_hide, sound_file, way_out,
)
from pictures import Sheet
from thing import TURNS, Thing
from window import come_forward

CLEAR = "#ff00ff"  # this colour is see-through, and clicks go through it
PAPER, CLOUD, INK, EDGE, RED = "#f8ecd0", "#e6f0f6", "#2a1712", "#2a1712", "#c8402c"
MEGAPHONE = 1 / 8  # how often one of them takes it, when the two are far apart
SLIDES = 0.6  # seconds to step beside another
BARS = 11  # that show how loud somebody speaks to him
STEP, SHOWN = 46, 5  # how far each head in a stack looks out behind the one before him, and how many do
# What flies off him in a special reaction: small pictures, their colours, and whether they rise or fall.
BITS = {
    "hearts": ((".#.#.", "#####", "#####", ".###.", "..#.."), ("#e0526a", "#f08a9a"), -1),
    "stars": (("..#..", ".###.", "#####", ".###.", "..#.."), ("#f6c945", "#fbe59a"), -1),
    "sparks": (("..#..", "..#..", "##.##", "..#..", "..#.."), ("#ffe14a", "#ffffff", "#7fe3ff"), 1),
    "feathers": (("....##", "..####", ".####.", "####..", ".##...", "#....."), ("#fff4dc", "#f0a35c", "#ffd9a0"), 1),
}

OWN = ("poke", "banter")  # kinds of words that are the avatars' own, and no answer of Claude's


class Head:
    is_you = False  # the avatar of the person is of another kind: see you.py

    def __init__(self, crowd, session):
        self.crowd, self.session = crowd, session
        self.window = self.root = tk.Toplevel(crowd.root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        backdrop = os.environ.get("PRATTLINGS_BACKDROP")  # only for taking test pictures
        if not backdrop:
            self.window.attributes("-transparentcolor", CLEAR)
        self.canvas = tk.Canvas(self.window, bg=backdrop or CLEAR, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.reachable, self.refused, self.cells = True, set(), {}
        self.worn = self.folder = self.look = self.speech = self.content = self.state = self.drawn = self.grabbed = None
        self.pose, self.pose_since, self.blink_at, self.lingers = None, 0, time.time() + random.uniform(1, 4), 0
        self.chat_spot, self.is_out = None, False  # where he stands while some talk to each other, and whether that is beside the stack
        self.slide = 0, 0, 0  # the way he still has to go there, and since when
        self.said_until = 0  # by himself or for Claude, but not to another avatar
        self.shouts, self.loud = False, (0, 0)  # through a megaphone, and from when to when he speaks
        self.ear, self.levels = None, [0] * BARS  # what he hears the person say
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

    alone = property(lambda self: bool((self.state or {}).get("alone")))  # the person's avatar stays away from him
    shows = property(lambda self: (self.state or {}).get("show", "both"))
    spot = property(lambda self: self.chat_spot or self.crowd.spot(self))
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

    def wear(self, folder, style=None):
        look = load_avatar(folder, style)
        sheet = Sheet(self.root, look["image"], look["scale"])
        width, height = look["cell"]
        self.columns = max(1, sheet.wide // width)
        rows = sheet.high // height
        for name, pose in look["poses"].items():
            if max([*pose["rows"], *pose.get("blink", [])]) >= rows:
                raise ValueError(f'pose "{name}" uses a row the picture does not have')
        things = Path(folder) / str(look.get("things", ""))
        self.things = Sheet(self.root, things, look["thingsScale"]) if things.suffix == ".png" and things.is_file() else None
        self.folder, self.look, self.sheet, self.cells, self.drawn, self.poked, self.recent = folder, look, sheet, {}, None, None, {}
        self.worn, self.gone = (folder, style), 1

    def cell(self, row, column, part, hanging, mirrored):
        """The part of a cell that breathes, or the still part below it."""
        key = row, column, part, hanging, mirrored
        if key not in self.cells:
            width, height = self.look["cell"]
            still = min(height - 1, max(0, int(self.look.get("still", 0))))
            top, bottom = (0, height - still) if part == "upper" else (height - still, height)
            self.cells[key] = self.sheet.part(
                column * width, row * height + top, (column + 1) * width, row * height + bottom, self.size, mirrored, hanging,
            ) if bottom > top else tk.PhotoImage(master=self.root, width=1, height=1)
        return self.cells[key]

    def settle(self):
        """Puts the window where he stands, with room for the bubble above him, or below at the top."""
        wide, high = (round(n * self.size) for n in self.look["cell"])
        user32 = ctypes.windll.user32
        left, top, across, down = (user32.GetSystemMetrics(n) for n in (76, 77, 78, 79))
        spot, box = self.spot, round(BOX * self.size)
        x, y = spot["x"], spot["y"]
        if x is None or y is None:  # the lower right corner of the main screen, above the task bar
            x, y = self.root.winfo_screenwidth() - box - 40, self.root.winfo_screenheight() - box - 60
        spot["x"], spot["y"] = min(max(x, left), left + across - box), min(max(y, top), top + down - box)
        # Those behind the first in a stack look out from behind him, towards the middle of the screen.
        rank = min(self.crowd.rank(self), SHOWN) if self.crowd.stacked and not self.is_out else 0
        self.place = (
            spot["x"] + (box - wide) // 2 + self.crowd.side(spot, self) * round(rank * STEP * self.size),
            spot["y"] + (0 if self.hanging else box - high) + (1 if self.hanging else -1) * round(rank * 6 * self.size),
        )
        self.font = ("Consolas", -round(14 * self.size), "bold")
        self.line = round(18 * self.size)
        self.letter = math.ceil(self.root.tk.call("font", "measure", self.font, "m" * 40) / 40)
        self.bubble_wide = COLUMNS * self.letter + round(24 * self.size)
        self.bubble_high = LINES * self.line + round(50 * self.size)
        room_above = self.place[1] - self.bubble_high >= top
        room_below = self.place[1] + high + self.bubble_high <= top + down
        self.above = (not room_below) if self.hanging else room_above
        self.on_left = self.place[0] + self.bubble_wide > left + across  # then it grows to the left
        self.margin = round(12 * self.size)  # room for hops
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

    def leaving_face(self):
        return self.look["leaves"].get("face", "asleep")

    def impatience(self, now):
        """How he shows that he waits, see figure.impatience(); only the person's avatar does."""

    def put(self):
        """The window where he stands, or as far from there as he has gone. With "+-9", as "-9" is from the right edge."""
        across, down = way_out(self.leaves_by(), self.gone, self.out)
        away_x, away_y, since = self.slide
        left = max(0, 1 - (time.time() - since) / SLIDES) ** 2
        self.slide = self.slide if left else (0, 0, 0)
        self.shift = across + round(away_x * left), round(down * self.size) + round(away_y * left)
        self.root.geometry("+{}+{}".format(self.place[0] - self.x + self.shift[0], self.place[1] - self.y + self.shift[1]))

    def step(self):
        """To where he stands now, but not at once."""
        if not self.look:
            return
        before = self.place
        self.settle()
        self.slide = before[0] - self.place[0], before[1] - self.place[1], time.time()
        self.put()

    def grab(self, event):
        self.may_move = bool(event.state & 0x4)  # Ctrl, so that a poke never shifts him
        if self.may_move:
            self.crowd.part()
        self.grabbed = event.x_root, event.y_root, self.spot["x"], self.spot["y"], False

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

    def release(self, event):
        if self.grabbed and self.grabbed[4]:
            self.crowd.arrange(self.crowd.together(self))
            self.crowd.keep()
        elif self.grabbed and (self.ear or self.state.get("listens") and not event.state & 0x1):  # 1: Shift is held
            self.dismissed, self.touched = None, time.time()
            self.crowd.saying = None
            self.crowd.tell({"did": "talk", "session": self.session})
        elif self.grabbed and self.crowd.is_talking(time.time()):
            self.crowd.stop_talking()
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
        words = {"did": "line", "session": self.session, "text": line["say"][:200], "mood": mood}
        silent = self.shows == "bubbles"
        if self.later:
            self.root.after_cancel(self.later)
            self.later = None
        if line.get("show") == "knock" and self.things and not self.thing:
            self.knock(words, silent, line.get("push", "curious"))
            return
        sound = 0 if silent else self.crowd.play(sound_file(self.folder, line.get("sound")))
        # The words come when the sound is over; a long one goes on under them.
        self.later = self.root.after(int(1000 * min(sound, 1.0)), lambda: self.crowd.tell(words))

    def knock(self, words, silent, face):
        """Pushes something off the edge, looks after it, and only then says something."""
        noise = lambda name: 0 if silent else self.crowd.play(sound_file(self.folder, name))
        side = self.things.wide // TURNS
        wide, high = (round(n * self.size) for n in self.look["cell"])
        way = -1 if self.mirrored else 1
        now = time.time()
        self.speech = face, now, now + 3

        def broken():
            noise("smash")
            self.thing = None
            self.later = self.root.after(650, lambda: self.crowd.tell(words))

        self.thing = Thing(
            self.things, self.pick("thing", range(self.things.high // side)), self.size,
            (self.place[0] + wide // 2 + way * (wide // 2 - round(6 * self.size)), self.place[1] + high), way,
            sum(ctypes.windll.user32.GetSystemMetrics(n) for n in (77, 79)),
            os.environ.get("PRATTLINGS_BACKDROP"), CLEAR, lambda: noise("scrape"), broken,
        )

    def choose(self, **change):
        self.crowd.tell({"did": "choose", "session": self.session, **change})

    def listen(self, ear, now):
        """What he has heard so far, how loud it is, or for how long it is still shown; None when that is over."""
        if ear and ear.get("was_called"):  # who called him may not be looking
            self.crowd.play(sound_file(self.folder, "pop"))
        if ear and not self.ear:
            self.crowd.to_front(self)
            self.dismissed, self.levels = None, [0] * BARS
        if ear:
            self.touched = now
            self.levels = [*self.levels[1:], ear.get("level", 0)]
            ear["until"] = now + ear["seconds"] if ear.get("seconds") else None
        self.ear = ear

    def menu(self, event):
        if self.ear:
            self.crowd.tell({"did": "forget", "session": self.session})
            return
        menu, corners = tk.Menu(self.root, tearoff=0), tk.Menu(self.root, tearoff=0)
        label = str((self.state or {}).get("label") or "")[:40]
        menu.add_command(label=" · ".join(filter(None, (self.look["name"], label))), state="disabled")
        menu.add_separator()
        menu.add_command(label="Stop talking", command=self.crowd.stop_talking)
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
        sizes, self.picked_size = tk.Menu(self.root, tearoff=0), tk.DoubleVar(self.root, self.size)
        for size, label in SIZES.items():
            sizes.add_radiobutton(label=label, variable=self.picked_size, value=size, command=lambda size=size: self.change("size", size))
        menu.add_cascade(label="Size", menu=sizes)
        menu.add_cascade(label="Voice", menu=self.voice_menu())
        self.style_menu(menu, lambda style: self.choose(style=style))
        shows = tk.Menu(self.root, tearoff=0)
        self.show = tk.StringVar(self.root, self.shows)
        for label, value in (
            ("Voice and bubbles", "both"), ("Voice only", "voice"), ("Bubbles only", "bubbles"),
            ("Voice for answers, silent thoughts", "silent thoughts"),
        ):
            shows.add_radiobutton(label=label, variable=self.show, value=value, command=lambda: self.choose(show=self.show.get()))
        menu.add_cascade(label="Show", menu=shows)
        self.ticks = {}
        for label, name in (
            ("Mirror", "mirrored"), ("Hang upside down", "hanging"), ("Always on top", "on_top"),
            ("Click through (Ctrl reaches him)", "through"),
        ):
            self.ticks[name] = tk.BooleanVar(self.root, getattr(self, name))
            menu.add_checkbutton(
                label=label, variable=self.ticks[name], command=lambda name=name: self.change(name, not getattr(self, name)),
                state="disabled" if name == "mirrored" and self.crowd.you else "normal",  # then he looks at the person
            )
        menu.add_separator()
        self.is_usual = tk.BooleanVar(self.root, bool(self.state.get("isUsual")))
        menu.add_checkbutton(
            label="Make him the default", variable=self.is_usual,
            command=lambda: self.crowd.tell({"did": "usual", "session": self.session, "is": self.is_usual.get()}),
        )
        if self.crowd.you:
            self.with_you = tk.BooleanVar(self.root, not self.alone)
            menu.add_checkbutton(label="My avatar comes up here", variable=self.with_you, command=lambda: self.choose(withYou=self.with_you.get()))
        menu.add_command(label="Not in this session", command=lambda: self.choose(avatar="none"))
        menu.add_command(label="Hide all avatars", command=lambda: self.crowd.tell({"did": "hide"}))
        menu.tk_popup(event.x_root, event.y_root)

    def style_menu(self, menu, choose):
        """The ways he was drawn, when there are several."""
        styles = list(dict.fromkeys([self.look["usual"], *(self.look.get("styles") or {})]))
        if len(styles) > 1:
            drawn = tk.Menu(self.root, tearoff=0)
            self.style = tk.StringVar(self.root, self.state.get("style") or styles[0])
            for name in styles:
                drawn.add_radiobutton(label=name.capitalize(), variable=self.style, value=name, command=lambda: choose(self.style.get()))
            menu.add_cascade(label="Style", menu=drawn)

    def voice_menu(self):
        """First the two of his own, his mumbling and a human one, then all others."""
        own, human = self.look.get("voice", voices.BLEEP), self.look.get("human")
        mumble = str(self.look.get("mumble") or "Mumbling")[:30]
        named = lambda voice: mumble if voice == voices.BLEEP else voice.partition("_")[2].capitalize()
        self.voice = tk.StringVar(self.root, self.state.get("voice", ""))
        menu = tk.Menu(self.root, tearoff=0)

        def add(place, label, voice):
            place.add_radiobutton(label=label, variable=self.voice, value=voice, command=lambda: self.speak_as(voice))

        add(menu, named(own), "")
        if own != voices.BLEEP:
            add(menu, mumble, voices.BLEEP)
        if voices.is_voice(human) and human != own:
            add(menu, f"Human ({named(human)})", human)
        menu.add_separator()
        others = tk.Menu(menu, tearoff=0)
        for kind, names in voices.english_voices(self.crowd.home).items():
            group = tk.Menu(others, tearoff=0)
            for name in names:
                add(group, named(name), name)
            others.add_cascade(label=kind, menu=group)
        menu.add_cascade(label="Other voices", menu=others)
        return menu

    def speak_as(self, voice):
        """Another voice for this avatar in this session, which he tries at once."""
        self.choose(voice=voice)
        self.crowd.stop_talking()
        self.remark("voice", time.time(), [{"say": "This is how I sound now.", "mood": "happy"}])

    def change(self, name, value):
        self.crowd.part()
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
        self.crowd.part()
        x0, y0, x1, y1 = self.work_area(self.spot)
        wide = high = round(BOX * self.size)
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
        middle = wintypes.POINT(*(int(at + BOX * spot["size"] / 2) for at in (spot["x"], spot["y"])))
        monitor = Monitor(size=ctypes.sizeof(Monitor))
        user32.GetMonitorInfoW(wintypes.HANDLE(user32.MonitorFromPoint(middle, 2)), ctypes.byref(monitor))
        return monitor.work.left, monitor.work.top, monitor.work.right, monitor.work.bottom

    # --- life

    def hear(self, content, now):
        """A sentence of his begins, or (None) the talking stops."""
        if content and content.get("kind") not in OWN:
            self.dismissed = None
        is_banter = content is not None and content.get("kind") == "banter"
        if content and not is_banter:  # what they say to each other does not keep them from going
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
            self.said_until = self.said_until if is_banter else end
            self.speaks_up(content["at"], end)
        elif self.speech and not finished:
            self.speech = *self.speech[:2], now  # cut off
            self.said_until = min(self.said_until, now)
            self.speaks_up(now, now)

    def speaks_up(self, since, until):
        """He begins to speak, or goes on. Now and then he takes the megaphone, if the person sits far away."""
        you = self.crowd.you
        if since > self.loud[1] + LINGER:
            self.shouts = bool(you and you.look and not self.alone and you.sits == "apart" and "megaphone" in self.look["poses"] and random.random() < MEGAPHONE)
            self.loud = since, until
        self.loud = self.loud[0], until

    def live(self, now):
        if self.thing and not self.thing.live(now):
            self.thing = None
        if self.ear and self.ear["until"] and now > self.ear["until"]:
            self.ear = None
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
        goes = self.wants_to_go(now, self.said_until)
        if goes and self.away:
            return False
        self.goes, before = goes, self.gone
        self.gone = min(1, max(0, self.gone + (passed if goes else -passed) / LEAVES[self.leaves_by()]))
        if goes and self.gone == 1:
            self.away = True
            self.crowd.tell({"did": "away", "session": self.session, "is": True})
            self.window.withdraw()
            self.crowd.arrange()  # the others close up
            return False
        if self.away:
            self.away, self.drawn = False, None
            self.crowd.tell({"did": "away", "session": self.session, "is": False})
            self.crowd.arrange()
        if self.gone != before or self.slide[2]:
            self.put()
        return True

    def wants_to_go(self, now, said_until):
        if self.dismissed:
            return now > max(self.dismissed + 3, said_until + 0.8)
        return should_hide(now, self.state, max(self.touched, said_until))

    def dismiss(self):
        """Says good night and goes, until something happens in his session."""
        self.crowd.stop_talking()
        self.remark("goodnight", time.time())
        self.dismissed = time.time()

    def appear(self):
        self.root.deiconify()
        self.dress()
        come_forward(self.root)

    def dress(self):
        """On top or not; never takes the keyboard; not in the task bar or Alt+Tab; clicks may go through him."""
        if bool(self.root.attributes("-topmost")) != self.on_top:
            self.root.attributes("-topmost", self.on_top)
            come_forward(self.root)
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
        if self.ear:
            name, since = "curious" if "curious" in poses and not self.is_you else "idle", 0
        if self.shouts and self.loud[0] <= now < self.loud[1] + 0.5:
            name, since = "megaphone", self.loud[0]
        moves = 0 < self.gone < 1
        waits = self.impatience(now)
        if waits:
            name, since = waits[0] if waits[0] in poses else "idle", waits[3]
        if moves and not (self.speech and now < self.speech[2]):  # on his way
            face = self.leaving_face() if self.goes else "hello"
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
        elif self.is_you and self.ear and self.ear["until"] is None:  # he says what the person says
            talking = self.columns > 1 and self.levels[-1] > 0.2
        breath = 1 if name != "asleep" and (now + self.breath_from) % 3.4 < 1.5 or name == "asleep" and (now + self.breath_from) % 5 < 2.4 else 0
        across, down = motion(waits[2] if waits else pose.get("move"), age)
        temper, line, at = self.poked or (0, 0, 0)
        since_poke, poke = now - at, self.look["pokes"][temper][line]
        if since_poke < SQUIRMS:
            across += (0, 3, 1, -2, -3, -1)[int(since_poke / 0.05) % 6]
        show = poke.get("show") if since_poke < SHOW_LASTS else None
        hanging = self.hanging != (show == "tumble" and since_poke > 0.3)
        mirrored = self.mirrored != (show == "spin" and int(since_poke / 0.13) % 2 == 1)
        bits = poke.get("bits") if show and poke.get("bits") in BITS else None
        text = bubble_lines(self.content["text"], said) if self.content and said and self.shows != "voice" else None
        if waits and waits[1] and not moves and age < 3.5 and self.shows != "voice":
            text = bubble_lines(waits[1], 9999)
        if self.leaves_by() == "sink":
            down += round(self.gone ** 2 * (self.look["cell"][1] + 14))
        elif moves:  # he looks where he goes
            mirrored = (self.out < 0) == self.goes
        sign = None
        if self.ear and (self.is_you or not moves) and (self.is_you or self.alone or not self.crowd.you or self.crowd.you.away):
            text, left = None, self.ear["until"] and self.ear["until"] - now
            sign = "ear", self.ear.get("text"), tuple(self.levels), left and round(left * 10)
        elif not text and not moves and self.gone == 0:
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
            self.bubble(*text, not self.content or self.content.get("kind") == "thought")
        elif sign and sign[0] == "ear":
            self.listening(left and left / self.ear["seconds"])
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

    def listening(self, left):
        """What he hears, over bars that move with the voice; and once it is over, how much longer it is shown."""
        s, box = self.size, self.canvas.create_rectangle
        said, rows, columns = bubble_lines(self.ear.get("text") or "", 9999)
        x, top, wide, high = self.bubble(said, rows + 1, max(columns, 14), False)
        middle = top + 9 * s + rows * self.line + self.line // 2
        if left is None:
            for n, level in enumerate(self.levels):
                half, at = round(1 + 7 * level) * s, x + 14 * s + n * 9 * s
                box(at, middle - half, at + 5 * s, middle + half, fill=RED, width=0)
        elif self.ear.get("is_asking"):  # a click in this time keeps it from being sent
            box(x + 12 * s, middle - 2 * s, x + 12 * s + round((wide - 24 * s) * max(0, left)), middle + 2 * s, fill=RED, width=0)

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
