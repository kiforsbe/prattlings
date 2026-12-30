"""A program that the host starts for itself, and talks to in JSON lines through its input and output."""
import json
import queue
import subprocess
import sys
import threading
from pathlib import Path


class Helper:
    def __init__(self, script, home, hear):
        self.script, self.home, self.hear = Path(__file__).with_name(script), home, hear
        self.process, self.lines = None, None
        self.lock = threading.RLock()

    @property
    def runs(self):
        return self.process is not None and self.process.poll() is None

    def send(self, message):
        with self.lock:
            if self.runs:
                self.lines.put(message)

    def start(self, *options):
        with self.lock:
            self.process = subprocess.Popen(
                [sys.executable, str(self.script), str(self.home), *options],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self.lines = queue.Queue()
            threading.Thread(target=self._write, args=(self.process, self.lines), daemon=True).start()
            threading.Thread(target=self._read, args=(self.process,), daemon=True).start()

    def end(self):
        """Closes its input, so that it ends by itself."""
        with self.lock:
            if self.process:
                self.lines.put(None)
            self.process = None

    def ended(self, process):
        """It has gone, whoever wanted that."""

    def _write(self, process, lines):
        """In a thread of its own, so that a program that hangs holds up nobody."""
        try:
            while (message := lines.get()) is not None:
                process.stdin.write(json.dumps(message).encode() + b"\n")
                process.stdin.flush()
            process.stdin.close()
        except OSError:
            pass

    def _read(self, process):
        for line in process.stdout:
            try:
                self.hear(json.loads(line))
            except ValueError:
                pass
        process.wait()
        self.ended(process)
