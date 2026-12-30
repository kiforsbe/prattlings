"""Listens to the microphone once, when it is told to, and says what it heard. The host starts this program.

    python ears.py <speech folder> moonshine|parakeet

In:  {"do": "listen"}   {"do": "finish"}   {"do": "forget"}
     {"do": "listen", "names": ["Baron Soot", ...]}   he was called: the sound comes from names.py, not from the microphone, with
         one of his names in it. That and what was said before it are taken out of the text. Without the name in it, it was
         a mistake: "nothing". Before the name is certain, nothing is said of what is heard
     {"do": "sound", "data": "..."}
Out: {"did": "hearing", "level": 0.4, "text": "so far"}     now and then, while the microphone is open
     {"did": "heard", "text": "..."}   {"did": "nothing"}   {"did": "failed", "message": "..."}

A program of its own, because a model takes much memory: that is all given back when it ends, which it does with its
input. What the microphone hears stays in memory, and is forgotten after each time.
"""
import base64
import difflib
import json
import os
import queue
import re
import sys
import threading
import time
import wave
from pathlib import Path

import numpy as np

import models

RATE, BLOCK = 16_000, 512  # what all three models want
TELL_EVERY = 0.1  # seconds
CERTAIN = 4.5  # seconds of sound, some two of them from before he was noticed, in which his name has to be understood


class Pause:
    """Decides when somebody has finished, from how likely it is that each bit of sound is speech."""

    QUIET, NOTHING, LONGEST, LEAST = 1.5, 8, 120, 0.2  # seconds

    def __init__(self):
        self.total = self.quiet = self.speech = 0.0
        self.has_spoken = False

    def __call__(self, likely, seconds):
        """None to go on, "heard" or "nothing"."""
        self.total += seconds
        if likely > 0.5:
            self.quiet = 0
            self.speech += seconds
            self.has_spoken = self.has_spoken or self.speech >= self.LEAST
        else:
            self.quiet += seconds
            if self.quiet > 0.4 and not self.has_spoken:
                self.speech = 0  # that was only a click or a cough
        if self.has_spoken:
            return "heard" if self.quiet >= self.QUIET or self.total >= self.LONGEST else None
        return "nothing" if self.total >= self.NOTHING else None


class Silero:
    """How likely it is that a block of sound is speech."""

    def __init__(self, home):
        import onnxruntime

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 1
        self.model = onnxruntime.InferenceSession(str(home / "models" / models.PAUSES[0]), options, providers=["CPUExecutionProvider"])
        self.forget()

    def forget(self):
        self.state, self.before = np.zeros((2, 1, 128), np.float32), np.zeros(64, np.float32)

    def __call__(self, block):
        given = {"input": np.concatenate([self.before, block])[None], "state": self.state, "sr": np.array(RATE, np.int64)}
        found, self.state = self.model.run(None, given)
        self.before = block[-64:]
        return float(found[0, 0])


class Moonshine:
    """English, with the words appearing while they are spoken."""

    def __init__(self, home):
        import moonshine_voice

        self.model = moonshine_voice.Transcriber(models.moonshine_files(home), moonshine_voice.ModelArch.SMALL_STREAMING)
        self.stream = None

    def begin(self, names=None):
        self.model.set_keyterms(names)  # so that it is spelled as it should be
        self.stream = self.model.create_stream(update_interval=0.4)
        self.stream.start()
        self.lines = []
        self.stream.add_listener(self)

    def __call__(self, event):
        while len(self.lines) and self.lines[-1][0] >= event.line.start_time:
            self.lines.pop()
        self.lines.append((event.line.start_time, event.line.text))

    @property
    def text(self):
        return " ".join(text.strip() for _, text in self.lines)

    def so_far(self, sound):
        return self.text

    def add(self, block):
        self.stream.add_audio(block.tolist(), RATE)

    def finish(self, sound):
        self.stream.stop()
        self.forget()
        # All at once is a little better than bit by bit, and takes a fraction of a second.
        return " ".join(line.text.strip() for line in self.model.transcribe_without_streaming(sound.tolist(), RATE).lines)

    def forget(self):
        if self.stream:
            self.stream.close()
            self.stream = None


class Parakeet:
    """25 European languages, once somebody has finished."""

    text = ""

    def __init__(self, home):
        import onnx_asr

        folder = models.folder_of(home, "parakeet")
        self.model = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v3", folder, quantization="int8", providers=["CPUExecutionProvider"])

    def begin(self, names=None):
        pass

    def add(self, block):
        pass

    def finish(self, sound):
        return self.model.recognize(sound, sample_rate=RATE)

    so_far = finish

    def forget(self):
        pass


KINDS = {"moonshine": Moonshine, "parakeet": Parakeet}


class Microphone:
    """Blocks of sound as they come, also those from while the model was loading."""

    def __init__(self):
        self.blocks = queue.Queue()

    def __enter__(self):
        import sounddevice

        self.stream = sounddevice.InputStream(
            samplerate=RATE, channels=1, dtype="float32", blocksize=BLOCK, callback=lambda sound, *_: self.blocks.put(sound[:, 0].copy()),
        )
        self.stream.start()
        return self

    def __exit__(self, *_):
        self.stream.stop()
        self.stream.close()


class Recording(Microphone):
    """A file in place of the microphone, for tests: SPOKEN_REPLIES_MICROPHONE names it."""

    def __enter__(self):
        with wave.open(os.environ["SPOKEN_REPLIES_MICROPHONE"]) as file:
            sound = np.frombuffer(file.readframes(file.getnframes()), "<i2").astype(np.float32) / 32768
        self.is_open = True

        def play():
            sounds = np.concatenate([sound, np.zeros(RATE * 20, np.float32)])
            for start in range(0, len(sounds) - BLOCK, BLOCK):
                if not self.is_open:
                    return
                self.blocks.put(sounds[start:start + BLOCK])
                time.sleep(BLOCK / RATE)

        threading.Thread(target=play, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.is_open = False


class Wire:
    """Sound that names.py has heard already, and goes on hearing."""

    def __init__(self):
        self.blocks, self.rest = queue.Queue(), np.zeros(0, np.float32)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def put(self, data):
        sound = np.concatenate([self.rest, np.frombuffer(base64.b64decode(data), "<i2").astype(np.float32) / 32767])
        whole = len(sound) // BLOCK * BLOCK
        for start in range(0, whole, BLOCK):
            self.blocks.put(sound[start:start + BLOCK])
        self.rest = sound[whole:]


def find_name(name, text):
    """(how alike, where it begins, where it ends) near the beginning of the text, however it was spelled there; or None."""
    plain = lambda some: re.sub(r"[^a-z]", "", some.lower())
    words, best, found = list(re.finditer(r"\S+", text)), 0.7 if " " in name else 0.85, None  # a short name is like more words
    for first in range(min(8, len(words))):
        for last in range(first, min(first + 3, len(words))):
            some = text[words[first].start():words[last].end()]
            if re.search(r"[,.!?;:]\s", some):
                break  # a name does not go on after that
            alike = difflib.SequenceMatcher(None, plain(some), plain(name)).ratio()
            alike += 0.15 * (last - first + 1 == len(name.split()))
            if alike > best:
                best, found = alike, (alike, words[first].start(), words[last].end())
    return found


def is_called(text, names):
    """Whether one of the names is there, and as somebody is called: at the beginning, or after a pause or a "Hey"."""
    found = [one for one in (find_name(name, text) for name in names) if one]
    return any(re.search(r"(^|[.!?,;:…-]\s*|\b(hey|hi|hello|okay|ok|so|and|please|yes|no|now)\s+)$", text[:first], re.IGNORECASE) for _, first, _ in found)


def after_names(text, names):
    """What follows his names. The end of what was said before he was called may stand in front of them."""
    found = [one for one in (find_name(name, text) for name in names) if one]
    end = max(found)[2] if found else 0
    # Of "Hey Baron Soot" both "Hey Baron" and "Baron Soot" are his; but only what hangs together is.
    end = max([end, *(last for _, first, last in found if first <= end)])
    rest = text[end:].lstrip(" ,.!?;:-") if end else text
    return rest[:1].upper() + rest[1:]


class Ears:
    def __init__(self, home, kind, orders, tell):
        self.home, self.kind, self.orders, self.tell = home, kind, orders, tell
        self.model = self.is_speech = None

    def order(self):
        """What the host wants meanwhile, or None."""
        try:
            return self.orders.get_nowait()
        except queue.Empty:
            return None

    def listen(self, wire=None, names=None):
        """Returns False when the host has gone."""
        sound, pause, told, text = [], Pause(), 0.0, None
        is_certain, looked = not names, 0
        clean = (lambda text: after_names(text, names)) if names else (lambda text: text)
        with wire or (Recording if "SPOKEN_REPLIES_MICROPHONE" in os.environ else Microphone)() as microphone:
            if is_certain:
                self.tell(did="hearing", level=0, text="")
            if not self.model:
                self.is_speech, self.model = Silero(self.home), KINDS[self.kind](self.home)
            self.is_speech.forget()
            self.model.begin(names)
            while True:
                order = self.order()
                if order == "finish":
                    break
                if order in ("forget", "end"):
                    self.model.forget()
                    return order != "end"
                try:
                    block = microphone.blocks.get(timeout=0.5)
                except queue.Empty:
                    continue
                sound.append(block)
                self.model.add(block)
                over = pause(self.is_speech(block), BLOCK / RATE)
                if not is_certain and (over or len(sound) - looked >= RATE // BLOCK // 2):
                    looked = len(sound)
                    is_certain = is_called(self.model.so_far(np.concatenate(sound)), names)
                    if not is_certain and (over or looked * BLOCK / RATE > CERTAIN):
                        # All at once is understood better than bit by bit, which may also lag behind.
                        is_certain = is_called(self.model.finish(np.concatenate(sound)), names)
                        if not is_certain:
                            self.model.forget()
                            self.tell(did="nothing")
                            return True
                        self.model.begin(names)
                        for one in sound:
                            self.model.add(one)
                if over == "nothing":
                    self.model.forget()
                    self.tell(did="nothing")
                    return True
                if over and names:
                    text = clean(self.model.finish(np.concatenate(sound)).strip())
                    if not text:  # only his name so far: the person waits for him to look up
                        pause = Pause()
                        self.model.begin(names)
                        continue
                if over:
                    break
                if is_certain and time.monotonic() - told > TELL_EVERY:
                    told = time.monotonic()
                    self.tell(did="hearing", level=round(min(1.0, float(np.sqrt((block ** 2).mean())) * 12), 2), text=clean(self.model.text))
        # The microphone is closed before the words are worked out.
        if text is None:
            text = clean(self.model.finish(np.concatenate(sound)).strip()) if sound and (pause.speech or names) else ""
        self.tell(did="heard", text=text) if text else self.tell(did="nothing")
        return True

    def run(self):
        while (order := self.orders.get()) != "end":
            if order != "listen" and not isinstance(order, tuple):
                continue
            try:
                if not self.listen(*order[1:] if isinstance(order, tuple) else ()):
                    return
            except Exception as error:  # no microphone, or it was unplugged
                self.tell(did="failed", message=f"{type(error).__name__}: {error}"[:300])


def main():
    orders = queue.Queue()

    def read():
        wire = None
        for line in sys.stdin.buffer:
            order = json.loads(line)
            if order["do"] == "sound":
                if wire:
                    wire.put(order["data"])
            elif order.get("names"):
                wire = Wire()
                orders.put(("listen", wire, order["names"]))
            else:
                orders.put(order["do"])
        orders.put("end")

    threading.Thread(target=read, daemon=True).start()
    Ears(Path(sys.argv[1]), sys.argv[2], orders, lambda **what: print(json.dumps(what), flush=True)).run()
    os._exit(0)


if __name__ == "__main__":
    main()
