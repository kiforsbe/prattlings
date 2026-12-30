"""Calling an avatar by his name: whom to wait for, and who is meant. names.py does the hearing."""
import time

import models
from alone import log
from helper import Helper

START_EVERY = 10  # seconds
ECHO = 0.6  # seconds that a name which an avatar said himself may still be in the air


class Calling(Helper):
    def __init__(self, host):
        super().__init__("names.py", host.home, self.heard)
        self.host, self.names, self.is_muted, self.started, self.trouble = host, [], False, -1e9, None
        self.mute_until = 0.0

    @property
    def is_wanted(self):
        return self.host.choices.of().get("comesWhenCalled") is True

    def who_can_come(self):
        """Sessions that can be spoken to, by each name of their avatar; the one that did something last goes before the others."""
        found = {}
        if self.is_wanted and models.is_there(self.home, "names"):
            for session in sorted(self.host.sessions.values(), key=lambda one: one.since):
                if session.connection and self.host.listening.can_hear(session):
                    found.update(dict.fromkeys(session.look.names, session))
        return found

    def check(self, now):
        """Now and then: the program runs as long as there is somebody to call, and knows their names."""
        names = sorted(self.who_can_come())
        if not names:
            if self.runs:
                self.end()
                self.names = []
            return
        if not self.runs:
            if now - self.started < START_EVERY:
                return
            self.started, self.names, self.is_muted = now, [], False
            self.start()
        if names != self.names:
            self.names = names
            self.send({"do": "names", "names": names})
        if self.is_muted and now > self.mute_until:
            self.is_muted = False
            self.send({"do": "mute", "is": False})

    def before_saying(self, text, seconds):
        """An avatar who says a name himself is not to be taken for the person."""
        if self.runs and any(name.lower() in text.lower() for name in self.names):
            self.is_muted, self.mute_until = True, time.monotonic() + seconds + ECHO
            self.send({"do": "mute", "is": True})

    def enough(self):
        self.send({"do": "enough"})

    def heard(self, message):
        """What names.py says."""
        with self.host.lock:
            did = message.get("did")
            if did == "called":
                session = self.who_can_come().get(message["name"])
                if not session or not self.host.listening.called(session):
                    self.enough()
            elif did == "sound":
                self.host.listening.pass_on(message["data"])
            elif did == "failed" and message.get("message") != self.trouble:  # it goes on trying, so say it once
                self.trouble = message.get("message")
                log(self.home, f"names: {self.trouble}")
