"""Checks without sound: python -m unittest discover tests (needs numpy)."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "host"))
import figure  # noqa: E402
import bleep  # noqa: E402
import head  # noqa: E402
import voices  # noqa: E402
from stage import Stage  # noqa: E402


NAMES = sorted(folder.name for folder in (Path(__file__).resolve().parent.parent / "avatars").iterdir() if folder.is_dir())


class Bleep(unittest.TestCase):
    def test_one_grunt_for_each_syllable(self):
        self.assertEqual(len(bleep.plan("the open settings")[0]), 5)
        self.assertEqual(len(bleep.plan("make it")[0]), 2)  # silent e

    def test_a_question_goes_up_and_a_statement_down(self):
        self.assertGreater(bleep.plan("Is it on?")[0][-1][3], 1)
        self.assertLess(bleep.plan("It is on.")[0][-1][3], 1)

    def test_letters_come_in_order_and_mouth_moves_within_the_sound(self):
        text = "All tests pass now! Do you want more?"
        sound, rate, letters, mouth = bleep.create(text)
        self.assertEqual(len(letters), len(text))
        self.assertEqual(letters, sorted(letters))
        self.assertLessEqual(mouth[-1][1], len(sound) / rate)
        self.assertLessEqual(float(np.abs(sound).max()), 0.36)

    def test_a_cat_keeps_the_time_of_the_others(self):
        text = "Is it dinner yet?"
        plain, cat = bleep.create(text, pitch=300), bleep.create(text, pitch=300, meow=1, purr=1)
        self.assertEqual((len(plain[0]), *plain[1:]), (len(cat[0]), *cat[1:]))
        self.assertTrue(np.isfinite(cat[0]).all())
        self.assertLessEqual(float(np.abs(cat[0]).max()), 0.36)

    def test_text_without_vowels_is_silent_and_safe(self):
        for text in ("...", "42", "Åäö", " "):
            self.assertTrue(np.isfinite(bleep.create(text)[0]).all())


class Shared(unittest.TestCase):
    def test_a_sentence_arrives_once_and_can_be_cleared(self):
        writer, reader = Stage("SpokenRepliesTest"), Stage("SpokenRepliesTest")
        writer.show("Hej på dig", [0.1], [(0, 0.1)])
        seen, content = reader.read(0)
        self.assertEqual(content["text"], "Hej på dig")
        self.assertIsNone(reader.read(seen))
        writer.clear()
        self.assertIsNone(reader.read(seen)[1])

    def test_clicks_survive_new_sentences(self):
        stage = Stage("SpokenRepliesTestClicks")
        stage.click()
        stage.show("x", [0], [])
        self.assertEqual(stage.clicks, 1)


class Avatars(unittest.TestCase):
    FOLDER = Path(__file__).resolve().parent.parent / "avatars"

    def test_the_avatars_here_are_complete(self):
        for name in NAMES:
            look = figure.load_avatar(self.FOLDER / name)
            self.assertLessEqual({
                "idle", "hello", "working", "happy", "surprised", "sorry", "proud", "curious", "sheepish", "determined",
                "worried", "asleep",
            }, set(look["poses"]))

    def test_a_broken_avatar_says_what_is_wrong(self):
        with tempfile.TemporaryDirectory() as place:
            folder = Path(place) / "robot"
            shutil.copytree(self.FOLDER / "robot", folder)
            good = json.loads((folder / "avatar.json").read_text())
            for change, words in (
                ({"format": 2}, "format"), ({"image": "../../secret.png"}, "folder"), ({"cell": [0, 5]}, "cell"),
                ({"poses": {}}, "idle"), ({"poses": {"idle": {"rows": []}}}, "rows"),
            ):
                (folder / "avatar.json").write_text(json.dumps({**good, **change}))
                with self.assertRaisesRegex(ValueError, words):
                    figure.load_avatar(folder)

    def test_the_pose_follows_speech_then_work_then_sleep(self):
        poses = dict.fromkeys(("idle", "happy", "working", "asleep"))
        working = {"doing": "working", "at": 100}
        self.assertEqual(figure.pose_for(101, poses, ("happy", 100, 103), working)[0], "happy")
        self.assertEqual(figure.pose_for(110, poses, ("happy", 100, 103), working)[0], "working")
        self.assertEqual(figure.pose_for(101, poses, ("sheepish", 100, 103), working)[0], "idle")
        self.assertEqual(figure.pose_for(900, poses, None, {"doing": "idle", "at": 100})[0], "asleep")
        self.assertEqual(figure.pose_for(9000, poses, None, working)[0], "asleep")

    def test_the_bubble_shows_what_has_been_said(self):
        self.assertEqual(figure.bubble_lines("Hello there", 5), (["Hello"], 1, 11))
        said, count, columns = figure.bubble_lines("word " * 60, 299)
        self.assertEqual((len(said), count), (4, 4))
        self.assertLessEqual(columns, figure.COLUMNS)


class Sleep(unittest.TestCase):
    def test_he_hides_when_nothing_happens_for_a_while(self):
        idle = {"doing": "idle", "at": 1000, "hideAfter": 15}
        self.assertFalse(figure.should_hide(1000 + 890, idle, 0))
        self.assertTrue(figure.should_hide(1000 + 910, idle, 0))
        self.assertFalse(figure.should_hide(1000 + 910, idle, 1500))  # touched or heard since
        self.assertFalse(figure.should_hide(9e9, {**idle, "hideAfter": 0}, 0))

    def test_he_stays_while_claude_works_or_waits_for_an_answer(self):
        for doing, seconds in (("working", 7200), ("background", 7200), ("curious", 1800)):
            state = {"doing": doing, "at": 1000, "hideAfter": 5}
            self.assertFalse(figure.should_hide(1000 + seconds - 10, state, 0))
            self.assertTrue(figure.should_hide(1000 + seconds + 10, state, 0))
            self.assertNotEqual(figure.pose_for(1000 + seconds - 10, {"idle": {}, "asleep": {}, "working": {}}, None, state)[0], "asleep")
        self.assertEqual(figure.pose_for(1100, {"idle": {}, "working": {}}, None, {"doing": "background", "at": 1000})[0], "working")

    def test_every_way_out_starts_in_his_place_and_ends_past_the_edge(self):
        for by in figure.LEAVES:
            self.assertEqual(figure.way_out(by, 0, -500), (0, 0))
            if by != "sink":
                self.assertEqual(figure.way_out(by, 1, -500)[0], -500)
        for name in NAMES:
            look = figure.load_avatar(Avatars.FOLDER / name)
            self.assertIn(look["leaves"]["face"], look["poses"])

    def test_he_dozes_before_he_hides(self):
        poses = {"idle": {}, "asleep": {}}
        self.assertEqual(figure.pose_for(1000 + 110, poses, None, {"doing": "idle", "at": 1000, "hideAfter": 5})[0], "asleep")
        self.assertEqual(figure.pose_for(1000 + 250, poses, None, {"doing": "idle", "at": 1000, "hideAfter": 15})[0], "idle")


class Pokes(unittest.TestCase):
    ROUNDS = [[{"say": "a"}, {"say": "b", "show": "spin"}], [{"say": "c"}]]

    def test_a_round_goes_on_until_its_special_end_and_then_changes(self):
        first = figure.next_poke(None, 100, self.ROUNDS, min)
        self.assertEqual(first, (0, 0, 100))
        last = figure.next_poke(first, 101, self.ROUNDS, min)
        self.assertEqual(last, (0, 1, 101))
        self.assertIsNone(figure.next_poke(last, 102, self.ROUNDS, min))
        self.assertEqual(figure.next_poke(last, 104, self.ROUNDS, min), (1, 0, 104))

    def test_he_forgives_after_a_while(self):
        self.assertEqual(figure.next_poke((0, 0, 100), 120, self.ROUNDS, min), (1, 0, 120))
        self.assertEqual(figure.next_poke((0, 0, 100), 120, self.ROUNDS[:1], min), (0, 0, 120))

    def test_the_avatars_use_only_faces_and_shows_that_exist(self):
        for name in NAMES:
            look = figure.load_avatar(Avatars.FOLDER / name)
            for line in (line for lines in (*look["pokes"], *look["lines"].values()) for line in lines):
                self.assertIn(line["mood"], look["poses"])
                self.assertIn(line.get("show"), (None, "tumble", "spin", "knock"))
                self.assertIn(line.get("bits"), (None, *head.BITS))
                if "sound" in line:
                    self.assertIsNotNone(figure.sound_file(Avatars.FOLDER / name, line["sound"]))

    def test_the_avatars_share_no_lines_and_have_enough(self):
        said = []
        for name in NAMES:
            look = figure.load_avatar(Avatars.FOLDER / name)
            self.assertGreaterEqual(min(map(len, look["lines"].values())), 6)
            self.assertRegex(look["human"], "[ab][fm]_[a-z]+")
            said += [line["say"] for lines in (*look["pokes"], *look["lines"].values()) for line in lines]
        self.assertEqual(len(said), len(set(said)))

    def test_a_line_does_not_come_straight_back(self):
        one = head.Head.__new__(head.Head)
        one.recent = {}
        picks = [one.pick("woken", range(6)) for _ in range(60)]
        self.assertTrue(all(len(set(picks[i:i + 5])) == 5 for i in range(56)))
        self.assertEqual([one.pick("one", range(1)) for _ in range(3)], [0, 0, 0])

    def test_a_sound_is_only_ever_a_name(self):
        for name in (None, 3, "", "../sounds/pop", "nothing"):
            self.assertIsNone(figure.sound_file(Avatars.FOLDER / "owl", name))


class Voices(unittest.TestCase):
    def test_a_choice_belongs_to_one_avatar_and_one_session(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(voices.chosen(home, "C:/x/owl", "bleep"), "bleep")
            (Path(home) / "avatar-voices.json").write_text('{"owl": "bf_emma", "robot": "bm_george"}')
            self.assertEqual(voices.chosen(home, "C:/elsewhere/owl", "bleep", "s1"), "bf_emma")
            self.assertEqual(voices.chosen(home, None, "am_adam", "s1"), "am_adam")
            voices.choose(home, "C:/x/owl", "", "s1")
            self.assertEqual(voices.chosen(home, "C:/x/owl", "bleep", "s1"), "bleep")
            self.assertEqual(voices.chosen(home, "C:/x/robot", "bleep", "s1"), "bm_george")
            self.assertEqual(voices.chosen(home, "C:/x/owl", "bleep", "s2"), "bf_emma")

    def test_a_session_can_show_him_in_its_own_way(self):
        with tempfile.TemporaryDirectory() as home:
            voices.choose(home, "C:/x/owl", "bm_lewis", "s1")
            voices.choose_show(home, "bubbles", "s1")
            self.assertEqual(voices.own_choices(home, "s1"), {"voices": {"owl": "bm_lewis"}, "show": "bubbles"})
            self.assertEqual((voices.is_heard(home, None, "s1"), voices.is_heard(home, None, "s2")), (False, True))
            self.assertEqual(voices.own_choices(home, "../s1"), {})

    def test_words_can_be_read_only_unless_he_is_hidden(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertTrue(voices.is_heard(home, "thought"))
            for show, answer, thought in (("both", True, True), ("voice", True, True), ("bubbles", False, False), ("silent thoughts", True, False)):
                (Path(home) / "avatar-show.json").write_text(json.dumps(show))
                self.assertEqual((voices.is_heard(home, None), voices.is_heard(home, "thought")), (answer, thought), show)
            (Path(home) / "avatar-hidden.json").write_text("true")
            self.assertTrue(voices.is_heard(home, "thought"))

    def test_a_broken_choice_is_ignored(self):
        with tempfile.TemporaryDirectory() as home:
            for text in ("[]", "{", '{"owl": 5}', '{"owl": "../../x"}'):
                (Path(home) / "avatar-voices.json").write_text(text)
                self.assertEqual(voices.chosen(home, "owl", "bleep"), "bleep")


if __name__ == "__main__":
    unittest.main()
