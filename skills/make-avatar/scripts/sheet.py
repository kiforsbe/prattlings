# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "numpy"]
# ///
"""Puts the pictures of draw.py together as an avatar's sheet, with hard edges and a mouth that moves.

    uv run sheet.py <folder> --portraits          before the faces are drawn: portraits.png shows every first*.png, cut
                                                  out and as large as on the desktop, on light and dark
    uv run sheet.py <folder> [--pixels] [--size 240]

Reads first.png and as many of the faces as there are, all on magenta or green. Writes sheet.png, preview.png with all of
them, closed and open, and the picture part of avatar.json; what else that file holds is kept. A face that is not there is
no pose: the avatar then looks as usual.

Where the mouth is, it finds out by itself: where "open" differs from the first picture. Pictures that came out a
little shifted are moved back.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from painted import bounds, shrunk, without_background

FACES = ("open", "blink", "up", "worried", "happy", "surprised", "sorry", "proud", "curious", "sheepish", "determined", "asleep", "megaphone")
MOVES = {"happy": "cheer", "surprised": "hop", "sorry": "droop", "proud": "nod", "worried": "shake", "hello": "hop"}
MOVED, NOTICED = 24, 40  # pixels a picture may be shifted at most; how much a colour changes when something is drawn anew


def grey(picture):
    return np.array(picture.convert("L")).astype(np.float32)


def shift_of(picture, first, head):
    """How far (down, across) a picture has to be moved so that its head lies on that of the first."""
    top, bottom, left, right = head
    a, b = (grey(p)[top:bottom, left:right] for p in (first, picture))
    window = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))
    cross = np.fft.fft2((a - a.mean()) * window) * np.conj(np.fft.fft2((b - b.mean()) * window))
    alike = np.fft.ifft2(cross / np.maximum(np.abs(cross), 1e-6)).real
    down, across = np.unravel_index(np.argmax(alike), alike.shape)
    down, across = (n - size if n > size // 2 else n for n, size in zip((down, across), alike.shape))
    return (int(down), int(across)) if max(abs(down), abs(across)) <= MOVED else (0, 0)


def changed(one, other):
    """Where two pictures differ: single specks do not count."""
    far = np.abs(np.array(one.convert("RGB")).astype(int) - np.array(other.convert("RGB"))).max(2) > NOTICED
    return np.array(Image.fromarray((far * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(4))) > 110


def coarse(mask, least=60):
    """One field for every 8 by 8 pixels, set when a good part of them is."""
    size = mask.shape[1] // 8, mask.shape[0] // 8
    return np.array(Image.fromarray((mask * 255).astype(np.uint8)).resize(size, Image.Resampling.BOX)) > least


def largest(fields):
    """The largest thing in it that hangs together."""
    left, best = fields.copy(), []
    while left.any():
        todo, found = [tuple(np.argwhere(left)[0])], []
        left[todo[0]] = False
        while todo:
            y, x = todo.pop()
            found.append((y, x))
            for a, b in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= a < left.shape[0] and 0 <= b < left.shape[1] and left[a, b]:
                    left[a, b] = False
                    todo.append((a, b))
        best = max(best, found, key=len)
    result = np.zeros_like(fields)
    result[tuple(np.array(best).T)] = True
    return result


def grown(fields, across, down):
    """Larger on all sides, rounded like an ellipse."""
    result = np.zeros_like(fields)
    ys, xs = np.nonzero(fields)
    for y in range(-down, down + 1):
        for x in range(-across, across + 1):
            if (y / (down + 0.5)) ** 2 + (x / (across + 0.5)) ** 2 <= 1:
                result[np.clip(ys + y, 0, fields.shape[0] - 1), np.clip(xs + x, 0, fields.shape[1] - 1)] = True
    return result


def mouth_of(opened):
    """The largest solid thing that changed. A cheek or whisker that hangs on it by a thread stays out."""
    for rim in (2, 1, 0):
        solid = ~grown(~opened, rim, rim)
        if solid.any():
            return grown(largest(solid), rim + 1, rim + 1) & opened
    return opened


def soft(fields, shape, blur=6):
    mask = Image.fromarray((fields * 255).astype(np.uint8)).resize(shape[::-1], Image.Resampling.BILINEAR)
    return np.array(mask.filter(ImageFilter.GaussianBlur(blur))) / 255


def mixed(below, above, mask):
    return tuple(b * (1 - m) + a * m for b, a, m in zip(below, above, (mask[..., None], mask)))


def make(folder, size, is_pixels):
    pictures = {name: Image.open(folder / f"{name}.png").convert("RGB") for name in ("first", *FACES) if (folder / f"{name}.png").is_file()}
    if not {"first", "open"} <= set(pictures):
        sys.exit("first.png and open.png are needed at least")
    first = pictures["first"]
    left, top, right, bottom = bounds(without_background(first)[1])
    head = top, top + (bottom - top) * 6 // 10, left, right
    said = []
    for name, picture in pictures.items():
        if name == "first":
            continue
        picture = picture if picture.size == first.size else picture.resize(first.size, Image.Resampling.LANCZOS)
        down, across = shift_of(picture, first, head)
        if (down, across) != (0, 0):
            said.append(f"{name} moved by {across}, {down}")
            wide = Image.new("RGB", first.size, first.getpixel((2, 2)))
            wide.paste(picture, (across, down))
            picture = wide
        pictures[name] = picture

    opened = coarse(changed(first, pictures["open"]))
    # What changes in a blink are the eyes. They are never part of the mouth, however close they are.
    eyes = grown(coarse(changed(first, pictures["blink"])), 1, 1) if "blink" in pictures else np.zeros_like(opened)
    opened &= ~eyes
    core = mouth_of(opened)
    if not core.any():
        sys.exit("open.png shows the same mouth as first.png: draw it again")
    tall = bottom - top
    columns, rows = (np.ptp(n) + 1 for n in np.nonzero(core)[::-1])
    if columns * rows * 64 > 0.12 * tall * (right - left):
        said.append("WARNING: more than the mouth differs in open.png. Look at the right column of preview.png")
    mouth = grown(core, 2, 2) & ~eyes
    near = grown(core, int(columns * 0.45), max(2, int(rows * 0.2)))  # a smile is wider, but the eyes are not far above

    cut = {name: without_background(picture) for name, picture in pictures.items()}
    shape = cut["first"][1].shape
    # The megaphone reaches out further, but nobody is to be smaller for that.
    left, top, right, bottom = bounds(np.max([alpha for name, (_, alpha) in cut.items() if name != "megaphone"], 0))
    side = max(bottom - top, right - left) * size / (size - 8)
    middle = (left + right) / 2

    def cell(figure, low):
        place = tuple(round(n) for n in (middle - side / 2, low - side, middle + side / 2, low))
        if not is_pixels:
            return shrunk(*figure, place, (size, size))
        return pixelated(figure, place, size)

    rows, names = [], [name for name in ("first", *FACES) if name in cut and name != "open"]
    for name in names:
        figure, area = cut[name], mouth
        if name != "first":  # a wide smile has to go as well when he speaks
            area = mouth | grown(coarse(changed(first, pictures[name])) & near, 1, 1) & ~eyes
        area = soft(area, shape)
        speaks = mixed(figure, cut["open"], area)
        low = bounds(figure[1])[3]  # he stands on the lower edge, also when he crouches
        # Surprised, his mouth is open already: then it closes in between.
        pair = (mixed(figure, cut["first"], area), figure) if name == "surprised" else (figure, speaks)
        pair = (figure, figure) if name == "megaphone" else pair  # it hides his mouth
        rows.append(np.hstack([cell(one, low) for one in pair]))
    sheet = np.vstack(rows)
    save(sheet, folder / "sheet.png", 47 if is_pixels else 255)
    preview(sheet, names, size, folder / "preview.png")

    row = {name: n for n, name in enumerate(names)}
    blink = {"blink": [row["blink"]]} if "blink" in row else {}
    poses = {"idle": {"rows": [0], **blink}, "hello": {"rows": [row.get("happy", 0)], "move": "hop"}}
    poses["working"] = {"rows": [row["up"]] if "up" in row else [0], **blink, "move": "sway"}
    for name in FACES[3:]:
        if name in row:
            poses[name] = {"rows": [row[name]], **({"move": MOVES[name]} if name in MOVES else {})}
    figure = sheet[:size, :size, 3] > 0
    peak = np.nonzero(figure.any(1))[0][0]
    points = [int(np.median(np.nonzero(figure[peak:peak + size // 12].any(0))[0])), int(peak) + size // 16]
    path = folder / "avatar.json"
    known = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    path.write_text(json.dumps({**known, "format": 1, "image": "sheet.png", "cell": [size, size], "still": 0, "head": points, "poses": poses}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(*said, f"sheet.png: {len(names)} faces, {(folder / 'sheet.png').stat().st_size // 1000} kB", "missing: " + (", ".join(n for n in FACES if n not in cut) or "none"), sep="\n")


def portraits(folder, size, is_pixels=False):
    """What the first pictures would look like on the desktop."""
    files = [file for file in sorted(folder.glob("first*.png")) if not file.stem.endswith("-old")]
    chosen = folder / "first.png"
    if chosen in files and any(file != chosen and file.read_bytes() == chosen.read_bytes() for file in files):
        files.remove(chosen)
    if not files:
        sys.exit("there is no first.png yet")
    whole = Image.new("RGB", (len(files) * (size + 24), 2 * size + 60), "#f3f3f3")
    pen = ImageDraw.Draw(whole)
    pen.rectangle((0, size + 40, whole.width, whole.height), fill="#1e2a38")
    for n, file in enumerate(files):
        style = file.stem.partition("-")[2]
        with Image.open(file) as picture:
            figure = without_background(picture.convert("RGB"))
        left, top, right, bottom = bounds(figure[1])
        side = max(bottom - top, right - left) * size / (size - 8)
        place = tuple(round(k) for k in ((left + right - side) / 2, bottom - side, (left + right + side) / 2, bottom))
        cell = Image.fromarray(pixelated(figure, place, size) if is_pixels or style == "pixel" else shrunk(*figure, place, (size, size)))
        x = n * (size + 24) + 12
        pen.text((x, 8), style or "portrait", fill="black")
        for y in (32, size + 52):
            whole.paste(cell, (x, y), cell)
    whole.save(folder / "portraits.png")
    print(f"portraits.png: {len(files)}")


def pixelated(figure, place, size):
    return np.repeat(np.repeat(shrunk(*figure, place, (size // 2, size // 2)), 2, 0), 2, 1)


def is_pixel_art(folder):
    try:
        return json.loads((folder / "character.json").read_text(encoding="utf-8")).get("style") == "pixel"
    except (OSError, ValueError):
        return False


def save(sheet, out, colours):
    """With a palette, whose last colour is the see-through one."""
    clear = sheet[..., 3] == 0
    palette = Image.fromarray(sheet[~clear][None, :, :3]).quantize(colours, method=Image.Quantize.MEDIANCUT, kmeans=2)
    flat = Image.fromarray(sheet[..., :3]).quantize(palette=palette, dither=Image.Dither.NONE)
    result = Image.fromarray(np.where(clear, 255, np.array(flat)).astype(np.uint8))
    result.putpalette((flat.getpalette() + [0] * 768)[:765] + [0, 0, 0])
    result.save(out, optimize=True, transparency=255)


def preview(sheet, names, size, out):
    across, wide = 4, 2 * size + 12
    whole = Image.new("RGB", (across * wide, -(-len(names) // across) * (size + 26)), "#466e96")
    for n, name in enumerate(names):
        x, y = n % across * wide + 6, n // across * (size + 26) + 20
        row = Image.fromarray(sheet[n * size:(n + 1) * size])
        whole.paste(row, (x, y), row)
        ImageDraw.Draw(whole).text((x + 4, y - 16), "idle" if name == "first" else name, fill="white")
    whole.save(out)


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("folder", type=Path)
    options.add_argument("--pixels", action="store_true", help="coarse, like pixel art, with few colours; by itself for the style pixel")
    options.add_argument("--portraits", action="store_true", help="only show the first pictures")
    options.add_argument("--size", type=int, default=240)
    given = options.parse_args()
    (portraits if given.portraits else make)(given.folder, given.size, given.pixels or is_pixel_art(given.folder))
