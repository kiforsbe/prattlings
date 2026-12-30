"""The talking heads on the desktop: one for each session that has an avatar.

    python avatar.py <speech folder>            shows them, until none is left
    python avatar.py <speech folder> --start    starts that as a program of its own, and returns

What goes on in a session, and which avatar it uses: avatar-now-<session>.json in the speech
folder, from the host. What is being said, and in which session: shared memory
(stage.py). The heads stand in one stack, with whoever speaks in front, or each in a place of his
own. A head leaves when his session switches him off ("doing": "gone") or ends. A click stops the
talking; when nobody talks it is a poke, and he answers with the next of his "pokes".
"""
import ctypes
import json
import msvcrt
import subprocess
import sys
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path

import voices
from alone import log, start_alone
from figure import play, read_json
from head import Head
from stage import Stage

USUAL = {"x": None, "y": None, "size": None, "on_top": True, "through": False, "mirrored": False, "hanging": False}


def full_screen_program():
    """True while a game, film or presentation fills the screen: then he stays out of the way."""
    state = ctypes.c_int()
    return ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value in (2, 3, 4)


def process_lives(pid):
    process = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
    if not process:
        return False
    code = wintypes.DWORD()
    ctypes.windll.kernel32.GetExitCodeProcess(wintypes.HANDLE(process), ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(wintypes.HANDLE(process))
    return code.value == 259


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
        self.checked, self.hidden, self.lonely = {}, True, time.time()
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


def main():
    home = Path(sys.argv[1])
    if "--start" in sys.argv:
        start_alone(__file__, home)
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
