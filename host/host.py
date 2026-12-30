"""Speaks for every program that connects: one voice model, one queue, and a session for each avatar.

    python host.py <speech folder>            serves, until nobody has been connected for a while
    python host.py <speech folder> --start    starts that as a program of its own, and returns

Clients connect through web.py. What they can say is in Host.receive(); docs/proposals/shared-host.md explains it.
"""
import json
import msvcrt
import os
import queue
import secrets
import sys
import threading
import time
from pathlib import Path

import looks
import voices
import web
from alone import log, start_alone
from sessions import CLAUDE, DOINGS, Session, checked
from speech import BLOCK_SECONDS, Maker, OneVoice, sentences
from stage import Stage
from turns import Turns

PROTOCOL = 1
BUILD = 1  # raise it when the host changes: a plugin with a newer one replaces the host that runs
IDLE_EXIT, MODEL_RESTS, GRACE = 300, 300, 10  # seconds
MOST_SESSIONS, MOST_IN_ALL, MOST_WAITING, LONGEST = 8, 64, 200, 20_000


class Refused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Client:
    def __init__(self, name):
        self.name, self.connection = name, secrets.token_urlsafe(24)
        self.events, self.sessions, self.is_done = queue.Queue(), {}, False

    def send(self, event, **more):
        self.events.put({"ev": event, **more})


class Said:
    """One "say", which may be several sentences."""

    def __init__(self, session, given, parts):
        self.session, self.id, self.parts, self.round = session, given.get("id"), len(parts), session.round
        self.mood = given.get("mood") if isinstance(given.get("mood"), str) else None
        self.kind = "thought" if given.get("kind") == "thought" else None
        self.has_begun = self.is_over = self.has_failed = False
        self.is_heard = True

    @property
    def is_wanted(self):
        return self.round == self.session.round

    def report(self, event, **more):
        client = self.session.connection
        if client:
            client.send(event, session=self.session.key, id=self.id, **more)

    def begin(self):
        if not self.has_begun:
            self.has_begun = True
            self.report("speaking")

    def part_done(self):
        self.parts -= 1
        if self.parts <= 0 or not self.is_wanted:
            self.end("stopped" if not self.is_wanted else "failed" if self.has_failed else "spoken" if self.is_heard else "read")

    def end(self, how):
        if not self.is_over:
            self.is_over = True
            self.report("done", how=how)


class Host:
    def __init__(self, home):
        self.home, self.lock = Path(home), threading.RLock()
        self.clients, self.sessions = {}, {}  # by connection; by the session's id
        self.turns, self.stage, self.maker = Turns(), Stage(), Maker(home)
        self.sounds = queue.Queue(maxsize=3)  # small, so that sound is made only a little ahead of what is heard
        self.warm_up = threading.Event()
        self.panel, self.last_needed, self.last_spoken = secrets.token_urlsafe(24), time.monotonic(), time.monotonic()
        self.is_retiring = False
        self.summoned = 0.0

    # --- clients

    def connect(self, given):
        """(client, None), or (None, why not)."""
        name = given.get("client") if isinstance(given, dict) else None
        if not isinstance(name, str) or not name.strip():
            return None, {"code": "hello", "error": 'start with {"cmd": "hello", "protocol": 1, "client": "your name"}'}
        if given.get("panel") == self.panel and isinstance(given.get("build"), int) and given["build"] > BUILD:
            self.is_retiring = True
        if self.is_retiring:
            return None, {"code": "retiring", "error": "a newer host takes over"}
        if given.get("protocol") != PROTOCOL:
            return None, {"code": "protocol", "error": f"this host speaks protocol {PROTOCOL}"}
        client = Client(name.strip()[:60])
        with self.lock:
            self.clients[client.connection] = client
        client.send("welcome", protocol=PROTOCOL, connection=client.connection, avatars=[
            {"id": look.id, "name": look.name} for look in looks.find_all(self.home).values()
        ])
        return client, None

    def client(self, connection):
        with self.lock:
            return self.clients.get(connection)

    def disconnect(self, client):
        """Its sessions wait a little for it to come back."""
        with self.lock:
            self.clients.pop(client.connection, None)
            for session in client.sessions.values():
                session.connection, session.missing_since = None, time.monotonic()
            self.last_needed = time.monotonic()

    # --- messages

    def receive(self, client, messages):
        """Does what they say, in order. Returns what was refused, and why."""
        errors = []
        for given in messages:
            command = given.get("cmd") if isinstance(given, dict) else None
            try:
                work = self.COMMANDS.get(command) if isinstance(command, str) else None
                if not work:
                    raise Refused("unknown", f"no such message: {str(command)[:40]}")
                with self.lock:
                    if command == "open":
                        self.open(client, given)
                    else:
                        work(self, self.session_of(client, given), given)
            except Refused as why:
                errors.append({"code": why.code, "message": str(why), "session": given.get("session") if isinstance(given, dict) else None})
            except Exception as error:  # a fault here must not end the connection
                log(self.home, f"host: {type(error).__name__}: {error}")
                errors.append({"code": "fault", "message": type(error).__name__, "session": None})
        return errors

    def session_of(self, client, given):
        key = given.get("session")
        if key is None and len(client.sessions) == 1:
            return next(iter(client.sessions.values()))
        session = client.sessions.get(key) if isinstance(key, str) else None
        if not session:
            raise Refused("closed", "open the session first")
        return session

    def open(self, client, given):
        key = given.get("session", "main")
        if not isinstance(key, str) or not 0 < len(key) <= 200:
            raise Refused("session", "a session needs a name")
        session = Session(self.home, client.name, key)
        session = self.sessions.get(session.id, session)
        if session.connection not in (None, client):
            raise Refused("taken", "this session is connected already")
        if session.id not in self.sessions:
            if len(client.sessions) >= MOST_SESSIONS or len(self.sessions) >= MOST_IN_ALL:
                raise Refused("full", "too many sessions")
        session.connection = client
        client.sessions[key] = self.sessions[session.id] = session
        session.suggested = checked(given)
        session.label = str(given.get("label") or (key if client.name == CLAUDE else client.name))[:60]
        session.is_quiet = given.get("quiet") is True
        voices.touch(self.home, session.id)
        self.settle(session)
        client.send("opened", **session.described())

    def settle(self, session, is_told=False):
        """After a change of settings: another avatar says hello, and the head hears of it."""
        if session.find_look():
            session.doing, session.since = "hello", time.time()
        session.tell()
        if session.look:
            self.summon()
        if is_told:
            session.connection.send("settings", **session.described())

    def state(self, session, given):
        doing = given.get("doing")
        if doing not in DOINGS:
            raise Refused("state", f"doing is one of {', '.join(DOINGS)}")
        session.doing, session.since = doing, time.time()
        session.find_look()
        session.tell()
        if session.look and doing != "idle":
            self.summon()
        if doing == "working" and not session.is_quiet and session.voice != voices.BLEEP and session.is_heard(None):
            self.warm_up.set()  # so that the voice is ready for the answer

    def say(self, session, given):
        text = given.get("text")
        if not isinstance(text, str) or not text.strip():
            raise Refused("text", "nothing to say")
        parts = sentences(text[:LONGEST])
        if self.turns.count(session.id) + len(parts) > MOST_WAITING:
            raise Refused("busy", "too much is waiting to be said")
        session.find_look()  # it can have been changed in the avatar's menu
        said = Said(session, given, parts)
        for part in parts:
            self.turns.add(session.id, (said, part))

    def remark(self, session, given):
        occasion = given.get("occasion")
        line = session.look.line(occasion, session.lately) if session.look and isinstance(occasion, str) else None
        if line:
            session.lately = [*session.lately, line["say"]][-5:]
            self.say(session, {"text": line["say"], "mood": line.get("mood"), "id": given.get("id")})

    def stop(self, session, _=None):
        session.round += 1
        for said, _ in self.turns.drop(session.id):
            said.end("stopped")

    def choose(self, session, given):
        if given.get("scope", "session") != "session":
            raise Refused("scope", "only this session's settings can be changed here")
        session.choose(given)
        self.settle(session, is_told=True)

    def reset(self, session, _):
        session.reset()
        self.settle(session, is_told=True)

    def close(self, session, _=None):
        self.stop(session)
        session.leave()
        self.sessions.pop(session.id, None)
        if session.connection:
            session.connection.sessions.pop(session.key, None)

    COMMANDS = {
        "open": open, "state": state, "say": say, "remark": remark, "stop": stop, "choose": choose, "reset": reset, "close": close,
    }

    # --- the avatars' program

    def summon(self):
        """Starts it. When it runs already, or the person has hidden the avatars, nothing happens."""
        if time.monotonic() - self.summoned > 2:
            self.summoned = time.monotonic()
            start_alone(Path(__file__).with_name("avatar.py"), self.home)

    # --- speech

    def make(self):
        while True:
            if self.warm_up.is_set():
                self.warm_up.clear()
                self.last_spoken = time.monotonic()
                try:
                    self.maker.warm("af_heart")
                except Exception as error:
                    log(self.home, f"host: voice model: {type(error).__name__}: {error}")
            following = self.turns.next(time.monotonic())
            if not following:
                if self.maker.kokoro and time.monotonic() - self.last_spoken > MODEL_RESTS:
                    self.maker.rest()
                self.warm_up.wait(0.03)
                continue
            session_id, (said, text) = following
            session, sound = said.session, None
            try:
                if said.is_wanted:
                    own = session.look.bleep if session.look else {}
                    said.is_heard = session.is_heard(said.kind)
                    sound = self.maker.make(text, session.voice, session.speed, own, said.is_heard)
            except Exception as error:  # one bad sentence must not end the voice
                said.has_failed = True
                log(self.home, f"host: {type(error).__name__}: {error}"[:300])
            # Also without a sound, so that everything ends in the order it began.
            self.sounds.put((said, text, session.look, sound))

    def play(self):
        import sounddevice as sd

        one_voice = OneVoice(self.home / "speaking.lock")  # heads that are poked speak by themselves, for now
        stream, stream_rate, clicks = None, 0, self.stage.clicks

        def silence(abort):
            nonlocal stream
            if stream is not None:
                old, stream = stream, None
                self.stage.clear()
                try:
                    old.abort() if abort else old.stop()
                finally:
                    old.close()

        while True:
            try:
                said, text, look, sound = self.sounds.get(timeout=0.05)
            except queue.Empty:
                if self.turns.under_way == 0:
                    silence(abort=False)
                    if not self.turns.is_held(time.monotonic()):
                        one_voice.release()
                continue
            try:
                wanted = lambda: said.is_wanted
                if sound and wanted() and one_voice.acquire(wanted):
                    samples, rate, letters, mouth = sound
                    if stream is None or stream_rate != rate:
                        silence(abort=False)
                        stream = sd.OutputStream(samplerate=rate, channels=1, dtype="float32", latency="low")
                        stream.start()
                        stream_rate, clicks = rate, self.stage.clicks
                    said.begin()
                    self.stage.show(
                        text, letters, mouth, stream.latency,
                        mood=said.mood, kind=said.kind, session=said.session.id, avatar=look.folder if look else None,
                    )
                    size = int(rate * BLOCK_SECONDS)
                    for start in range(0, len(samples), size):
                        if self.stage.clicks != clicks:  # the avatar was clicked: enough
                            clicks = self.stage.clicks
                            with self.lock:
                                self.stop(said.session)
                            said.report("clicked")
                        if not wanted():
                            silence(abort=True)
                            break
                        stream.write(samples[start:start + size].astype("float32").reshape(-1, 1))
            except Exception as error:  # an unplugged headset, say: try afresh next time
                said.has_failed = True
                log(self.home, f"host: {type(error).__name__}: {error}"[:300])
                try:
                    silence(abort=True)
                except Exception:
                    pass
            finally:
                said.part_done()
                self.last_spoken = time.monotonic()
                self.turns.done(self.last_spoken)

    # --- life

    def live(self):
        """Lets sessions go whose client did not come back. False when the host has nothing left to do."""
        now = time.monotonic()
        with self.lock:
            for session in [s for s in self.sessions.values() if not s.connection and now - s.missing_since > GRACE]:
                self.close(session)
            if self.is_retiring:
                return self.turns.under_way > 0
            if self.clients or self.sessions or self.turns.is_held(now):
                self.last_needed = now
            return now - self.last_needed < IDLE_EXIT


def main():
    home = Path(sys.argv[1])
    if "--start" in sys.argv:
        return start_alone(__file__, home)
    lock = open(home / "host.lock", "a+b")
    try:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        return  # there is one already
    voices.forget_old(home)
    host = Host(home)
    service = web.open_service(host)
    where = home / "host.json"

    def guarded(work):
        def run():
            try:
                work()
            except BaseException as error:  # without it the host is of no use: clients start another
                log(home, f"host ended: {type(error).__name__}: {error}")
                where.unlink(missing_ok=True)
                os._exit(1)
        return run

    for work in (host.make, host.play, service.serve_forever):
        threading.Thread(target=guarded(work), daemon=True).start()
    where.write_text(json.dumps({"protocol": PROTOCOL, "build": BUILD, "port": service.server_port, "pid": os.getpid(), "panel": host.panel}))
    log(home, f"host started on port {service.server_port}")
    while host.live():
        time.sleep(0.5)
    where.unlink(missing_ok=True)
    log(home, "host ended")
    os._exit(0)


if __name__ == "__main__":
    main()
