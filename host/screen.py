"""The host's line to avatar.py, which it starts itself: only that program hears what everybody says."""
import time

from helper import Helper

START_EVERY, LONELY = 5, 5  # seconds
YOU = ":you"  # in place of a session: the avatar of the person


class Screen(Helper):
    def __init__(self, home, hear):
        super().__init__("avatar.py", home, hear)
        self.states = {}  # by session: what its head has to know
        self.started = self.needed = -1e9

    def update(self, session, state):
        """A head comes, goes on or, with None, leaves."""
        with self.lock:
            if state is None:
                if self.states.pop(session, None) is None:
                    return
            else:
                self.states[session] = state
            if self.runs:
                self.send({"do": "head", "session": session, "state": state})
            elif state:
                self.check(time.monotonic())

    def check(self, now):
        """Now and then: starts the program when there are heads, also after it broke down, and ends it when there are none."""
        with self.lock:
            if self.states:
                self.needed = now
                if not self.runs and now - self.started > START_EVERY:
                    self.start(now)
            elif self.runs and now - self.needed > LONELY:
                self.end()

    def start(self, now):
        self.started = now
        super().start()
        for session, state in self.states.items():
            self.lines.put({"do": "head", "session": session, "state": state})

    def end(self):
        super().end()
        self.started = -1e9
