"""Speaks text with Kokoro, or mumbles it (voice "bleep"). Controlled by JSON lines on stdin; reports JSON lines on stdout.

In:  {"cmd": "say", "text": "...", "voice": "af_heart", "speed": 1.0}   {"cmd": "stop"}
     {"cmd": "warm", "voice": "af_heart", "avatar": "folder"}   {"cmd": "log", "text": "..."}
     "say" may also hold "mood", "avatar" (its folder), "kind" ("thought") and "session", for the talking head, and "bleep", numbers for its own bleep voice.
Out: {"ev": "ready" | "speaking" | "idle" | "clicked"}   {"ev": "error", "message": "..."}

Exits when stdin closes, or after IDLE_EXIT seconds with nothing to say.
"""
import json
import msvcrt
import os
import queue
import re
import sys
import threading
import time
from pathlib import Path

import numpy as np

import bleep
import voices
from stage import Stage

HOME = Path(sys.argv[1])
BLEEP = voices.BLEEP
BLEEP_LIMITS = {"letter": (0.01, 0.1), "grunt": (0.03, 0.3), "pitch": (50, 600), "mouth": (0.4, 2.5), "meow": (0, 1), "purr": (0, 1)}
IDLE_EXIT = float(sys.argv[2]) if len(sys.argv) > 2 else 300.0
BLOCK_SECONDS = 0.04
READ_SECONDS = 0.9  # words that are only read stay this much longer
TURN_SECONDS = 1.2  # a session keeps its turn this long, as Haiku's next sentence may be on its way
SENTENCE = re.compile(r"(?<=[.!?…])[\"')\]]*\s+(?=[\"'(\[]?[A-Z0-9])|\n+")

out_lock = threading.Lock()


def emit(ev, **more):
    if ev in ("speaking", "error"):
        log(f"{ev} {more.get('message', '')}".strip())
    with out_lock:
        try:
            print(json.dumps({"ev": ev, **more}), flush=True)
        except OSError:
            os._exit(0)


def log(text):
    """Timings and faults only; starts over at 200 KB."""
    path = HOME / "speech.log"
    big = path.exists() and path.stat().st_size > 200_000
    with open(path, "w" if big else "a", encoding="utf8") as file:
        file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")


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


class Speaker:
    def __init__(self):
        self.generation = 0  # raised by stop: anything older is dropped
        self.pending = 0
        self.lock = threading.Lock()
        self.texts = queue.Queue()
        # Small, so generation stays only a little ahead of playback.
        self.sounds = queue.Queue(maxsize=3)
        self.last_active = time.monotonic()
        self.stage = Stage()

    def warm(self, voice):
        """Loads the model ahead of time, when this voice needs it."""
        with self.lock:
            self.pending += 1
        self.texts.put((self.generation, None, voice, 1.0, ({}, {})))

    def say(self, message):
        given = message.get("bleep") if isinstance(message.get("bleep"), dict) else {}
        own = {
            name: min(high, max(low, float(given[name])))
            for name, (low, high) in BLEEP_LIMITS.items() if isinstance(given.get(name), (int, float))
        }
        voice = voices.chosen(HOME, message.get("avatar"), message.get("voice") or "af_heart", message.get("session"))
        manner = {name: message.get(name) for name in ("mood", "avatar", "kind", "session")}, own
        for text in sentences(str(message.get("text", ""))):
            with self.lock:
                self.pending += 1
                generation = self.generation
            self.texts.put((generation, text, voice, float(message.get("speed") or 1.0), manner))

    def stop(self):
        with self.lock:
            self.generation += 1

    def finished(self):
        with self.lock:
            self.pending -= 1
        self.last_active = time.monotonic()

    def generate(self):
        kokoro = None
        while True:
            generation, text, voice, speed, (manner, own) = self.texts.get()
            sound = None
            try:
                if voice != BLEEP and kokoro is None:
                    from kokoro_onnx import Kokoro

                    kokoro = Kokoro(str(HOME / "kokoro-v1.0.int8.onnx"), str(HOME / "voices-v1.0.bin"))
                if text is None:
                    emit("ready")
                elif generation == self.generation:
                    if manner["avatar"] and not voices.is_heard(HOME, manner["kind"], manner["session"]):  # in the bubble only: the same time, but silence
                        samples, rate, letters, mouth = bleep.create(text, speed)
                        sound = np.zeros(len(samples) + int(READ_SECONDS * rate), np.float32), rate, letters, mouth
                    elif voice == BLEEP:
                        sound = bleep.create(text, speed, **own)
                    else:
                        lang = "en-gb" if voice.startswith("b") else "en-us"
                        samples, rate = kokoro.create(text, voice=voice, speed=speed, lang=lang)
                        sound = samples, rate, *movements(samples, rate, text)
            except Exception as error:  # one bad sentence must not end the voice
                emit("error", message=f"{type(error).__name__}: {error}"[:300])
            if sound is None:
                self.finished()
            else:
                self.sounds.put((generation, text, manner, *sound))

    def play(self):
        import sounddevice as sd

        voice_lock = OneVoice(HOME / "speaking.lock")
        stream = None
        clicks = self.stage.clicks

        def close(abort, keep_turn=False):
            nonlocal stream
            if stream is not None:
                stream.abort() if abort else stream.stop()
                stream.close()
                stream = None
                self.stage.clear()
                emit("idle")
            if not keep_turn:
                voice_lock.release()

        while True:
            try:
                generation, text, manner, samples, rate, letters, mouth = self.sounds.get(timeout=0.1)
            except queue.Empty:
                if self.pending == 0:
                    close(abort=False, keep_turn=time.monotonic() - self.last_active < TURN_SECONDS)
                continue
            try:
                current = lambda: generation == self.generation
                if voice_lock.acquire(current):
                    if stream is None and current():
                        stream = sd.OutputStream(samplerate=rate, channels=1, dtype="float32", latency="low")
                        stream.start()
                        clicks = self.stage.clicks
                        emit("speaking")
                    if current():
                        self.stage.show(text, letters, mouth, stream.latency, **manner)
                    size = int(rate * BLOCK_SECONDS)
                    for start in range(0, len(samples), size):
                        if self.stage.clicks != clicks:  # the avatar was clicked: enough
                            clicks = self.stage.clicks
                            self.stop()
                            emit("clicked")
                        if not current():
                            break
                        stream.write(samples[start:start + size].astype("float32").reshape(-1, 1))
                if not current():
                    close(abort=True)
            except Exception as error:  # an unplugged headset, say: try afresh next time
                emit("error", message=f"{type(error).__name__}: {error}"[:300])
                try:
                    close(abort=True)
                except Exception:
                    stream = None
                    voice_lock.release()
            finally:
                self.finished()


def guarded(work):
    def run():
        try:
            work()
        except BaseException as error:
            emit("error", message=f"{type(error).__name__}: {error}"[:300])
            os._exit(1)
    return run


def main():
    speaker = Speaker()

    def read():
        for line in sys.stdin.buffer:
            try:
                message = json.loads(line)
                if message.get("cmd") == "say":
                    speaker.say(message)
                elif message.get("cmd") == "stop":
                    speaker.stop()
                elif message.get("cmd") == "warm":
                    speaker.warm(voices.chosen(HOME, message.get("avatar"), message.get("voice") or "af_heart", message.get("session")))
                elif message.get("cmd") == "log":
                    log(message.get("text", ""))
            except Exception as error:
                emit("error", message=f"{type(error).__name__}: {error}"[:300])
        os._exit(0)

    for work in (read, speaker.generate, speaker.play):
        threading.Thread(target=guarded(work), daemon=True).start()
    while speaker.pending > 0 or time.monotonic() - speaker.last_active < IDLE_EXIT:
        time.sleep(0.5)
    os._exit(0)


if __name__ == "__main__":
    main()
