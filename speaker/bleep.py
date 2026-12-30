"""Mumbling in the way of old console games: one little grunt for each syllable.

The rhythm, tune and sound come from the game Pocket Miner (src/game/speech.js and
src/engine/audio.js). The same plan moves the avatar's mouth and shows the letters.
"""
import math
import re

import numpy as np

RATE = 24000
LETTER = 0.030  # seconds for each letter
GRUNT = 0.085  # seconds a syllable sounds
PITCH = 172
MOUTH = 1.2  # factor on the resonances, higher in a smaller head
PAUSES = {",": 0.1, ".": 0.24, "!": 0.24, "?": 0.24, "\n": 0.2}
PITCH_STEPS = (-4, -2, 0, 0, 2, 3, 5)  # semitones, picked per syllable
VOWELS = {"a": 720, "e": 560, "i": 430, "o": 480, "u": 340, "y": 430}  # main resonance in Hz
LOUDNESS = 0.35


def starts_syllable(text, index):
    """At the first vowel of a group; a silent "e" at the end counts only when alone, as in "the"."""
    if text[index] not in VOWELS or (index and text[index - 1] in VOWELS):
        return False
    if text[index] != "e" or re.match("[a-z]", text[index + 1:index + 2]):
        return True
    return not any(letter in VOWELS for letter in re.search("[a-z]*$", text[:index])[0])


def plan(text, speed=1.0, letter=LETTER, grunt=GRUNT, pitch=PITCH, mouth=MOUTH):
    """(grunts as (at, seconds, pitch, bend, resonance), when each letter is said, seconds in all)"""
    low, now, grunts, letters = text.lower(), 0.0, [], []
    for index, sign in enumerate(low):
        if starts_syllable(low, index):
            if grunts:
                now = max(now, grunts[-1][0] + grunts[-1][1])
            stop = re.search(r"[.!?\n]", low[index:])
            end = stop.start() if stop else -1
            last = end >= 0 and not re.search("[aeiouy]", re.sub("e$", "", low[index + 1:index + end])[1:])
            asking = last and low[index + end] == "?"
            # It wanders, falls towards a full stop and rises towards a question mark.
            steps = 6 if asking else -5 if last else PITCH_STEPS[(ord(text[index]) * 7 + index * 3) % len(PITCH_STEPS)]
            grunts.append((
                now, grunt / speed * (1.4 if last else 1), pitch * 2 ** (steps / 12), 1.25 if asking else 0.82,
                VOWELS[sign] * mouth,
            ))
        now += letter / speed
        letters.append(now)
        now += PAUSES.get(sign, 0) / speed
    return grunts, letters, max([now, *(at + seconds for at, seconds, *_ in grunts)])


def band_pass(frequency, sharpness):
    turn = 2 * math.pi * frequency / RATE
    alpha = math.sin(turn) / (2 * sharpness)
    return (alpha, 0, -alpha), (1 + alpha, -2 * math.cos(turn), 1 - alpha)


def low_pass(frequency, decibels):
    turn = 2 * math.pi * frequency / RATE
    alpha = math.sin(turn) / (2 * 10 ** (decibels / 20))
    slope = 1 - math.cos(turn)
    return (slope / 2, slope, slope / 2), (1 + alpha, -2 * math.cos(turn), 1 - alpha)


def filtered(samples, shape):
    (b0, b1, b2), (a0, a1, a2) = shape
    out, x1, x2, y1, y2 = np.empty_like(samples), 0.0, 0.0, 0.0, 0.0
    for index, x0 in enumerate(samples.tolist()):
        y0 = (b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0
        out[index] = y0
        x2, x1, y2, y1 = x1, x0, y1, y0
    return out


def create(text, speed=1.0, **voice):
    """(samples, rate, when each letter is said, [(mouth opens, mouth closes)])"""
    grunts, letters, seconds = plan(text, speed, **voice)
    sound = np.zeros(int((seconds + 0.12) * RATE), np.float32)
    for at, length, pitch, bend, resonance in grunts:
        time = np.arange(int(length * RATE)) / RATE
        turns = np.cumsum(pitch * (1 + (bend - 1) * time / length)) / RATE
        buzz = filtered(2 * (turns % 1) - 1, band_pass(resonance, 3.5))  # throat, then mouth
        buzz = filtered(buzz, low_pass(900, 0.7))  # and nose
        buzz *= np.minimum(time / 0.018, 1) * np.clip((length - time) / (length - 0.018), 0, 1)
        start = int(at * RATE)
        sound[start:start + len(buzz)] += buzz[:len(sound) - start]
    peak = float(np.abs(sound).max()) if grunts else 0
    if peak:
        sound *= LOUDNESS / peak
    return sound, RATE, letters, [(at, at + length * 0.7) for at, length, *_ in grunts]
