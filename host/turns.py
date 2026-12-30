"""Whose turn it is to speak: sessions go in the order they asked, and each finishes what it has to say."""
import threading
from collections import deque

TURN_SECONDS = 1.2  # a session keeps its turn this long, as its next sentence may be on its way


class Turns:
    def __init__(self):
        self.waiting = {}  # session: its sentences; in the order the sessions asked
        self.holder, self.under_way, self.quiet_since = None, 0, 0.0
        self.lock = threading.Lock()

    def add(self, session, sentence):
        with self.lock:
            self.waiting.setdefault(session, deque()).append(sentence)

    def count(self, session):
        with self.lock:
            return len(self.waiting.get(session, ()))

    def next(self, now):
        """(session, sentence) to make now, or None. Call done() when it has been spoken or dropped."""
        with self.lock:
            if self.holder not in self.waiting:
                if self._is_held(now):
                    return None
                self.holder = next(iter(self.waiting), None)
                if self.holder is None:
                    return None
            queue = self.waiting[self.holder]
            sentence = queue.popleft()
            if not queue:
                del self.waiting[self.holder]
            self.under_way += 1
            return self.holder, sentence

    def done(self, now):
        with self.lock:
            self.under_way -= 1
            self.quiet_since = now

    def drop(self, session):
        """Forgets what the session still had to say, and returns it. Its turn is over."""
        with self.lock:
            if self.holder == session:
                self.holder = None
            return list(self.waiting.pop(session, ()))

    def is_held(self, now):
        with self.lock:
            return bool(self.waiting) or self._is_held(now)

    def _is_held(self, now):
        # Sentences already being made or spoken are played in order, so a dropped turn waits for none.
        return self.holder is not None and (self.under_way > 0 or now - self.quiet_since < TURN_SECONDS)
