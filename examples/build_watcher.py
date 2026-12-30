"""An avatar that works while a command runs, and says how it went. Python's standard library is enough.

    python build_watcher.py npm run build
"""
import http.client
import json
import subprocess
import sys
import threading

HOST, PORT = "127.0.0.1", 47800


class Avatar:
    def __init__(self, client, session, **wishes):
        # This answer never ends while we are connected: every line of it is an event.
        link = http.client.HTTPConnection(HOST, PORT)
        link.request("POST", "/v1/connect", json.dumps({"protocol": 1, "client": client}), {"Content-Type": "application/json"})
        self.events = link.getresponse()
        welcome = json.loads(self.events.readline())
        if self.events.status != 200:
            raise RuntimeError(welcome["error"])
        self.connection, self.is_done = welcome["connection"], threading.Event()
        threading.Thread(target=self.listen, daemon=True).start()
        self.send("open", session=session, **wishes)

    def listen(self):
        for line in self.events:
            event = json.loads(line) if line.strip() else {}  # an empty line only says that the host is still there
            if event.get("ev") == "clicked":
                print("(You clicked the avatar.)")
            if event.get("ev") == "done":
                self.is_done.set()

    def send(self, cmd, **more):
        link = http.client.HTTPConnection(HOST, PORT, timeout=10)
        link.request("POST", "/v1/messages", json.dumps({"cmd": cmd, **more}), {
            "Content-Type": "application/json", "Authorization": f"Bearer {self.connection}",
        })
        for error in json.loads(link.getresponse().read()).get("errors", []):
            print("Refused:", error["message"])

    def say(self, text, mood):
        """Returns when it has been said."""
        self.is_done.clear()
        self.send("say", text=text, mood=mood)
        self.is_done.wait(60)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    owl = Avatar("build watcher", "main", avatar="owl", label="Build")
    owl.send("state", doing="working")
    failed = subprocess.run(" ".join(sys.argv[1:]), shell=True).returncode
    owl.send("state", doing="failed" if failed else "idle")
    owl.say("I regret to say that the build has failed." if failed else "The build has passed.", "sorry" if failed else "proud")
    owl.send("close")
