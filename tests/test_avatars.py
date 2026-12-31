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
import pictures  # noqa: E402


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


class Avatars(unittest.TestCase):
    FOLDER = Path(__file__).resolve().parent.parent / "avatars"

    def test_the_avatars_here_are_complete(self):
        for name in NAMES:
            look = figure.load_avatar(self.FOLDER / name)
            self.assertLessEqual({
                "idle", "hello", "working", "happy", "surprised", "sorry", "proud", "curious", "sheepish", "determined",
                "worried", "asleep", "megaphone",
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

    def test_a_style_has_its_own_picture_and_poses_and_the_same_words(self):
        with tempfile.TemporaryDirectory() as place:
            folder = Path(place) / "robot"
            shutil.copytree(self.FOLDER / "robot", folder)
            shutil.copyfile(folder / "sheet.png", folder / "style-clay.png")
            good = json.loads((folder / "avatar.json").read_text(encoding="utf-8"))
            clay = {"image": "style-clay.png", "poses": {"idle": {"rows": [3]}}, "name": "Someone else"}
            (folder / "avatar.json").write_text(json.dumps({**good, "styles": {"clay": clay}}), encoding="utf-8")
            look = figure.load_avatar(folder, "clay")
            self.assertEqual((Path(look["image"]).name, look["poses"], look["name"]), ("style-clay.png", clay["poses"], "Sprocket"))
            for style in (None, "usual", "wool"):
                self.assertEqual(Path(figure.load_avatar(folder, style)["image"]).name, "sheet.png")
            clay["image"] = "../../secret.png"
            (folder / "avatar.json").write_text(json.dumps({**good, "styles": {"clay": clay}}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "folder"):
                figure.load_avatar(folder, "clay")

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


class Pictures(unittest.TestCase):
    def test_a_smaller_one_is_the_mean_and_keeps_hard_edges(self):
        pixels = np.zeros((4, 4, 4), np.uint8)
        pixels[:, :3] = 200, 100, 0, 255  # the last column is not there
        pixels[0, 0] = 0, 100, 0, 255
        small = pictures.scaled(pixels, 2, 2)
        self.assertEqual(small[..., 3].tolist(), [[255, 0], [255, 0]])  # half of it is not enough
        self.assertEqual(small[0, 0].tolist(), [150, 100, 0, 255])
        self.assertEqual(pictures.scaled(pixels, 3, 3)[2, 1].tolist(), [200, 100, 0, 255])  # nothing gets darker at the edge
        self.assertEqual(pictures.scaled(pixels, 6, 6).shape, (6, 6, 4))

    def test_what_it_writes_it_can_read(self):
        pixels = np.random.default_rng(1).integers(0, 255, (5, 7, 4), np.uint8)
        self.assertTrue((pictures.unpacked(pictures.png(pixels))[0] == pixels).all())
        self.assertRaises(ValueError, pictures.unpacked, b"GIF89a")

    def test_all_sheets_here_are_read_at_once_and_hold_what_they_say(self):
        for folder in (Path(__file__).resolve().parents[1] / "avatars").iterdir():
            if not folder.is_dir():
                continue
            look = figure.load_avatar(folder)
            numbers, colours = pictures.unpacked(Path(look["image"]).read_bytes())
            rows = 1 + max(row for pose in look["poses"].values() for row in [*pose["rows"], *pose.get("blink", [])])
            self.assertEqual(numbers.shape, (rows * look["cell"][1] * look["scale"], 2 * look["cell"][0] * look["scale"]), folder.name)
            self.assertEqual((look["scale"], set(colours[:, 3])), (2, {0, 255}))

    def test_a_style_says_itself_how_large_it_is_drawn(self):
        with tempfile.TemporaryDirectory() as place:
            folder = Path(place) / "him"
            shutil.copytree(Path(__file__).resolve().parents[1] / "avatars" / "robot", folder)
            look = json.loads((folder / "avatar.json").read_text(encoding="utf-8"))
            for styles, scale in (({"old": {"image": "sheet.png"}}, 1), ({"old": {"head": [1, 1]}}, 2), ({"old": {"image": "sheet.png", "scale": 3}}, 3)):
                (folder / "avatar.json").write_text(json.dumps({**look, "styles": styles}), encoding="utf-8")
                self.assertEqual(figure.load_avatar(folder, "old")["scale"], scale)
            (folder / "avatar.json").write_text(json.dumps({**look, "scale": 0}), encoding="utf-8")
            self.assertRaises(ValueError, figure.load_avatar, folder)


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

    def test_the_person_sits_across_at_a_table_of_any_size(self):
        area = (0, 0, 1000, 800)
        self.assertEqual(figure.across_from((700, 560, 240, 240, False), area, 200, 200), (60, 600))
        self.assertEqual(figure.across_from((60, 560, 240, 240, False), area, 200, 200), (740, 600))
        self.assertEqual(figure.across_from((60, 0, 240, 240, True), area, 200, 200)[1], 600)  # he hangs, the person does not
        right, left = (2000, 560, 240, 240, False), (20, 560, 240, 240, False)
        for table, places in (("dinner", (1400, 660)), ("podcast", (1700, 360)), ("beside", (1700, 360)), ("nonsense", (320, 2340))):
            wide = (0, 0, 2560, 800)
            self.assertEqual(tuple(figure.across_from(one, wide, 200, 200, table)[0] for one in (right, left)), places, table)
        self.assertEqual(figure.across_from(right, (0, 0, 2560, 800), 200, 200, "podcast", 92)[0], 1608)  # others look out behind him
        self.assertEqual(figure.across_from((700, 560, 240, 240, False), area, 200, 200, "dinner"), (100, 600))

    def test_who_was_drawn_looking_left_looks_left(self):
        self.assertEqual([figure.looks_left(look, mirrored) for look in ({}, {"facing": "left"}) for mirrored in (False, True)], [False, True, True, False])
        for look in ({}, {"facing": "left"}):
            for to_left in (False, True):
                self.assertEqual(figure.looks_left(look, figure.mirrored_to_look(look, to_left)), to_left)

    def test_there_is_a_picture_of_every_table(self):
        for name in figure.TABLES:
            self.assertEqual((Path(figure.__file__).parent / "props" / f"{name}.png").is_file(), name not in figure.BARE, name)

    def test_the_person_waits_for_the_answer(self):
        awaits, idle, working = figure.awaits_answer, {"doing": "idle", "at": 900}, {"doing": "working", "at": 1005}
        self.assertEqual(awaits(None, working, 1000), (False, None))
        self.assertEqual(awaits((1000, False), idle, 1010), (True, (1000, False)))  # not sent yet
        self.assertEqual(awaits((1000, False), idle, 1030), (False, (1000, False)))
        self.assertEqual(awaits((1000, False), idle, 1061), (False, None))
        self.assertEqual(awaits((1000, False), working, 1006), (True, (1000, True)))
        self.assertEqual(awaits((1000, True), working, 1059), (True, (1000, True)))
        self.assertEqual(awaits((1000, True), working, 1060), (False, None))  # it takes too long
        self.assertEqual(awaits((1000, True), {"doing": "idle", "at": 1020}, 1030), (True, (1000, True)))  # still to be spoken
        self.assertEqual(awaits((1000, True), {"doing": "idle", "at": 1020}, 1036), (False, None))
        self.assertEqual(awaits((1000, True), None, 1010), (False, None))  # who was asked has left

    def test_he_grows_impatient_in_stages(self):
        faces = lambda ending: [(figure.impatience((1000, True), 1000 + after, ending) or [None])[0] for after in (5, 15, 25, 40, 55)]
        self.assertEqual(faces("walks off"), [None, "curious", "working", "determined", "determined"])
        self.assertEqual(faces("falls asleep"), [None, "curious", "working", "determined", "asleep"])
        self.assertIsNone(figure.impatience((1000, False), 1040, "walks off"))  # nobody has been asked yet
        self.assertTrue(figure.awaits_answer((1000, True), {"doing": "working"}, 1100, figure.WAITS["falls asleep"])[0])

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


if __name__ == "__main__":
    unittest.main()
