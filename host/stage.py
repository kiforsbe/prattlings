"""What is being said right now, shared between the speech programs and the avatar.

It lives in memory only, so nothing that was said is ever written to disk.
"""
import json
import mmap
import os
import struct
import time

SIZE = 65536
HEAD = struct.Struct("<III")  # changes (odd while writing), length, how often the avatar was clicked


class Stage:
    def __init__(self, name=None):
        name = name or os.environ.get("SPOKEN_REPLIES_STAGE", "SpokenRepliesStage")  # another one is for tests
        self.memory = mmap.mmap(-1, SIZE, tagname=name)

    def show(self, text, letters, mouth, delay=0.0, mood=None, avatar=None, kind=None, session=None):
        """A sentence begins: its letters and mouth movements, in seconds from now + delay."""
        self._write({
            "text": text[:2000], "mood": mood, "avatar": avatar, "kind": kind, "session": session, "at": time.time() + delay,
            "letters": [round(at, 3) for at in letters[:2000]],
            "mouth": [[round(a, 3), round(b, 3)] for a, b in mouth[:2000]],
        })

    def clear(self):
        self._write(None)

    def _write(self, content):
        data = json.dumps(content).encode()
        if len(data) > SIZE - HEAD.size:
            data = b"null"
        changes, _, clicks = HEAD.unpack_from(self.memory)
        changes |= 1
        self.memory[0:4] = struct.pack("<I", changes & 0xFFFFFFFF)
        self.memory[HEAD.size:HEAD.size + len(data)] = data
        self.memory[4:8] = struct.pack("<I", len(data))
        self.memory[0:4] = struct.pack("<I", (changes + 1) & 0xFFFFFFFF)

    def read(self, seen):
        """(changes, content) when there is something newer than `seen`, else None."""
        changes, length, _ = HEAD.unpack_from(self.memory)
        if changes == seen or changes & 1:
            return None
        data = bytes(self.memory[HEAD.size:HEAD.size + length])
        if HEAD.unpack_from(self.memory)[0] != changes:
            return None  # it changed meanwhile; the next look gets it
        try:
            return changes, json.loads(data) if data else None
        except ValueError:
            return None

    @property
    def clicks(self):
        return HEAD.unpack_from(self.memory)[2]

    def click(self):
        self.memory[8:12] = struct.pack("<I", (self.clicks + 1) & 0xFFFFFFFF)
