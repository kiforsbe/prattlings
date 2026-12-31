"""Pictures for the desktop, from files that are drawn larger than they are shown: scaled once, and with hard edges.

Tk itself can only repeat pixels or leave some out, and takes long for a large file. No edge may be half see-through: it would mix with the colour that
stands for "nothing here".
"""
import struct
import tkinter as tk
import zlib
from pathlib import Path

import numpy as np


class Sheet:
    """A picture file of which parts are shown. All measures are in pixels of the smallest size; `scale` is how many there are in the file for each."""

    def __init__(self, root, file, scale=1):
        self.root, self.scale = root, scale
        self.pixels, self.colours = opened(root, file)
        self.wide, self.high = self.pixels.shape[1] // scale, self.pixels.shape[0] // scale

    def part(self, left, top, right, bottom, size, mirrored=False, hanging=False):
        """This part, `size` times as large, or turned round."""
        left, top, right, bottom = (n * self.scale for n in (left, top, right, bottom))
        pixels = self.pixels[top:bottom, left:right][::-1 if hanging else 1, ::-1 if mirrored else 1]
        if self.colours is not None:
            pixels = self.colours[pixels]
        times = size / self.scale
        if times == int(times):
            pixels = pixels.repeat(int(times), 0).repeat(int(times), 1)
        else:
            pixels = scaled(pixels, round(pixels.shape[1] * times), round(pixels.shape[0] * times))
        return tk.PhotoImage(master=self.root, data=png(pixels))


def opened(root, file):
    """(numbers of colours, the colours), or (pixels, None). Tk needs seconds for a large sheet, so it only reads what is unusual."""
    data = Path(file).read_bytes()
    try:
        return unpacked(data)
    except (ValueError, KeyError, IndexError, struct.error, zlib.error):
        picture = tk.PhotoImage(master=root, data=data)
        return unpacked(picture.tk.call(picture, "data", "-format", "png"))


def unpacked(data):
    """What a PNG holds that has eight bits to a channel, one pass, and rows as they are: so Pillow writes it with a palette, and Tk always."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    parts, at = {}, 8
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        parts[kind] = parts.get(kind, b"") + data[at + 8:at + 8 + length]
        at += length + 12
    wide, high, depth, colour, _, _, passes = struct.unpack(">IIBBBBB", parts[b"IHDR"])
    channels = {2: 3, 3: 1, 6: 4}[colour]
    rows = np.frombuffer(zlib.decompress(parts[b"IDAT"]), np.uint8).reshape(high, 1 + wide * channels)
    if depth != 8 or passes or rows[:, 0].any():
        raise ValueError("packed in another way")
    if colour == 3:
        colours = np.zeros((256, 4), np.uint8)
        palette = np.frombuffer(parts[b"PLTE"], np.uint8).reshape(-1, 3)
        solid = np.frombuffer(parts.get(b"tRNS", b""), np.uint8)
        colours[:len(palette), :3], colours[:, 3], colours[:len(solid), 3] = palette, 255, solid
        return rows[:, 1:], colours
    pixels = rows[:, 1:].reshape(high, wide, channels)
    return (pixels if channels == 4 else np.dstack([pixels, np.full((high, wide), 255, np.uint8)])), None


def shares(before, after):
    """How much of each pixel before is in each pixel after."""
    edges = np.linspace(0, before, after + 1)
    pixels = np.arange(before)
    part = np.minimum(edges[1:, None], pixels + 1) - np.maximum(edges[:-1, None], pixels)
    return np.maximum(part, 0).astype(np.float32) * after / before


def scaled(pixels, wide, high):
    """The mean of what lies in each new pixel; solid where more than half of it is."""
    solid = pixels[..., 3:] / np.float32(255)
    both = np.concatenate([pixels[..., :3] * solid, solid], 2)
    down, across = shares(pixels.shape[0], high), shares(pixels.shape[1], wide)
    small = np.einsum("yr,rxc->yxc", down, np.einsum("xr,yrc->yxc", across, both, optimize=True), optimize=True)
    colours = small[..., :3] / np.maximum(small[..., 3:], 0.01)
    return np.dstack([np.clip(colours + 0.5, 0, 255), np.where(small[..., 3] > 0.5, 255, 0)]).astype(np.uint8)


def png(pixels):
    high, wide = pixels.shape[:2]
    rows = np.zeros((high, 1 + wide * 4), np.uint8)
    rows[:, 1:] = pixels.reshape(high, -1)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head = struct.pack(">IIBBBBB", wide, high, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(rows.tobytes(), 1)) + chunk(b"IEND", b"")
