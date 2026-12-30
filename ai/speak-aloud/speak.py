"""Says something through the Spoken replies host. Needs Python 3.9 or later, and no packages.

    python speak.py --client Codex --avatar robot --mood proud "The tests pass."
"""
import argparse
import http.client
import json
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home() / ".claude-speech"
START_SECONDS = 10


def start(home, script=None):
    """Starts the host, which has left behind where it is unless `script` says so. Returns whether there is one."""
    try:
        script = Path(script or (home / "host-path.txt").read_text(encoding="utf-8").strip())
    except OSError:
        return False
    python = next((path for path in (home / "venv/Scripts/python.exe", home / "venv/bin/python") if path.exists()), script and sys.executable)
    if not python or not script.exists():
        return False
    subprocess.run([str(python), str(script), str(home), "--start"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=False)
    return True


def say(words, home=HOME, script=None):
    """(whether it will be said, "waiting" or how it ended or why not). `words` is as for POST /v1/say."""
    began, has_started = time.monotonic(), False
    while time.monotonic() - began < START_SECONDS:
        try:
            port = json.loads((home / "host.json").read_text(encoding="utf-8"))["port"]
            link = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
            link.request("POST", "/v1/say", json.dumps(words), {"Content-Type": "application/json"})
            answer = link.getresponse()
            found = json.loads(answer.read())
            return answer.status == 200, str(found.get("how") or found.get("error"))
        except TimeoutError:
            return False, "the host does not answer"
        except (OSError, ValueError, KeyError, http.client.HTTPException):
            pass  # it does not run, or is just starting
        if not has_started:
            if not start(home, script):
                break
            has_started = True
        time.sleep(0.2)
    return False, "the host does not run and could not be started"


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("text", help="what to say")
    options.add_argument("--client", required=True, help="who you are")
    for name in ("avatar", "mood", "session"):
        options.add_argument(f"--{name}")
    options.add_argument("--wait", action="store_true", help="return only when it has been said")
    options.add_argument("--folder", type=Path, default=HOME, help="the speech folder")
    given = vars(options.parse_args())
    home = given.pop("folder")
    is_said, how = say({name: value for name, value in given.items() if value is not None}, home)
    print(how if is_said else f"Not said: {how}")
    sys.exit(0 if is_said else 1)


if __name__ == "__main__":
    main()
