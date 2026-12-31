"""What an avatar looks like, which pose fits, and how he moves: rules only, nothing on the screen."""
import json
import math
import random
import re
import textwrap
import wave
import winsound
from pathlib import Path

COLUMNS, LINES, LINGER = 34, 4, 2.5
SLEEPY_AFTER = 600
# Seconds he believes the plugin that something goes on, without hearing it again.
BUSY = {"working": 7200, "background": 7200, "curious": 1800}
HIDE_AFTER = 15  # minutes without anything happening until he goes, unless the settings say otherwise
LEAVES = {"sink": 0.9, "fly": 1.7, "stroll": 2.8, "bounce": 2.2}  # how he can go, and come, and how many seconds that takes
FORMAT = 1
SIZES = {1: "Small", 1.5: "Medium", 2: "Large"}
BOX = 240  # everybody has a place of this size, whatever his cell is: he stands in its middle, on its lower edge
DRAWN = ("image", "scale", "things", "thingsScale", "cell", "still", "head", "poses")  # what a style has of its own
FORGETS, SQUIRMS, SHOW_LASTS = 9, 0.7, 2.6  # seconds: pokes are forgiven, he squirms, a special reaction goes on
POKES = [[{"say": "Hey!", "mood": "surprised"}, {"say": "Hee hee!", "mood": "happy"}, {"say": "Whoa!", "mood": "surprised", "show": "tumble"}]]


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_avatar(folder, style=None):
    """The checked avatar.json of a folder, in one of his styles; raises ValueError saying what is wrong."""
    folder = Path(folder)
    look = read_json(folder / "avatar.json")
    if not isinstance(look, dict):
        raise ValueError("avatar.json is missing or not JSON")
    if look.get("format") != FORMAT:
        raise ValueError(f"format must be {FORMAT}")
    styles = look.get("styles") if isinstance(look.get("styles"), dict) else {}
    look["usual"] = str(look.get("style") or "usual")
    if style != look["usual"] and isinstance(styles.get(style), dict):  # another picture, and what belongs to it
        own = {name: value for name, value in styles[style].items() if name in DRAWN}
        # How large a picture is drawn is said beside it: another one does not follow the usual one in that.
        own = {**({"scale": 1} if "image" in own else {}), **({"thingsScale": 1} if "things" in own else {}), **own}
        look = {**look, **own, "style": style}
    image = (folder / str(look.get("image", ""))).resolve()
    if folder.resolve() not in image.parents or not image.is_file():
        raise ValueError("image must name a picture in the avatar's folder")
    cell = look.get("cell")
    if not (isinstance(cell, list) and len(cell) == 2 and all(isinstance(n, int) and 16 <= n <= 1024 for n in cell)):
        raise ValueError("cell must be [width, height] in pixels")
    for name in ("scale", "thingsScale"):
        look.setdefault(name, 1)
        if look[name] not in (1, 2, 3, 4):
            raise ValueError(f"{name} must be 1, 2, 3 or 4")
    poses = look.get("poses")
    if not isinstance(poses, dict) or "idle" not in poses:
        raise ValueError('poses must have at least "idle"')
    for name, pose in poses.items():
        rows = pose.get("rows") if isinstance(pose, dict) else None
        if not rows or not all(isinstance(row, int) and row >= 0 for row in rows):
            raise ValueError(f'pose "{name}" needs rows, like [0]')
    pokes = look.get("pokes") or POKES
    if not isinstance(pokes, list) or not all(
        isinstance(lines, list) and lines and all(isinstance(line, dict) and isinstance(line.get("say"), str) for line in lines)
        for lines in pokes
    ):
        raise ValueError('pokes must be a list of rounds, like [[{"say": "Hey!", "mood": "surprised"}]]')
    lines = look.get("lines") if isinstance(look.get("lines"), dict) else {}
    lines = {
        when: [line for line in some if isinstance(line, dict) and isinstance(line.get("say"), str)]
        for when, some in lines.items() if isinstance(some, list)
    }
    leaves = look.get("leaves") if isinstance(look.get("leaves"), dict) else {}
    leaves = {**leaves, "by": leaves.get("by") if leaves.get("by") in LEAVES else "sink"}
    return {**look, "image": str(image), "pokes": pokes, "lines": lines, "leaves": leaves}


PATIENCE = 15  # seconds for the words to be sent, and for the answer to be spoken once the work is done
WAITS = {"walks off": 60, "falls asleep": 180}  # how his waiting may end when it takes too long, and after how many seconds he leaves
# How he waits: (after so many seconds, his face, what he may think, how he moves).
IMPATIENCE = (
    (12, "curious", ("Hm?", "Any news?", "Still there?"), None),
    (22, "working", (), "sway"),
    (34, "determined", ("Any day now.", "Tick. Tock.", "Hello? Anybody?", "I had plans today."), "tap"),
)
IMPATIENCE_ENDS = {
    "walks off": (52, "determined", ("Right. I'm off.", "That's it. I'm leaving.", "You know where to find me."), None),
    "falls asleep": (46, "asleep", (), None),
}
COMES = ("speaking", "spoken to", "always")  # when the person's avatar is there: when he speaks, also when somebody else does
TABLES = {"apart": None, "conference": 2, "dinner": 2, "podcast": 0.5, "beside": 0.5}  # how far the two sit apart, in widths of a figure; None is across the screen
BARE = ("apart", "beside")  # with no table between them


def across_from(other, area, wide, high, table="apart", behind=0):
    """Where the person's avatar sits: opposite the one he talks to, at a table of this size.

    `other` is (x, y, width, height, hangs), `area` the screen without the task bar, `behind` how far others look out from
    behind him.
    """
    x, y, other_wide, other_high, hangs = other
    left, _, right, bottom = area
    is_right = x + other_wide / 2 > (left + right) / 2
    widths = TABLES.get(table)
    gap = right - left if widths is None else widths * wide + behind
    # Across the screen he is as far from his edge as the other is from his; and never further away than that.
    if is_right:
        place = max(left + right - x - other_wide, x - gap - wide)
    else:
        place = min(left + right - x - wide, x + other_wide + gap)
    return round(place), round((bottom if hangs else y + other_high) - high)


def awaits_answer(asked, state, now, longest=60):
    """(whether the person still waits for an answer, `asked` from now on), after he said something.

    `asked` is (when, whether Claude has begun on it) or None, `state` what goes on in that session. The words may first
    lie in the message box, and the answer is spoken a little after the work ends. It ends after `longest` seconds.
    """
    if not asked or not state or now >= asked[0] + longest:
        return False, None
    at, has_begun = asked
    if state.get("doing") == "working":
        return True, (at, True)
    if has_begun:
        waits = now < max(at, float(state.get("at", 0))) + PATIENCE
        return waits, asked if waits else None
    return now < at + PATIENCE, asked


def impatience(asked, now, ending):
    """(his face, what he may think, how he moves, since when) while he waits for an answer, or None as long as he is calm."""
    if not asked or not asked[1]:
        return None
    stages = [stage for stage in (*IMPATIENCE, IMPATIENCE_ENDS[ending]) if now >= asked[0] + stage[0]]
    return (*stages[-1][1:], asked[0] + stages[-1][0]) if stages else None


def looks_left(look, mirrored):
    return mirrored != (look.get("facing") == "left")


def mirrored_to_look(look, to_left):
    return to_left != (look.get("facing") == "left")


def next_poke(poked, now, pokes, pick=random.choice):
    """(round, line, when) for a poke after the one before; None while a special reaction goes on.

    A round is one temper, ticklish or grumpy say, never the same twice in a row.
    """
    if poked:
        temper, line, at = poked
        lines = pokes[temper]
        if lines[line].get("show") and now - at < SHOW_LASTS:
            return None
        if line + 1 < len(lines) and now - at < FORGETS:
            return temper, line + 1, now
    others = [index for index in range(len(pokes)) if len(pokes) == 1 or not poked or index != poked[0]]
    return pick(others), 0, now


def sound_file(folder, name):
    """The avatar's own <name>.wav, or the one that comes with the plugin; None when there is neither."""
    if isinstance(name, str) and re.fullmatch(r"[\w-]+", name):
        for place in (Path(folder), Path(__file__).parent / "sounds"):
            if (place / f"{name}.wav").is_file():
                return place / f"{name}.wav"
    return None


def play(path):
    """Starts a sound and returns how long it lasts, in seconds; None is silence."""
    if not path:
        return 0
    try:
        with wave.open(str(path)) as file:
            seconds = file.getnframes() / file.getframerate()
        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return seconds
    except (OSError, EOFError, wave.Error, RuntimeError, ZeroDivisionError):
        return 0


def motion(kind, age):
    """How far the whole figure is moved, in pixels: (across, down), `age` seconds into a pose."""
    if kind == "hop" and age < 0.45:
        return 0, -round(9 * math.sin(math.pi * age / 0.45))
    if kind == "cheer" and age < 1.2:
        return 0, -round(6 * abs(math.sin(math.pi * age / 0.4)))
    if kind == "shake" and age < 0.5:
        return round(3 * math.sin(age * 40)), 0
    if kind == "droop":
        return 0, round(5 * min(1, age / 0.6))
    if kind == "sway":
        return round(2 * math.sin(age * 2.2)), 0
    if kind == "tap":  # two quick ones, and a pause
        return 0, -round(4 * abs(math.sin(math.pi * age / 0.25))) if age % 1.6 < 0.5 else 0
    if kind == "nod" and age < 0.7:
        return 0, round(4 * abs(math.sin(math.pi * age / 0.35)))
    return 0, 0


def way_out(by, gone, out):
    """How far from his place he is, (across, down), when he is `gone` from 0 to 1 and the edge is `out` away."""
    if by == "fly":
        return round(out * gone ** 1.6), round(-230 * gone - 13 * math.sin(gone * math.pi * 10))
    if by == "stroll":
        return round(out * gone), -round(3 * abs(math.sin(gone * math.pi * 12)))
    if by == "bounce":
        return round(out * gone), -round(48 * abs(math.sin(gone * math.pi * 6)))
    return 0, 0


def minutes_until_hidden(state):
    """0 is never."""
    minutes = (state or {}).get("hideAfter", HIDE_AFTER)
    return minutes if isinstance(minutes, (int, float)) and minutes >= 0 else HIDE_AFTER


def should_hide(now, state, active):
    """Whether nothing happened in his session for so long that he goes. `active`: when he last spoke or was touched."""
    doing, since = (state or {}).get("doing", "idle"), float((state or {}).get("at", 0))
    if now - since < BUSY.get(doing, 0):
        return False
    minutes = minutes_until_hidden(state)
    return minutes > 0 and now - max(since, active) > minutes * 60


def pose_for(now, poses, speech, state):
    """(name of the pose, since when). `speech`: (mood, start, end) of the latest sentence, or None."""
    if speech and now < speech[2] + LINGER:
        name, since = speech[0] or "idle", speech[1]
        return (name if name in poses else "idle"), since
    doing, since = (state or {}).get("doing", "idle"), float((state or {}).get("at", 0))
    if doing in BUSY and now - since > BUSY[doing] or doing in ("hello", "worried") and now - since > 60:
        doing = "idle"
    hides = minutes_until_hidden(state) * 60
    if doing == "idle" and now - max(since, speech[2] if speech else 0) > min(SLEEPY_AFTER, hides / 3 or SLEEPY_AFTER):
        doing = "asleep"
    if doing == "background":  # Claude is done talking, but something it started still runs
        doing = "working"
    return (doing if doing in poses else "idle"), since


def bubble_lines(text, letters_said):
    """(the last lines as far as they have been said, how many rows and columns the bubble needs)"""
    lines, said, count = textwrap.wrap(text, COLUMNS) or [""], [], 0
    for width in range(COLUMNS - 12, COLUMNS):  # even lines, rather than one word alone on the last
        closer = textwrap.wrap(text, width)
        if 1 < len(lines) == len(closer):
            lines = closer
            break
    for line in lines:
        if count >= letters_said:
            break
        said.append(line[:letters_said - count])
        count += len(line) + 1
    return said[-LINES:], min(LINES, len(lines)), max(map(len, lines))
