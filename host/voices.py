"""The voices there are: Kokoro's, and mumbling."""
import re
import zipfile
from pathlib import Path

BLEEP = "bleep"
VOICE = re.compile("bleep|[ab][fm]_[a-z]+")


def is_voice(name):
    return isinstance(name, str) and bool(VOICE.fullmatch(name))


def english_voices(home):
    """{"US, female": ["af_heart", ...], ...} as they are in the voices file."""
    try:
        with zipfile.ZipFile(Path(home) / "voices-v1.0.bin") as file:
            names = sorted(Path(name).stem for name in file.namelist())
    except (OSError, zipfile.BadZipFile):
        return {}
    kinds = {"af": "US, female", "am": "US, male", "bf": "UK, female", "bm": "UK, male"}
    return {kind: [name for name in names if name.startswith(start + "_")] for start, kind in kinds.items()}
