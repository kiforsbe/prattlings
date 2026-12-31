"""What the host needs to know of an avatar: his voice, his character and his own lines. avatar.py checks the rest."""
import json
import random
from pathlib import Path

import voices
from choices import is_style

BLEEP_LIMITS = {"letter": (0.01, 0.1), "grunt": (0.03, 0.3), "pitch": (50, 600), "mouth": (0.4, 2.5), "meow": (0, 1), "purr": (0, 1)}
SCENES = json.loads((Path(__file__).parent / "banter.json").read_text(encoding="utf-8"))
HERE = Path(__file__).resolve().parent.parent / "avatars"


def bleep_numbers(given):
    return {
        name: min(high, max(low, float(given[name])))
        for name, (low, high) in BLEEP_LIMITS.items() if isinstance(given, dict) and isinstance(given.get(name), (int, float))
    }


def scenes(given):
    """His part in each scene of banter.json that he knows whole: for each beat the lines he may say, one or several."""
    found = {}
    for name, beats in SCENES.items():
        his = given.get(name) if isinstance(given, dict) else None
        if isinstance(his, dict):
            ways = {beat: way if isinstance(way, list) else [way] for beat, way in his.items() if beat in beats}
            fits = all(way and all(isinstance(line, dict) and isinstance(line.get("say"), str) and line["say"].strip() for line in way) for way in ways.values())
            if fits and len(ways) == len(beats):
                found[name] = ways
    return found


def leanings(given):
    """How much likelier than others he is to take a branch, by its name."""
    return {
        name: min(10, max(0, times)) for name, times in given.items() if isinstance(times, (int, float))
    } if isinstance(given, dict) else {}


class Look:
    def __init__(self, folder):
        found = json.loads((folder / "avatar.json").read_text(encoding="utf-8"))
        if found.get("format") != 1 or not isinstance(found.get("name"), str):
            raise ValueError("not an avatar")
        self.id, self.folder, self.name = folder.name, folder.as_posix(), found["name"].strip()[:20]
        self.is_person = found.get("person") is True  # he stands for the person, and speaks for nobody
        voice = found.get("voice")
        self.voice = voice if voices.is_voice(voice) else voices.BLEEP
        nicknames = found.get("nicknames") if isinstance(found.get("nicknames"), list) else []
        # What he comes to when he is called.
        self.names = [self.name, *(name.strip()[:40] for name in nicknames[:6] if isinstance(name, str) and name.strip())]
        self.bleep = bleep_numbers(found.get("bleep"))
        # How he can be drawn, the usual way first.
        styles = found.get("styles") if isinstance(found.get("styles"), dict) else {}
        self.styles = [str(found.get("style") or "usual")[:30], *(name for name in styles if is_style(name) and name)]
        self.manner, self.examples = str(found.get("manner") or ""), found.get("examples") or []
        self.lines = found.get("lines") if isinstance(found.get("lines"), dict) else {}
        self.scenes, self.leans = scenes(found.get("banter")), leanings(found.get("leans"))

    @property
    def character(self):
        """For clients that word things with a model of their own."""
        return {"name": self.name, "manner": self.manner, "examples": self.examples}

    def line(self, occasion, lately=()):
        lines = self.lines.get(occasion)
        lines = [line for line in lines if isinstance(line, dict) and isinstance(line.get("say"), str)] if isinstance(lines, list) else []
        return random.choice([line for line in lines if line["say"] not in lately] or lines or [None])


def find_all(home):
    """Those that come with the plugin, and the person's own, by the name of their folder."""
    found = {}
    for place in (HERE, Path(home) / "avatars"):
        for folder in sorted(place.iterdir()) if place.is_dir() else ():
            try:
                found[folder.name] = Look(folder)
            except (OSError, ValueError, AttributeError):
                pass
    return found
