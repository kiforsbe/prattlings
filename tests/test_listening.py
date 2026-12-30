"""Being spoken to: what the host makes of it, and when somebody has finished. Neither a microphone nor a model is needed."""
import json
import queue
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from test_host import ROOT, Program, Served, sessions

import ears
import listening  # noqa: E402
import looks
import models
import names


class Talked(Served):
    def setUp(self):
        super().setUp()
        there = mock.patch.object(models, "is_there", lambda home, name: name in (*models.MODELS, "names"))
        there.start()
        self.addCleanup(there.stop)
        self.orders, self.started, self.ended = [], [], []
        ears_now = self.host.listening
        ears_now.send = lambda message: self.orders.append(message["do"])
        ears_now.start = self.started.append
        ears_now.end = lambda: self.ended.append(1)
        self.host.choices.change({"listensWith": "moonshine"})
        self.me = Program(self.port, "kitchen timer")

    def did(self, did, key="main", **more):
        self.host.hear({"did": did, "session": sessions.file_name("kitchen timer", key), **more})

    def ear(self):
        return next((m["ear"] for m in reversed(self.screen.told) if m["do"] == "ear"), "never")

    def test_a_click_a_sentence_and_the_client_has_it(self):
        self.me("open", avatar="tabby", listens=True)
        self.assertTrue(self.state("kitchen timer", "main")["listens"])
        self.did("talk")
        self.assertEqual((self.started, self.orders, self.ear()["is_open"]), (["moonshine"], ["listen"], True))
        self.host.listening.heard({"did": "hearing", "level": 0.5, "text": "Five more"})
        self.assertEqual((self.ear()["text"], self.ear()["level"]), ("Five more", 0.5))
        self.did("talk")
        self.assertEqual(self.orders[-1], "finish")
        self.host.listening.heard({"did": "heard", "text": "Five more minutes."})
        self.assertEqual(self.me.wait("heard"), {"ev": "heard", "session": "main", "text": "Five more minutes.", "isSure": None})
        self.assertFalse(self.ear()["is_open"])

    def test_only_who_wants_to_is_listened_to(self):
        self.me("open", session="deaf", avatar="tabby"), self.me("open", session="bodiless", avatar="none", voice="bleep", listens=True)
        self.did("talk", "deaf"), self.did("talk", "bodiless")
        self.assertEqual(self.me("talk", session="deaf")[0]["code"], "unknown")  # no program can open the microphone
        self.assertEqual((self.orders, self.ear()), ([], "never"))
        self.assertFalse(self.state("kitchen timer", "deaf")["listens"])
        self.host.choices.change({"listensWith": "none"})
        self.me("open", session="main", avatar="tabby", listens=True)
        self.did("talk")
        self.assertEqual(self.orders, [])

    def test_there_is_time_to_think_again(self):
        self.me("open", avatar="tabby", listens=True, confirm=0.4)
        self.me.wait("opened")
        for click, sure in ((False, True), (True, False)):
            self.me.events.clear()
            self.did("talk")
            self.host.listening.heard({"did": "heard", "text": "Send it."})
            self.assertTrue(self.ear()["is_asking"])
            self.assertEqual(self.me.events, [])
            if click:
                self.did("talk")
            self.assertEqual(self.me.wait("heard")["isSure"], sure)
            time.sleep(0.5)
            self.assertEqual(len(self.me.events), 1)

    def test_a_right_click_forgets_it(self):
        self.me("open", avatar="tabby", listens=True)
        self.did("talk"), self.did("forget")
        self.assertEqual((self.orders[-1], self.ear()), ("forget", None))
        self.host.listening.heard({"did": "heard", "text": "Too late."})
        self.me("say", id=1, text="Go on.")
        self.me.wait("done", id=1)
        self.assertFalse([e for e in self.me.events if e["ev"] == "heard"])

    def test_all_are_silent_meanwhile_and_the_others_go_on_after_it(self):
        self.me("open", session="main", avatar="tabby", listens=True), self.me("open", session="other", avatar="robot")
        self.me("say", session="other", id=1, text="A long story, with many words in it, that goes on and on. " * 12)
        self.me("say", session="main", id=2, text="I wait for my turn.")
        self.me.wait("speaking", id=1)
        self.did("talk")
        self.assertEqual(self.me.wait("done", id=2)["how"], "stopped")  # his own words are out of date
        time.sleep(0.6)
        self.assertFalse([e for e in self.me.events if e["ev"] == "done" and e["id"] == 1])
        self.host.listening.heard({"did": "nothing"})
        self.assertEqual(self.me.wait("done", id=1)["how"], "spoken")
        self.me("say", session="main", id=3, text="And I am back.")
        self.me.wait("done", id=3)
        words = [m["content"] for m in self.screen.told if m["do"] == "words"]
        self.assertTrue([w for w in words if w["kind"] == "poke"])  # he said that he did not catch it

    def test_the_session_ends_while_it_is_listened_to(self):
        self.me("open", avatar="tabby", listens=True)
        self.did("talk")
        self.me("close")
        self.assertEqual((self.orders[-1], self.host.listening.is_open), ("forget", False))

    def test_something_for_the_bubble_only(self):
        self.me("open", avatar="tabby")
        self.me("say", id=1, text="Psst.", quietly=True)
        self.assertEqual(self.me.wait("done", id=1)["how"], "read")
        self.me("choose", show="voice")
        self.me("say", id=2, text="Psst.", quietly=True)
        self.assertEqual(self.me.wait("done", id=2)["how"], "spoken")  # there is no bubble

    def test_the_panel_hears_which_model_it_is_and_others_cannot_choose_it(self):
        self.assertEqual(self.me("open"), [])
        self.assertEqual(self.me("choose", scope="all", listensWith="parakeet")[0]["code"], "scope")
        self.me("choose", listensWith="parakeet")
        self.assertEqual(self.host.choices.of()["listensWith"], "moonshine")
        panel = Program(self.port, "Claude Code", panel=self.host.panel)
        panel("open", session="p")
        self.assertEqual(panel.wait("listener")["status"], "ready")
        panel("choose", scope="all", listensWith="parakeet", id=1)
        panel.wait("listener", **{"with": "parakeet"})
        self.assertTrue(self.ended)


class Called(Talked):
    def setUp(self):
        super().setUp()
        self.names, calling = [], self.host.calling
        calling.send = self.names.append
        calling.start = lambda: setattr(calling, "process", mock.Mock(poll=lambda: None))
        self.host.choices.change({"comesWhenCalled": True})

    def call(self, name):
        self.host.calling.heard({"did": "called", "name": name})

    def test_he_is_called_by_name_and_hears_what_followed(self):
        self.me("open", avatar="cat", listens=True)
        self.host.calling.check(1000)
        self.assertEqual(self.names, [{"do": "names", "names": sorted(looks.find_all(self.home)["cat"].names)}])
        sent = self.host.listening.send = mock.Mock()
        self.call("Baron Soot")
        self.host.calling.heard({"did": "sound", "data": "AAAA"})
        self.assertEqual([c.args[0] for c in sent.call_args_list], [{"do": "listen", "names": looks.find_all(self.home)["cat"].names}, {"do": "sound", "data": "AAAA"}])
        self.assertEqual(self.ear(), "never")  # not before it is certain
        self.host.listening.heard({"did": "hearing", "level": 0.2, "text": "Run"})
        self.assertTrue([m["ear"] for m in self.screen.told if m["do"] == "ear"][0]["was_called"])
        self.host.listening.heard({"did": "heard", "text": "Run the tests."})
        self.assertEqual(self.me.wait("heard")["text"], "Run the tests.")
        self.assertEqual(self.names[-1], {"do": "enough"})
        self.host.calling.heard({"did": "sound", "data": "AAAA"})
        self.assertEqual(sent.call_count, 2)

    def test_for_nothing_he_goes_quiet_without_a_word(self):
        self.me("open", avatar="cat", listens=True)
        self.call("Baron Soot")
        self.host.listening.heard({"did": "nothing"})
        time.sleep(0.3)
        self.assertEqual((self.ear(), [m for m in self.screen.told if m["do"] == "words"]), ("never", []))

    def test_a_mistake_interrupts_nobody(self):
        self.me("open", avatar="cat", listens=True)
        self.me("say", id=1, text="This is a long story about a mouse. " * 4)
        self.me.wait("speaking", id=1)
        self.call("Baron Soot")
        self.assertFalse(self.host.listening.is_open)
        self.host.listening.heard({"did": "nothing"})
        self.assertEqual(self.me.wait("done", id=1)["how"], "spoken")

    def test_who_is_not_there_does_not_come(self):
        self.me("open", session="a", avatar="cat"), self.me("open", session="b", avatar="owl", listens=True)
        self.assertEqual({one.key for one in self.host.calling.who_can_come().values()}, {"b"})
        self.assertIn("Quill", self.host.calling.who_can_come())
        for name in ("Baron Soot", "Nobody"):
            self.call(name)
            self.assertEqual((self.ear(), self.names[-1]), ("never", {"do": "enough"}))
        self.host.choices.change({"comesWhenCalled": False})
        self.call("Quill")
        self.assertEqual(self.ear(), "never")

    def test_of_two_the_one_that_did_something_last_comes(self):
        for key in ("a", "b"):
            self.me("open", session=key, avatar="cat", listens=True)
        time.sleep(0.02)
        self.me("state", session="a", doing="idle")
        self.assertEqual(self.host.calling.who_can_come()["Baron Soot"].key, "a")

    def test_his_own_name_from_his_own_mouth_does_not_count(self):
        self.me("open", avatar="cat", listens=True)
        self.host.calling.check(1000)
        self.me("say", id=1, text="Nothing of note.")
        self.me.wait("done", id=1)
        self.assertEqual(len(self.names), 1)
        self.me("say", id=2, text="Baron Soot is not amused.")
        self.me.wait("done", id=2)
        self.assertEqual(self.names[-1], {"do": "mute", "is": True})
        self.host.calling.check(time.monotonic() + 60)
        self.assertEqual(self.names[-1], {"do": "mute", "is": False})

    def test_nobody_waits_for_names_when_there_is_nobody_to_call(self):
        self.host.calling.check(1000)
        self.assertFalse(self.host.calling.runs)
        self.me("open", avatar="cat", listens=True)
        self.host.calling.check(1001)
        self.assertTrue(self.host.calling.runs)
        self.host.calling.end = lambda: setattr(self.host.calling, "process", None)
        self.me("close")
        self.host.calling.check(1002)
        self.assertFalse(self.host.calling.runs)


class TakenBack(Talked):
    def test_the_last_words_can_throw_all_away(self):
        for text in (
            "Make the header smaller. Ignore that.", "Make the header smaller ignore that", "Never mind.", "Delete all the, no wait, scratch that!",
            "Send it to Anna. Don\u2019t send that.", "Gör rubriken mindre. Glöm det.", "Rename it to, forget it",
        ):
            self.assertTrue(listening.is_taken_back(text), text)
        for text in (
            "If the test fails, you can ignore that.", "Fix this shit.", "Run the tests, oh shit.", "Shit!", "Damn it.", "Never mind the tests, commit it.", "I want to delete that", "Do not forget it is Friday.",
            "Should we cancel that?", "Make it blue.", "", "The button says cancel",
        ):
            self.assertFalse(listening.is_taken_back(text), text)

    def test_then_nothing_is_sent(self):
        self.me("open", avatar="cat", listens=True)
        self.did("talk")
        self.host.listening.heard({"did": "heard", "text": "Delete everything. Ignore that."})
        self.assertEqual(self.ear()["text"], "Forgotten.")
        self.did("talk")
        self.host.listening.heard({"did": "heard", "text": "Run the tests."})
        self.assertEqual(self.me.wait("heard")["text"], "Run the tests.")
        self.assertEqual(sum(event["ev"] == "heard" for event in self.me.events), 1)


class Name(unittest.TestCase):
    def test_the_name_is_taken_out_however_it_was_spelled(self):
        for text, name, rest in (
            ("Baron Soot, can you run the tests?", "Baron Soot", "Can you run the tests?"), ("Hey Biscuit. Stop.", "Biscuit", "Stop."),
            ("Baron suit make it blue.", "Baron Soot", "Make it blue."), ("Barensoot, no.", "Baron Soot", "No."), ("Baron Seward.", "Baron Soot", ""),
            ("Quill!", "Quill", ""), ("Make it blue.", "Baron Soot", "Make it blue."), ("I will wait.", "Quill", "I will wait."), ("", "Quill", ""),
            ("So, Sprocket, what does Sprocket say?", "Sprocket", "What does Sprocket say?"),
            ("Bill tomorrow. Baron Soot, can you hear me?", "Baron Soot", "Can you hear me?"),
        ):
            self.assertEqual(ears.after_names(text, [name]), rest, text)
        his = looks.find_all("none")["cat"].names
        for text in ("Hey Baron Soot, can you hear me?", "Hey Baron, can you hear me?", "Your Grumpiness, can you hear me?", "Hey, black cat. Can you hear me?"):
            self.assertEqual(ears.after_names(text, his), "Can you hear me?", text)

    def test_somebody_is_called_only_by_name_and_not_in_the_middle_of_a_sentence(self):
        for text, name, is_so in (
            ("Baron Soot, run the tests.", "Baron Soot", True), ("Bill tomorrow. Quill!", "Quill", True), ("so hey Quill, stop", "Quill", True),
            ("The quilt on the bed was made by my grandmother.", "Quill", False), ("Internal models, brute force,", "Fumblewick", False),
            ("Chapter equally sized on the seventh day.", "Hey Wizard", False), ("", "Quill", False), ("I read about the baron soot.", "Baron Soot", False),
        ):
            self.assertEqual(ears.is_called(text, [name]), is_so, text)

    def test_names_in_letters_the_model_knows(self):
        for name, plain in (("Baron Soot", "BARON SOOT"), ("Åke Öst-2", "AKE OST"), ("O'Malley", "O'MALLEY"), ("猫", ""), ("  a  b ", "A B")):
            self.assertEqual(names.spelled(name), plain)


class Waits(unittest.TestCase):
    """names.py with sound that is made up, and somebody who finds a name in the 100th block."""

    def test_the_sound_from_before_the_name_until_enough(self):
        told, orders, count = [], queue.Queue(), [0]

        def spot(block):
            count[0] += 1
            return ("Quill", 0.32) if count[0] == 100 else None

        one = names.Waiting(mock.Mock(side_effect=spot), orders, lambda **what: told.append(what))
        for n in range(110):
            one.hear(np.full(ears.BLOCK, n / 1000, np.float32))
        self.assertEqual(told[0]["did"], "called")
        wire = ears.Wire()
        for sound in told[1:]:
            wire.put(sound["data"])
        blocks = [round(float(wire.blocks.get()[0]) * 1000) for _ in range(wire.blocks.qsize())]
        self.assertEqual(blocks, list(range(blocks[0], 110)))  # without a gap
        self.assertAlmostEqual(len([b for b in blocks if b < 100]) * 0.032, 0.32 + names.LATE, delta=0.04)
        orders.put({"do": "enough"}), orders.put({"do": "mute", "is": True})
        one.obey()
        one.hear(np.zeros(ears.BLOCK, np.float32))
        self.assertEqual((count[0], len(told)), (100, 12))
        orders.put(None)
        one.obey()
        self.assertTrue(one.has_ended)


class Finished(unittest.TestCase):
    def after(self, *parts):
        """What comes of it, and after how many seconds. Parts are seconds of speech, and negative ones of silence."""
        pause, at = ears.Pause(), 0.0
        for part in (*parts, -200):
            for _ in range(round(abs(part) / 0.1)):
                at += 0.1
                over = pause(0.9 if part > 0 else 0.1, 0.1)
                if over:
                    return over, round(at, 1)

    def test_a_pause_is_the_end_but_a_breath_is_not(self):
        self.assertEqual(self.after(-1, 2, -1, 2), ("heard", 7.5))

    def test_silence_and_a_cough_are_nothing(self):
        self.assertEqual(self.after()[0], "nothing")
        self.assertEqual(self.after(-1, 0.1, -2, 0.1, -9)[0], "nothing")
        self.assertAlmostEqual(self.after()[1], 8, delta=0.2)

    def test_nobody_talks_for_ever(self):
        self.assertEqual(self.after(300)[0], "heard")
        self.assertAlmostEqual(self.after(300)[1], 120, delta=0.2)


class Heard(unittest.TestCase):
    """ears.py with a recording, and a model that repeats how much sound it was given."""

    def listen(self, seconds, *orders):
        told, given = [], queue.Queue()
        with tempfile.TemporaryDirectory() as home:
            one = ears.Ears(Path(home), "none", given, lambda **what: told.append(what))
            one.model = mock.Mock(text="so far", finish=lambda sound: f" {len(sound) / ears.RATE:.1f} ")
            one.is_speech = mock.Mock(side_effect=lambda block: float(np.abs(block).max() > 0.1))
            blocks = queue.Queue()
            for n in range(round(20 * ears.RATE / ears.BLOCK)):
                blocks.put(np.full(ears.BLOCK, 0.5 if n * ears.BLOCK / ears.RATE < seconds else 0, np.float32))
            microphone = mock.MagicMock()
            microphone.__enter__.return_value.blocks = blocks
            for order in orders:
                given.put(order)
            with mock.patch.object(ears, "Microphone", lambda: microphone):
                goes_on = one.listen()
        self.assertTrue(microphone.__exit__.called)  # whatever happens, it is closed
        return goes_on, told[-1]

    def test_after_his_name_alone_he_goes_on_listening(self):
        blocks, texts = ears.Wire(), iter(["Baron Soot.", "Baron Soot. Make it blue."])
        for n in range(round(8 * ears.RATE / ears.BLOCK)):
            at = n * ears.BLOCK / ears.RATE
            blocks.blocks.put(np.full(ears.BLOCK, 0.5 if at < 1 or 3.5 < at < 5 else 0, np.float32))
        told = []
        with tempfile.TemporaryDirectory() as home:
            one = ears.Ears(Path(home), "none", queue.Queue(), lambda **what: told.append(what))
            one.model = mock.Mock(text="", so_far=lambda sound: "Baron Soot.", finish=lambda sound: next(texts))
            one.is_speech = mock.Mock(side_effect=lambda block: float(np.abs(block).max() > 0.1))
            self.assertTrue(one.listen(blocks, ["Baron Soot"]))
        self.assertEqual(told[-1], {"did": "heard", "text": "Make it blue."})

    def test_how_it_ends(self):
        goes_on, last = self.listen(2)
        self.assertEqual((goes_on, last["did"]), (True, "heard"))
        self.assertAlmostEqual(float(last["text"]), 3.5, delta=0.1)
        self.assertEqual(self.listen(0), (True, {"did": "nothing"}))
        self.assertEqual(self.listen(2, "forget")[1]["did"], "hearing")
        self.assertEqual(self.listen(2, "finish"), (True, {"did": "nothing"}))  # at once, before a word
        self.assertFalse(self.listen(2, "end")[0])


class Fetched(unittest.TestCase):
    def test_a_model_is_only_there_when_all_of_it_is(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.object(models.importlib.util, "find_spec", lambda name: name):
            folder = models.folder_of(home, "parakeet")
            folder.mkdir(parents=True)
            self.assertFalse(models.is_there(home, "parakeet"))
            (folder / "ready").write_text("")
            self.assertTrue(models.is_there(home, "parakeet"))
            self.assertFalse(models.is_there(home, "../parakeet"))

    def test_a_download_that_is_wrong_leaves_nothing(self):
        with tempfile.TemporaryDirectory() as home:
            source, path = Path(home, "source"), Path(home, "model")
            source.write_bytes(b"12345")
            for size, digest in ((4, None), (5, "0" * 64)):
                with self.assertRaises(ValueError):
                    models.download(source.as_uri(), path, size, digest)
                self.assertEqual([p.name for p in Path(home).iterdir()], ["source"])
            models.download(source.as_uri(), path, 5)
            self.assertEqual(path.read_bytes(), b"12345")

    def test_a_failure_is_told(self):
        with tempfile.TemporaryDirectory() as home:
            done = subprocess.run([sys.executable, str(ROOT / "host" / "models.py"), home, "nothing"], capture_output=True, text=True)
            self.assertEqual(json.loads(done.stdout.splitlines()[-1])["status"], "failed")


if __name__ == "__main__":
    unittest.main()
