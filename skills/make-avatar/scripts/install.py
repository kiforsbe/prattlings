# /// script
# requires-python = ">=3.10"
# ///
"""Checks an avatar and puts it where the person's own avatars are, so that it stands in the menu.

    uv run install.py <folder> --as <id>          checks, and copies only what an avatar needs
    uv run install.py <folder> --check            only checks
    uv run install.py <folder> --as <id> --style <name>    adds the pictures as another style of an avatar that is there
    ... --person                                  it stands for the person, across from the one they talk to, and speaks for nobody
    ... --replace                                 an avatar with that id may be overwritten
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FEELINGS = ("happy", "surprised", "sorry", "proud", "curious", "sheepish", "determined", "worried")
SHOWS, BITS, WAYS = ("tumble", "spin", "knock"), ("hearts", "stars", "sparks", "feathers"), ("sink", "fly", "stroll", "bounce")
OCCASIONS = ("start", "aside", "answer", "hello", "permission", "voice", "misheard", "lifted", "hanging", "goodnight", "woken", "mutter")
STYLE, STYLE_IS = "[a-z0-9-]{1,30}", "lower case letters, digits and dashes"
SILENT = ("start", "aside", "answer", "hello", "permission", "misheard", "mutter")
SCENES = json.loads((ROOT / "host" / "banter.json").read_text(encoding="utf-8"))


def problems(folder, is_person=False):
    """What is wrong, and what could be better."""
    wrong, better = [], []
    try:
        look = json.loads((folder / "avatar.json").read_text(encoding="utf-8"))
        assert isinstance(look, dict)
    except (OSError, ValueError, AssertionError) as error:
        return [f"avatar.json is missing or not JSON: {error}"], []
    name = look.get("name")
    if not isinstance(name, str) or not 0 < len(name.strip()) <= 20:
        wrong.append("name: needs 1 to 20 letters")
    poses = look.get("poses") or {}
    if look.get("format") != 1 or "idle" not in poses or not (folder / str(look.get("image"))).is_file():
        wrong.append("no picture yet: run sheet.py first")
    missing = [pose for pose in FEELINGS if pose not in poses]
    if missing:
        better.append(f"no face for {', '.join(missing)}: it looks as usual then")
    if len(look.get("nicknames") or []) > 6:
        wrong.append("nicknames: six at most")
    voice = "[ab][fm]_[a-z]+"
    if not re.fullmatch(f"bleep|{voice}", str(look.get("voice", "bleep"))):
        wrong.append('voice: "bleep" or a Kokoro voice such as "bm_george"')
    if "human" in look and not re.fullmatch(voice, str(look["human"])):
        wrong.append('human: a Kokoro voice such as "bm_george"')
    if len(str(look.get("manner") or "")) > 400:
        wrong.append(f"manner: {len(look['manner'])} letters, 400 at most")
    leaves = look.get("leaves") or {}
    if leaves and (leaves.get("by") not in WAYS or leaves.get("face", "idle") not in poses):
        wrong.append(f"leaves: by must be one of {', '.join(WAYS)}, and face a pose")

    lines, pokes = look.get("lines") or {}, look.get("pokes") or []
    said = []
    for where, some in [*lines.items(), *((f"pokes {n + 1}", some) for n, some in enumerate(pokes))]:
        if where not in OCCASIONS and not where.startswith("pokes"):
            wrong.append(f"lines: there is no occasion {where}")
        if where in OCCASIONS and len(some) < 6:
            better.append(f"{where}: {len(some)} lines, six or more do not repeat so soon")
        for line in some:
            say = line.get("say")
            said.append(say)
            here = f'{where}, "{say}"'
            if not isinstance(say, str) or not say.strip():
                wrong.append(f"{where}: a line without words")
            if line.get("mood", "idle") not in poses:
                wrong.append(f"{here}: no face for {line['mood']}")
            if line.get("show") not in (None, *SHOWS) or line.get("bits") not in (None, *BITS):
                wrong.append(f"{here}: show is one of {', '.join(SHOWS)}, bits one of {', '.join(BITS)}")
            if line.get("show") == "knock" and not look.get("things"):
                wrong.append(f"{here}: knock needs things to push")
            sound = line.get("sound")
            if sound and where in SILENT:
                wrong.append(f"{here}: no sounds there")
            if sound and not any((place / f"{sound}.wav").is_file() for place in (folder, ROOT / "host" / "sounds")):
                wrong.append(f"{here}: there is no sound {sound}")
    banter = look.get("banter") or {}
    for scene, beats in banter.items():
        if scene not in SCENES:
            wrong.append(f"banter: there is no scene {scene}")
            continue
        for word, names in (("no", set(SCENES[scene]) - set(beats)), ("an unknown", set(beats) - set(SCENES[scene]))):
            wrong += [f"banter, {scene}: {word} beat {name}" for name in sorted(names)]
        for line in [line for beat in beats.values() for line in (beat if isinstance(beat, list) else [beat])]:
            said.append(line.get("say"))
            if not isinstance(line.get("say"), str) or not line["say"].strip():
                wrong.append(f"banter, {scene}: a line without words")
            if line.get("mood", "idle") not in poses:
                wrong.append(f'banter, {scene}, "{line.get("say")}": no face for {line["mood"]}')
    known = {beat for scene in SCENES.values() for beat in scene} | {"end"}
    wrong += [f"leans: there is no beat {name}" for name in sorted(set(look.get("leans") or {}) - known)]
    wrong += [f'said twice: "{say}"' for say in sorted({say for say in said if say and said.count(say) > 1})]
    if not is_person:
        wrong += [f"{field} is missing" for field in ("manner", "human") if not look.get(field)]
        absent = [when for when in OCCASIONS if when not in lines]
        better += [f"no lines for {', '.join(absent)}"] if absent else []
        missing = [scene for scene in SCENES if scene not in banter]
        better += [f"no part in the scenes {', '.join(missing)}: it does not chat with the others then"] if missing else []
        better += ["no pokes: it only says Hey"] if not pokes else []
        better += ["fewer than three examples: they shape the way it talks most"] if len(look.get("examples") or []) < 3 else []
    return wrong, better


def write(place, look):
    (place / "avatar.json").write_text(json.dumps(look, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def style_of(folder):
    """The name of the style it was drawn in; a description in many words is no name."""
    try:
        style = str(json.loads((folder / "character.json").read_text(encoding="utf-8")).get("style") or "ink")
    except (OSError, ValueError):
        return "usual"
    return style if re.fullmatch(STYLE, style) else "usual"


def add_style(folder, place, style, may_replace):
    """Another way to draw an avatar that is there: only the picture and what belongs to it."""
    if not re.fullmatch(STYLE, style):
        sys.exit(f"--style needs {STYLE_IS}")
    look = json.loads((place / "avatar.json").read_text(encoding="utf-8"))
    drawn = json.loads((folder / "avatar.json").read_text(encoding="utf-8"))
    styles = look.get("styles") or {}
    if style == look.get("style", "usual"):
        sys.exit(f"{style} is the usual style: install without --style, with --replace")
    if style in styles and not may_replace:
        sys.exit(f"{style} is there already: --replace")
    lost = sorted(set(look["poses"]) - set(drawn.get("poses") or {}))
    if "idle" in lost or not (folder / str(drawn.get("image"))).is_file():
        sys.exit("no picture yet: run sheet.py first")
    if lost:
        print(f"could be better: no face for {', '.join(lost)} in this style")
    own = {name: drawn[name] for name in ("scale", "cell", "still", "head", "poses") if name in drawn}
    shutil.copyfile(folder / drawn["image"], place / f"style-{style}.png")
    write(place, {**look, "styles": {**styles, style: {"image": f"style-{style}.png", **own}}})
    print(f"added: {style}, to {place}")


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("folder", type=Path)
    options.add_argument("--as", dest="id", help="lower case letters, digits and dashes: the name of its folder")
    options.add_argument("--style", help="what this way of drawing is called; else as in character.json")
    options.add_argument("--check", action="store_true")
    options.add_argument("--person", action="store_true")
    options.add_argument("--replace", action="store_true")
    options.add_argument("--home", type=Path, default=Path.home() / ".claude-speech", help="the speech folder, if it is another one")
    given = options.parse_args()
    place = given.home / "avatars" / (given.id or "")
    if given.style and given.id and (place / "avatar.json").is_file():
        return add_style(given.folder, place, given.style, given.replace)
    wrong, better = problems(given.folder, given.person)
    print(*(f"could be better: {line}" for line in better), *(f"WRONG: {line}" for line in wrong), sep="\n")
    if wrong:
        sys.exit(1)
    if given.check:
        return print("fine")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", given.id or ""):
        sys.exit("--as needs lower case letters, digits and dashes")
    if (ROOT / "avatars" / given.id).exists():
        sys.exit(f"{given.id} comes with the plugin: take another id")
    if place.exists() and not given.replace:
        sys.exit(f"{place} is there already: take another id, or --replace")
    look = json.loads((given.folder / "avatar.json").read_text(encoding="utf-8"))
    style = given.style or style_of(given.folder)
    if not re.fullmatch(STYLE, style):
        sys.exit(f"--style needs {STYLE_IS}")
    place.mkdir(parents=True, exist_ok=True)
    # Other styles that were added to the one it replaces stay.
    before = json.loads((place / "avatar.json").read_text(encoding="utf-8")) if (place / "avatar.json").is_file() else {}
    styles = {name: drawn for name, drawn in (before.get("styles") or {}).items() if name != style}
    look = {**look, "style": style, **({"styles": styles} if styles else {}), **({"person": True} if given.person else {})}
    # The photo and the drawings stay where they are.
    for file in (given.folder / look["image"], *([given.folder / look["things"]] if look.get("things") else []), *given.folder.glob("*.wav")):
        shutil.copyfile(file, place / file.name)
    write(place, look)
    print(f"installed: {place}")


if __name__ == "__main__":
    main()
