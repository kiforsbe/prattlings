"""Makes the sound effects of poked avatars, speaker/sounds/*.wav, out of nothing but arithmetic.

    python tools/make-sounds.py      (needs numpy)
"""
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "speaker"))
from bleep import RATE, band_pass, filtered, meowed  # noqa: E402

chance = np.random.default_rng(7)


def clock(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def tone(pitch, shape="sine"):
    """A tone whose pitch, one number for each sample, may glide."""
    turns = np.cumsum(pitch) / RATE
    if shape == "saw":
        return 2 * (turns % 1) - 1
    return np.sin(2 * np.pi * turns) if shape == "sine" else 2 * np.abs(2 * (turns % 1) - 1) - 1


def fade(t, attack, decay):
    """Quickly in, slowly out, and silent at the end."""
    return np.minimum(t / attack, 1) * np.exp(-t / decay) * np.minimum((t[-1] - t) / 0.01, 1)


def mix(*parts):
    """Parts as (when, samples)."""
    whole = np.zeros(max(int(at * RATE) + len(sound) for at, sound in parts))
    for at, sound in parts:
        whole[int(at * RATE):int(at * RATE) + len(sound)] += sound
    return whole


def syllable(pitch, seconds, vowel, breath=0.25):
    """A bit of voice: a breath, then a falling buzz through a mouth."""
    t = clock(seconds)
    buzz = tone(pitch * (1.12 - 0.3 * t / seconds), "saw") + breath * chance.normal(size=len(t)) * np.exp(-t / 0.03)
    return sum(filtered(buzz, band_pass(at, 5)) * loud for at, loud in vowel) * fade(t, 0.012, seconds / 1.6)


HEE, HOO, HA = ((430, 1), (2500, 0.8)), ((380, 1), (800, 0.6)), ((800, 1), (1300, 0.7))


def laugh(pitches, vowel, step=0.115):
    return mix(*((i * step * (1 + 0.04 * i), syllable(p, 0.1, vowel)) for i, p in enumerate(pitches)))


def noise(seconds, at, sharpness, decay):
    t = clock(seconds)
    return filtered(chance.normal(size=len(t)), band_pass(at, sharpness)) * fade(t, 0.002, decay)


def boing(low=150, seconds=0.6):
    t = clock(seconds)
    wobble = low * (1 + 0.9 * np.exp(-t / 0.12)) * (1 + 0.22 * np.sin(2 * np.pi * (9 + 16 * t) * t))
    return (tone(wobble, "triangle") + 0.4 * tone(2.01 * wobble)) * fade(t, 0.004, 0.2)


def squeak(start, top, seconds=0.13):
    t = clock(seconds)
    return tone(start + (top - start) * np.sin(np.pi * t / seconds) ** 0.7) * np.sin(np.pi * t / seconds) ** 0.5


def slide(start, end, seconds):
    t = clock(seconds)
    pitch = start * (end / start) ** (t / seconds) * (1 + 0.025 * np.sin(2 * np.pi * 7 * t))
    return tone(pitch) * np.minimum(t / 0.03, 1) * np.minimum((seconds - t) / 0.03, 1) * 0.7


def thud():
    t = clock(0.3)
    return 1.3 * tone(55 + 110 * np.exp(-t / 0.03)) * fade(t, 0.002, 0.08) + noise(0.3, 500, 1, 0.03)


def bell(pitch, seconds=0.5):
    t = clock(seconds)
    return (tone(pitch + 0 * t) + 0.35 * tone(2.76 * pitch + 0 * t) * np.exp(-t / 0.06)) * fade(t, 0.002, 0.14)


def clatter():
    hits = np.cumsum([0, 0.09, 0.11, 0.08, 0.06, 0.05, 0.04])
    return mix(*((at, bell(p, 0.25) * (0.9 - 0.1 * i)) for i, (at, p) in enumerate(zip(hits, (900, 1430, 700, 1810, 1130, 1600, 2100)))), (0, thud()))


def honk():
    t = clock(0.2)
    one = sum(filtered(tone(p + 0 * t, "saw"), band_pass(900, 2)) for p in (311, 392)) * np.sin(np.pi * t / 0.2) ** 0.3
    return mix((0, one), (0.24, one))


def flutter(count=9):
    return mix(*((i * 0.055, noise(0.06, 700 + 90 * (i % 3), 1, 0.018) * (1 - i / (count + 3))) for i in range(count)))


def beeps(pitches=(880, 1175, 1480, 1109, 1760)):
    t = clock(0.07)
    return mix(*((i * 0.085, tone(p * (1 + 0.15 * t / 0.07), "triangle") * np.minimum(np.minimum(t, 0.07 - t) / 0.006, 1)) for i, p in enumerate(pitches)))


def whirr():
    t = clock(0.7)
    speed = 90 + 260 * np.sin(np.pi * t / 0.7) ** 0.8
    return (filtered(tone(speed, "saw"), band_pass(1100, 1.5)) + 0.25 * tone(4 * speed)) * np.minimum(np.minimum(t, 0.7 - t) / 0.06, 1)


def screech():
    t = clock(0.38)
    cry = tone(1500 + 900 * np.sin(np.pi * t / 0.38) + 60 * np.sin(2 * np.pi * 45 * t))
    return (cry + 0.5 * filtered(chance.normal(size=len(t)), band_pass(2600, 2))) * np.sin(np.pi * t / 0.38) ** 0.6


def meow(pitch, seconds, bend=0.75, vowel=900):
    t = clock(seconds)
    return meowed(t, seconds, pitch * (1 + 0.012 * np.sin(2 * np.pi * 6 * t)), bend, vowel, 1) * fade(t, 0.03, seconds) * np.minimum((seconds - t) / 0.12, 1)


def rolled(pitch, seconds):
    """The "mrrp" of a cat that says hello."""
    t = clock(seconds)
    glide = pitch * (0.8 + 0.75 * (t / seconds) ** 1.5)
    trill = 0.55 + 0.45 * np.sin(2 * np.pi * 32 * t) * (1 - t / seconds)
    return filtered(tone(glide, "saw"), band_pass(1100, 1.5)) * trill * np.minimum(np.minimum(t / 0.02, (seconds - t) / 0.05), 1)


def purring(seconds=1.3):
    t = clock(seconds)
    beat = np.maximum(np.sin(2 * np.pi * 26 * t), 0) ** 2
    rumble = filtered(chance.normal(size=len(t)), band_pass(170, 1.2)) + 0.5 * filtered(chance.normal(size=len(t)), band_pass(420, 1.5))
    breath = 0.65 + 0.35 * np.sin(2 * np.pi * t / 1.3)
    return rumble * beat * breath * np.minimum(np.minimum(t, seconds - t) / 0.12, 1)


def hiss():
    t = clock(0.55)
    return filtered(chance.normal(size=len(t)), band_pass(4200, 0.8)) * np.minimum(t / 0.05, 1) * np.exp(-np.maximum(t - 0.15, 0) / 0.14)


def scrape():
    t = clock(0.5)
    grip = 0.4 + 0.6 * (np.sin(2 * np.pi * (24 + 20 * t) * t) > 0)
    return filtered(chance.normal(size=len(t)), band_pass(900, 2)) * grip * np.minimum(np.minimum(t, 0.5 - t) / 0.05, 1)


def smash():
    pieces = [(0.02 + 0.5 * chance.random() ** 2, bell(1800 + 3200 * chance.random(), 0.22) * (0.2 + 0.5 * chance.random())) for _ in range(18)]
    return mix((0, noise(0.3, 2600, 0.6, 0.05) * 1.6), (0, thud()), *pieces)


SOUNDS = {
    "meow": lambda: meow(520, 0.6),
    "mrow": lambda: meow(210, 0.7, 0.6, 700),
    "mrrp": lambda: rolled(420, 0.28),
    "mrrps": lambda: mix((0, rolled(400, 0.2)), (0.24, rolled(480, 0.3))),
    "purr": purring,
    "hiss": hiss,
    "scrape": scrape,
    "smash": smash,
    "beeps": beeps,
    "whirr": whirr,
    "screech": screech,
    "giggle": lambda: laugh((420, 470, 440, 400, 370), HEE),
    "laugh": lambda: laugh((250, 275, 262, 245, 230, 215, 200), HA, 0.13),
    "hoots": lambda: laugh((330, 370, 350, 390, 320), HOO, 0.14),
    "hmph": lambda: mix((0, syllable(150, 0.13, HOO, 0.6)), (0.12, noise(0.16, 1500, 0.8, 0.05) * 0.5)),
    "boing": boing,
    "pop": lambda: squeak(300, 1500, 0.07),
    "squeak": lambda: mix((0, squeak(900, 1700)), (0.15, squeak(1000, 2100, 0.1))),
    "honk": honk,
    "flutter": flutter,
    "tumble": lambda: mix((0, slide(1500, 260, 0.75)), (0.78, thud()), (0.86, boing(110, 0.5) * 0.7)),
    "whirl": lambda: mix(*((i * 0.13, slide(420 + 70 * i, 900 + 90 * i, 0.12)) for i in range(7)), (0.95, squeak(1200, 2300))),
    "clatter": lambda: mix((0, slide(500, 1300, 0.35)), (0.4, clatter())),
    "sparkle": lambda: mix(*((i * 0.075, bell(p)) for i, p in enumerate((1047, 1319, 1568, 2093, 1568, 2093, 2637)))),
    "feathers": lambda: mix((0, slide(1300, 420, 0.5) * 0.8), (0.2, flutter(16)), (0.95, squeak(500, 900))),
}


def main():
    folder = ROOT / "speaker" / "sounds"
    folder.mkdir(exist_ok=True)
    for name, make in SOUNDS.items():
        samples = make()
        samples = samples / np.abs(samples).max()
        # The same loudness to the ear for all, about that of the bleeps.
        samples *= min(0.6, 0.11 / np.sqrt((samples[np.abs(samples) > 0.02] ** 2).mean()))
        with wave.open(str(folder / f"{name}.wav"), "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(RATE)
            file.writeframes((samples * 32767).astype("<i2").tobytes())
        print(f"{name}: {len(samples) / RATE:.2f} s, highest {np.abs(samples).max():.2f}")


if __name__ == "__main__":
    main()
