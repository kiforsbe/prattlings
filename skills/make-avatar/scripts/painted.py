"""Takes painted figures off their magenta or green background and shrinks them, with hard edges."""
import numpy as np
from PIL import Image


def without_background(picture):
    """(colours as numbers, how solid each pixel is from 0 to 1)"""
    pixels = np.array(picture.convert("RGB")).astype(int)
    border = np.concatenate([pixels[:4].reshape(-1, 3), pixels[:, :4].reshape(-1, 3), pixels[:, -4:].reshape(-1, 3)])
    red, green, blue = (pixels[..., i] for i in range(3))
    if np.median(border, 0)[1] > 128:  # green
        alpha = np.clip(1.25 - (green - np.maximum(red, blue)) / 120, 0, 1)
        pixels[..., 1] = np.minimum(green, np.maximum(red, blue))
        return pixels, alpha
    key = np.minimum(red, blue) - green
    over = np.maximum(key, 0) * (key > 25)
    pixels[..., 0] -= over
    pixels[..., 2] -= over
    return pixels, np.clip(1.25 - key / 120, 0, 1)


def bounds(alpha):
    solid = alpha > 0.5
    rows, columns = np.nonzero(solid.sum(1) > 3)[0], np.nonzero(solid.sum(0) > 3)[0]
    return int(columns[0]), int(rows[0]), int(columns[-1]) + 1, int(rows[-1]) + 1


def shrunk(pixels, alpha, box, size):
    """The box in this size, as pixels that are fully solid or fully clear."""
    def small(values):
        return np.array(Image.fromarray(values.astype(np.float32)).crop(box).resize(size, Image.Resampling.BOX))

    weight = small(alpha)
    colours = [np.clip(small(pixels[..., i] * alpha) / np.maximum(weight, 0.01), 0, 255) for i in range(3)]
    return np.dstack([*colours, np.where(weight > 0.5, 255, 0)]).astype(np.uint8)
