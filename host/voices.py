"""What the person chose in the avatar's menu: another voice for him, and whether he is heard, read or both."""
import json
import os
import re
import time
import zipfile
from pathlib import Path

BLEEP = "bleep"
VOICE = re.compile("bleep|[ab][fm]_[a-z]+")


def _read(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _own_file(home, session):
    """What was chosen for one session only: {"voices": {...}, "show": ...}. All else comes from the shared files."""
    return Path(home) / f"avatar-own-{session}.json" if isinstance(session, str) and re.fullmatch(r"[\w-]+", session) else None


def own_choices(home, session):
    path = _own_file(home, session)
    found = _read(path) if path else None
    return found if isinstance(found, dict) else {}


def keep_own(home, session, change):
    path = _own_file(home, session)
    path.write_text(json.dumps({**own_choices(home, session), **change}), encoding="utf-8")


def touch(home, session):
    """It is in use, so forget_old() leaves it alone."""
    path = _own_file(home, session)
    if path and path.exists():
        os.utime(path)


def forget_own(home, session):
    path = _own_file(home, session)
    if path:
        path.unlink(missing_ok=True)


def usual_avatar(home):
    """What sessions have that chose nothing: an avatar, "none", or a plain voice such as "voice:af_heart"."""
    found = _read(Path(home) / "avatar-usual.json")
    return found if isinstance(found, str) and found else "none"


def all_choices(home):
    found = _read(Path(home) / "avatar-voices.json")
    return found if isinstance(found, dict) else {}


def chosen(home, folder, usual, session=None):
    """The voice for the avatar in this folder, or `usual` when nothing (valid) was chosen. "" is his own voice."""
    if not folder:
        return usual
    own, name = own_choices(home, session).get("voices"), Path(folder).name
    voice = own[name] if isinstance(own, dict) and name in own else all_choices(home).get(name)
    return voice if isinstance(voice, str) and VOICE.fullmatch(voice) else usual


def choose(home, folder, voice, session):
    """For this session only; "" is the avatar's own voice."""
    voices = own_choices(home, session).get("voices")
    keep_own(home, session, {"voices": {**(voices if isinstance(voices, dict) else {}), Path(folder).name: voice}})


SHOWS = ("both", "voice", "bubbles", "silent thoughts")


def show(home, session=None, suggested=None):
    """Whether an avatar is heard, read, or both; "silent thoughts" are read only, answers are both.

    What the person chose for the session goes first, then what its client suggests, then what is chosen for all.
    """
    own = own_choices(home, session).get("show")
    found = own if own in SHOWS else suggested if suggested in SHOWS else _read(Path(home) / "avatar-show.json")
    return found if found in SHOWS else "both"


def choose_show(home, value, session):
    keep_own(home, session, {"show": value})


def is_heard(home, kind, session=None, suggested=None):
    """False when these words are only to be read. A hidden avatar cannot be read, so then he is heard."""
    choice = show(home, session, suggested)
    silent = choice == "bubbles" or (choice == "silent thoughts" and kind == "thought")
    return not silent or _read(Path(home) / "avatar-hidden.json") is True


def forget_old(home, days=90):
    for path in Path(home).glob("avatar-own-*.json"):
        if time.time() - path.stat().st_mtime > days * 86400:
            path.unlink(missing_ok=True)


def english_voices(home):
    """{"US, female": ["af_heart", ...], ...} as they are in the voices file."""
    try:
        with zipfile.ZipFile(Path(home) / "voices-v1.0.bin") as file:
            names = sorted(Path(name).stem for name in file.namelist())
    except (OSError, zipfile.BadZipFile):
        return {}
    kinds = {"af": "US, female", "am": "US, male", "bf": "UK, female", "bm": "UK, male"}
    return {kind: [name for name in names if name.startswith(start + "_")] for start, kind in kinds.items()}
