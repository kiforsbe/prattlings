# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "numpy"]
# ///
"""Makes the tables that the person's avatar and the other one sit at: uv run tools/art/make-props.py

Reads source/prop-<name>.png and writes host/props/: of each only the upper part is
kept. See host/table.py.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "skills" / "make-avatar" / "scripts"))
from painted import bounds, shrunk, without_background  # noqa: E402

SCALE = 2  # as host/table.py expects
OUT, FRONT = HERE.parents[1] / "host" / "props", 32  # how high the front of a table is, above the feet of the two
WIDE = {"podcast": 500, "conference": 820, "dinner": 820}


def save(cells, name):
    clear = cells[..., 3] == 0
    palette = Image.fromarray(cells[~clear][None, :, :3]).quantize(255, method=Image.Quantize.MEDIANCUT, kmeans=2)
    flat = Image.fromarray(cells[..., :3]).quantize(palette=palette, dither=Image.Dither.NONE)
    result = Image.fromarray(np.where(clear, 255, np.array(flat)).astype(np.uint8))
    result.putpalette((flat.getpalette() + [0] * 768)[:765] + [0, 0, 0])
    result.save(OUT / f"{name}.png", optimize=True, transparency=255)
    print(name, result.size, (OUT / f"{name}.png").stat().st_size // 1000, "kB")


def main():
    OUT.mkdir(exist_ok=True)
    for name, wide in WIDE.items():
        pixels, alpha = without_background(Image.open(HERE / "source" / f"prop-{name}.png"))
        left, top, right, bottom = bounds(alpha)
        wide *= SCALE
        scale = (right - left) / wide
        # Cut off flat, as the figures are. The top begins where it is solid from side to side.
        bottom = top + int(np.nonzero((alpha[top:, left:right] > 0.5).mean(1) > 0.9)[0][0]) + round(FRONT * SCALE * scale)
        save(shrunk(pixels, alpha, (left, top, right, bottom), (wide, round((bottom - top) / scale))), name)


main()
