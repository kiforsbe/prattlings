"""Connects one Claude Code session to the host. A plugin can start a program, but not hold a connection itself.

    python connect.py <speech folder>

Passes JSON lines from stdin to the host and its events to stdout; starts the host when there is none, and opens
the sessions again when it was replaced. {"cmd": "log", "text": "..."} goes to speech.log. Ends with stdin.
"""
import http.client
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

SHARED = Path(__file__).resolve().parent.parent / "host"
sys.path.insert(0, str(SHARED))
from alone import log, start_alone  # noqa: E402

HOME = Path(sys.argv[1])
CLIENT = "Claude Code"
# As in host.py, but read, not imported: that would load everything the host needs.
BUILD = int(re.search(r"^BUILD = (\d+)", (SHARED / "host.py").read_text(encoding="utf-8"), re.M)[1])
START_SECONDS, TAKEN_SECONDS = 20, 6


class Relay:
    def __init__(self):
        self.lock = threading.RLock()  # one thing at a time goes to the host
        self.out = threading.Lock()
        self.port = self.connection = None
        self.open = {}  # by session: what opened it, and its state, for a host that knows nothing of it

    def emit(self, line):
        with self.out:
            try:
                sys.stdout.write(line + "\n")
                sys.stdout.flush()
            except (OSError, ValueError):
                os._exit(0)

    def ask(self, port, path, content, timeout, **headers):
        """The answer, which can still be going on."""
        link = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
        link.connect()
        socket = link.sock
        link.request("POST", path, json.dumps(content), {"Content-Type": "application/json", **headers})
        answer = link.getresponse()
        answer.socket = socket
        return answer

    def connect(self):
        """Finds the host, or starts it; then opens the sessions that were open before."""
        began = started = time.monotonic()
        is_first = True
        while time.monotonic() - began < START_SECONDS:
            try:
                where = json.loads((HOME / "host.json").read_text(encoding="utf-8"))
                hello = {"cmd": "hello", "protocol": 1, "client": CLIENT, "build": BUILD, "panel": where["panel"]}
                stream = self.ask(where["port"], "/v1/connect", hello, 5)
                if stream.status == 200:
                    welcome = json.loads(stream.readline())
                    stream.socket.settimeout(60)  # the host gives a sign of life more often than that
                    self.port, self.connection = where["port"], welcome["connection"]
                    threading.Thread(target=self.listen, args=(stream, self.connection), daemon=True).start()
                    for messages in list(self.open.values()):
                        self.post(messages)
                    return
            except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
                pass
            if is_first or time.monotonic() - started > 3:  # a second one leaves by itself when there is one
                start_alone((SHARED / "host.py"), HOME)
                is_first, started = False, time.monotonic()
            time.sleep(0.1)
        raise ConnectionError("the host does not answer")

    def listen(self, stream, connection):
        try:
            for line in stream:
                if line.strip():
                    self.emit(line.decode().strip())
        except (OSError, ValueError, http.client.HTTPException):
            pass
        with self.lock:
            if self.connection != connection:
                return
            self.connection = None
            if self.open:  # the avatar is to come back, also when nothing is said
                self.guard(self.connect)

    def post(self, messages):
        """Raises OSError when the host is gone."""
        began = time.monotonic()
        while True:
            answer = self.ask(self.port, "/v1/messages", messages, 10, Authorization=f"Bearer {self.connection}")
            if answer.status != 200:
                raise ConnectionError(f"status {answer.status}")
            errors = json.loads(answer.read())["errors"]
            # After a reload the host may not have noticed yet that the relay before this one has gone.
            if any(error["code"] == "taken" for error in errors) and time.monotonic() - began < TAKEN_SECONDS:
                time.sleep(0.2)
                continue
            for error in errors:
                self.emit(json.dumps({"ev": "error", **error}))
            return

    def send(self, message):
        command, session = message.get("cmd"), message.get("session")
        with self.lock:
            if command == "open":
                self.open[session] = [message, *self.open.get(session, [])[1:]]
            elif command == "state" and session in self.open:
                self.open[session] = [self.open[session][0], message]
            elif command == "close":
                self.open.pop(session, None)
                if not self.connection:
                    return
            for is_retry in (False, True):
                try:
                    if not self.connection:
                        self.connect()
                        if command in ("open", "state"):
                            return  # that was sent along
                    return self.post([message])
                except (OSError, ValueError, http.client.HTTPException):
                    self.connection = None
                    if is_retry or command == "close":
                        raise

    def guard(self, work, *given):
        """The plugin starts a new relay when this one ends, the next time there is something to say."""
        try:
            work(*given)
        except Exception as error:
            log(HOME, f"relay: {type(error).__name__}: {error}")
            self.emit(json.dumps({"ev": "error", "message": f"{type(error).__name__}: {error}"[:300]}))
            os._exit(1)


def main():
    relay = Relay()
    for line in sys.stdin.buffer:
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if message.get("cmd") == "log":
            log(HOME, str(message.get("text", "")))
        else:
            relay.guard(relay.send, message)
    os._exit(0)


if __name__ == "__main__":
    main()
