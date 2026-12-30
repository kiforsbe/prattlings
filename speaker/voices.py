"""What the person chose in the avatar's menu: another voice for him, and whether he is heard, read or both."""
import json
import re
import zipfile
from pathlib import Path

BLEEP = "bleep"
VOICE = re.compile("bleep|[ab][fm]_[a-z]+")


def all_choices(home):
    try:
        found = json.loads((Path(home) / "avatar-voices.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def chosen(home, folder, usual):
    """The voice for the avatar in this folder, or `usual` when nothing (valid) was chosen."""
    voice = all_choices(home).get(Path(folder).name) if folder else None
    return voice if isinstance(voice, str) and VOICE.fullmatch(voice) else usual


def choose(home, folder, voice):
    """`voice` None goes back to the avatar's own."""
    choices = all_choices(home)
    choices.pop(Path(folder).name, None)
    if voice:
        choices[Path(folder).name] = voice
    (Path(home) / "avatar-voices.json").write_text(json.dumps(choices), encoding="utf-8")


SHOWS = ("both", "voice", "bubbles", "silent thoughts")


def show(home):
    """Whether an avatar is heard, read, or both; "silent thoughts" are read only, answers are both."""
    try:
        found = json.loads((Path(home) / "avatar-show.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "both"
    return found if found in SHOWS else "both"


def is_heard(home, kind):
    """False when these words are only to be read. A hidden avatar cannot be read, so then he is heard."""
    choice = show(home)
    silent = choice == "bubbles" or (choice == "silent thoughts" and kind == "thought")
    if not silent:
        return True
    try:
        return json.loads((Path(home) / "avatar-hidden.json").read_text(encoding="utf-8")) is True
    except (OSError, ValueError):
        return False


def english_voices(home):
    """{"US, female": ["af_heart", ...], ...} as they are in the voices file."""
    try:
        with zipfile.ZipFile(Path(home) / "voices-v1.0.bin") as file:
            names = sorted(Path(name).stem for name in file.namelist())
    except (OSError, zipfile.BadZipFile):
        return {}
    kinds = {"af": "US, female", "am": "US, male", "bf": "UK, female", "bm": "UK, male"}
    return {kind: [name for name in names if name.startswith(start + "_")] for start, kind in kinds.items()}
