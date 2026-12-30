"""Turns the generated pictures in source/ into the avatars' sheets: python tools/art/make-avatars.py [robot] [owl]

An image generator only imitates pixel art. Here every block becomes one real pixel, with few
colours and hard edges. Each expression is an edited copy of one picture, and only the part that
should change is taken from it, so nothing else can move. The method and most of the code come
from the game Pocket Miner (tools/art). Needs Pillow and numpy.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
CELL = 240
COLOURS = 60
INK = (24, 10, 12)
EDITS = (
    "open", "blink", "up", "worried", "happy", "surprised", "sorry", "proud", "curious", "sheepish", "determined", "asleep", "megaphone",
)

# block: generated pixels for one real one. The boxes are parts of a picture, from 0 to 420 both ways.
# mouth: where the open mouth goes, and from which picture each part of it comes.
AVATARS = {
    "robot": {
        "block": 4.57,
        "face": [(116, 160, 272, 281)],
        "arm": [(262, 246, 420, 420)],
        "lamp": [(142, 55, 194, 105)],
        "mouth": [(174, 249, 262, 275, "open"), (192, 236, 262, 249, "open")],
        "mouths": {  # the smile that has to go differs, and so does what is close to it
            "happy": [(160, 236, 192, 249, "blink"), (160, 249, 240, 276, "open"), (192, 231, 240, 249, "open")],
            "proud": [(160, 236, 192, 249, "blink"), (160, 249, 262, 276, "open"), (192, 228, 254, 249, "open")],
            **dict.fromkeys(
                ("sorry", "curious", "sheepish", "determined"),
                [(174, 249, 241, 275, "open"), (192, 236, 241, 249, "open")],
            ),
        },
        "round mouth": ("surprised", (194, 244, 219, 276)),
    },
    "owl": {
        "block": 4.97,
        "face": [(100, 140, 290, 292)],
        "arm": [(290, 140, 420, 420), (276, 226, 290, 292), (264, 292, 290, 420)],
        "mouth": [(196, 226, 236, 291, "open")],
        "beak shut": ("happy",),
    },
}


def background(pixels):
    """The magenta around the figure, reached from the edges of the picture."""
    red, green, blue = (pixels[..., i].astype(int) for i in range(3))
    pink = (np.minimum(red, blue) - green > 90) & (abs(red - blue) < 90)
    picture = Image.fromarray(np.where(pink, 255, 0).astype(np.uint8)).copy()
    for corner in ((0, 0), (picture.width - 1, 0)):
        if picture.getpixel(corner) == 255:
            ImageDraw.floodfill(picture, corner, 128)
    return (np.array(picture) == 128) | pink


def snapped(pixels, solid, width, height):
    """width x height real pixels: each takes the colour under it that is closest to all the others."""
    flat = Image.fromarray(pixels[solid][None]).quantize(COLOURS, Image.Quantize.MAXCOVERAGE, kmeans=3, dither=Image.Dither.NONE)
    palette = np.array(flat.getpalette()).reshape(-1, 3)[:COLOURS].astype(int)
    for colour in palette:  # edges mixed with the magenta behind them
        if min(colour[0], colour[2]) - colour[1] > 12 and colour[2] * 0.8 < colour[0] < colour[2] * 1.7:
            if colour.sum() < 260:
                colour[:] = INK
            else:
                colour[1] = min(colour[0], colour[2])
    numbers = np.zeros(solid.shape, int)
    numbers[solid] = np.array(flat)[0]
    distance = ((palette[:, None].astype(float) - palette[None]) ** 2).sum(2)
    across = np.linspace(0, solid.shape[1], width + 1).round().astype(int)
    down = np.linspace(0, solid.shape[0], height + 1).round().astype(int)
    result = np.zeros((height, width, 4), np.uint8)
    for y in range(height):
        for x in range(width):
            area = np.s_[down[y]:down[y + 1], across[x]:across[x + 1]]
            if solid[area].mean() >= 0.5:
                patch = numbers[area][solid[area]]
                result[y, x] = (*palette[patch[distance[patch][:, patch].sum(1).argmin()]], 255)
    return result


def no_specks(pixels):
    solid = np.pad(pixels[..., 3] > 0, 1)
    around = sum(np.roll(solid, (y, x), (0, 1)).astype(int) for y in (-1, 0, 1) for x in (-1, 0, 1) if y or x)[1:-1, 1:-1]
    solid = solid[1:-1, 1:-1]
    pixels[solid & (around <= 1)] = 0
    for y, x in np.argwhere(~solid & (around == 8)):
        pixels[y, x] = pixels[y, x - 1]
    return pixels


def make(name, look):
    pictures = [Image.open(HERE / "source" / f"{name}{part}.png").convert("RGB") for part in ("", *(f"-{edit}" for edit in EDITS))]
    size = pictures[0].size
    arrays = [np.array(p if p.size == size else p.resize(size, Image.Resampling.NEAREST)) for p in pictures]
    solid = ~background(arrays[0])
    rows, columns = np.nonzero(solid.any(1))[0], np.nonzero(solid.any(0))[0]
    side = round(CELL * look["block"])
    left, bottom = (columns[0] + columns[-1] + 1 - side) // 2, rows[-1] + 1
    # All in one strip, so that they share their colours.
    strip = np.full((side, side * len(arrays), 3), (255, 0, 255), np.uint8)
    for i, array in enumerate(arrays):
        part = Image.new("RGB", (side, side), (255, 0, 255))
        part.paste(Image.fromarray(array), (-left, side - bottom))
        strip[:, i * side:(i + 1) * side] = np.array(part)
    small = no_specks(snapped(strip, ~background(strip), CELL * len(arrays), CELL))
    cells = {edit: small[:, i * CELL:(i + 1) * CELL] for i, edit in enumerate(("base", *EDITS))}

    def area(x0, y0, x1, y1):
        xs = [min(CELL, max(0, round((x * size[0] / 420 - left) / look["block"]))) for x in (x0, x1)]
        ys = [min(CELL, max(0, round(CELL - (bottom - y * size[1] / 420) / look["block"]))) for y in (y0, y1)]
        return np.s_[ys[0]:ys[1], xs[0]:xs[1]]

    def with_parts(cell, boxes, source=None):
        """A copy of the cell with the boxes taken from another picture."""
        result = cell.copy()
        for box in boxes:
            part = area(*box[:4])
            result[part] = (cells[box[4]] if len(box) > 4 else source)[part]
        return result

    def smaller(cell, box):
        """A copy in which the dark mouth in the box is half as high."""
        result = cell.copy()
        part = result[area(*box)]
        dark = part[..., :3].sum(2) < 330
        rows = np.nonzero(dark.any(1))[0]
        lines, marks = part[rows[0]:rows[-1] + 1:2].copy(), dark[rows[0]:rows[-1] + 1:2]
        part[dark] = part[rows[0] - 1, 0]
        start = (rows[0] + rows[-1] + 1 - len(lines)) // 2
        part[start:start + len(lines)][marks] = lines[marks]
        return result

    def pose(face, arm, lamp=None):
        cell = with_parts(with_parts(cells["base"], look["face"], cells[face]), look["arm"], cells[arm])
        if lamp is not None and "lamp" in look:
            cell = with_parts(cell, look["lamp"], lamp)
        opened = with_parts(cell, look.get("mouths", {}).get(face, look["mouth"]))
        if face == look.get("round mouth", ("",))[0]:  # he says "oh": it is smaller when closed
            opened, cell = cell, smaller(cell, look["round mouth"][1])
        if face in look.get("beak shut", ()):
            cell = with_parts(cell, [box[:4] for box in look["mouth"]], cells["base"])
        return np.hstack([cell, opened])

    dim = cells["base"].copy()  # thinking: the lamp on his head goes dim and bright
    dim[..., :3] = (dim[..., :3] * np.array([0.62, 0.5, 0.45])).astype(np.uint8)
    # The rows of the sheet; avatar.json counts them from 0.
    sheet = np.vstack([
        pose("base", "asleep"), pose("blink", "asleep"),  # 0 idle, 1 blinking
        pose("base", "base"), pose("blink", "base"),  # 2 hello, 3 blinking
        pose("up", "asleep"), pose("up", "asleep", dim),  # 4 and 5 working
        *(pose(edit, edit) for edit in EDITS[4:11]),  # 6 happy ... 12 determined
        pose("worried", "asleep"),  # 13 worried
        pose("asleep", "asleep", cells["asleep"]),  # 14 asleep
        np.hstack([cells["megaphone"]] * 2),  # 15 with a megaphone, which hides his mouth
    ])
    out = HERE.parent.parent / "avatars" / name / "sheet.png"
    # The colours of the figure only; the last number of the palette is the see-through one.
    clear = sheet[..., 3] == 0
    palette = Image.fromarray(sheet[~clear][None, :, :3]).quantize(255, method=Image.Quantize.MEDIANCUT, kmeans=2)
    flat = Image.fromarray(sheet[..., :3]).quantize(palette=palette, dither=Image.Dither.NONE)
    result = Image.fromarray(np.where(clear, 255, np.array(flat)).astype(np.uint8))
    result.putpalette((flat.getpalette() + [0] * 768)[:765] + [0, 0, 0])
    result.save(out, optimize=True, transparency=255)
    check = np.array(Image.open(out).convert("RGBA"))
    assert set(np.unique(check[..., 3])) <= {0, 255}, "soft edges"
    print(name, sheet.shape[1::-1], "colours:", len(np.unique(sheet[sheet[..., 3] > 0], axis=0)), out.stat().st_size, "bytes")


for name in sys.argv[1:] or AVATARS:
    make(name, AVATARS[name])
