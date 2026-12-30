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
import models


class Talked(Served):
    def setUp(self):
        super().setUp()
        there = mock.patch.object(models, "is_there", lambda home, name: name in models.MODELS)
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
