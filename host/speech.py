"""Text to sound, with Kokoro or by mumbling, and what speaking needs besides."""
import msvcrt
import re
import time
from pathlib import Path

import numpy as np

import bleep
from voices import BLEEP

BLOCK_SECONDS = 0.04
READ_SECONDS = 0.9  # words that are only read stay this much longer
SENTENCE = re.compile(r"(?<=[.!?…])[\"')\]]*\s+(?=[\"'(\[]?[A-Z0-9])|\n+")


def sentences(text):
    """Split long text so sound can start before all of it is generated."""
    parts, held = [], ""
    for piece in SENTENCE.split(text):
        held = f"{held} {piece.strip()}".strip()
        if len(held) >= 40:
            parts.append(held)
            held = ""
    if held:
        parts.append(held)
    return parts


def movements(samples, rate, text):
    """When the letters are said and the mouth is open, read off the sound of a real voice."""
    size = int(rate * 0.05)
    count = max(1, len(samples) // size)
    loud = np.sqrt((samples[:count * size].reshape(count, -1) ** 2).mean(1)) if len(samples) >= size else np.zeros(1)
    is_open = loud > max(0.01, loud.max() * 0.3)
    # No longer than two steps at a time, so that he chews his words and does not just gape.
    mouth = [(i * 0.05, (i + 1) * 0.05) for i in range(count) if is_open[i] and i % 3 != 2]
    heard = np.nonzero(loud > max(0.005, loud.max() * 0.05))[0]
    first, last = (heard[0] * 0.05, (heard[-1] + 1) * 0.05) if len(heard) else (0, count * 0.05)
    return [first + (last - first) * (i + 1) / len(text) for i in range(len(text))], mouth


class OneVoice:
    """A lock file, so two sessions never talk over each other."""

    def __init__(self, path):
        self.file = open(path, "a+b")
        self.held = False

    def acquire(self, still_wanted):
        while not self.held and still_wanted():
            try:
                self.file.seek(0)
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
                self.held = True
            except OSError:
                time.sleep(0.05)
        return self.held

    def release(self):
        if self.held:
            self.file.seek(0)
            msvcrt.locking(self.file.fileno(), msvcrt.LK_UNLCK, 1)
            self.held = False


class Maker:
    """Holds the voice model, from when it is first needed until rest()."""

    def __init__(self, home):
        self.home, self.kokoro = Path(home), None

    def warm(self, voice):
        if voice != BLEEP and self.kokoro is None:
            from kokoro_onnx import Kokoro

            self.kokoro = Kokoro(str(self.home / "kokoro-v1.0.int8.onnx"), str(self.home / "voices-v1.0.bin"))

    def rest(self):
        self.kokoro = None

    def make(self, text, voice, speed, own, is_heard=True):
        """(samples, rate, when each letter is said, when the mouth is open)"""
        if not is_heard:
            samples, rate, letters, mouth = bleep.create(text, speed)
            return np.zeros(len(samples) + int(READ_SECONDS * rate), np.float32), rate, letters, mouth
        if voice == BLEEP:
            return bleep.create(text, speed, **own)
        self.warm(voice)
        samples, rate = self.kokoro.create(text, voice=voice, speed=speed, lang="en-gb" if voice.startswith("b") else "en-us")
        return samples, rate, *movements(samples, rate, text)
