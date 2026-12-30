"""Plays sound: two sessions through the relay and the host, the way Claude Code runs them, and how long it all takes.

    python tests/check_sound.py <speech folder>

Uses the host that runs, or starts one.
"""
import json
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

RELAY = Path(__file__).resolve().parent.parent / "claude" / "connect.py"


class Session:
    def __init__(self, name, **settings):
        self.name, self.events = name, queue.Queue()
        self.relay = subprocess.Popen([sys.executable, str(RELAY), sys.argv[1]], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        threading.Thread(target=self.read, daemon=True).start()
        self.send("open", avatar="none", **settings)

    def read(self):
        for line in self.relay.stdout:
            self.events.put((time.perf_counter(), json.loads(line)))

    def send(self, cmd, **more):
        self.relay.stdin.write(json.dumps({"cmd": cmd, "session": self.name, **more}).encode() + b"\n")
        self.relay.stdin.flush()
        return time.perf_counter()

    def wait(self, ev, **more):
        while True:
            at, event = self.events.get(timeout=30)
            if event["ev"] == "error":
                raise SystemExit(f"FAIL {event}")
            if event["ev"] == ev and all(event.get(k) == v for k, v in more.items()):
                return at


def ok(name, good, detail=""):
    print("PASS" if good else "FAIL", name, detail)


began = time.perf_counter()
a = Session("check-a", voice="af_heart")
print(f"ready after {a.wait('opened') - began:.2f} s")
b = Session("check-b", voice="bleep")
b.wait("opened")
asked = a.send("say", id=1, text="Hello, this is the first session.")
ok("a human voice speaks", True, f"after {(a.wait('speaking') - asked) * 1000:.0f} ms, the model included")
asked_b = b.send("say", id=2, text="May I speak now?")
time.sleep(0.6)
a.send("say", id=3, text="And this is its second sentence.")
ended, began_b = a.wait("done", id=3), b.wait("speaking")
ok("a session finishes first", began_b >= ended, f"the other waited {began_b - asked_b:.1f} s")
b.wait("done", id=2, how="spoken")
time.sleep(1.3)
asked = b.send("say", id=4, text="Beep, and I am quick.")
ok("mumbling is quick", (took := b.wait("speaking") - asked) < 0.5, f"{took * 1000:.0f} ms")
b.wait("done", id=4)
a.send("say", id=5, text="This is a much longer sentence that I am going to interrupt. " * 4)
a.wait("speaking")
time.sleep(0.8)
asked = a.send("stop")
ok("stop is quick", (took := a.wait("done", id=5, how="stopped") - asked) < 0.4, f"{took * 1000:.0f} ms")
for session in (a, b):
    session.send("close")
    session.relay.stdin.close()
    ok("the relay ends with its input", session.relay.wait(5) == 0)
