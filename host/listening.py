"""Talking to an avatar: whose turn it is to be spoken to, and what becomes of the words. ears.py does the hearing."""
import importlib
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import models
from alone import log
from helper import Helper

EARS_REST = 300  # seconds
TOO_LONG = 150  # something is wrong when it takes longer than ears.py allows itself
SHOWN = 3  # seconds that the bubble shows what was heard


class Ear:
    """One time that somebody is listened to."""

    def __init__(self, session):
        self.session, self.began = session, time.monotonic()
        self.is_open = True  # the microphone is
        self.was_called = False
        self.is_decided = False


class Listening(Helper):
    def __init__(self, host):
        super().__init__("ears.py", host.home, self.heard)
        self.host, self.ear, self.kind, self.last = host, None, None, 0.0
        self.fetching = {}  # by name: how far it is
        self.trouble = None

    # --- which model

    @property
    def chosen(self):
        return self.host.choices.of().get("listensWith", "none")

    @property
    def names_status(self):
        there = models.is_there(self.home, "names")
        return "off" if not self.host.calling.is_wanted else "ready" if there else "fetching" if "names" in self.fetching else "failed"

    def can_hear(self, session):
        return session.listens and session.look is not None and models.is_there(self.home, self.chosen)

    def status(self):
        """For the settings panel."""
        name = self.chosen
        is_there = models.is_there(self.home, name)
        return {
            "with": name, "status": "none" if name == "none" else "ready" if is_there else "fetching" if name in self.fetching else "failed",
            "done": self.fetching.get(name), "message": None if is_there else self.trouble, "names": self.names_status,
        }

    def prepare(self, name=None):
        """Another model was chosen, or "names": fetches it when it is not here yet."""
        if not name:
            name = self.chosen
            self.end()
        if name != "none" and not models.is_there(self.home, name) and name not in self.fetching:
            self.fetching[name], self.trouble = 0, None
            threading.Thread(target=self.fetch, args=(name,), daemon=True).start()

    def fetch(self, name):
        try:
            work = subprocess.Popen(
                [sys.executable, str(Path(models.__file__)), str(self.home), name],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW, text=True,
            )
            for line in work.stdout:
                found = json.loads(line)
                if found.get("status") == "failed":
                    self.trouble = found["message"]
                    log(self.home, f"host: {name}: {self.trouble}")
                self.fetching[name] = found.get("done", self.fetching[name])
                self.host.tell_panels()
        finally:
            importlib.invalidate_caches()  # the package is new to this program
            self.fetching.pop(name, None)
            with self.host.lock:
                self.host.changed_for_all()
            self.host.tell_panels()

    # --- being spoken to; all with the host's lock

    @property
    def is_open(self):
        return self.ear is not None and self.ear.is_open

    def click(self, session):
        """Begins, or finishes; or, while the words are shown before they are sent, keeps them from being sent."""
        ear = self.ear
        if ear and ear.session is session:
            if ear.is_open:
                self.send({"do": "finish"})
            else:
                self.decide(ear, False)
            return
        if ear:
            self.forget()
        if self.can_hear(session):
            self.begin(session, {"do": "listen"})

    def called(self, session):
        """The same, but he was called by name. Returns whether he listens now."""
        if self.is_open:
            return False
        if self.ear:
            self.decide(self.ear, bool(self.ear.session.confirms) or None)
        self.begin(session, {"do": "listen", "names": session.look.names})
        self.ear.was_called = True
        self.show(level=0, text="", was_called=True)
        return True

    def pass_on(self, data):
        if self.is_open and self.ear.was_called:
            self.send({"do": "sound", "data": data})

    def close(self, ear):
        """The microphone is not needed any more, at least not for this."""
        ear.is_open = False
        if ear.was_called:
            self.host.calling.enough()

    def begin(self, session, order):
        self.host.stop(session)
        self.host.quiet(session)
        self.ear, self.last = Ear(session), time.monotonic()
        if not self.runs or self.kind != self.chosen:
            self.end()
            self.kind = self.chosen
            self.start(self.kind)
        self.show(level=0, text="")
        self.send(order)

    def forget(self, session=None):
        ear = self.ear
        if ear and session in (None, ear.session):
            ear.is_decided = True
            if ear.is_open:
                self.send({"do": "forget"})
            self.show(None)
            self.close(ear)
            self.ear = None

    def show(self, is_shown=True, **ear):
        self.host.screen.send({"do": "ear", "session": self.ear.session.id, "ear": {"is_open": self.ear.is_open, **ear} if is_shown else None})

    def heard(self, message):
        """What ears.py says."""
        with self.host.lock:
            ear, did = self.ear, message.get("did")
            if not ear or not ear.is_open:
                return
            self.last = time.monotonic()
            if did == "hearing":
                self.show(level=message["level"], text=message["text"])
                return
            self.close(ear)
            if did == "heard":
                wait = ear.session.confirms
                self.show(text=message["text"], seconds=wait or SHOWN, is_asking=bool(wait))
                ear.text = message["text"]
                if wait:
                    threading.Timer(wait, self.decide, (ear, True)).start()
                else:
                    self.decide(ear, None)
                return
            self.show(None)
            self.ear = None
            if did == "failed":
                log(self.home, f"ears: {message.get('message')}")
                self.host.speak(ear.session, {"text": "I cannot use the microphone. Is it plugged in and allowed?", "mood": "worried", "kind": "poke"})
            elif not ear.was_called:  # called for nothing, most likely, he goes quiet again without a word
                self.host.remark_or(ear.session, "misheard", "I did not catch that.")

    def decide(self, ear, is_sure):
        """The words go to the client: to be sent (True), only filled in (False), or as it likes (None)."""
        with self.host.lock:
            if ear.is_decided:
                return
            ear.is_decided = True
            if is_sure is not None:
                self.show(text=ear.text, seconds=1)
            client = ear.session.connection
            if client:
                client.send("heard", session=ear.session.key, text=ear.text, isSure=is_sure)
            if self.ear is ear:
                self.ear = None

    def ended(self, process):
        if self.process is process and self.is_open:
            self.heard({"did": "failed", "message": "ears.py ended"})

    def check(self, now):
        if self.ear and now - self.ear.began > TOO_LONG:
            self.forget()
        if self.runs and not self.ear and now - self.last > EARS_REST:
            self.end()
