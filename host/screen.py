"""The host's line to avatar.py, which it starts itself: only that program hears what everybody says."""
import json
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

START_EVERY, LONELY = 5, 5  # seconds


class Screen:
    def __init__(self, home, hear):
        self.home, self.hear = home, hear
        self.states = {}  # by session: what its head has to know
        self.process, self.lines = None, None
        self.started = self.needed = -1e9
        self.lock = threading.RLock()

    @property
    def runs(self):
        return self.process is not None and self.process.poll() is None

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

    def send(self, message):
        with self.lock:
            if self.runs:
                self.lines.put(message)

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
        self.process = subprocess.Popen(
            [sys.executable, str(Path(__file__).with_name("avatar.py")), str(self.home)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.lines = queue.Queue()
        threading.Thread(target=self.write, args=(self.process, self.lines), daemon=True).start()
        threading.Thread(target=self.read, args=(self.process,), daemon=True).start()
        for session, state in self.states.items():
            self.lines.put({"do": "head", "session": session, "state": state})

    def end(self):
        with self.lock:
            if self.process:
                self.lines.put(None)
            self.process, self.started = None, -1e9

    def write(self, process, lines):
        """In a thread of its own, so that a program that hangs holds up nobody."""
        try:
            while (message := lines.get()) is not None:
                process.stdin.write(json.dumps(message).encode() + b"\n")
                process.stdin.flush()
            process.stdin.close()
        except OSError:
            pass

    def read(self, process):
        for line in process.stdout:
            try:
                self.hear(json.loads(line))
            except ValueError:
                pass
        process.wait()
