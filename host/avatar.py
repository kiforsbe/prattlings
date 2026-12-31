"""The talking heads on the desktop: one for each session that has an avatar. The host starts this program.

    python avatar.py <speech folder>

It reads JSON lines from the host and answers with its own; it ends with its input.

In:  {"do": "head", "session": "...", "state": {...}}    what goes on in a session, see Session.state(); null: he leaves
     The session ":you" is the avatar of the person himself: see you.py.
     {"do": "words", "content": {...}}                   a sentence begins, with the times of its letters and mouth
     {"do": "silence"}
     {"do": "chat", "sessions": ["...", "..."]}          these talk to each other: the first steps out and faces them; null: no longer
     {"do": "ear", "session": "...", "ear": {...}}       the person speaks to him, see Listening.show(); null: no longer
Out: {"did": "click"}                                    whoever is heard is to stop
     {"did": "talk", "session": "..."}                   he was clicked to be spoken to, or because that is finished
     {"did": "forget", "session": "..."}                 what was said to him is to be forgotten
     {"did": "line", "session": "...", "text": "...", "mood": "..."}   he says something of himself
     {"did": "choose", "session": "...", ...}            the person chose this in his menu
     {"did": "usual", "session": "...", "is": true}      he is to be the avatar of all sessions, or no longer
     {"did": "you", "style": "..."}                      the person's own avatar: another style, "table" or "comes", or "is": false to do without; with a "session", only there
     {"did": "hide"}
     {"did": "away", "session": "...", "is": true}      he has gone out of sight, or is there again
     {"did": "covered", "is": true}                     something fills the screen, and all are gone for so long

The heads stand in one stack, with whoever speaks in front, or each in a place of his own. A click
stops the talking; when nobody talks it is a poke, and he answers with the next of his "pokes".
When he can be spoken to, a click is for that, and Shift and click is the poke.
"""
import ctypes
import json
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

from alone import log
from figure import BOX, SIZES, mirrored_to_look, play, read_json
from head import OWN, SHOWN, STEP, Head
from screen import YOU
from window import come_forward, is_before, outer, task_bars
from you import You

USUAL = {"x": None, "y": None, "size": None, "on_top": True, "through": False, "mirrored": False, "hanging": False}
BESIDE = 1.02  # how far from each other two stand who talk, in widths of a figure


def full_screen_program():
    """True while a game, film or presentation fills the screen: then he stays out of the way."""
    state = ctypes.c_int()
    return ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value in (2, 3, 4)


def checked_spot(found, usual):
    """A place with its options, from what a file holds."""
    spot = {**usual, **{k: v for k, v in (found if isinstance(found, dict) else {}).items() if k in USUAL}}
    for name in ("x", "y"):
        spot[name] = spot[name] if isinstance(spot[name], int) else None
    spot["size"] = spot["size"] if spot["size"] in SIZES else usual["size"]
    return spot


class Crowd:
    """All heads together: who is there, who is in front, and where they stand."""

    def __init__(self, home, news, tell):
        self.home, self.news = Path(home), news
        self.root = tk.Tk()
        self.root.withdraw()
        self.heads, self.order = {}, []  # by session; the order begins with the one in front
        self.checked, self.hidden = {}, True
        self.talker = self.saying = None  # what anybody says
        self.tell = tell
        self.you = None  # the avatar of the person
        found = read_json(self.home / "avatar-place.json") or {}
        usual = {**USUAL, "size": min(SIZES, key=lambda size: abs(size - self.root.winfo_fpixels("1i") / 144))}
        self.stacked = found.get("stacked") is not False
        self.stack = checked_spot(found.get("stack") or found, usual)  # before there were stacks it was all one place
        moved = found.get("you")
        self.moved = moved if isinstance(moved, list) and len(moved) == 2 and all(isinstance(n, int) for n in moved) else None
        own = found.get("own")
        self.own = {key: checked_spot(spot, usual) for key, spot in own.items()} if isinstance(own, dict) else {}

    # --- places

    def spot(self, head):
        if self.stacked:
            return self.stack
        if head.session not in self.own:  # a new one stands beside the others
            row = sum(other.session in self.own for other in self.heads.values())
            side = self.side(self.stack, head)
            wide = round(BOX * self.stack["size"])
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
        return -1 if spot["x"] + BOX * spot["size"] / 2 > (x0 + x1) / 2 else 1

    def together(self, head):
        """The heads that share his place."""
        return [h for h in self.heads.values() if h.look] if self.stacked and not head.is_you else [head]

    def rank(self, head):
        """How far back in the stack he stands; those who sleep out of sight take no place."""
        if head.is_you:
            return 0
        return [s for s in self.order if s == head.session or not (self.heads[s].away or self.heads[s].is_out)].index(head.session)

    def arrange(self, heads=None):
        """Puts them where they belong, those in front last so that they cover the others."""
        for session in reversed(self.order):
            head = self.heads.get(session)
            if head and head.look and not head.away and (heads is None or head in heads):
                head.settle()
                if not self.hidden:
                    head.appear()
        if self.you:
            self.you.table.lift()

    def to_front(self, head):
        if not head.is_you and self.order[0] != head.session:
            self.order.remove(head.session)
            self.order.insert(0, head.session)
            if self.stacked:
                self.arrange()
            else:
                come_forward(head.window)
                if self.you:
                    self.you.table.lift()

    def keep_order(self):
        """The task bar in front, then the table, then all of them: Windows raises whom somebody clicks."""
        everybody = [head for head in (*self.heads.values(), self.you) if head and head.look and not head.away and head.on_top]
        windows, bars = [outer(head.window) for head in everybody], list(task_bars())
        if any(is_before(window, bar) for window in windows for bar in bars):
            self.arrange()
            if self.you and self.you.look and not self.you.away:
                self.you.appear()
        elif self.you and self.you.table.shown and any(is_before(window, outer(self.you.table.window)) for window in windows):
            self.you.table.lift()

    def bring_together(self, heads):
        """The first steps out of the stack, stays close, and faces the others; and all of those look at him."""
        if len(heads) < 2 or any(not head or not head.look or head.away or head.spot["x"] is None for head in heads):
            return
        if self.stacked and self.you and self.you.look and not self.you.away:
            return  # the person sits where he would go
        first, spots = heads[0], {}
        if self.stacked:
            stack = [head for head in self.heads.values() if head.look and not head.away and head is not first]
            way, wide = self.side(self.stack, first), round(BOX * self.stack["size"])
            behind = round(min(SHOWN, len(stack) - 1) * STEP * self.stack["size"])  # so far those look out who stand behind
            spots[first] = {**self.stack, "x": self.stack["x"] + way * (round(wide * BESIDE) + behind), "mirrored": mirrored_to_look(first.look, way > 0)}
            spots |= {head: {**self.stack, "mirrored": mirrored_to_look(head.look, way < 0)} for head in stack}
        else:
            spots[first] = {**first.spot, "mirrored": mirrored_to_look(first.look, heads[1].spot["x"] < first.spot["x"])}
            spots |= {head: {**head.spot, "mirrored": mirrored_to_look(head.look, first.spot["x"] < head.spot["x"])} for head in heads[1:]}
        self.order = [heads[1].session, *(session for session in self.order if session != heads[1].session)]
        self.move(spots, first)

    def part(self):
        self.move({head: None for head in self.heads.values() if head.chat_spot})

    def move(self, spots, out=None):
        """Heads to other places, None being where they belong; `out` stands beside the stack."""
        for head, spot in spots.items():  # all of them first, as where one stands in the stack depends on the others
            head.chat_spot, head.is_out = spot, head is out
        for head in spots:
            head.step()
        if spots:
            self.arrange()

    def restack(self, stacked):
        self.part()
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
        (self.home / "avatar-place.json").write_text(json.dumps({"stacked": self.stacked, "stack": self.stack, "own": own, "you": self.moved}))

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
        except Exception as error:  # one fault must not freeze them on the screen
            log(self.home, f"avatar: {type(error).__name__}: {error}")
        self.root.after(33, self.tick)

    def live(self, now):
        while not self.news.empty():
            message = self.news.get()
            if message is None:
                return False  # the host has ended, or needs nobody here
            self.obey(message, now)
        if self.due("screen", 1):
            hidden = full_screen_program()
            if hidden != self.hidden:
                self.hidden = hidden
                self.tell({"did": "covered", "is": hidden})
                if hidden:
                    for head in self.heads.values():
                        head.window.withdraw()
                    if self.you:
                        self.you.window.withdraw()
                        self.you.table.hide()
                else:
                    self.arrange()
                    if self.you and self.you.look and not self.you.away:
                        self.you.appear()
        for head in list(self.heads.values()):
            head.live(now)
        if self.you:
            self.you.live(now)
        if not self.hidden and self.due("order", 0.2):
            self.keep_order()
        return True

    def obey(self, message, now):
        if message["do"] == "head":
            self.meet(message["session"], message["state"])
            return
        if message["do"] == "chat":
            self.part()
            self.bring_together([self.heads.get(session) for session in message["sessions"] or ()])
            return
        if message["do"] == "ear":
            head = self.heads.get(message["session"])
            if head and head.look:
                head.listen(message["ear"], now)
                if self.you and self.you.look and not head.alone:  # what the person says stands beside the person
                    self.you.talks_to(head, message["ear"], now)
            return
        content = message.get("content")
        self.saying = content
        if content:
            before, self.talker = self.talker, self.heads.get(content["session"])
            if before and before is not self.talker and before.look:
                before.hear(None, now)  # his words go a little after another one began
        if self.talker and self.talker.look:
            self.talker.hear(content, now)
            if content:
                self.to_front(self.talker)
                if self.you and content.get("kind") not in OWN and not self.talker.alone:
                    self.you.hears(self.talker, content["at"] + (content["letters"] or [0])[-1], content.get("kind") == "thought", now)

    def meet(self, session, state):
        """A head comes, hears what goes on, or leaves."""
        if session == YOU:
            if self.you and not state:
                self.you.leave()
                self.you = None
            elif state:
                self.you = self.you or You(self)
                if self.moved and self.you.state and self.you.state.get("table") != state.get("table"):
                    self.moved = None  # at another table he sits where he belongs
                    self.keep()
                self.you.state = state
                self.dress_up(self.you, state)
            return
        head = self.heads.get(session)
        if not state:
            if head:
                self.part()
                self.heads.pop(session).leave()
                self.order.remove(session)
                if self.talker is head:
                    self.talker = None
                self.arrange()
            return
        if not head:
            head = self.heads[session] = Head(self, session)
            self.order.append(session)
            self.tell({"did": "away", "session": session, "is": False})
        head.state = state
        if self.dress_up(head, state):
            self.arrange()

    def dress_up(self, head, state):
        """Puts on what he is to look like. Returns whether that is something new."""
        wanted = state["folder"], state.get("style")
        if head.worn != wanted and wanted not in head.refused:
            try:
                head.wear(*wanted)
                return True
            except (ValueError, TypeError, tk.TclError) as error:
                head.refused.add(wanted)
                log(self.home, f"avatar {Path(state['folder']).name}: {error}")

    def is_talking(self, now):
        """Whether Claude is being heard; what a poked head says does not count."""
        said = self.saying
        return bool(said and said.get("kind") not in OWN and now < said["at"] + (said["letters"] or [0])[-1] + 0.3)

    def stop_talking(self):
        self.saying = None
        self.tell({"did": "click"})

    play = staticmethod(play)

    def run(self):
        self.tick()
        self.root.mainloop()


def main():
    home, news, lock = Path(sys.argv[1]), queue.Queue(), threading.Lock()

    def read():
        for line in sys.stdin.buffer:
            news.put(json.loads(line))
        news.put(None)

    def tell(message):
        with lock:
            try:
                print(json.dumps(message), flush=True)
            except OSError:
                pass  # the host has ended, and so will its input

    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    threading.Thread(target=read, daemon=True).start()
    try:
        Crowd(home, news, tell).run()
    except Exception as error:
        log(home, f"avatar: {type(error).__name__}: {error}")
        raise


if __name__ == "__main__":
    main()
