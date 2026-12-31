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
LOOKS, LOWEST, HIGHEST = 178, 218, 250  # so large everybody looks: the root of the pixels he fills; and his height, at least and at most
SCALE = 2  # pixels in the sheet for each one of the smallest size on the desktop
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


def around(core, fields):
    """What else of the changes belongs to the mouth: a smile can be much wider than the open mouth, and hang lower. What is
    mostly elsewhere, as an arm that touches the chin, only counts close by."""
    (top, bottom), (left, right) = ((n.min(), n.max() + 1) for n in np.nonzero(core))
    high, wide = bottom - top, right - left
    near, close = np.zeros_like(core), grown(core, int(wide * 0.45), max(2, int(high * 0.2)))
    near[max(0, top - max(2, int(high * 0.3))):bottom + max(3, int(high * 1.2)), max(0, left - int(wide * 1.2)):right + int(wide * 1.2)] = True
    found, left_over = np.zeros_like(core), fields.copy()
    while (left_over & near).any():
        piece = np.zeros_like(core)
        piece[tuple(np.argwhere(left_over & near)[0])] = True
        piece = linked(piece, left_over)
        left_over &= ~piece
        if not piece[:, left + wide // 3:right - wide // 3].any():
            continue  # every mouth runs through the middle: this is a cheek, or the lid of an eye
        found |= piece & (near if (piece & near).sum() > 0.8 * piece.sum() else close)
    return found


def linked(start, fields):
    """All of the fields that hang together with the start."""
    found, size = start.copy(), 0
    while found.sum() > size:
        size = found.sum()
        found = start | grown(found, 1, 1) & fields
    return found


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
    mouth = (grown(core, 2, 2) | grown(around(core, opened), 1, 1)) & ~eyes

    cut = {name: without_background(picture) for name, picture in pictures.items()}
    shape = cut["first"][1].shape
    # He stands in the middle of his cell, which is as large as his widest and highest pose needs.
    scale, middle = scale_of(cut["first"][1], size), (left + right) / 2
    reach = [bounds(alpha) for _, alpha in cut.values()]
    aside = max(max(middle - a, c - middle) for a, _, c, _ in reach)
    wide = max(size, 4 * int(np.ceil((2 * aside / scale + 6) / 4)))
    high = max(size, 4 * int(np.ceil((max(d - b for _, b, _, d in reach) / scale + 6) / 4)))

    def cell(figure, low):
        return fitted(figure, middle, low, scale / SCALE, (wide * SCALE, high * SCALE), is_pixels, 2 * SCALE)

    rows, names = [], [name for name in ("first", *FACES) if name in cut and name != "open"]
    for name in names:
        figure, area = cut[name], mouth
        if name != "first":  # a wide smile has to go as well when he speaks
            area = mouth | grown(around(core, coarse(changed(first, pictures[name])) & ~eyes), 1, 1) & ~eyes
        area = soft(area, shape)
        speaks = mixed(figure, cut["open"], area)
        low = bounds(figure[1])[3]  # he stands on the lower edge, also when he crouches
        # Surprised, his mouth is open already: then it closes in between.
        pair = (mixed(figure, cut["first"], area), figure) if name == "surprised" else (figure, speaks)
        pair = (figure, figure) if name == "megaphone" else pair  # it hides his mouth
        rows.append(np.hstack([cell(one, low) for one in pair]))
    sheet = np.vstack(rows)
    save(sheet, folder / "sheet.png", 47 if is_pixels else 255)
    preview(sheet, names, (wide * SCALE, high * SCALE), folder / "preview.png")

    row = {name: n for n, name in enumerate(names)}
    blink = {"blink": [row["blink"]]} if "blink" in row else {}
    poses = {"idle": {"rows": [0], **blink}, "hello": {"rows": [row.get("happy", 0)], "move": "hop"}}
    poses["working"] = {"rows": [row["up"]] if "up" in row else [0], **blink, "move": "sway"}
    for name in FACES[3:]:
        if name in row:
            poses[name] = {"rows": [row[name]], **({"move": MOVES[name]} if name in MOVES else {})}
    figure = sheet[:high * SCALE, :wide * SCALE, 3][::SCALE, ::SCALE] > 0
    peak = np.nonzero(figure.any(1))[0][0]
    points = [int(np.median(np.nonzero(figure[peak:peak + size // 12].any(0))[0])), int(peak) + size // 16]
    path = folder / "avatar.json"
    known = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    path.write_text(json.dumps({**known, "format": 1, "image": "sheet.png", "scale": SCALE, "cell": [wide, high], "still": 0, "head": points, "poses": poses}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(*said, f"sheet.png: {len(names)} faces, {(folder / 'sheet.png').stat().st_size // 1000} kB", "missing: " + (", ".join(n for n in FACES if n not in cut) or "none"), sep="\n")


def scale_of(alpha, size):
    """How many pixels of the drawing make one on the desktop, so that all avatars look equally large."""
    _, top, _, bottom = bounds(alpha)
    high = bottom - top
    return max(min((alpha > 0.5).sum() ** 0.5 / LOOKS, high / LOWEST), high / HIGHEST) * 240 / size


def fitted(figure, middle, low, scale, cell, is_pixels, coarse=2):
    """The figure in a cell, standing on its lower edge."""
    wide, high = (n * scale for n in cell)
    place = tuple(round(n) for n in (middle - wide / 2, low - high, middle + wide / 2, low))
    if not is_pixels:
        return shrunk(*figure, place, cell)
    return np.repeat(np.repeat(shrunk(*figure, place, tuple(n // coarse for n in cell)), coarse, 0), coarse, 1)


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
        cell = Image.fromarray(fitted(figure, (left + right) / 2, bottom, scale_of(figure[1], size), (size, size + 12), is_pixels or style == "pixel"))
        x = n * (size + 24) + 12
        pen.text((x, 8), style or "portrait", fill="black")
        for y in (24, size + 44):
            whole.paste(cell, (x, y), cell)
    whole.save(folder / "portraits.png")
    print(f"portraits.png: {len(files)}")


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
    across, high = 4, size[1]
    wide = 2 * size[0] + 12
    whole = Image.new("RGB", (across * wide, -(-len(names) // across) * (high + 26)), "#466e96")
    for n, name in enumerate(names):
        x, y = n % across * wide + 6, n // across * (high + 26) + 20
        row = Image.fromarray(sheet[n * high:(n + 1) * high])
        whole.paste(row, (x, y), row)
        ImageDraw.Draw(whole).text((x + 4, y - 16), "idle" if name == "first" else name, fill="white", font_size=18)
    whole.resize((whole.width // SCALE, whole.height // SCALE), Image.Resampling.BOX).save(out)


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("folder", type=Path)
    options.add_argument("--pixels", action="store_true", help="coarse, like pixel art, with few colours; by itself for the style pixel")
    options.add_argument("--portraits", action="store_true", help="only show the first pictures")
    options.add_argument("--size", type=int, default=240)
    given = options.parse_args()
    (portraits if given.portraits else make)(given.folder, given.size, given.pixels or is_pixel_art(given.folder))
