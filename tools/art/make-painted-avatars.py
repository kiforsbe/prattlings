"""Turns the painted pictures in source/ into sheets: python tools/art/make-painted-avatars.py [cat] [tabby]

Unlike the pixel art of make-avatars.py these are only shrunk. Every expression is a whole picture,
so the body may move as it likes; the head stays, because the open mouth is taken from one picture
for all. Needs Pillow and numpy.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "make-avatar" / "scripts"))
from painted import bounds, shrunk, without_background  # noqa: E402

HERE = Path(__file__).resolve().parent
CELL, TURNS, THING = 240, 8, 120


def box(x0, y0, x1, y1):
    return (x0, y0), (x1, y0), (x1, y1), (x0, y1)


# head: the part of a picture, from 0 to 1 both ways, that is taken from another face when the body differs.
# mouth: the part that is taken from "open" when he speaks.
# mouths: the same for expressions with a wider smile that has to go.
AVATARS = {
    "cat": {
        "head": box(0, 0, 1, 0.625), "mouth": box(0.385, 0.497, 0.66, 0.645),
        "mouths": {"happy": box(0.36, 0.47, 0.675, 0.645)}, "things": (0, 1),
    },
    "tabby": {
        "head": box(0.27, 0.2, 0.745, 0.66),
        "mouth": ((0.34, 0.45), (0.42, 0.46), (0.54, 0.5), (0.57, 0.54), (0.57, 0.6), (0.52, 0.69), (0.38, 0.69), (0.33, 0.55)),
        "mouths": dict.fromkeys(("happy", "proud"), (
            (0.3, 0.4), (0.4, 0.44), (0.5, 0.47), (0.56, 0.495), (0.67, 0.515), (0.67, 0.58), (0.58, 0.7), (0.4, 0.7), (0.3, 0.55),
        )),
        "things": (2, 3),
    },
}
# The rows of the sheet, as (face and body, the part that blinks or not); avatar.json counts them from 0.
ROWS = (
    "asleep+base", "asleep+blink", "base", "blink", "asleep+up", "asleep+up",
    "happy", "surprised", "sorry", "proud", "curious", "sheepish", "determined", "asleep+worried", "asleep", "megaphone",
)


def soft(shape, corners):
    """1 inside the corners, fading to 0 at the edge, so that no seam shows in the fur."""
    height, width = shape
    mask = Image.new("L", (width, height))
    ImageDraw.Draw(mask).polygon([(x * width, y * height) for x, y in corners], fill=255)
    return np.array(mask.filter(ImageFilter.GaussianBlur(5))) / 255


def mixed(below, above, mask):
    return tuple(b * (1 - m) + a * m for b, a, m in zip(below, above, (mask[..., None], mask)))


def make(name, look):
    names = {part.split("+")[-1] for part in ROWS} | {"open", "asleep"}
    pictures = {}
    for part in names:
        picture = Image.open(HERE / "source" / f"{name}{'' if part == 'base' else '-' + part}.png")
        size = picture.size if not pictures else size
        pictures[part] = without_background(picture if picture.size == size else picture.resize(size, Image.Resampling.LANCZOS))
    everything = np.max([alpha for part, (_, alpha) in pictures.items() if part != "megaphone"], 0)
    left, top, right, bottom = bounds(everything)
    scale = min((CELL - 8) / (bottom - top), CELL / (right - left))
    side = CELL / scale
    middle = (left + right) / 2
    frame = tuple(round(n) for n in (middle - side / 2, bottom - side, middle + side / 2, bottom))
    shape = everything.shape
    head = soft(shape, look["head"])

    rows = []
    for row in ROWS:
        body, _, face = row.rpartition("+")
        figure = mixed(pictures[body], pictures[face], head) if body else pictures[face]
        mouth = soft(shape, look["mouths"].get(face, look["mouth"]))
        if face == "surprised":  # he says "oh": it is open already, so closed is what changes
            closed, opened = mixed(figure, pictures["worried"], mouth), figure
        elif face == "megaphone":  # which hides his mouth
            closed = opened = figure
        else:
            closed, opened = figure, mixed(figure, pictures["open"], mouth)
        # Every one of them stands on the lower edge, also when he crouches.
        down = bounds(figure[1])[3] - bottom
        place = (frame[0], frame[1] + down, frame[2], frame[3] + down)
        rows.append(np.hstack([shrunk(*closed, place, (CELL, CELL)), shrunk(*opened, place, (CELL, CELL))]))
    save(np.vstack(rows), name, "sheet.png")

    pixels, alpha = without_background(Image.open(HERE / "source" / "things.png"))
    solid = np.nonzero((alpha > 0.5).any(0))[0]
    parts = np.split(solid, np.nonzero(np.diff(solid) > 20)[0] + 1)
    things = []
    for n in look["things"]:
        a, b = parts[n][0], parts[n][-1] + 1
        x0, y0, x1, y1 = bounds(np.where((np.arange(alpha.shape[1]) >= a) & (np.arange(alpha.shape[1]) < b), alpha, 0))
        high = 78
        figure = Image.fromarray(shrunk(pixels, alpha, (x0, y0, x1, y1), (round((x1 - x0) * high / (y1 - y0)), high)))
        cell = Image.new("RGBA", (THING, THING))
        cell.paste(figure, ((THING - figure.width) // 2, THING - high))
        loose = Image.new("RGBA", (THING, THING))  # in the middle, so that no corner is lost as it turns
        loose.paste(figure, ((THING - figure.width) // 2, (THING - high) // 2))
        turns = []
        for turn in range(TURNS):
            turned = np.array(loose.rotate(-360 / TURNS * turn, Image.Resampling.BICUBIC) if turn else cell)
            turned[..., 3] = np.where(turned[..., 3] > 127, 255, 0)
            turns.append(turned)
        things.append(np.hstack(turns))
    save(np.vstack(things), name, "things.png")


def save(sheet, name, file):
    clear = sheet[..., 3] == 0
    out = HERE.parent.parent / "avatars" / name / file
    # The colours of the figure only; the last number of the palette is the see-through one.
    palette = Image.fromarray(sheet[~clear][None, :, :3]).quantize(255, method=Image.Quantize.MEDIANCUT, kmeans=2)
    flat = Image.fromarray(sheet[..., :3]).quantize(palette=palette, dither=Image.Dither.NONE)
    numbers = np.where(clear, 255, np.array(flat)).astype(np.uint8)
    result = Image.fromarray(numbers)  # as grey, until it gets its palette
    result.putpalette((flat.getpalette() + [0] * 768)[:765] + [0, 0, 0])
    result.save(out, optimize=True, transparency=255)
    assert set(np.unique(np.array(Image.open(out).convert("RGBA"))[..., 3])) <= {0, 255}, "soft edges"
    print(name, file, sheet.shape[1::-1], out.stat().st_size, "bytes")


for name in sys.argv[1:] or AVATARS:
    make(name, AVATARS[name])
