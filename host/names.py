"""Waits until somebody calls an avatar by his name. The host starts this program, only when the person has switched that on.

    python names.py <speech folder>

In:  {"do": "names", "names": ["Baron Soot", ...]}   whom to wait for
     {"do": "mute", "is": true}                       an avatar says a name himself just now
     {"do": "enough"}                                 the sound is not needed any more
Out: {"did": "called", "name": "Baron Soot"}
     {"did": "sound", "data": "..."}                  what the microphone hears from before the name, until "enough"
     {"did": "failed", "message": "..."}

The microphone is open all the time. A tiny model that knows nothing but the names looks at the sound; the last
seconds are kept in memory, and nothing else is.
"""
import base64
import collections
import json
import os
import queue
import sys
import threading
import time
import unicodedata
from pathlib import Path

import numpy as np

import models
from ears import BLOCK, RATE, Microphone, Recording

KEPT = 4  # seconds of sound; a name and the time to notice it take less
LATE = 1.4  # seconds, at most, from the end of a name until it is noticed, and a little more
AGAIN = 10  # seconds until the microphone is tried again
SURE, SURE_SHORT = 0.1, 0.2  # how sure the model has to be, and for names of one short syllable or so
SCORE = 2.0  # how much more likely a name is than other words


def spelled(name):
    """Letters the model knows, or nothing."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().upper()
    return " ".join("".join(c if c.isalpha() or c == "'" else " " for c in plain).split())


class Spotter:
    """Finds names in sound."""

    def __init__(self, home):
        import sentencepiece

        self.folder = models.folder_of(home, "names")
        self.letters = sentencepiece.SentencePieceProcessor(str(self.folder / "bpe.model"))
        self.model, self.known, self.ears = None, {}, []

    def wait_for(self, names):
        import sherpa_onnx

        self.known, lines = {}, []
        for name in names:
            plain = spelled(name)
            if plain:
                key = f"N{len(self.known)}"
                self.known[key] = name
                sure = SURE_SHORT if len(plain) < 6 else SURE
                lines.append(f"{' '.join(self.letters.encode(plain, out_type=str))} :{SCORE} #{sure} @{key}")
        self.model = None
        if lines:
            words = self.folder / "names.txt"
            words.write_text("\n".join(lines) + "\n", encoding="utf-8")
            parts = {part: str(self.folder / f"{part}-epoch-12-avg-2-chunk-16-left-64{small}.onnx") for part, small in (("encoder", ".int8"), ("decoder", ""), ("joiner", ".int8"))}
            self.model = sherpa_onnx.KeywordSpotter(tokens=str(self.folder / "tokens.txt"), keywords_file=str(words), num_threads=1, **parts)
        self.forget()

    def forget(self):
        self.ears = [Attention(self.model, None), Attention(self.model, 25)] if self.model else []

    def __call__(self, block):
        """(name, for how many seconds it was spoken), or None."""
        for ear in self.ears:
            found = ear(block)
            if found:
                self.forget()
                name = self.known.get(found[0])
                return name and (name, found[1])
        return None


class Attention:
    """The model listening in one way. It misses names after some talk, and others when it has only just begun to
    listen; so one goes on and on, and another begins afresh in every quiet moment. Together they miss fewest."""

    LEAD = RATE  # sound from before the quiet moment that it is given to begin with

    def __init__(self, model, fresh_after):
        self.model, self.fresh_after = model, fresh_after  # blocks of quiet
        self.before, self.quiet, self.loud = collections.deque(maxlen=self.LEAD // BLOCK), 0, 0.0
        self.stream = model.create_stream()

    def __call__(self, block):
        level = float(np.sqrt((block ** 2).mean()))
        self.loud = max(level, self.loud * 0.995)  # half of it after four seconds
        self.before.append(block)
        self.stream.accept_waveform(RATE, block)
        while self.model.is_ready(self.stream):
            self.model.decode_stream(self.stream)
            found = self.model.keyword_spotter.get_result(self.stream)
            if found.keyword:
                return found.keyword.strip(), found.timestamps[-1] - found.timestamps[0]
        self.quiet = self.quiet + 1 if level < 0.3 * self.loud else 0
        if self.quiet == self.fresh_after:
            self.stream = self.model.create_stream()
            self.stream.accept_waveform(RATE, np.concatenate(self.before))
        return None


class Waiting:
    def __init__(self, spotter, orders, tell):
        self.spotter, self.orders, self.tell = spotter, orders, tell
        self.kept = collections.deque(maxlen=round(KEPT * RATE / BLOCK))
        self.is_muted = self.is_passing = self.has_ended = False

    def obey(self):
        while not self.orders.empty():
            order = self.orders.get()
            do = order["do"] if order else "end"
            if do == "end":
                self.has_ended = True
            elif do == "names":
                self.spotter.wait_for(order["names"])
            elif do == "mute":
                self.is_muted = order["is"]
                self.spotter.forget()
            elif do == "enough":
                self.is_passing = False
                self.kept.clear()
                self.spotter.forget()

    def hear(self, block):
        if self.is_passing:
            self.pass_on([block])
            return
        self.kept.append(block)
        found = None if self.is_muted else self.spotter(block)
        if found:
            name, seconds = found
            sound = list(self.kept)[-round((seconds + LATE) * RATE / BLOCK):]
            self.kept.clear()
            self.is_passing = True
            self.tell(did="called", name=name)
            self.pass_on(sound)

    def pass_on(self, blocks):
        sound = (np.clip(np.concatenate(blocks), -1, 1) * 32767).astype("<i2").tobytes()
        self.tell(did="sound", data=base64.b64encode(sound).decode())

    def run(self):
        while not self.has_ended:
            try:
                with (Recording if "SPOKEN_REPLIES_MICROPHONE" in os.environ else Microphone)() as microphone:
                    silent = 0.0
                    while not self.has_ended:
                        self.obey()
                        try:
                            self.hear(microphone.blocks.get(timeout=0.5))
                            silent = 0.0
                        except queue.Empty:
                            silent += 0.5
                            if silent > AGAIN:  # unplugged, or the computer slept
                                raise OSError("the microphone went silent") from None
            except Exception as error:
                self.is_passing = False
                self.tell(did="failed", message=f"{type(error).__name__}: {error}"[:300])
                until = time.monotonic() + AGAIN
                while time.monotonic() < until and not self.has_ended:
                    self.obey()
                    time.sleep(0.2)


def main():
    orders = queue.Queue()

    def read():
        for line in sys.stdin.buffer:
            orders.put(json.loads(line))
        orders.put(None)

    threading.Thread(target=read, daemon=True).start()
    Waiting(Spotter(Path(sys.argv[1])), orders, lambda **what: print(json.dumps(what), flush=True)).run()
    os._exit(0)


if __name__ == "__main__":
    main()
