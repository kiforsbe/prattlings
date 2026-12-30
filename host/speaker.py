"""What avatars say of themselves, when they are poked say; all else is spoken by host.py.

Controlled by JSON lines on stdin; reports JSON lines on stdout.

In:  {"cmd": "say", "text": "...", "voice": "af_heart", "speed": 1.0}   {"cmd": "stop"}
     {"cmd": "warm", "voice": "af_heart", "avatar": "folder"}   {"cmd": "log", "text": "..."}
     "say" may also hold "mood", "avatar" (its folder), "kind" ("thought") and "session", for the talking head, and "bleep", numbers for its own bleep voice.
Out: {"ev": "ready" | "speaking" | "idle" | "clicked"}   {"ev": "error", "message": "..."}

Exits when stdin closes, or after IDLE_EXIT seconds with nothing to say.
"""
import json
import os
import queue
import sys
import threading
import time
from pathlib import Path

import voices
from alone import log
from looks import bleep_numbers
from speech import BLOCK_SECONDS, Maker, OneVoice, sentences
from stage import Stage
from turns import TURN_SECONDS

HOME = Path(sys.argv[1])
IDLE_EXIT = float(sys.argv[2]) if len(sys.argv) > 2 else 300.0

out_lock = threading.Lock()


def emit(ev, **more):
    if ev in ("speaking", "error"):
        log(HOME, f"{ev} {more.get('message', '')}".strip())
    with out_lock:
        try:
            print(json.dumps({"ev": ev, **more}), flush=True)
        except OSError:
            os._exit(0)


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
        own = bleep_numbers(message.get("bleep"))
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
        maker = Maker(HOME)
        while True:
            generation, text, voice, speed, (manner, own) = self.texts.get()
            sound = None
            try:
                if text is None:
                    maker.warm(voice)
                    emit("ready")
                elif generation == self.generation:
                    # In the bubble only: the same time, but silence.
                    is_heard = not manner["avatar"] or voices.is_heard(HOME, manner["kind"], manner["session"])
                    sound = maker.make(text, voice, speed, own, is_heard)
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
                    log(HOME, message.get("text", ""))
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
