"""Speaks text with Kokoro. Controlled by JSON lines on stdin; reports JSON lines on stdout.

In:  {"cmd": "say", "text": "...", "voice": "af_heart", "speed": 1.0}   {"cmd": "stop"}
     {"cmd": "log", "text": "..."}
Out: {"ev": "ready" | "speaking" | "idle"}   {"ev": "error", "message": "..."}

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

HOME = Path(sys.argv[1])
IDLE_EXIT = float(sys.argv[2]) if len(sys.argv) > 2 else 300.0
BLOCK_SECONDS = 0.04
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

    def say(self, message):
        for text in sentences(str(message.get("text", ""))):
            with self.lock:
                self.pending += 1
                generation = self.generation
            self.texts.put((generation, text, message.get("voice") or "af_heart", float(message.get("speed") or 1.0)))

    def stop(self):
        with self.lock:
            self.generation += 1

    def finished(self):
        with self.lock:
            self.pending -= 1
        self.last_active = time.monotonic()

    def generate(self):
        from kokoro_onnx import Kokoro

        kokoro = Kokoro(str(HOME / "kokoro-v1.0.int8.onnx"), str(HOME / "voices-v1.0.bin"))
        emit("ready")
        while True:
            generation, text, voice, speed = self.texts.get()
            sound = None
            if generation == self.generation:
                try:
                    lang = "en-gb" if voice.startswith("b") else "en-us"
                    sound = kokoro.create(text, voice=voice, speed=speed, lang=lang)
                except Exception as error:  # one bad sentence must not end the voice
                    emit("error", message=f"{type(error).__name__}: {error}"[:300])
            if sound is None:
                self.finished()
            else:
                self.sounds.put((generation, *sound))

    def play(self):
        import sounddevice as sd

        voice_lock = OneVoice(HOME / "speaking.lock")
        stream = None

        def close(abort):
            nonlocal stream
            if stream is not None:
                stream.abort() if abort else stream.stop()
                stream.close()
                stream = None
                emit("idle")
            voice_lock.release()

        while True:
            try:
                generation, samples, rate = self.sounds.get(timeout=0.1)
            except queue.Empty:
                if self.pending == 0:
                    close(abort=False)
                continue
            try:
                current = lambda: generation == self.generation
                if voice_lock.acquire(current):
                    if stream is None and current():
                        stream = sd.OutputStream(samplerate=rate, channels=1, dtype="float32", latency="low")
                        stream.start()
                        emit("speaking")
                    size = int(rate * BLOCK_SECONDS)
                    for start in range(0, len(samples), size):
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
