"""One thing that a client is represented by: an avatar or a voice, with settings and a state of its own."""
import hashlib
import json
import os
import re
import time
from pathlib import Path

import looks
import voices

CLAUDE = "Claude Code"
# What a client says goes on, and what avatar.py calls that.
DOINGS = {"hello": "hello", "idle": "idle", "working": "working", "background": "background", "waiting": "curious", "failed": "worried"}
SUGGESTIONS = ("avatar", "voice", "speed", "show", "hideAfter")
HIDE_AFTER = 15


def file_name(client, key):
    """How a session is called in file names. Claude Code's keys are kept, as avatars had files before there was a host."""
    if client == CLAUDE and re.fullmatch(r"[\w-]{1,80}", key, re.ASCII):
        return key
    plain = re.sub(r"[^a-z0-9]+", "-", f"{client} {key}".lower()).strip("-")[:40]
    return f"{plain}--{hashlib.sha256(json.dumps([client, key]).encode()).hexdigest()[:10]}"


def checked(given):
    """The settings among these that make sense."""
    fits = {
        "avatar": lambda v: isinstance(v, str) and len(v) <= 100,
        "voice": lambda v: isinstance(v, str) and (v == "" or voices.VOICE.fullmatch(v)),
        "speed": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and 0.5 <= v <= 2,
        "show": lambda v: v in voices.SHOWS,
        "hideAfter": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 10_000,
    }
    return {name: given[name] for name in SUGGESTIONS if name in given and fits[name](given[name])}


class Session:
    def __init__(self, home, client, key):
        self.home, self.client, self.key = Path(home), client, key
        self.id = file_name(client, key)
        self.suggested, self.label, self.is_quiet = {}, "", False
        self.doing, self.since = "hello", time.time()
        self.connection = None  # None while its client is gone
        self.missing_since = 0.0
        self.round = 0  # raised by stop: sentences of an earlier round are not wanted any more
        self.lately = []
        self.look = None

    # --- settings: what the person chose for this session, then what the client suggests, then what is chosen for all

    def setting(self, name, usual=None):
        own = checked(voices.own_choices(self.home, self.id))
        return own.get(name, self.suggested.get(name, usual))

    def find_look(self):
        """The avatar that counts now, or None. Returns whether that is another one than before."""
        before = self.look and self.look.folder
        wanted = self.setting("avatar", voices.usual_avatar(self.home))
        everybody = looks.find_all(self.home)
        by_name = {look.name.lower(): look for look in everybody.values()}
        self.look = everybody.get(wanted) or by_name.get(str(wanted).lower())
        return (self.look and self.look.folder) != before

    @property
    def voice(self):
        if not self.look:
            picked = str(self.setting("avatar", voices.usual_avatar(self.home)))
            plain = picked.removeprefix("voice:")
            return self.setting("voice") or (plain if picked.startswith("voice:") and voices.VOICE.fullmatch(plain) else "af_heart")
        own = voices.own_choices(self.home, self.id).get("voices")
        if self.suggested.get("voice") and not (isinstance(own, dict) and self.look.id in own):
            return self.suggested["voice"]
        return voices.chosen(self.home, self.look.folder, self.look.voice, self.id)

    @property
    def speed(self):
        return float(self.setting("speed", 1.0))

    def is_heard(self, kind):
        return not self.look or voices.is_heard(self.home, kind, self.id, self.suggested.get("show"))

    def choose(self, change):
        """The person chose this, for this session."""
        change = checked(change)
        voice = change.pop("voice", None)
        if change:
            voices.keep_own(self.home, self.id, change)
        self.find_look()
        if voice is not None and self.look:
            voices.choose(self.home, self.look.folder, voice, self.id)
        elif voice:
            voices.keep_own(self.home, self.id, {"voice": voice})

    def reset(self):
        voices.forget_own(self.home, self.id)

    def described(self):
        return {
            "session": self.key, "avatar": self.look.id if self.look else None, "character": self.look.character if self.look else None,
            "settings": {
                "voice": self.voice, "speed": self.speed, "show": voices.show(self.home, self.id, self.suggested.get("show")),
                "hideAfter": self.setting("hideAfter", HIDE_AFTER),
            },
        }

    # --- the head on the desktop, which reads this file

    @property
    def state_file(self):
        return self.home / f"avatar-now-{self.id}.json"

    def tell(self):
        """What goes on, for avatar.py. Without an avatar there is nothing to tell."""
        if not self.look:
            self.state_file.unlink(missing_ok=True)
            return
        state = {
            "doing": DOINGS[self.doing], "at": self.since, "folder": self.look.folder, "pid": os.getpid(), "label": self.label,
            "hideAfter": self.setting("hideAfter", HIDE_AFTER), "show": self.suggested.get("show"), "voice": self.suggested.get("voice"),
        }
        self.state_file.write_text(json.dumps(state), encoding="utf-8")

    def leave(self):
        self.state_file.unlink(missing_ok=True)
