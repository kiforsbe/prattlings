"""Starting the host so that it goes on by itself, and the log that all share. Loads nothing heavy."""
import subprocess
import sys
import time
from pathlib import Path


def start_alone(script, home):
    """Starts a program that goes on when the one that started it has ended."""
    command = [sys.executable, str(script), str(home)]
    quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True}
    # A hidden console, not none at all: the pythonw.exe of uv starts python.exe, which would open its own.
    alone = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        subprocess.Popen(command, creationflags=alone | subprocess.CREATE_BREAKAWAY_FROM_JOB, **quiet)
    except OSError:  # not allowed to leave the job of the app that started us
        subprocess.Popen(command, creationflags=alone, **quiet)


def log(home, text):
    """Timings and faults only, never what is said; starts over at 200 KB."""
    path = Path(home) / "speech.log"
    try:
        big = path.exists() and path.stat().st_size > 200_000
        with open(path, "w" if big else "a", encoding="utf8") as file:
            file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    except OSError:
        pass
