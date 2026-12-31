"""The scripts of the make-avatar skill, with a drawn face and without the image model (needs numpy and pillow)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "make-avatar" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "host")]
import draw  # noqa: E402
import figure  # noqa: E402
import install  # noqa: E402

try:
    from PIL import Image, ImageDraw
    import numpy as np
    import sheet
except ImportError:  # the speech environment has no pillow
    sheet = None

WHO = {"who": "a snowman", "look": "Round.", "fixed": "hat", "free": "both arms"}


def face(mouth="closed", eyes="open", shift=0):
    """A snowman of 400 pixels on magenta."""
    picture = Image.new("RGB", (400, 400), "#ff00ff")
    pen = ImageDraw.Draw(picture)
    at = lambda *box: tuple(n + (0 if i % 2 else shift) for i, n in enumerate(box))
    pen.rectangle(at(90, 250, 310, 380), fill="#eeeeee", outline="black", width=5)
    pen.ellipse(at(100, 40, 300, 270), fill="#ffffff", outline="black", width=5)
    pen.rectangle(at(140, 20, 260, 70), fill="#222222")
    for x in (150, 220):
        pen.ellipse(at(x, 110, x + 30, 140), fill="black") if eyes == "open" else pen.line(at(x, 125, x + 30, 125), fill="black", width=5)
    pen.ellipse(at(165, 180, 235, 235), fill="#a01010") if mouth == "open" else pen.line(at(170, 200, 230, 200), fill="black", width=5)
    return picture


def figure_size(cells, cell):
    rows, columns = np.nonzero(cells[:cell[1], :cell[0], 3])
    return int(np.ptp(rows)), int(np.ptp(columns))


class Words(unittest.TestCase):
    def test_a_photo_is_only_mentioned_when_there_is_one(self):
        self.assertNotIn("photograph", draw.first_prompt(WHO))
        self.assertIn("photograph", draw.first_prompt({**WHO, "photo": "me.jpg"}))

    def test_every_face_has_words_and_its_own_gesture_goes_first(self):
        for name in draw.FACES:
            self.assertIn("a snowman", draw.face_prompt(WHO, name))
        self.assertIn("the hat flies up", draw.face_prompt({**WHO, "gestures": {"happy": "the hat flies up"}}, "happy"))
        self.assertIn("#00FF00", draw.face_prompt({**WHO, "background": "green"}, "sorry"))


    def test_a_style_is_a_name_or_words(self):
        for style, words in ((None, "watercolour"), ("clay", "stop-motion"), ("like a woodcut", "Style: like a woodcut")):
            self.assertIn(words, draw.first_prompt({**WHO, "style": style}))

    def test_the_picked_portrait_becomes_the_first_and_faces_of_another_are_not_mixed_in(self):
        with tempfile.TemporaryDirectory() as place:
            folder = Path(place)
            (folder / "first-clay.png").write_bytes(b"clay")
            draw.pick(folder, WHO, "clay")
            self.assertEqual((folder / "first.png").read_bytes(), b"clay")
            self.assertEqual(json.loads((folder / "character.json").read_text())["style"], "clay")
            with self.assertRaises(SystemExit):
                draw.pick(folder, WHO, "ink")
            (folder / "open.png").touch()
            with self.assertRaises(SystemExit):
                draw.pick(folder, WHO, "clay")


@unittest.skipUnless(sheet, "needs pillow")
class Sheet(unittest.TestCase):
    def setUp(self):
        place = tempfile.TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.folder = Path(place.name)
        for name, picture in (("first", face()), ("open", face("open")), ("blink", face(eyes="closed", shift=6))):
            picture.save(self.folder / f"{name}.png")

    def cell(self):
        """How large one is in the file."""
        look = figure.load_avatar(self.folder)
        self.assertEqual(look["scale"], sheet.SCALE)
        return [n * sheet.SCALE for n in look["cell"]]

    def cells(self):
        return np.array(Image.open(self.folder / "sheet.png").convert("RGBA")).astype(int)

    def test_faces_line_up_and_only_the_mouth_opens(self):
        sheet.make(self.folder, 240, False)
        cells = self.cells()
        wide, high = self.cell()
        self.assertEqual(cells.shape, (2 * high, 2 * wide, 4))
        self.assertLessEqual(set(np.unique(cells[..., 3])), {0, 255})
        differs = lambda a, b: (np.abs(a - b).max(2) > 60)
        first, opened, blink = cells[:high, :wide], cells[:high, wide:], cells[high:, :wide]
        rows, _ = np.nonzero(differs(first, opened))
        self.assertGreater(rows.min(), 0.36 * high)  # below the eyes
        self.assertLess(rows.max(), 0.68 * high)
        rows, _ = np.nonzero(differs(first, blink))
        self.assertLess(rows.max(), 0.4 * high)  # it was moved back: only the eyes are different

    def test_everybody_is_equally_large_and_wide_poses_get_a_wider_cell(self):
        sheet.make(self.folder, 240, False)
        before = self.cell()
        small = figure_size(self.cells(), before)
        for name in ("first", "open", "blink"):  # drawn half as large, and in one pose he stretches out an arm
            picture = Image.open(self.folder / f"{name}.png")
            tiny = Image.new("RGB", (400, 400), "#ff00ff")
            tiny.paste(picture.resize((240, 240)), (80, 150))
            picture.close()
            tiny.save(self.folder / f"{name}.png")
        with Image.open(self.folder / "first.png") as picture:
            ImageDraw.Draw(picture).rectangle((200, 300, 395, 320), fill="#884400")
            picture.save(self.folder / "happy.png")
        sheet.make(self.folder, 240, False)
        wide = self.cell()
        self.assertGreater(wide[0], before[0])
        for before, now in zip(small, figure_size(self.cells(), wide)):
            self.assertAlmostEqual(before, now, delta=5 * sheet.SCALE)

    def test_the_preview_shows_every_portrait_once(self):
        face().save(self.folder / "first-clay.png")
        face("open").save(self.folder / "first-pixel.png")
        face("open").save(self.folder / "first-clay-old.png")
        sheet.portraits(self.folder, 240)  # first.png is the one in clay
        with Image.open(self.folder / "portraits.png") as shown:
            self.assertEqual(shown.size, (2 * 264, 540))

    def test_what_was_written_by_hand_is_kept_and_he_can_be_loaded(self):
        (self.folder / "avatar.json").write_text(json.dumps({"name": "Frosty"}))
        sheet.make(self.folder, 240, True)
        look = figure.load_avatar(self.folder)
        self.assertEqual((look["name"], look["poses"]["idle"]), ("Frosty", {"rows": [0], "blink": [1]}))
        self.assertNotIn("happy", look["poses"])

    def test_an_eye_close_to_the_mouth_does_not_come_along(self):
        def with_eye(picture, is_open):  # a second look at the left eye, right above the corner of the mouth
            pen = ImageDraw.Draw(picture)
            pen.ellipse((140, 150, 170, 178), fill="black" if is_open else "white")
            return picture
        for name, mouth, is_open in (("first", "closed", True), ("open", "open", True), ("blink", "closed", False)):
            with_eye(face(mouth), is_open).save(self.folder / f"{name}.png")
        sheet.make(self.folder, 240, False)
        cells = self.cells()
        wide, high = self.cell()
        closed, speaks = cells[high:, :wide], cells[high:, wide:]
        self.assertEqual(int((np.abs(closed - speaks).max(2)[:int(0.45 * high), :int(0.42 * wide)] > 60).sum()), 0)

    def test_a_wide_smile_goes_when_he_speaks_and_an_arm_at_the_chin_stays(self):
        smile = face("open")
        ImageDraw.Draw(smile).ellipse((165, 180, 235, 235), fill="#ffffff")
        ImageDraw.Draw(smile).arc((114, 130, 286, 232), 10, 170, fill="black", width=5)  # much wider than the open mouth
        ImageDraw.Draw(smile).rectangle((20, 262, 180, 285), fill="#3050c0")  # an arm, which mostly lies elsewhere
        smile.save(self.folder / "happy.png")
        sheet.make(self.folder, 240, False)
        cells, (wide, high) = self.cells(), self.cell()
        row = figure.load_avatar(self.folder)["poses"]["happy"]["rows"][0] * high
        closed, speaks = cells[row:row + high, :wide], cells[row:row + high, wide:]
        dark = lambda cell, a, b: int((cell[int(0.36 * high):int(0.62 * high), int(a * wide):int(b * wide), :3].max(2) < 60).sum())
        for a, b in ((0.18, 0.34), (0.66, 0.82)):  # both ends of the smile
            outline = dark(cells[:high, :wide], a, b)  # what is dark there without a smile
            smiles = dark(closed, a, b) - outline
            self.assertGreater(smiles, 100)
            self.assertLess(dark(speaks, a, b) - outline, 0.1 * smiles)
        blue = lambda cell: int(((cell[..., 2] > 150) & (cell[..., 0] < 90)).sum())
        self.assertGreater(blue(speaks), 0.97 * blue(closed))

    def test_the_same_mouth_twice_is_refused(self):
        shutil.copyfile(self.folder / "first.png", self.folder / "open.png")
        with self.assertRaises(SystemExit):
            sheet.make(self.folder, 240, False)


class Install(unittest.TestCase):
    def test_the_avatars_here_pass(self):
        for name in ("robot", "owl", "cat", "tabby", "octopus"):
            self.assertEqual(install.problems(ROOT / "avatars" / name), ([], []), name)

    def test_it_says_what_is_wrong(self):
        with tempfile.TemporaryDirectory() as place:
            folder = Path(place) / "him"
            shutil.copytree(ROOT / "avatars" / "robot", folder)
            good = json.loads((folder / "avatar.json").read_text(encoding="utf-8"))
            for change, words in (
                ({"name": ""}, "name"), ({"manner": "x" * 401}, "400"), ({"image": "no.png"}, "sheet.py"),
                ({"lines": {"hello": [{"say": "Hi", "mood": "bored"}]}}, "bored"),
                ({"lines": {"hello": [{"say": "Hi", "sound": "pop"}]}}, "no sounds"),
                ({"pokes": [[{"say": "Hi", "sound": "../pop"}]]}, "no sound"), ({"pokes": [[{"say": "Hi", "show": "knock"}]]}, "things"),
            ):
                (folder / "avatar.json").write_text(json.dumps({**good, **change}))
                self.assertIn(words, " ".join(install.problems(folder)[0]))

    def test_only_what_he_needs_is_copied_and_nobody_is_overwritten(self):
        with tempfile.TemporaryDirectory() as place:
            folder = Path(place) / "work"
            shutil.copytree(ROOT / "avatars" / "robot", folder)
            (folder / "photo.jpg").write_bytes(b"private")
            run = lambda *more: subprocess.run([sys.executable, SCRIPTS / "install.py", folder, "--home", place, *more], capture_output=True, text=True)
            self.assertEqual(run("--as", "me").returncode, 0)
            self.assertEqual({file.name for file in (Path(place) / "avatars" / "me").iterdir()}, {"avatar.json", "sheet.png"})
            self.assertIn("there already", run("--as", "me").stderr)
            self.assertEqual(run("--as", "me", "--replace").returncode, 0)
            self.assertIn("added", run("--as", "me", "--style", "clay").stdout)
            self.assertIn("there already", run("--as", "me", "--style", "clay").stderr)
            self.assertIn("usual style", run("--as", "me", "--style", "usual").stderr)
            self.assertEqual(run("--as", "me", "--replace").returncode, 0)  # which keeps the other style
            look = figure.load_avatar(Path(place) / "avatars" / "me", "clay")
            self.assertEqual((Path(look["image"]).name, look["usual"]), ("style-clay.png", "usual"))
            self.assertEqual(run("--as", "me", "--replace", "--person").returncode, 0)
            self.assertTrue(json.loads((Path(place) / "avatars" / "me" / "avatar.json").read_text(encoding="utf-8"))["person"])
            for bad in ("robot", "../me", "Me"):
                self.assertNotEqual(run("--as", bad).returncode, 0)


if __name__ == "__main__":
    unittest.main()
