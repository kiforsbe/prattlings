"""One thing that a client is represented by: an avatar or a voice, with settings and a state of its own."""
import hashlib
import json
import re
import time
from types import SimpleNamespace

import looks
from voices import is_voice

CLAUDE = "Claude Code"
# What a client says goes on, and what avatar.py calls that.
DOINGS = {"hello": "hello", "idle": "idle", "working": "working", "background": "background", "waiting": "curious", "failed": "worried"}
SUGGESTIONS = ("avatar", "voice", "style", "speed", "show", "hideAfter")
HIDE_AFTER = 15
PLAIN = "voice:"


def file_name(client, key):
    """How a session is called in file names. Claude Code's keys are kept, so that its plugin finds the file."""
    if client == CLAUDE and re.fullmatch(r"[\w-]{1,80}", key, re.ASCII) and key not in ("all", "hidden"):
        return key
    plain = re.sub(r"[^a-z0-9]+", "-", f"{client} {key}".lower()).strip("-")[:40]
    return f"{plain}--{hashlib.sha256(json.dumps([client, key]).encode()).hexdigest()[:10]}"


class Session:
    def __init__(self, home, choices, client, key):
        self.home, self.choices, self.client, self.key = home, choices, client, key
        self.id = file_name(client, key)
        self.suggested, self.label, self.is_quiet = {}, "", False
        self.listens, self.confirms = False, 0  # whether the client wants what is said to the avatar; seconds to think again
        self.doing, self.since = "hello", time.time()
        self.connection = None  # None while its client is gone
        self.missing_since = 0.0
        self.round = 0  # raised by stop: sentences of an earlier round are not wanted any more
        self.asides = SimpleNamespace(round=0)  # the same for what he says of himself, when he is poked say
        self.lately = []
        self.look, self.is_away = None, False  # whether he hides or sleeps out of sight, as avatar.py says

    def setting(self, name, usual=None):
        """What the person chose for this session, then what the client suggests, then what is chosen for all."""
        for chosen in (self.choices.of(self.id), self.suggested, self.choices.of()):
            if name in chosen:
                return chosen[name]
        return usual

    def find_look(self):
        """The avatar that counts now, or None. Returns whether that is another one than before."""
        before = self.look and self.look.folder
        wanted = "none" if self.is_quiet else self.setting("avatar", "none")  # switched off, he leaves too
        everybody = {id: look for id, look in looks.find_all(self.home).items() if not look.is_person}
        self.look = everybody.get(wanted) or {look.name.lower(): look for look in everybody.values()}.get(wanted.lower())
        return (self.look and self.look.folder) != before

    def picked(self, name):
        """The voice or style chosen for his avatar; "" is the avatar's own."""
        own = self.choices.of(self.id).get(f"{name}s", {})
        if self.look.id in own:
            return own[self.look.id]
        return self.suggested.get(name) or self.choices.of().get(f"{name}s", {}).get(self.look.id, "")

    @property
    def style(self):
        """One of the avatar's styles, or None without an avatar."""
        if self.look:
            picked = self.picked("style")
            return picked if picked in self.look.styles else self.look.styles[0]

    @property
    def voice(self):
        if self.look:
            return self.picked("voice") or self.look.voice
        plain = self.setting("avatar", "none").removeprefix(PLAIN)
        return plain if is_voice(plain) else self.suggested.get("voice") or "af_heart"

    @property
    def speed(self):
        return float(self.setting("speed", 1.0))

    @property
    def show(self):
        return self.setting("show", "both")

    def is_heard(self, kind):
        """False when these words are only to be read. A hidden avatar cannot be read, so then he is heard."""
        silent = self.show == "bubbles" or (self.show == "silent thoughts" and kind == "thought")
        return not self.look or not silent or self.choices.are_hidden

    def described(self):
        return {
            "session": self.key, "avatar": self.look.id if self.look else None, "style": self.style,
            "character": self.look.character if self.look else None,
            "settings": {"voice": self.voice, "speed": self.speed, "show": self.show, "hideAfter": self.setting("hideAfter", HIDE_AFTER)},
        }

    def state(self):
        """What avatar.py has to know, or None without an avatar."""
        return self.look and {
            "doing": DOINGS[self.doing], "at": self.since, "folder": self.look.folder, "label": self.label, "show": self.show,
            "hideAfter": self.setting("hideAfter", HIDE_AFTER), "voice": self.picked("voice"),
            "style": self.style, "alone": self.choices.of(self.id).get("withYou") is False,
            "isUsual": self.choices.of().get("avatar") == self.look.id,
        }
