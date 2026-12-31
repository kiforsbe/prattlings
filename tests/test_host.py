"""The host as its clients see it, through real requests, but with a loudspeaker that makes no sound."""
import http.client
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "host"))


class Silent:
    """A loudspeaker that takes no time and keeps count."""
    latency = 0.0

    def __init__(self, **_):
        pass

    def write(self, samples):
        time.sleep(0.001)

    start = stop = abort = close = lambda self: None


sys.modules["sounddevice"] = types.SimpleNamespace(OutputStream=Silent)
import host as hosting  # noqa: E402
import sessions  # noqa: E402
from choices import Choices  # noqa: E402
from screen import YOU, Screen  # noqa: E402
import web  # noqa: E402
from turns import TURN_SECONDS, Turns  # noqa: E402


class Queue(unittest.TestCase):
    def test_sessions_go_in_the_order_they_asked_and_finish_first(self):
        turns = Turns()
        for session, text in (("a", 1), ("b", 2), ("a", 3)):
            turns.add(session, text)
        self.assertEqual([turns.next(0), turns.next(0)], [("a", 1), ("a", 3)])
        self.assertIsNone(turns.next(0))  # a is still being heard
        turns.done(10), turns.done(10)
        self.assertIsNone(turns.next(10 + TURN_SECONDS / 2))  # more of a may be on its way
        turns.add("a", 4)
        self.assertEqual(turns.next(10.5), ("a", 4))
        turns.done(11)
        self.assertEqual(turns.next(11.1 + TURN_SECONDS), ("b", 2))

    def test_who_is_stopped_gives_up_his_turn(self):
        turns = Turns()
        for session, text in (("a", 1), ("a", 2), ("b", 3)):
            turns.add(session, text)
        turns.next(0)
        self.assertEqual(turns.drop("a"), [2])
        self.assertEqual(turns.next(0), ("b", 3))


def until(is_so, seconds=8):
    end = time.monotonic() + seconds
    while not is_so():
        if time.monotonic() > end:
            raise AssertionError("it did not happen")
        time.sleep(0.005)


class Program:
    """A client, the way another program would write one."""

    def __init__(self, port, name="tester", **more):
        self.port, self.events = port, []
        self.link = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
        self.link.connect()
        self.socket = self.link.sock
        self.link.request("POST", "/v1/connect", json.dumps({"cmd": "hello", "protocol": 1, "client": name, **more}), {"Content-Type": "application/json"})
        self.stream = self.link.getresponse()
        self.status = self.stream.status
        self.welcome = json.loads(self.stream.readline())
        self.connection = self.welcome.get("connection")
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        try:
            for line in self.stream:
                if line.strip():
                    self.events.append(json.loads(line))
        except (OSError, ValueError):
            pass

    def __call__(self, cmd, **more):
        return post(self.port, "/v1/messages", {"cmd": cmd, **more}, Authorization=f"Bearer {self.connection}")[1]["errors"]

    def wait(self, ev, **more):
        end = time.monotonic() + 8
        while time.monotonic() < end:
            for event in list(self.events):
                if event["ev"] == ev and all(event.get(k) == v for k, v in more.items()):
                    return event
            time.sleep(0.01)
        raise AssertionError(f"no {ev} {more} in {self.events}")

    def leave(self):
        import socket
        self.socket.shutdown(socket.SHUT_RDWR)
        self.stream.close()


def post(port, path, content, method="POST", **headers):
    link = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    link.request(method, path, json.dumps(content), {"Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in headers.items()}})
    answer = link.getresponse()
    return answer.status, json.loads(answer.read() or b"{}")


class NoScreen:
    """Stands for avatar.py: what it was told."""

    def __init__(self):
        self.states, self.told, self.has_ended = {}, [], False

    def update(self, session, state):
        self.states[session] = state

    def send(self, message):
        self.told.append(message)

    def check(self, now):
        pass

    def end(self):
        self.has_ended = True


class Served(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home, True)
        self.prepare()
        self.host = hosting.Host(self.home)
        self.screen = self.host.screen = NoScreen()
        self.service = web.open_service(self.host, 48200)
        self.addCleanup(self.service.shutdown)
        self.port = self.service.server_port
        for work in (self.host.make, self.host.play, self.service.serve_forever):
            threading.Thread(target=work, daemon=True).start()

    def prepare(self):
        pass

    def state(self, client, key):
        return self.screen.states[sessions.file_name(client, key)]


class Talking(Served):
    def test_a_program_opens_speaks_and_closes(self):
        me = Program(self.port, "backup tool")
        self.assertEqual({a["id"] for a in me.welcome["avatars"]}, {"robot", "owl", "cat", "tabby", "octopus"})
        self.assertEqual(me("open", session="nightly", avatar="robot", label="Nightly backup"), [])
        self.assertEqual(me.wait("opened")["character"]["name"], "Sprocket")
        self.assertEqual(self.state("backup tool", "nightly")["doing"], "hello")
        me("state", doing="waiting")
        self.assertEqual(self.state("backup tool", "nightly")["doing"], "curious")
        me("say", id=1, text="The backup is done. Everything went well, as far as I can see.", mood="proud")
        self.assertEqual(me.wait("done", id=1)["how"], "spoken")
        self.assertEqual([e["ev"] for e in me.events], ["opened", "speaking", "done"])
        self.assertEqual([m["do"] for m in self.screen.told], ["words"])
        self.assertEqual(self.screen.told[0]["content"]["mood"], "proud")
        me("close")
        self.assertIsNone(self.state("backup tool", "nightly"))
        self.assertEqual(me("say", text="Hello?")[0]["code"], "closed")

    def test_one_request_is_enough(self):
        for text in ("The backup is done.", "And so am I."):
            self.assertEqual(post(self.port, "/v1/say", {"client": "backup", "avatar": "robot", "text": text}), (200, {"how": "spoken"}))
        self.assertEqual((self.state("backup", "main")["label"], len(self.host.sessions), self.host.clients), ("backup", 1, {}))
        for wrong, code in (({"client": "x"}, "text"), ({"text": "x"}, "hello"), ([], "hello")):
            status, why = post(self.port, "/v1/say", wrong)
            self.assertEqual((status, why["code"]), (409, code))
        self.assertEqual(post(self.port, "/v1/say", {"client": "x", "text": "Hi"}, Origin="https://example.com")[0], 403)

    def test_several_requests_wait_in_line(self):
        long = {"client": "agent", "avatar": "robot", "text": "This takes a while, so there is something to wait for. " * 10}
        self.assertEqual(post(self.port, "/v1/say", {**long, "wait": False}), (200, {"how": "waiting"}))
        self.assertEqual(post(self.port, "/v1/say", {**long, "session": 5})[1]["code"], "session")
        self.assertEqual(post(self.port, "/v1/say", {"client": "agent", "avatar": "robot", "text": "And this comes last."}), (200, {"how": "spoken"}))
        self.assertEqual(self.screen.told[-2]["content"]["text"] if self.screen.told[-1]["do"] == "silence" else self.screen.told[-1]["content"]["text"], "And this comes last.")
        self.assertEqual((self.host.passing, self.host.clients), ({}, {}))

    def test_stop_drops_what_waits_and_others_go_on(self):
        a, b = Program(self.port, "a"), Program(self.port, "b")
        for one in (a, b):
            one("open", avatar="none", voice="bleep")
        a("say", id=1, text="This is a long sentence that goes on for a while. " * 30)
        b("say", id=2, text="My turn.")
        a.wait("speaking")
        self.assertFalse([e for e in b.events if e["ev"] == "speaking"])
        a("stop")
        self.assertEqual(a.wait("done")["how"], "stopped")
        self.assertEqual(b.wait("done")["how"], "spoken")

    def test_a_click_stops_only_the_one_who_speaks(self):
        me = Program(self.port)
        me("open", session="x", avatar="cat"), me("open", session="y", avatar="owl", voice="bleep")
        me("say", session="x", id=1, text="Meow, meow and more of it, my dear friend. " * 30)
        me("say", session="y", id=2, text="Hoo.")
        me.wait("speaking", session="x")
        self.host.hear({"did": "click"})
        me.wait("clicked", session="x")
        self.assertEqual(me.wait("done", session="x")["how"], "stopped")
        self.assertEqual(me.wait("done", session="y")["how"], "spoken")

    def test_words_in_a_bubble_are_read(self):
        me = Program(self.port)
        me("open", avatar="robot", show="bubbles")
        self.assertEqual(self.state("tester", "main")["show"], "bubbles")
        me("say", id=1, text="Psst.")
        self.assertEqual(me.wait("done")["how"], "read")

    def test_an_avatar_has_lines_of_his_own(self):
        me = Program(self.port)
        me("open", avatar="Quill", voice="bleep")
        me("remark", occasion="hello", id=5)
        me.wait("done", id=5)
        self.assertEqual(me("remark", occasion="nonsense"), [])


class Settings(Served):
    def test_the_persons_choice_goes_before_the_suggestion_and_that_before_the_global_one(self):
        self.host.choices.change({"avatar": "tabby"})
        me = Program(self.port)
        me("open", session="plain")
        self.assertEqual(me.wait("opened", session="plain")["avatar"], "tabby")
        me("open", session="s", avatar="robot", speed=1.2)
        self.assertEqual(me.wait("opened", session="s")["settings"]["speed"], 1.2)
        me("choose", session="s", avatar="owl", voice="bm_lewis", hideAfter=5)
        changed = me.wait("settings")
        self.assertEqual((changed["avatar"], changed["settings"]["voice"], changed["settings"]["hideAfter"]), ("owl", "bm_lewis", 5))
        me("close", session="s"), me.events.clear()
        me("open", session="s", avatar="robot")  # another day
        self.assertEqual(me.wait("opened")["avatar"], "owl")
        me("reset", session="s")
        self.assertEqual(me.wait("settings")["avatar"], "robot")

    def test_nonsense_is_not_kept_and_global_settings_are_not_theirs(self):
        me = Program(self.port)
        me("open", avatar="robot", voice="../../x", speed="fast", show=[], hideAfter=True)
        self.assertEqual(me.wait("opened")["settings"], {"voice": "bleep", "speed": 1.0, "show": "both", "hideAfter": 15})
        self.assertEqual(me("choose", scope="all", avatar="owl")[0]["code"], "scope")

    def test_file_names_are_safe_and_differ(self):
        names = [sessions.file_name(*who) for who in (("a", "../../x"), ("a", "x"), ("a x", ""), ("Claude Code", "../x"), ("b", "å ä"), ("b", "ä å"))]
        self.assertEqual(len(set(names)), len(names))
        for name in names:
            self.assertRegex(name, r"^[a-z0-9-]+$")


    def panel(self):
        return Program(self.port, "Claude Code", panel=self.host.panel)

    def test_the_panel_changes_what_counts_for_all_and_everybody_hears_of_it(self):
        panel, other = self.panel(), Program(self.port)
        panel("open", session="abc-1"), other("open")
        self.assertIsNone(other.wait("opened")["avatar"])
        panel("choose", scope="all", avatar="owl", speed=1.2, id=7)
        self.assertEqual(panel.wait("settings", id=7)["avatar"], "owl")
        self.assertEqual(other.wait("settings", id=None)["settings"]["speed"], 1.2)
        self.assertEqual((self.state("tester", "main")["doing"], self.state("tester", "main")["isUsual"]), ("hello", True))
        panel("choose", scope="all", voice="am_puck", of="owl"), panel("choose", voice="", of="owl")
        self.assertEqual((self.state("tester", "main")["voice"], self.state("Claude Code", "abc-1")["voice"]), ("am_puck", ""))
        panel("choose", scope="all", voice="", of="owl")
        self.assertEqual(self.host.choices.of()["voices"], {})
        self.assertEqual(self.host.choices.of("abc-1"), {"voices": {"owl": ""}})

    def test_an_avatar_drawn_in_several_styles(self):
        folder = self.home / "avatars" / "me"
        shutil.copytree(ROOT / "avatars" / "robot", folder)
        look = json.loads((folder / "avatar.json").read_text(encoding="utf-8"))
        look |= {"name": "Me", "style": "plush", "styles": {"anime": {"image": "style-anime.png"}}}
        (folder / "avatar.json").write_text(json.dumps(look), encoding="utf-8")
        panel, other = self.panel(), Program(self.port)
        self.assertIn({"id": "me", "name": "Me", "styles": ["plush", "anime"]}, other.welcome["avatars"])
        panel("open", session="abc-1", avatar="me"), other("open", avatar="me")
        self.assertEqual(other.wait("opened")["style"], "plush")
        panel("choose", scope="all", style="anime", of="me"), panel("choose", style="plush", of="me")
        self.assertEqual((self.state("tester", "main")["style"], self.state("Claude Code", "abc-1")["style"]), ("anime", "plush"))
        self.host.hear({"did": "choose", "session": sessions.file_name("tester", "main"), "style": "crayon"})
        self.assertEqual(self.state("tester", "main")["style"], "plush")  # there is none of that name
        self.assertEqual(self.host.choices.of(), {"styles": {"me": "anime"}})
        self.host.hear({"did": "choose", "session": sessions.file_name("tester", "main"), "style": "../x"})
        self.assertEqual(self.host.choices.of(sessions.file_name("tester", "main")), {"styles": {"me": "crayon"}})

    def test_a_session_that_is_off_has_no_avatar(self):
        panel = self.panel()
        panel("open", session="abc-1", avatar="cat")
        self.assertIsNotNone(self.state("Claude Code", "abc-1"))
        panel("open", session="abc-1", avatar="cat", quiet=True)
        self.assertIsNone(self.state("Claude Code", "abc-1"))
        panel("open", session="abc-1", avatar="cat")
        self.assertEqual(self.state("Claude Code", "abc-1")["doing"], "hello")

    def test_the_avatar_of_the_person(self):
        folder = self.home / "avatars" / "me"
        shutil.copytree(ROOT / "avatars" / "robot", folder)
        look = json.loads((folder / "avatar.json").read_text(encoding="utf-8"))
        look |= {"name": "Me", "person": True, "style": "plush", "styles": {"anime": {"image": "style-anime.png"}}}
        (folder / "avatar.json").write_text(json.dumps(look), encoding="utf-8")
        panel, you = self.panel(), lambda: self.screen.states.get(":you")
        self.assertNotIn("me", [one["id"] for one in panel.welcome["avatars"]])
        panel("open", session="abc-1", avatar="me")
        self.assertIsNone(panel.wait("opened")["avatar"])  # he speaks for nobody
        self.assertIsNone(you())  # and there is nobody to talk to yet
        panel("choose", avatar="cat")
        self.assertEqual(you(), {"folder": folder.as_posix(), "style": "plush", "table": "apart", "comes": "speaking"})
        self.host.hear({"did": "you", "style": "anime"}), self.host.hear({"did": "you", "table": "podcast"}), self.host.hear({"did": "you", "comes": "always"}), self.host.hear({"did": "you", "comes": "never"})
        self.assertEqual((you()["style"], you()["table"], you()["comes"]), ("anime", "podcast", "always"))
        self.host.hear({"did": "you", "session": "abc-1"})  # only this session does without him
        self.assertEqual((self.screen.states["abc-1"]["alone"], you() is None), (True, False))
        self.host.hear({"did": "choose", "session": "abc-1", "withYou": True})
        self.assertFalse(self.screen.states["abc-1"]["alone"])
        self.assertEqual(panel("choose", scope="all", you="none"), [])
        self.assertIsNone(you())
        panel("choose", scope="all", you="me")
        self.assertIsNotNone(you())
        self.host.hear({"did": "hide"})
        self.assertIsNone(you())
        panel("choose", avatar="cat")
        self.host.hear({"did": "you", "is": False})
        self.assertIsNone(you())
        self.assertEqual(self.host.choices.of(), {"you": "none", "table": "podcast", "comes": "always", "styles": {"me": "anime"}})
        panel("choose", scope="all", you="me"), panel("close", session="abc-1")
        self.assertIsNone(you())

    def test_a_voice_without_an_avatar(self):
        me = Program(self.port)
        me("open", voice="bf_emma")
        self.assertEqual(me.wait("opened")["settings"]["voice"], "bf_emma")
        me("choose", voice="am_adam")
        self.assertEqual(me.wait("settings")["settings"]["voice"], "am_adam")

    def test_the_avatars_menu(self):
        me = Program(self.port)
        me("open", avatar="cat")
        self.host.hear({"did": "choose", "session": sessions.file_name("tester", "main"), "voice": "bleep", "show": "bubbles", "scope": "all"})
        self.assertEqual(me.wait("settings")["settings"]["show"], "bubbles")
        self.assertEqual(self.host.choices.of(), {})  # his menu belongs to his session
        self.host.hear({"did": "usual", "session": sessions.file_name("tester", "main"), "is": True})
        self.assertEqual(self.host.choices.of()["avatar"], "cat")
        self.host.hear({"did": "hide"})
        self.assertTrue(self.screen.has_ended)
        self.assertIsNone(self.state("tester", "main"))
        me("say", id=1, text="Can you hear me?")
        self.assertEqual(me.wait("done", id=1)["how"], "spoken")  # nobody can read it now
        me("choose", avatar="cat")
        self.assertIsNotNone(self.state("tester", "main"))

    def test_a_poked_avatar_speaks_for_himself(self):
        me = Program(self.port)
        me("open", avatar="cat")
        who = sessions.file_name("tester", "main")
        self.host.hear({"did": "line", "session": who, "text": "What now? " * 60, "mood": "worried"})
        self.host.hear({"did": "line", "session": who, "text": "Purr.", "mood": "happy"})
        me("say", id=1, text="Hello.", kind="poke")
        me.wait("done", id=1)
        words = [m["content"] for m in self.screen.told if m["do"] == "words"]
        self.assertEqual([(w["text"], w["kind"]) for w in words[-2:]], [("Purr.", "poke"), ("Hello.", None)])
        self.assertLess(len(words), 6)  # the second line took the place of the first
        self.assertEqual([e["id"] for e in me.events if e["ev"] in ("speaking", "done")], [1, 1])


class Before(Served):
    def prepare(self):
        for name, value in {
            "usual": "owl", "voices": {"owl": "bm_daniel", "cat": "../x"}, "show": "nonsense", "hidden": False,
            "own-abc-123": {"voices": {"owl": "am_adam"}, "show": "voice"}, "own-abc-9": {},
        }.items():
            (self.home / f"avatar-{name}.json").write_text(json.dumps(value))

    def test_choices_from_before_there_was_a_host_still_count(self):
        self.assertEqual(self.host.choices.of(), {"avatar": "owl", "voices": {"owl": "bm_daniel"}})
        me = Program(self.port, "Claude Code")
        me("open", session="abc-123")
        self.assertEqual(me.wait("opened")["settings"], {"voice": "am_adam", "speed": 1.0, "show": "voice", "hideAfter": 15})
        self.host.choices.change({"avatar": "cat"})
        self.assertEqual(Choices(self.home).of()["avatar"], "cat")  # brought over once only

    def test_old_choices_are_forgotten(self):
        self.host.choices.change({"speed": 1.2}, "old"), self.host.choices.change({"speed": 1.2}, "new")
        for name in ("old", "all"):
            os.utime(self.home / "choices" / f"{name}.json", (1, 1))
        Choices(self.home)
        self.assertEqual((self.host.choices.of("old"), self.host.choices.of("new"), self.host.choices.of()["avatar"]), ({}, {"speed": 1.2}, "owl"))


class OnScreen(unittest.TestCase):
    """The real avatar.py, with its window, for a moment."""

    def test_it_comes_with_the_first_head_comes_back_and_leaves_with_the_last(self):
        home, told = Path(tempfile.mkdtemp()), []
        self.addCleanup(shutil.rmtree, home, True)
        screen = Screen(home, told.append)
        state = {"doing": "idle", "at": time.time(), "folder": (ROOT / "avatars" / "robot").as_posix(), "show": "both", "voice": "", "hideAfter": 15}
        screen.update("a", None)
        self.assertFalse(screen.runs)
        screen.update("a", state)
        first = screen.process
        screen.update(YOU, {"folder": state["folder"], "style": None})  # and the person, who is spoken to and answers
        screen.send({"do": "words", "content": {"session": "a", "text": "Hi", "mood": None, "kind": None, "at": time.time(), "letters": [0, 0.1], "mouth": [[0, 0.1]]}})
        time.sleep(1)
        screen.send({"do": "ear", "session": "a", "ear": {"is_open": True, "level": 0.5, "text": "Hello"}})
        time.sleep(0.5)
        screen.send({"do": "ear", "session": "a", "ear": None})
        time.sleep(0.2)
        screen.update(YOU, None)
        self.assertTrue(screen.runs)
        first.kill()
        first.wait(5)
        screen.check(time.monotonic())
        self.assertFalse(screen.runs)  # not at once, in case it breaks down every time
        screen.check(time.monotonic() + 6)
        self.assertTrue(screen.runs)
        second = screen.process
        screen.update("a", None)
        screen.check(time.monotonic() + 20)
        self.assertEqual(second.wait(5), 0)
        self.assertFalse((home / "speech.log").exists(), "a fault was logged")


class Guard(Served):
    def test_web_pages_do_not_get_in(self):
        hello, port = {"protocol": 1, "client": "page"}, self.port
        for headers in (
            {"Origin": "https://example.com"}, {"Origin": "null"}, {"Sec_Fetch_Site": "cross-site"}, {"Sec_Fetch_Site": "same-origin"},
            {"Host": f"evil.example:{port}"}, {"Host": "127.0.0.1"}, {"Host": f"127.0.0.1.evil.example:{port}"},
        ):
            for method in ("POST", "GET", "OPTIONS"):
                self.assertEqual(post(port, "/v1/connect", hello, method, **headers)[0], 403, (method, headers))
        self.assertEqual(post(port, "/v1/connect", hello, Content_Type="text/plain")[0], 415)
        self.assertEqual(self.host.clients, {})

    def test_requests_that_are_too_large_or_not_json(self):
        self.assertEqual(post(self.port, "/v1/messages", "x" * 70_000)[0], 413)
        link = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        link.request("POST", "/v1/connect", b"{", {"Content-Type": "application/json"})
        self.assertEqual(link.getresponse().status, 400)

    def test_only_the_connection_that_opened_a_session_controls_it(self):
        a, b = Program(self.port, "same"), Program(self.port, "same")
        a("open", session="mine", avatar="robot")
        self.assertEqual(post(self.port, "/v1/messages", {"cmd": "stop"}, Authorization="Bearer guess")[0], 401)
        self.assertEqual(b("say", session="mine", text="Boo")[0]["code"], "closed")
        self.assertEqual(b("open", session="mine")[0]["code"], "taken")
        a("say", session="mine", id=1, text="Secret.")
        a.wait("done")
        self.assertEqual(b.events, [])

    def test_limits(self):
        me = Program(self.port)
        errors = [me("open", session=str(n), avatar="none") for n in range(9)]
        self.assertEqual([e[0]["code"] for e in errors if e], ["full"])
        self.assertEqual(me("say", session="0", text="Word and word and word and word and word. " * 400)[0]["code"], "busy")
        for wrong in ({"cmd": []}, 5, {"cmd": "say", "session": {}}, {"cmd": "state", "session": "1", "doing": []}):
            self.assertEqual(len(post(self.port, "/v1/messages", [wrong], Authorization=f"Bearer {me.connection}")[1]["errors"]), 1, wrong)

    def test_nobody_else_can_listen_on_the_port(self):
        other = web.open_service(self.host, self.port)
        self.addCleanup(other.server_close)
        self.assertNotEqual(other.server_port, self.port)


class Leaving(Served):
    def test_a_session_waits_for_its_client_and_then_leaves(self):
        me = Program(self.port, "same")
        me("open", session="s", avatar="robot")
        me.wait("opened")
        me.leave()
        again = Program(self.port, "same")
        for _ in range(100):
            errors = again("open", session="s", avatar="robot")
            if not errors:
                break
            time.sleep(0.02)
        self.assertEqual(errors, [])
        self.host.live()
        self.assertEqual(len(self.host.sessions), 1)
        again.leave()
        while self.host.clients:
            time.sleep(0.02)
        self.host.live()
        self.assertEqual(len(self.host.sessions), 1)
        for session in self.host.sessions.values():
            session.missing_since -= hosting.GRACE + 1
        self.host.live()
        self.assertEqual((self.host.sessions, self.state("same", "s")), ({}, None))

    def test_only_a_newer_plugin_with_the_secret_replaces_the_host(self):
        self.assertEqual(Program(self.port, build=99).status, 200)
        self.assertTrue(self.host.live())
        self.assertEqual(post(self.port, "/v1/connect", {"client": "x", "protocol": 1, "build": 99, "panel": self.host.panel})[1]["code"], "retiring")
        self.assertFalse(self.host.live())

    def test_a_key_from_the_host_before_is_refused(self):
        """Else a session that read host.json too early could not change settings, and would think that nobody listens."""
        status, why = post(self.port, "/v1/connect", {"client": "x", "protocol": 1, "panel": "of the one before"})
        self.assertEqual((status, why["code"], self.host.clients), (409, "panel", {}))


class Bantering(Served):
    def setUp(self):
        super().setUp()
        self.panel = Program(self.port, "Claude Code", panel=self.host.panel)
        for key, avatar in (("abc-1", "cat"), ("abc-2", "owl")):
            self.panel("open", session=key, avatar=avatar), self.panel("state", session=key, doing="idle")
        self.panel("choose", session="abc-1", scope="all", banter="often")
        self.now = time.monotonic() + 100
        for session in self.host.sessions.values():
            session.since -= 100

    def begins(self):
        """Whether they would begin after a quiet while."""
        with self.host.lock:
            return self.host.banter.may_begin(self.now) and bool(self.host.banter.who_can())

    def test_two_play_a_scene_in_turns_and_no_client_hears_of_it(self):
        with self.host.lock:
            self.host.banter.check(self.now, chance=lambda: 0)
        until(lambda: self.host.heard is None and not self.host.turns.is_held(time.monotonic()))
        said = [m["content"] for m in self.screen.told if m["do"] == "words"]
        self.assertEqual({one["kind"] for one in said}, {"banter"})
        self.assertEqual({one["session"] for one in said}, {"abc-1", "abc-2"})  # even the shortest scene has two beats
        self.assertEqual({m["sessions"][0] for m in self.screen.told if m["do"] == "chat"}, {said[0]["session"]})  # face to face
        until(lambda: not self.host.banter.is_going_on)
        with self.host.lock:
            self.host.banter.check(self.now, chance=lambda: 1)
        self.assertEqual([m for m in self.screen.told if m["do"] == "chat"][-1]["sessions"], None)  # and back again
        self.assertFalse(any("{name}" in one["text"] for one in said))
        self.assertFalse([e for e in self.panel.events if e["ev"] in ("speaking", "done")])

    def test_only_when_nothing_goes_on(self):
        self.assertTrue(self.begins())
        self.panel("state", session="abc-1", doing="working")
        self.assertFalse(self.begins())
        self.panel("state", session="abc-1", doing="idle")
        self.assertFalse(self.begins())  # only just finished
        self.host.sessions["abc-1"].since -= 100
        self.assertTrue(self.begins())
        for on, off in (({"did": "covered", "is": True}, {"did": "covered", "is": False}), ({"did": "hide"}, None)):
            self.host.hear(on)
            self.assertFalse(self.begins(), on)
            self.host.hear(off) if off else self.host.choices.hide(False)
        self.host.hear({"did": "away", "session": "abc-1", "is": True})
        self.assertEqual([one.key for one in self.host.banter.who_can()], ["abc-2"])
        for session in self.host.sessions.values():
            session.since -= 3600
        self.assertFalse(self.begins())  # the room is empty
        for session in self.host.sessions.values():
            session.since += 3600
        self.assertTrue(self.begins())
        self.panel("choose", session="abc-1", scope="all", banter="off")
        self.assertFalse(self.begins())

    def test_anything_real_ends_it_at_once(self):
        banter, long = self.host.banter, {"text": "This goes on and on. " * 30, "kind": "banter"}
        for name, real in (
            ("speaks", lambda: self.panel("say", session="abc-1", id=1, text="It works.")), ("works", lambda: self.panel("state", session="abc-2", doing="working")),
            ("clicked", self.host.click), ("a film", lambda: self.host.hear({"did": "covered", "is": True})),
        ):
            with self.host.lock:
                said = self.host.speak(self.host.sessions["abc-1"], long, banter)
            until(lambda: self.host.heard is said)
            real()
            self.assertFalse(said.is_wanted, name)
            self.assertEqual(self.host.turns.count("!banter"), 0, name)
            until(lambda: self.host.heard is not said)
        self.assertEqual(self.panel.wait("done", id=1)["how"], "spoken")

    def test_everybody_knows_every_scene(self):
        import looks
        for id, look in looks.find_all(self.home).items():
            self.assertEqual(set(look.scenes), set(looks.SCENES), id)
            self.assertLessEqual(set(look.leans), {beat for scene in looks.SCENES.values() for beat in scene} | {"end"}, id)
            self.assertGreaterEqual(len(look.lines["mutter"]), 6, id)
        self.assertEqual(looks.scenes({"snack": {"opens": {"say": "x"}}, "none": {}, "noise": "x", "yawn": {"opens": {"say": "x"}, "answers": {}}}), {})
        for name, scene in looks.SCENES.items():
            for beat, found in scene.items():
                for following in {*found.get("then", {}), *filter(None, [found.get("deep")])} - {"end"}:
                    self.assertTrue(following in scene or following in looks.SCENES["any"], (name, beat, following))

    def test_scenes_take_different_ways_and_come_to_an_end(self):
        import banter
        both, talks = [self.host.sessions["abc-1"], self.host.sessions["abc-2"]], []
        for _ in range(3000):
            talk = self.host.banter.play(random.sample(both, 2))
            talks.append(talk)
            self.assertTrue(all(one[0] is not other[0] for one, other in zip(talk, talk[1:])))  # in turns
            self.assertEqual(len({line["from"] for _, line in talk}), len(talk))  # and nobody repeats himself
        self.assertFalse(any(line["beat"] in ("chimes in", "runs for it", "goes on") for talk in talks for _, line in talk))  # it takes three
        sizes = [len(talk) for talk in talks]
        self.assertEqual((min(sizes), max(sizes)), (2, banter.DEEPEST))
        self.assertLess(sum(size > banter.LONGEST for size in sizes) / len(sizes), 0.05)  # long ones are rare
        brushed = lambda one: sum(talk[1][0] is one and talk[1][1]["beat"] == "brushes off" for talk in talks)
        self.panel("open", session="abc-3", avatar="tabby"), self.panel("open", session="abc-4", avatar="robot")
        all_four, seen = list(self.host.sessions.values()), set()
        for _ in range(2000):
            talk = self.host.banter.pick(all_four)
            self.assertTrue(all(one[0] is not other[0] for one, other in zip(talk, talk[1:])))
            who = {session.key: line["beat"] for session, line in talk}
            seen |= {(line["beat"], len(who)) for _, line in talk}
        self.assertTrue({("chimes in", 3), ("runs for it", 4), ("goes on", 4), ("answers", 2)} <= seen, seen)
        self.assertGreater(brushed(both[0]), 2 * brushed(both[1]))  # Baron Soot is not as polite as Quill


class Relayed(unittest.TestCase):
    """The programs as they really run: the relay starts the host, and brings everything back when that ends."""

    def test_the_relay_survives_the_end_of_the_host(self):
        home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, home, True)
        relay = subprocess.Popen([sys.executable, str(ROOT / "claude" / "connect.py"), str(home)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        lines = []
        threading.Thread(target=lambda: lines.extend(json.loads(line) for line in iter(relay.stdout.readline, b"")), daemon=True).start()

        def send(**message):
            relay.stdin.write(json.dumps(message).encode() + b"\n")
            relay.stdin.flush()

        def opened(times):
            end = time.monotonic() + 25
            while time.monotonic() < end:
                if len([line for line in lines if line["ev"] == "opened"]) >= times:
                    return json.loads((home / "host.json").read_text())["pid"]
                time.sleep(0.05)
            raise AssertionError(lines)

        pid = None
        try:
            send(cmd="open", session="s1", avatar="none")
            send(cmd="state", session="s1", doing="working")
            pid = opened(1)
            time.sleep(6)  # quiet for longer than any answer may take
            os.kill(pid, 9)
            pid, before = opened(2), pid
            self.assertNotEqual(pid, before)
            send(cmd="say", session="s1", text="...", id=3)
            send(cmd="close", session="s1")
            relay.stdin.close()
            self.assertEqual(relay.wait(5), 0)
        finally:
            relay.kill()
            relay.stdout.close()
            if pid:
                os.kill(pid, 9)


if __name__ == "__main__":
    unittest.main()
