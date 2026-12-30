# /// script
# requires-python = ">=3.10"
# ///
"""Draws the pictures of an avatar with an image model, through the Codex CLI. One takes about a minute.

    uv run draw.py <folder> first                 the portrait, from character.json: first.png
    uv run draw.py <folder> first --styles ink pixel clay    one portrait in each style: first-ink.png and so on
    uv run draw.py <folder> pick ink              takes that one: first.png, and the style in character.json
    uv run draw.py <folder> faces [name ...]      the other pictures, as edits of it; those that exist are skipped
    uv run draw.py <folder> first --show          only prints the words that would be sent

character.json says who it is:
    "who"         in a few words, as "a woman in her thirties with curly red hair and green glasses"
    "look"        everything about the first picture: pose, clothes, what is typical
    "fixed"       what never changes, as "hair, glasses, ears and beard"
    "free"        what may move with a feeling, as "both arms and hands"
    "style"       one of the styles below, or your own words for how it is painted; "ink" when there is none
    "hand"        what it holds a megaphone with, when that is no hand: "paw", "wing"
    "background"  "magenta", or "green" when there is pink or purple in the figure
    "facing"      "front", or "right": turned a little that way, for one who talks to somebody beside him
    "photo"       a picture beside character.json to draw after. It is sent to the image model!
    "gestures"    what the body does with a feeling, where the usual does not fit: {"happy": "the hat flies up"}
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

STYLES = {
    "ink": "loose hand-painted ink and watercolour illustration with visible brush texture and dark ink outlines",
    "pixel": "chunky retro pixel art of a 16-bit game, made of big square pixels, about 120 across the whole picture, with a dark outline, few colours and no blur",
    "clay": "a handmade clay figure from a stop-motion film: soft rounded shapes, slight fingerprints, matt colours, even studio light",
    "comic": "a bold comic book drawing: strong black outlines of varying width, flat bright colours, one hard shadow tone",
    "flat": "a modern flat vector illustration: simple geometric shapes, few clear colours, no outlines and no texture",
    "anime": "a cel-shaded anime character: clean thin lines, large expressive eyes, two hard tones for each colour",
    "crayon": "a warm picture book drawing in wax crayon and coloured pencil: rough grain, wobbly dark outlines",
    "plush": "a sewn plush toy of felt and short fleece: visible stitches, embroidered mouth, button-like eyes that can still show feelings",
}
COLOURS = {"magenta": "#FF00FF", "green": "#00FF00"}
FACING = {
    "front": "Seen from the front, head and upper body, looking at the viewer.",
    "right": "Sitting at a slight angle: shoulders and body turned about 30 degrees towards the RIGHT edge of the picture, the head turned "
             "only about 15 to 20 degrees that way and tilted a little, relaxed. NOT a profile: both eyes, both cheeks and the whole mouth are "
             "clearly visible. The eyes look slightly to the right, past the viewer, as in a talk with somebody who sits there while the "
             "viewer is part of it too.",
}
AVOID = {"magenta": "magenta, purple or strong pink", "green": "green"}
ONCE = "Use the built-in image_gen tool exactly once{}. Do not run shell commands or edit files."
# Small changes: everything but the face stays.
CHANGES = {
    "open": "the mouth is open in the middle of a word: a clearly visible rounded dark red-brown opening about 90 image pixels high, "
            "in the place of the closed mouth. Eyes and nose do not change",
    "blink": "both eyes are closed in a slow relaxed blink: each eye is a lid with one thick gently curved dark line. "
             "The mouth does not change",
    "up": "both eyes look up and to the right, thinking. The mouth does not change",
    "worried": "a worried face: the eyebrows slant up towards the middle of the forehead, the eyes are wide, "
               "the closed mouth is a small wavy uneasy line",
}
# Feelings: face and body.
FEELINGS = {
    "happy": ("OVERJOYED: eyes closed in two upward curves like ^ ^, a huge closed smile", "cheering"),
    "surprised": ("STARTLED: eyes huge and perfectly round, eyebrows high up, the mouth a small round dark O", "thrown up in surprise"),
    "sorry": ("SORRY and sad: eyes look down with half lowered lids, eyebrows slant up to the middle, mouth turned down", "hanging low"),
    "proud": ("PROUD: eyes closed in calm downward curves, eyebrows raised, a satisfied closed smile", "resting proudly on the chest"),
    "curious": ("CURIOUS: one eyebrow much higher than the other, eyes wide open, a small closed mouth", "asking, with one finger or the like held up"),
    "sheepish": ("SHEEPISH, caught doing something silly: eyes look away to the side, blush on both cheeks, a crooked closed smile", "held together nervously"),
    "determined": ("DETERMINED: eyebrows slant steeply down over bright eyes, mouth firmly closed", "ready to start, clenched"),
    "asleep": ("ASLEEP: both eyes closed in relaxed downward curves, a tiny smile", "relaxed, at rest"),
}
MEGAPHONE = (
    "SHOUTING through a megaphone: one {hand} holds a red megaphone with a cream-white band by its grip, firmly and naturally. Its small end "
    "is right at the open mouth and hides it, the wide horn points to the RIGHT and a little up. Eyebrows raised, eyes wide open and "
    "visible, full of zeal"
)
FACES = [*CHANGES, *FEELINGS, "megaphone"]


def first_prompt(who):
    colour = who.get("background", "magenta")
    photo = (
        "Image 1: a photograph. Use it ONLY for who it is: turn that person or animal into a friendly drawn character with the same "
        "hair, face shape and typical details, simplified and kind, never a caricature. Leave out spots, redness, shine and tiredness. Do NOT copy its pose, light or background.\n"
        if who.get("photo") else ""
    )
    style = who.get("style") or "ink"
    return f"""{ONCE.format("")}
{photo}Primary request: a character for the corner of a computer desktop: {who["who"]}. {who["look"]}
{FACING["right" if who.get("facing") == "right" else "front"]} The head is large and takes up at least half of the height. The mouth is closed in a small calm smile, clearly visible, with nothing in front of it and room below it so that it can be opened later. Both eyes are clearly visible.
Style: {STYLES.get(style, style)}. Bold simple shapes: it will be shown about 240 pixels high.
The figure fills most of the square picture, with clear space above it and on both sides: the whole width of shoulders, arms and sleeves is inside the picture, and nothing touches its left or right edge. The bottom is cut off flat by a straight horizontal edge.
Constraints: crisp hard outer edge, no glow, haze or shadow, no text, no logo, nothing else in the picture. No {AVOID[colour]} in the figure.
Background: one flat solid {colour} {COLOURS[colour]} everywhere."""


def face_prompt(who, face):
    colour = who.get("background", "magenta")
    same = f"the same drawing style, texture, colours and lines, the same flat {colour} {COLOURS[colour]} background"
    start = f"""{ONCE.format(", as an EDIT of Image 1")}
Image 1: a finished drawn character, {who["who"]}. """
    if face in CHANGES:
        return start + f"""Return exactly the same picture: same size, same position, {same}, with ONE change: {CHANGES[face]}.
Head shape and tilt, {who["fixed"]}, clothes, body and {who["free"]} stay exactly where and as they are. No text. Everything else does not change at all."""
    if face == "megaphone":
        return start + f"""Draw the same character in the same picture, now {MEGAPHONE.format(hand=who.get("hand", "hand"))}.
Must stay exactly the same: picture size, the position, size, tilt and outline of the HEAD with {who["fixed"]}, the clothes, {same}, the flat straight cut at the bottom. Free to change: eyes, eyebrows, and {who["free"]}.
The whole megaphone is inside the picture, with clear background around it. No text, no letters, no sound waves, no shadow, nothing else outside the outline of the character."""
    feeling, gesture = FEELINGS[face]
    gesture = who.get("gestures", {}).get(face) or f"{who['free']}: {gesture}"
    return start + f"""Draw the same character in the same picture with a new emotion and new BODY LANGUAGE, strong and easy to read at small size: {feeling}. Body language: {gesture}.
Must stay exactly the same: picture size, the position, size, tilt and outline of the HEAD with {who["fixed"]}, the clothes, {same}, the flat straight cut at the bottom. Free to change: eyes, eyebrows and mouth inside the face, and {who["free"]}.
Everything stays inside the picture. Nothing ever covers eyes, nose or mouth. No text, no letters, no shadow, nothing outside the outline of the character."""


def draw(prompt, out, image, model, timeout=400):
    """Returns what went wrong, or None."""
    codex = shutil.which("codex")
    if not codex:
        return "the Codex CLI is not installed (npm install -g @openai/codex, then: codex login)"
    picture = ["-i", str(image.resolve())] if image else []
    command = [codex, "exec", "-m", model, "--skip-git-repo-check", "-s", "read-only", "-C", str(out.parent.resolve()), *picture, "-"]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        said = process.communicate(prompt.encode(), timeout=timeout)[0].decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        if os.name == "nt":  # it runs below a .cmd that would die alone
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
        process.kill()
        return f"no picture after {timeout} seconds"
    session = re.search(r"session id: ([0-9a-f-]+)", said, re.IGNORECASE)
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    found = sorted((home / "generated_images" / session[1]).glob("*.png"), key=lambda p: p.stat().st_mtime) if session else []
    if not found:
        return "no picture: " + " ".join(said.split())[-300:]
    shutil.copyfile(found[-1], out)
    return None


def pick(folder, who, style=None):
    if not style or not (folder / f"first-{style}.png").is_file():
        sys.exit("pick needs a style that was drawn with --styles")
    if any((folder / f"{name}.png").is_file() for name in FACES):
        sys.exit("there are faces of another portrait already: move them away first")
    shutil.copyfile(folder / f"first-{style}.png", folder / "first.png")
    (folder / "character.json").write_text(json.dumps({**who, "style": style}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"first.png: {style}")


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("folder", type=Path)
    options.add_argument("what", choices=("first", "pick", "faces"))
    options.add_argument("names", nargs="*", metavar="name", help=f"of the faces: {', '.join(FACES)}; after pick, a style")
    options.add_argument("--styles", nargs="+", choices=STYLES, metavar="style", help=", ".join(STYLES))
    options.add_argument("--again", action="store_true", help="draw it anew; the old one is kept as <name>-old.png")
    options.add_argument("--show", action="store_true", help="only print the words")
    options.add_argument("--model", default="gpt-6.3-astra", help="the Codex model that calls the image tool")
    options.add_argument("--at-once", type=int, default=3)
    given = options.parse_args()
    who = json.loads((given.folder / "character.json").read_text(encoding="utf-8"))
    missing = [name for name in ("who", "look", "fixed", "free") if not who.get(name)]
    unknown = [name for name in given.names if name not in (STYLES if given.what == "pick" else FACES)]
    if missing or unknown:
        sys.exit(f"character.json has no {', '.join(missing)}" if missing else f"there is no {', '.join(unknown)}")
    first = given.folder / "first.png"
    if given.what == "pick":
        return pick(given.folder, who, *given.names[:1])
    if given.what == "first":
        photo = given.folder / who["photo"] if who.get("photo") else None
        work = [(given.folder / f"first-{style}.png", first_prompt({**who, "style": style}), photo) for style in given.styles or ()]
        work = work or [(first, first_prompt(who), photo)]
    else:
        work = [(given.folder / f"{name}.png", face_prompt(who, name), first) for name in given.names or FACES]
    if given.show:
        return print("\n\n---\n\n".join(prompt for _, prompt, _ in work))

    def one(job):
        out, prompt, image = job
        if image and not image.is_file():
            return f"{out.name}: {image.name} is not there"
        if out.exists():
            if not given.again:
                return f"{out.name}: there already"
            out.replace(out.with_name(f"{out.stem}-old.png"))
        return f"{out.name}: {draw(prompt, out, image, given.model) or 'drawn'}"

    with ThreadPoolExecutor(max(1, min(4, given.at_once))) as several:
        for said in several.map(one, work):
            print(said, flush=True)
    sys.exit(0 if all(out.exists() for out, *_ in work) else 1)


if __name__ == "__main__":
    main()
