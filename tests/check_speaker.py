"""Drives speaker.py the way the mod will, and times it. Plays sound."""
import json, queue, subprocess, sys, threading, time

PY, SCRIPT, HOME = sys.argv[1:4]


class Child:
    def __init__(self, idle="300"):
        self.t0 = time.perf_counter()
        self.p = subprocess.Popen([PY, SCRIPT, HOME, idle], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.q = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        self.send(cmd="warm", voice="af_heart")

    def _read(self):
        for line in self.p.stdout:
            self.q.put((time.perf_counter(), json.loads(line)))

    def send(self, **m):
        self.p.stdin.write((json.dumps(m) + "\n").encode()); self.p.stdin.flush()
        return time.perf_counter()

    def wait(self, ev, timeout=25):
        end = time.perf_counter() + timeout
        while True:
            t, m = self.q.get(timeout=max(0.01, end - time.perf_counter()))
            if m["ev"] == "error":
                raise SystemExit(f"FAIL error event: {m}")
            if m["ev"] == ev:
                return t


def ok(name, good, detail=""):
    print(("PASS " if good else "FAIL ") + name, detail)


a = Child()
ready = a.wait("ready"); print(f"start to ready: {ready - a.t0:.2f}s")
s = a.send(cmd="say", text="Hello, this is a quick test.", voice="af_heart")
t = a.wait("speaking"); ok("speaks", True, f"first sound opened after {(t - s) * 1000:.0f} ms")
ok("goes idle after speaking", a.wait("idle") > t)
a.send(cmd="say", text="This is a much longer sentence that I am going to interrupt. " * 4, voice="bf_emma")
a.wait("speaking"); time.sleep(0.8)
s = a.send(cmd="stop"); t = a.wait("idle"); ok("stop is quick", t - s < 0.4, f"{(t - s) * 1000:.0f} ms")
s = a.send(cmd="say", text="Speaking again.", voice="af_heart"); t = a.wait("speaking"); ok("speaks after a stop", True, f"{(t - s) * 1000:.0f} ms"); a.wait("idle")

s = a.send(cmd="say", text="And this is how I bleep. Do you like it?", voice="bleep"); t = a.wait("speaking"); ok("bleeps", True, f"{(t - s) * 1000:.0f} ms"); a.wait("idle")

b = Child(); b.wait("ready")
a.send(cmd="say", text="The first session is talking now.", voice="af_heart"); a.wait("speaking")
b.send(cmd="say", text="And the second one waited.", voice="bm_george")
bt = b.wait("speaking"); at = a.wait("idle")
ok("two sessions take turns", bt >= at - 0.15, f"gap {(bt - at) * 1000:.0f} ms"); b.wait("idle")

a.send(cmd="say", text="This is my first sentence.", voice="bleep"); a.wait("speaking")
b.send(cmd="say", text="May I speak now?", voice="bleep")
a.wait("idle"); time.sleep(0.6)
a.send(cmd="say", text="And my second one, a little later.", voice="bleep"); a.wait("speaking")
at = a.wait("idle"); bt = b.wait("speaking")
ok("a session finishes its whole answer first", bt > at, f"waited {bt - at:.1f} s more"); b.wait("idle")
for c, n in ((a, "a"), (b, "b")):
    c.p.stdin.close()
    try: ok(f"exits when input closes ({n})", c.p.wait(5) == 0)
    except subprocess.TimeoutExpired: ok(f"exits when input closes ({n})", False); c.p.kill()
c = Child("2"); c.wait("ready")
try: ok("exits when idle", c.p.wait(8) == 0)
except subprocess.TimeoutExpired: ok("exits when idle", False); c.p.kill()
