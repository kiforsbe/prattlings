"""The avatar of the person: he stands across from the one the person talks to, looks at him, and has the person's words in his bubble.

He comes when somebody begins to speak, or when the person speaks to somebody, and leaves a little after the last word.
"""
import time
import tkinter as tk

from figure import TABLES, across_from, looks_left
from head import SHOWN, STEP, Head
from screen import YOU

STAYS = 15  # seconds after the last word: time to think of an answer


class You(Head):
    is_you = True
    spot = property(lambda self: self.place_now)

    def __init__(self, crowd):
        self.place_now, self.until = {**crowd.stack}, 0
        super().__init__(crowd, YOU)

    @property
    def other(self):
        """Whom he talks to: who listens to him, or who was clicked or spoke last."""
        heads = [self.crowd.heads[session] for session in self.crowd.order]
        there = [head for head in heads if head.look and head.spot["x"] is not None and not head.away]
        return next((head for head in there if head.ear), there[0] if there else None)

    def stay(self, last_word):
        self.until = max(self.until, last_word + STAYS)

    def leaves_by(self):
        return "sink"  # quick, and his bubble is in its place at once

    def talks_to(self, head, ear, now):
        if ear:
            self.crowd.to_front(head)
        self.stay(now)
        self.listen(ear and {**ear, "was_called": False}, now)  # the other one has made the sound already

    def live(self, now):
        other = self.other
        if self.look and other and not self.grabbed:
            self.face(other)
        if other:  # he stays awake as long as the other one has something to do
            state = other.state or {}
            self.state = {**(self.state or {}), "doing": "idle", "hideAfter": 0, "at": state.get("at", 0) if state.get("doing") == "idle" else now}
        was_away = self.away
        super().live(now)
        if was_away and not self.away:
            self.settle()
            self.appear()

    def face(self, other):
        """Across from him, as large as he is, and turned the other way."""
        spot, look = other.spot, other.look
        wide, high = (n * spot["size"] for n in self.look["cell"])
        his = spot["x"], spot["y"], *(n * spot["size"] for n in look["cell"]), spot["hanging"]
        behind = 0
        if self.crowd.stacked:  # they look out towards the middle, where he sits
            behind = min(SHOWN, sum(bool(head.look) and not head.away for head in self.crowd.heads.values()) - 1) * STEP * spot["size"]
        self.straight = across_from(his, other.work_area(spot), wide, high, (self.state or {}).get("table"), behind)
        away, up = self.crowd.moved or (0, 0)
        self.is_right = self.straight[0] > spot["x"]
        x, y = self.straight[0] + (away if self.is_right else -away), self.straight[1] - up
        mirrored = looks_left(self.look, not looks_left(look, spot["mirrored"]))
        wanted = {**spot, "x": x, "y": y, "hanging": False, "mirrored": mirrored}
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
        return not self.ear and (now > self.until or not self.other)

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
        self.table = tk.StringVar(self.root, (self.state or {}).get("table"))
        for name, label in zip(TABLES, ("Banquet table: across the screen", "Dinner table: closer", "Podcast desk: next to each other")):
            tables.add_radiobutton(label=label, variable=self.table, value=name, command=lambda: self.crowd.tell({"did": "you", "table": self.table.get()}))
        menu.add_cascade(label="Sits at", menu=tables)
        menu.add_command(label="Straight across again", command=self.back, state="normal" if self.crowd.moved else "disabled")
        menu.add_command(label="Do without my avatar", command=lambda: self.crowd.tell({"did": "you", "is": False}))
        menu.tk_popup(event.x_root, event.y_root)

    def back(self):
        self.crowd.moved = None
        self.crowd.keep()
