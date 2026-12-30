"""Cuts sample pictures of possible avatars out of their background: python tools/art/make-ideas.py

Reads source/idea-<name>.png and writes ideas/<name>.png, 240 pixels high with hard edges, as an avatar needs them, and one
picture of all of them together. Needs Pillow and numpy.
"""
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent / "ideas"
CELL = 240
NAMES = ("bat", "ghost", "computer", "cat", "slime", "wizard", "fox")


def cut_out(path):
    pixels = np.array(Image.open(path).convert("RGB")).astype(int)
    border = np.concatenate([pixels[:4].reshape(-1, 3), pixels[:, :4].reshape(-1, 3), pixels[:, -4:].reshape(-1, 3)])
    behind = np.median(border, 0)
    red, green, blue = (pixels[..., i] for i in range(3))
    # How much of the background colour is in each pixel: magenta or green.
    is_green = behind[1] > 128
    key = green - np.maximum(red, blue) if is_green else np.minimum(red, blue) - green
    alpha = np.clip(1.25 - key / 120, 0, 1)
    if is_green:
        pixels[..., 1] = np.minimum(green, np.maximum(red, blue))
    else:
        over = np.maximum(np.minimum(red, blue) - green, 0) * (key > 25)
        pixels[..., 0] -= over
        pixels[..., 2] -= over
    solid = alpha > 0.5
    rows, columns = np.nonzero(solid.sum(1) > 3)[0], np.nonzero(solid.sum(0) > 3)[0]
    box = columns[0], rows[0], columns[-1] + 1, rows[-1] + 1
    scale = min((CELL - 8) / (box[3] - box[1]), CELL / (box[2] - box[0]))
    size = round((box[2] - box[0]) * scale), round((box[3] - box[1]) * scale)
    # Shrunk with the see-through part left out of the colours, then hard edges.
    weight = np.array(Image.fromarray(alpha.astype(np.float32)).crop(box).resize(size, Image.Resampling.BOX))
    colours = [
        np.array(Image.fromarray((pixels[..., i] * alpha).astype(np.float32)).crop(box).resize(size, Image.Resampling.BOX))
        for i in range(3)
    ]
    picture = np.dstack([np.clip(c / np.maximum(weight, 0.01), 0, 255) for c in colours] + [np.where(weight > 0.5, 255, 0)])
    cell = Image.new("RGBA", (CELL, CELL))
    figure = Image.fromarray(picture.astype(np.uint8))
    cell.paste(figure, ((CELL - size[0]) // 2, CELL - size[1]), figure)
    return cell


def main():
    HERE.mkdir(exist_ok=True)
    cells = []
    for name in NAMES:
        path = HERE.parent / "source" / f"idea-{name}.png"
        if path.is_file():
            cells.append(cut_out(path))
            cells[-1].save(HERE / f"{name}.png", optimize=True)
    across = 4
    whole = Image.new("RGB", (across * (CELL + 20) + 20, -(-len(cells) // across) * (CELL + 20) + 20), "#466e96")
    for i, cell in enumerate(cells):
        whole.paste(cell, (20 + i % across * (CELL + 20), 20 + i // across * (CELL + 20)), cell)
    whole.save(HERE / "all.png", optimize=True)


main()
