"""Cuts sample pictures of possible avatars out of their background: python tools/art/make-ideas.py

Reads source/idea-<name>.png and writes ideas/<name>.png, 240 pixels high with hard edges, as an avatar needs them, and one
picture of all of them together. Needs Pillow and numpy.
"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "make-avatar" / "scripts"))
from painted import bounds, shrunk, without_background  # noqa: E402

HERE = Path(__file__).resolve().parent / "ideas"
CELL = 240
NAMES = ("bat", "ghost", "computer", "cat", "slime", "wizard", "fox")


def cut_out(path):
    pixels, alpha = without_background(Image.open(path))
    box = bounds(alpha)
    scale = min((CELL - 8) / (box[3] - box[1]), CELL / (box[2] - box[0]))
    size = round((box[2] - box[0]) * scale), round((box[3] - box[1]) * scale)
    cell = Image.new("RGBA", (CELL, CELL))
    figure = Image.fromarray(shrunk(pixels, alpha, box, size))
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
