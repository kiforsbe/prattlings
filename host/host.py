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
import web
from alone import log, start_alone
from calling import Calling
from choices import Choices, checked
from listening import Listening
from screen import YOU, Screen
from banter import AT_WORK, KIND, TURN, Banter
from sessions import CLAUDE, DOINGS, PLAIN, SUGGESTIONS, Session
from speech import BLOCK_SECONDS, Maker, sentences
from turns import Turns
from voices import BLEEP

PROTOCOL = 1
BUILD = 22  # raise it when the host changes: a plugin with a newer one replaces the host that runs
IDLE_EXIT, MODEL_RESTS, GRACE = 300, 300, 10  # seconds
MOST_SESSIONS, MOST_IN_ALL, MOST_WAITING, LONGEST = 8, 64, 200, 20_000


class Refused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Client:
    def __init__(self, name, is_panel=False):
        self.name, self.is_panel, self.connection = name, is_panel, secrets.token_urlsafe(24)
        self.events, self.sessions, self.is_done = queue.Queue(), {}, False

    def send(self, event, **more):
        self.events.put({"ev": event, **more})


class Said:
    """One "say", which may be several sentences; or with kind "poke" or "banter" a line of the avatar's own, that no client hears of."""

    def __init__(self, session, given, parts, rounds=None):
        self.session, self.id, self.parts = session, given.get("id"), len(parts)
        self.rounds = rounds or (session.asides if given.get("kind") == "poke" else session)
        self.round = self.rounds.round
        self.mood = given.get("mood") if isinstance(given.get("mood"), str) else None
        self.kind = given.get("kind")
        self.is_shown_only = given.get("quietly") is True
        self.has_begun = self.has_failed = False
        self.over, self.how = threading.Event(), None
        self.is_heard = True

    @property
    def is_wanted(self):
        return self.round == self.rounds.round

    def report(self, event, **more):
        client = self.session.connection
        if client and self.kind not in ("poke", KIND):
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
        if not self.how:
            self.how = how
            self.over.set()
            self.report("done", how=how)


class Host:
    def __init__(self, home):
        self.home, self.lock = Path(home), threading.RLock()
        self.clients, self.sessions = {}, {}  # by connection; by the session's id
        self.passing = {}  # by name: clients that only say something, and how many of their sentences are not over yet
        self.choices, self.turns, self.maker = Choices(home), Turns(), Maker(home)
        self.screen, self.heard = Screen(home, self.hear), None  # who is being heard just now
        self.listening, self.calling, self.banter = Listening(self), Calling(self), Banter(self)
        self.sounds = queue.Queue(maxsize=3)  # small, so that sound is made only a little ahead of what is heard
        self.warm_up = threading.Event()
        self.panel, self.last_needed, self.last_spoken = secrets.token_urlsafe(24), time.monotonic(), time.monotonic()
        self.is_retiring = False
        self.you = self.you_shown = None  # the avatar that stands for the person, and what avatar.py knows of him

    # --- clients

    def connect(self, given):
        """(client, None), or (None, why not)."""
        name = given.get("client") if isinstance(given, dict) else None
        if not isinstance(name, str) or not name.strip():
            return None, {"code": "hello", "error": 'start with {"cmd": "hello", "protocol": 1, "client": "your name"}'}
        is_panel = given.get("panel") == self.panel
        if is_panel and isinstance(given.get("build"), int) and given["build"] > BUILD:
            self.is_retiring = True
        if self.is_retiring:
            return None, {"code": "retiring", "error": "a newer host takes over"}
        if given.get("protocol") != PROTOCOL:
            return None, {"code": "protocol", "error": f"this host speaks protocol {PROTOCOL}"}
        if given.get("panel") and not is_panel:  # read before this host wrote its own: it is to look again
            return None, {"code": "panel", "error": "that key is not of this host: read host.json again"}
        client = Client(name.strip()[:60], is_panel)
        with self.lock:
            self.clients[client.connection] = client
        client.send("welcome", protocol=PROTOCOL, connection=client.connection, avatars=[
            {"id": look.id, "name": look.name, "styles": look.styles} for look in looks.find_all(self.home).values() if not look.is_person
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

    def say_once(self, given):
        """All in one: opens the session, speaks and disconnects. (how it ended, None), or (None, why not)."""
        given = given if isinstance(given, dict) else {}
        name = given.get("client") if isinstance(given.get("client"), str) else None
        with self.lock:
            client, count = self.passing.get(name, (None, 0))
            if not client:
                client, refused = self.connect({"protocol": PROTOCOL, "client": name})
                if refused:
                    return None, {**refused, "error": '"client" and "text" are needed'} if refused["code"] == "hello" else refused
            try:
                self.open(client, given)
                said = self.say(self.session_of(client, {"session": given.get("session", "main")}), given)
            except Refused as why:
                if not count:
                    self.disconnect(client)
                return None, {"code": why.code, "error": str(why)}
            self.passing[name] = client, count + 1

        def finish():
            said.over.wait()
            with self.lock:
                client, count = self.passing.pop(name)
                if count > 1:
                    self.passing[name] = client, count - 1
                else:
                    self.disconnect(client)  # the avatar stays a little, in case there is more

        if given.get("wait") is False:
            threading.Thread(target=finish, daemon=True).start()
            return "waiting", None
        finish()
        return said.how, None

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
                known = given if isinstance(given, dict) else {}
                errors.append({"code": why.code, "message": str(why), "session": known.get("session"), "id": known.get("id")})
            except Exception as error:  # a fault here must not end the connection
                log(self.home, f"host: {type(error).__name__}: {error}")
                errors.append({"code": "fault", "message": type(error).__name__, "session": None, "id": given.get("id")})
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
        session = Session(self.home, self.choices, client.name, key)
        session = self.sessions.get(session.id, session)
        if session.connection not in (None, client):
            raise Refused("taken", "this session is connected already")
        if session.id not in self.sessions:
            if len(client.sessions) >= MOST_SESSIONS or len(self.sessions) >= MOST_IN_ALL:
                raise Refused("full", "too many sessions")
        session.connection = client
        client.sessions[key] = self.sessions[session.id] = session
        session.suggested = checked(given, *SUGGESTIONS)
        session.label = str(given.get("label") or (key if client.name == CLAUDE else client.name))[:60]
        session.is_quiet, session.listens = given.get("quiet") is True, given.get("listens") is True
        wait = given.get("confirm")
        session.confirms = min(10, max(0, wait)) if isinstance(wait, (int, float)) else 0
        self.choices.touch(session.id)
        self.settle(session, is_told=False)
        client.send("opened", **session.described())
        if client.is_panel:
            client.send("listener", **self.listening.status())

    def settle(self, session, id=None, is_told=True):
        """After a change of settings: another avatar says hello, and the head and the client hear of it."""
        if session.find_look():
            session.doing, session.since = "hello", time.time()
        self.find_you()
        self.tell(session)
        if is_told and session.connection:
            session.connection.send("settings", id=id, **session.described())

    def tell(self, session):
        """What goes on, to his head on the desktop."""
        state = None if self.choices.are_hidden else session.state()
        self.screen.update(session.id, state and {**state, "listens": self.listening.can_hear(session)})
        self.tell_you()

    def find_you(self):
        """Who stands for the person: the one that was chosen, or the first that was made for that."""
        people = {id: look for id, look in looks.find_all(self.home).items() if look.is_person}
        wanted = self.choices.of().get("you")
        self.you = people.get(wanted) if wanted else next(iter(people.values()), None)

    def tell_you(self):
        """He is there as long as there is somebody to talk to."""
        state = None
        if self.you and not self.choices.are_hidden and any(one.look for one in self.sessions.values()):
            picked = self.choices.of().get("styles", {}).get(self.you.id)
            state = {"folder": self.you.folder, "style": picked if picked in self.you.styles else self.you.styles[0], "table": self.choices.of().get("table", "apart"), "comes": self.choices.of().get("comes", "speaking")}
        if state != self.you_shown:
            self.you_shown = state
            self.screen.update(YOU, state)

    def state(self, session, given):
        doing = given.get("doing")
        if doing not in DOINGS:
            raise Refused("state", f"doing is one of {', '.join(DOINGS)}")
        session.doing, session.since = doing, time.time()
        if doing in AT_WORK:
            self.banter.stop()
        self.tell(session)
        if doing == "working" and not session.is_quiet and session.voice != BLEEP and session.is_heard(None):
            self.warm_up.set()  # so that the voice is ready for the answer

    def say(self, session, given):
        return self.speak(session, {**given, "kind": "thought" if given.get("kind") == "thought" else None})

    def speak(self, session, given, rounds=None):
        text = given.get("text")
        if not isinstance(text, str) or not text.strip():
            raise Refused("text", "nothing to say")
        parts = sentences(text[:LONGEST])
        if given.get("kind") == KIND:
            turn = TURN
        else:
            self.banter.stop()
            turn = session.id + "!" if given.get("kind") == "poke" else session.id
        if self.turns.count(turn) + len(parts) > MOST_WAITING:
            raise Refused("busy", "too much is waiting to be said")
        said = Said(session, given, parts, rounds)
        for part in parts:
            self.turns.add(turn, (said, part))
        return said

    def remark(self, session, given):
        occasion = given.get("occasion")
        line = session.look.line(occasion, session.lately) if session.look and isinstance(occasion, str) else None
        if line:
            session.lately = [*session.lately, line["say"]][-5:]
            self.say(session, {"text": line["say"], "mood": line.get("mood"), "id": given.get("id")})

    def remark_or(self, session, occasion, usual):
        """One of his own lines, or else this one; as something he says himself."""
        line = session.look and session.look.line(occasion, session.lately) or {"say": usual, "mood": "sheepish"}
        self.speak(session, {"text": line["say"], "mood": line.get("mood"), "kind": "poke"})

    def stop(self, session, _=None):
        session.round += 1
        for said, _ in self.turns.drop(session.id):
            said.end("stopped")

    def choose(self, session, given):
        """The person chose something: for this session, or for all."""
        is_for_all = given.get("scope") == "all"
        if is_for_all and not session.connection.is_panel:
            raise Refused("scope", "only this session's settings can be changed here")
        # Which model listens takes room on the disk and in memory, so that is one choice for all.
        change = checked(given, *SUGGESTIONS, *(["listensWith", "comesWhenCalled", "you", "table", "comes", "banter"] if is_for_all else ["withYou"]))
        whose = None if is_for_all else session.id
        voice, style = change.pop("voice", None), change.pop("style", None)
        if change:
            self.choices.change(change, whose)
        if "banter" in change:
            self.banter.stop()
        if "listensWith" in change:
            self.listening.prepare()
        if change.get("comesWhenCalled"):
            self.listening.prepare("names")
        if "listensWith" in change or "comesWhenCalled" in change:
            self.tell_panels()
        if "avatar" in change and self.choices.are_hidden:  # who picks an avatar wants to see him
            self.choices.hide(False)
            for one in self.sessions.values():
                self.tell(one)
        if voice is not None or style is not None:
            session.find_look()
            avatar = given["of"] if isinstance(given.get("of"), str) else session.look and session.look.id
            for name, value in (("voices", voice), ("styles", style)):
                if avatar and value is not None:
                    self.choices.change_for(avatar[:100], name, value, whose)
            if voice and not avatar:  # a voice without an avatar
                self.choices.change({"avatar": PLAIN + voice}, whose)
        self.changed(session, given.get("id"), is_for_all)

    def reset(self, session, given):
        self.choices.reset(session.id)
        self.changed(session, given.get("id"))

    def changed(self, session, id=None, is_for_all=False):
        for one in list(self.sessions.values()) if is_for_all else [session]:
            self.settle(one, id if one is session else None)

    def changed_for_all(self):
        for one in list(self.sessions.values()):
            self.settle(one)

    def tell_panels(self):
        with self.lock:
            for client in self.clients.values():
                if client.is_panel:
                    client.send("listener", **self.listening.status())

    def close(self, session, _=None):
        self.listening.forget(session)
        self.stop(session)
        self.quiet(session)
        self.screen.update(session.id, None)
        self.sessions.pop(session.id, None)
        self.tell_you()
        if session.connection:
            session.connection.sessions.pop(session.key, None)

    COMMANDS = {
        "open": open, "state": state, "say": say, "remark": remark, "stop": stop, "choose": choose, "reset": reset, "close": close,
    }

    # --- what avatar.py says

    def hear(self, message):
        did = message.get("did")
        with self.lock:
            session = self.sessions.get(message.get("session"))
            if did == "click":
                self.click()
            elif did == "hide":
                self.choices.hide(True)
                for one in self.sessions.values():
                    self.tell(one)
                self.screen.end()
            elif did == "you" and "session" in message:  # from his own menu: not with this one
                if session:
                    self.choices.change({"withYou": False}, session.id)
                    self.changed(session)
            elif did == "you":
                if "style" in message and self.you:
                    self.choices.change_for(self.you.id, "styles", str(message["style"]))
                elif message.get("is") is False:
                    self.choices.change({"you": "none"})
                self.choices.change(checked(message, "table", "comes"))
                self.find_you()
                self.tell_you()
                self.changed_for_all()
            elif did == "covered":
                self.banter.is_covered = message.get("is") is True
                if self.banter.is_covered:
                    self.banter.stop()
            elif not session:
                return
            elif did == "away":
                session.is_away = message.get("is") is True
            elif did == "talk":
                self.listening.click(session)
            elif did == "forget":
                self.listening.forget(session)
            elif did == "line":
                self.quiet(session)
                self.speak(session, {"text": message.get("text"), "mood": message.get("mood"), "kind": "poke"})
            elif did == "choose":
                self.choose(session, {**message, "scope": "session"})
            elif did == "usual":
                self.choices.change({"avatar": session.look.id if message.get("is") and session.look else "none"})
                self.changed(session, is_for_all=True)

    def click(self):
        """Who is heard falls silent."""
        said = self.heard
        if said and said.kind == KIND:
            self.banter.stop()
        elif said and said.kind == "poke":
            self.quiet(said.session)
        elif said:
            self.stop(said.session)
            said.report("clicked")

    def quiet(self, session):
        """Drops what he was saying of himself."""
        session.asides.round += 1
        self.turns.drop(session.id + "!")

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
            _, (said, text) = following
            session, sound = said.session, None
            try:
                if said.is_wanted:
                    own = session.look.bleep if session.look else {}
                    can_read = session.look and session.show != "voice" and not self.choices.are_hidden
                    said.is_heard = session.is_heard(said.kind) and not (said.is_shown_only and can_read)
                    sound = self.maker.make(text, session.voice, session.speed, own, said.is_heard)
            except Exception as error:  # one bad sentence must not end the voice
                said.has_failed = True
                log(self.home, f"host: {type(error).__name__}: {error}"[:300])
            # Also without a sound, so that everything ends in the order it began.
            self.sounds.put((said, text, sound))

    def play(self):
        import sounddevice as sd

        stream, stream_rate = None, 0

        def silence(abort):
            nonlocal stream
            if stream is not None:
                old, stream = stream, None
                self.screen.send({"do": "silence"})
                try:
                    old.abort() if abort else old.stop()
                finally:
                    old.close()

        while True:
            try:
                said, text, sound = self.sounds.get(timeout=0.05)
            except queue.Empty:
                if self.turns.under_way == 0:
                    silence(abort=False)
                continue
            try:
                self.hold(said, silence)
                if sound and said.is_wanted:
                    samples, rate, letters, mouth = sound
                    if stream is None or stream_rate != rate:
                        silence(abort=False)
                        stream = sd.OutputStream(samplerate=rate, channels=1, dtype="float32", latency="low")
                        stream.start()
                        stream_rate = rate
                    said.begin()
                    self.calling.before_saying(text, len(samples) / rate)
                    self.heard = said
                    self.screen.send({"do": "words", "content": {
                        "text": text[:2000], "mood": said.mood, "kind": said.kind, "session": said.session.id,
                        "at": time.time() + stream.latency, "letters": [round(at, 3) for at in letters[:2000]],
                        "mouth": [[round(a, 3), round(b, 3)] for a, b in mouth[:2000]],
                    }})
                    size = int(rate * BLOCK_SECONDS)
                    for start in range(0, len(samples), size):
                        self.hold(said, silence)
                        if stream is None and said.is_wanted:  # it was closed while somebody else was listened to
                            stream = sd.OutputStream(samplerate=rate, channels=1, dtype="float32", latency="low")
                            stream.start()
                        if not said.is_wanted:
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
                self.heard = None
                said.part_done()
                self.last_spoken = time.monotonic()
                self.turns.done(self.last_spoken)

    def hold(self, said, silence):
        """Nobody speaks while the person does: he would be heard as well."""
        if self.listening.is_open:
            silence(abort=True)
            while self.listening.is_open and said.is_wanted:
                time.sleep(0.05)

    # --- life

    def live(self):
        """Lets sessions go whose client did not come back. False when the host has nothing left to do."""
        now = time.monotonic()
        with self.lock:
            for session in [s for s in self.sessions.values() if not s.connection and now - s.missing_since > GRACE]:
                self.close(session)
            self.screen.check(now)
            self.listening.check(now)
            self.calling.check(now)
            if self.is_retiring:
                self.banter.stop()
                return self.turns.under_way > 0
            self.banter.check(now)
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
    for path in home.glob("avatar-now-*.json"):  # from before the host had its own line to the avatars
        path.unlink(missing_ok=True)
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
    (home / "host-path.txt").write_text(str(Path(__file__).resolve()), encoding="utf-8")  # for clients that start it
    log(home, f"host started on port {service.server_port}")
    while host.live():
        time.sleep(0.5)
    where.unlink(missing_ok=True)
    log(home, "host ended")
    os._exit(0)


if __name__ == "__main__":
    main()
