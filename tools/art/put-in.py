"""Puts what the make-avatar skill has drawn into an avatar of this project: python tools/art/put-in.py <folder> <name>

After sheet.py. The picture and where its bubble points are replaced; words, voice and how he moves in each pose are kept.
"""
import json
import re
import shutil
import sys
from pathlib import Path


def main(folder, name):
    place = Path(__file__).resolve().parents[2] / "avatars" / name
    new = json.loads((folder / "avatar.json").read_text(encoding="utf-8"))
    text = (place / "avatar.json").read_text(encoding="utf-8")
    known = json.loads(text)["poses"]
    poses = {pose: {**{k: v for k, v in known.get(pose, {}).items() if k in ("move", "seconds")}, **{k: v for k, v in how.items() if k != "move" or pose not in known}} for pose, how in new["poses"].items()}
    lines = ",\n".join(f"    {json.dumps(pose)}: {json.dumps(how)}" for pose, how in poses.items())
    start = text.index('  "poses": {')
    end = text.index("\n  }", start) + 4
    text = text[:start] + '  "poses": {\n' + lines + "\n  }" + text[end:]
    for field in ("cell", "still", "head"):
        text = re.sub(rf'"{field}": (\[[^\]]*\]|\d+)', f'"{field}": {json.dumps(new[field])}', text, count=1)
    text = re.sub(r'"credit": "[^"]*"', '"credit": "Drawn with an image model by the make-avatar skill"', text, count=1)
    text = re.sub(r'"image": "sheet.png",\n(  "scale": \d+,\n)?', f'"image": "sheet.png",\n  "scale": {new["scale"]},\n', text, count=1)
    json.loads(text)
    (place / "avatar.json").write_text(text, encoding="utf-8", newline="\n")
    shutil.copyfile(folder / "sheet.png", place / "sheet.png")


main(Path(sys.argv[1]), sys.argv[2])
