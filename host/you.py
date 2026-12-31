"""The avatar of the person: he stands across from the one the person talks to, looks at him, and has the person's words in his bubble.

He comes when the person speaks to somebody, waits for the answer, and leaves a little after its last word. If the person wants that, he also comes
when somebody else begins to speak, or is always there.
"""
import os
import random
import time
import tkinter as tk

from figure import BARE, BOX, COMES, TABLES, WAITS, across_from, awaits_answer, impatience, mirrored_to_look
from head import CLEAR, SHOWN, STEP, Head
from screen import YOU
from table import Table

STAYS = 15  # seconds after the last word: time to think of an answer
STAYS_SHORT = 4  # when he is only there to speak


class You(Head):
    is_you = True
    spot = property(lambda self: self.place_now)

    def __init__(self, crowd):
        self.place_now, self.until = {**crowd.stack}, 0
        super().__init__(crowd, YOU)
        self.table = Table(crowd.root, os.environ.get("PRATTLINGS_BACKDROP"), CLEAR)
        self.straight, self.is_right = (0, 0), False
        self.asked = self.asked_whom = None  # what he said and waits for an answer to: see awaits_answer()
        self.ending, self.storms_off, self.thinks = "walks off", False, (0, "")

    @property
    def other(self):
        """Whom he talks to: who listens to him, or who was clicked or spoke last."""
        heads = [self.crowd.heads[session] for session in self.crowd.order]
        there = [head for head in heads if head.look and head.spot["x"] is not None and not head.away and not head.alone]
        return next((head for head in there if head.ear), there[0] if there else None)

    def stay(self, last_word):
        self.until = max(self.until, last_word + (STAYS_SHORT if self.comes == "speaking" else STAYS))

    def leaves_by(self):
        return "stroll" if self.storms_off and self.out else "sink"  # quick, and his bubble is in its place at once

    def leaving_face(self):
        return "determined" if self.storms_off else super().leaving_face()

    def impatience(self, now):
        waits = None if self.ear or self.speech and now < self.speech[2] else impatience(self.asked, now, self.ending)
        if not waits:
            return None
        face, thoughts, moves, since = waits
        if self.thinks[0] != since:
            self.thinks = since, self.pick(face, thoughts) if thoughts else ""
        return face, self.thinks[1], moves, since

    @property
    def comes(self):
        return (self.state or {}).get("comes") or "speaking"

    @property
    def sits(self):
        return (self.state or {}).get("table") or "apart"

    def talks_to(self, head, ear, now):
        if ear and ear["is_open"] and not self.ear:
            self.speaks_up(now, float("inf"))
        elif not ear or not ear["is_open"]:
            self.speaks_up(now, now)
        if ear:
            self.crowd.to_front(head)
        self.stay(now)
        is_said = ear and not ear["is_open"] and ear.get("text") and not ear.get("is_forgotten")
        self.asked, self.asked_whom = ((now, False), head.session) if is_said else (None, None)
        self.ending, self.storms_off = random.choice(list(WAITS)), False
        self.listen(ear and {**ear, "was_called": False}, now)  # the other one has made the sound already

    def hears(self, head, last_word, is_note, now):
        """Somebody speaks: he stays for that if it is the answer to him, or if he is there for everybody."""
        if self.comes != "speaking" or head.session == self.asked_whom and not self.away:
            self.stay(last_word)
        if self.asked and head.session == self.asked_whom:
            waits = self.impatience(now)
            if waits and waits[0] == "asleep":
                self.speech = "surprised", now, now + 1.2  # wakes with a start
            if not is_note:  # patient again; and once the work is done, this is the answer
                is_done = self.asked[1] and (head.state or {}).get("doing") != "working"
                self.asked = None if is_done else (last_word, self.asked[1])

    def live(self, now):
        asked = self.crowd.heads.get(self.asked_whom)
        before, longest = self.asked, WAITS[self.ending]
        waits, self.asked = awaits_answer(before, asked and asked.state, now, longest)
        if before and before[1] and now >= before[0] + longest and self.ending == "walks off":
            self.storms_off = True
        elif self.away:
            self.storms_off = False
        if waits:
            self.until = max(self.until, now)
        other = self.other
        if self.look and other and not self.grabbed and not other.chat_spot:
            self.face(other)
        if other:  # he stays awake as long as the other one has something to do
            state = other.state or {}
            self.state = {**(self.state or {}), "doing": "idle", "hideAfter": 0, "at": state.get("at", 0) if state.get("doing") == "idle" else now}
        was_away = self.away
        super().live(now)
        if was_away and not self.away:
            self.settle()
            self.appear()
        self.lay_table(other)

    def lay_table(self, other):
        """The table stands in front of both, as long as they sit at one height."""
        spot = self.place_now
        if self.sits in BARE or not self.look or not other or self.away or self.crowd.hidden or other.hanging or other.grabbed or abs(self.straight[1] - spot["y"]) > 40:
            return self.table.hide()
        box = round(BOX * self.size)
        self.table.show(self.sits, (spot["x"] + other.spot["x"] + box) / 2, other.spot["y"] + box, self.size, self.gone, self.on_top)

    def appear(self):
        super().appear()
        self.table.lift()

    def leave(self):
        self.table.window.destroy()
        super().leave()

    def face(self, other):
        """Across from him and as large as he is; and both look at each other."""
        spot, look = other.spot, other.look
        box = round(BOX * spot["size"])
        his = spot["x"], spot["y"], box, box, spot["hanging"]
        behind = 0
        if self.crowd.stacked:  # they look out towards the middle, where he sits
            behind = min(SHOWN, sum(bool(head.look) and not head.away for head in self.crowd.heads.values()) - 1) * STEP * spot["size"]
        self.straight = across_from(his, other.work_area(spot), box, box, (self.state or {}).get("table"), behind)
        away, up = self.crowd.moved or (0, 0)
        self.is_right = self.straight[0] > spot["x"]
        x, y = self.straight[0] + (away if self.is_right else -away), self.straight[1] - up
        turned = mirrored_to_look(look, to_left=not self.is_right)
        if spot["mirrored"] != turned:
            spot["mirrored"] = turned
            self.crowd.keep()
        wanted = {**spot, "x": x, "y": y, "hanging": False, "mirrored": mirrored_to_look(self.look, to_left=self.is_right)}
        if wanted == self.place_now and self.drawn is not None:
            return
        if wanted["size"] != self.place_now["size"]:
            self.cells = {}
        self.place_now = wanted
        self.settle()
        self.place_now.update(x=x, y=y)  # also where the screen would not have it, so that this is not done over and over
        if not self.crowd.hidden and not self.away:
            self.appear()

    def wants_to_go(self, now, said_until):
        return not self.ear and (not self.other or now > self.until and self.comes != "always")

    def release(self, event):
        other, grabbed, self.grabbed = self.other, self.grabbed, None
        self.stay(time.time())
        if grabbed and grabbed[4] and other:
            away = self.place_now["x"] - self.straight[0]
            self.crowd.moved = [away if self.is_right else -away, self.straight[1] - self.place_now["y"]]
            self.drawn = None
            self.crowd.keep()
        elif grabbed and other and (other.ear or (other.state or {}).get("listens")):
            other.dismissed, other.touched = None, time.time()
            self.crowd.saying = None
            self.crowd.tell({"did": "talk", "session": other.session})

    def remark(self, when, now, usual=None):
        return False  # the person speaks for himself

    def menu(self, event):
        other = self.other
        if self.ear and other:
            self.crowd.tell({"did": "forget", "session": other.session})
            return
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label=f"{self.look['name']} · You", state="disabled")
        menu.add_separator()
        self.style_menu(menu, lambda style: self.crowd.tell({"did": "you", "style": style}))
        tables = tk.Menu(self.root, tearoff=0)
        self.sits_at = tk.StringVar(self.root, (self.state or {}).get("table"))
        for name, label in zip(TABLES, ("Across the screen", "At a conference table", "At a dinner table", "At a podcast desk", "Next to each other")):
            tables.add_radiobutton(label=label, variable=self.sits_at, value=name, command=lambda: self.crowd.tell({"did": "you", "table": self.sits_at.get()}))
        menu.add_cascade(label="Sits", menu=tables)
        comes = tk.Menu(self.root, tearoff=0)
        self.comes_up = tk.StringVar(self.root, self.comes)
        for name, label in zip(COMES, ("When I speak", "When somebody speaks", "Always")):
            comes.add_radiobutton(label=label, variable=self.comes_up, value=name, command=lambda: self.crowd.tell({"did": "you", "comes": self.comes_up.get()}))
        menu.add_cascade(label="Comes up", menu=comes)
        menu.add_command(label="Straight across again", command=self.back, state="normal" if self.crowd.moved else "disabled")
        if other:
            menu.add_command(label="Not in this session", command=lambda: self.crowd.tell({"did": "you", "session": other.session}))
        menu.add_command(label="Do without my avatar", command=lambda: self.crowd.tell({"did": "you", "is": False}))
        menu.tk_popup(event.x_root, event.y_root)

    def back(self):
        self.crowd.moved = None
        self.crowd.keep()
