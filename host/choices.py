"""What the person chose, for all sessions and for each: the folder "choices", which only the host writes.

all.json holds what counts for all, and <session>.json what counts for one. Both can have:
    avatar      his id, "none", or a plain voice such as "voice:af_heart"
    voices      {avatar's id: voice}; "" is the avatar's own, over one that was chosen for all
    styles      {avatar's id: style}, for avatars that were drawn in several; "" is the usual one
    speed, hideAfter, show
<session>.json only:
    withYou     whether the person's avatar comes up in this session; without it, he does
and all.json only:
    listensWith the model that turns speech into text, or "none"
    you         the avatar that stands for the person, or "none"; without it, the first there is
    table       how far the two sit apart: "apart", "conference", "dinner", "podcast" or "beside"
    comes       when the person's avatar comes up: "speaking", "spoken to" or "always"
    banter      whether idle avatars chat with each other: "off", "sometimes", "often" or "silent"
    comesWhenCalled  whether the microphone waits for the avatars' names
"""
import json
import os
import re
import time
from pathlib import Path

from figure import COMES, TABLES
from models import MODELS
from voices import is_voice

BANTER = ("off", "sometimes", "often", "silent")
SHOWS = ("both", "voice", "bubbles", "silent thoughts")
DAYS = 90


def _is_number(value, low, high):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high


def is_style(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9-]{0,30}", value) is not None


FITS = {
    "avatar": lambda v: isinstance(v, str) and 0 < len(v) <= 100,
    "you": lambda v: isinstance(v, str) and 0 < len(v) <= 100,
    "comes": lambda v: isinstance(v, str) and v in COMES,
    "table": lambda v: isinstance(v, str) and v in TABLES,
    "voice": lambda v: v == "" or is_voice(v),
    "speed": lambda v: _is_number(v, 0.5, 2),
    "show": lambda v: isinstance(v, str) and v in SHOWS,
    "hideAfter": lambda v: _is_number(v, 0, 10_000),
    "withYou": lambda v: isinstance(v, bool),
    "banter": lambda v: isinstance(v, str) and v in BANTER,
    "voices": lambda v: isinstance(v, dict),
    "style": is_style,
    "styles": lambda v: isinstance(v, dict),
    "comesWhenCalled": lambda v: isinstance(v, bool),
    "listensWith": lambda v: isinstance(v, str) and v in ("none", *MODELS),
}


def checked(given, *names):
    """The settings among these that make sense."""
    found = {name: given[name] for name in names or FITS if name in given and FITS[name](given[name])}
    if "voices" in found:
        found["voices"] = {name: voice for name, voice in found["voices"].items() if voice == "" or is_voice(voice)}
    if "styles" in found:
        found["styles"] = {name: style for name, style in found["styles"].items() if is_style(style)}
    return found


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


class Choices:
    def __init__(self, home):
        self.home, self.folder = Path(home), Path(home) / "choices"
        if not self.folder.is_dir():
            self.folder.mkdir()
            self._bring_old()
        for path in (*self.folder.glob("*.json"), *self.home.glob("avatar-own-*.json")):
            if path.name not in ("all.json", "hidden.json") and time.time() - path.stat().st_mtime > DAYS * 86400:
                path.unlink(missing_ok=True)

    def _bring_old(self):
        """From version 0.4 and before, which had a file for each setting. They stay, for who goes back to it."""
        old = {name: read_json(self.home / f"avatar-{name}.json") for name in ("usual", "voices", "show", "hidden")}
        found = {"avatar": old["usual"], "voices": old["voices"], "show": old["show"]}
        self._write("all", checked({name: value for name, value in found.items() if value is not None}))
        self._write("hidden", old["hidden"] is True)
        for path in self.home.glob("avatar-own-*.json"):
            own = read_json(path)
            if isinstance(own, dict) and own:
                self._write(path.stem.removeprefix("avatar-own-"), checked(own, "voices", "show"))

    def _write(self, name, value):
        """Whole or not at all, as the plugin reads these files too."""
        path = self.folder / f"{name}.json"
        fresh = path.with_suffix(".new")
        fresh.write_text(json.dumps(value), encoding="utf-8")
        for _ in range(20):
            try:
                return os.replace(fresh, path)
            except PermissionError:  # somebody is reading it just now
                time.sleep(0.01)
        os.replace(fresh, path)

    def of(self, session=None):
        """What was chosen for this session only, or for all."""
        found = read_json(self.folder / f"{session or 'all'}.json")
        return checked(found) if isinstance(found, dict) else {}

    def change(self, change, session=None):
        self._write(session or "all", {**self.of(session), **change})

    def change_for(self, avatar, name, value, session=None):
        """What counts for one avatar only: `name` is "voices" or "styles", and "" his usual one."""
        found = {**self.of(session).get(name, {}), avatar: value}
        if not session and not value:  # there is nothing it would have to go over
            del found[avatar]
        self.change({name: found}, session)

    def reset(self, session):
        (self.folder / f"{session}.json").unlink(missing_ok=True)

    def touch(self, session):
        """It is in use, so it is not old."""
        path = self.folder / f"{session}.json"
        if path.exists():
            os.utime(path)

    @property
    def are_hidden(self):
        return read_json(self.folder / "hidden.json") is True

    def hide(self, are_hidden):
        if are_hidden != self.are_hidden:
            self._write("hidden", are_hidden)
