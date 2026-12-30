"""The models that turn speech into text: what they are, where they are kept and how they get here.

    python models.py <speech folder> <name>      fetches one, and says in JSON lines how far it is
"""
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

PARAKEET = "https://huggingface.co/istupakov/parakeet-tdt-0.6b-v3-onnx/resolve/14bad591109f9512ad41f964d38c55b3c5d4a67e/"
SILERO = "https://github.com/snakers4/silero-vad/raw/v6.2.1/src/silero_vad/data/silero_vad.onnx"
# Hears whether somebody speaks at all. Both models need it. Its name, address, size and SHA-256.
PAUSES = ("silero_vad.onnx", SILERO, 2_327_524, "1a153a22f4509e292a94e67d6f9b85e8deb25b4988682b7e174c65279d8788e3")
MODELS = {
    "moonshine": {"package": "moonshine-voice==0.1.6", "module": "moonshine_voice", "files": ()},  # brings its own files
    "parakeet": {"package": "onnx-asr==0.13.0", "module": "onnx_asr", "files": (
        ("config.json", 221), ("vocab.txt", 93_939), ("nemo128.onnx", 138_778),
        ("decoder_joint-model.int8.onnx", 23_543_873), ("encoder-model.int8.onnx", 636_386_400),
    )},
}
# Hears nothing but the names of avatars. It is there for calling them, beside one of the others.
NAMES = {
    "packages": ("sherpa-onnx==2.0.4", "sentencepiece==0.2.3"), "module": "sherpa_onnx",
    "url": "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2",
    "digest": "f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a",
    "files": ("bpe.model", "tokens.txt", *(f"{part}-epoch-12-avg-2-chunk-16-left-64{small}.onnx" for part, small in (("encoder", ".int8"), ("decoder", ""), ("joiner", ".int8")))),
}


def folder_of(home, name):
    return Path(home) / "models" / name


def is_there(home, name):
    """Whether it can be used: the last thing that fetching leaves behind is a mark that all is there."""
    known = {**MODELS, "names": NAMES}
    return name in known and (folder_of(home, name) / "ready").exists() and importlib.util.find_spec(known[name]["module"]) is not None


def moonshine_files(home):
    """The folder with the model, deep in the one its library made."""
    return next((path.parent for path in folder_of(home, "moonshine").rglob("encoder.ort")), None)


def tell(**what):
    print(json.dumps(what), flush=True)


def download(url, path, size, digest=None, tick=lambda count: None):
    """Whole and right, or not at all."""
    if path.exists() and path.stat().st_size == size:
        return tick(size)
    part, found = path.with_name(path.name + ".part"), hashlib.sha256()
    with urllib.request.urlopen(url, timeout=60) as source, open(part, "wb") as file:
        while piece := source.read(1 << 20):
            file.write(piece)
            found.update(piece)
            tick(len(piece))
    if part.stat().st_size != size or digest and found.hexdigest() != digest:
        part.unlink()
        raise ValueError(f"{path.name} did not arrive as it should")
    part.replace(path)


def install(*packages):
    uv = shutil.which("uv") or next((str(path) for path in (Path.home() / ".local" / "bin").glob("uv*") if path.stem == "uv"), None)
    if not uv:
        raise FileNotFoundError("uv is needed: https://docs.astral.sh/uv/")
    quiet = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    done = subprocess.run([uv, "pip", "install", "--python", sys.executable, *packages], capture_output=True, text=True, **quiet)
    if done.returncode:
        raise RuntimeError((done.stderr.strip().splitlines() or ["the package could not be installed"])[-1][:200])


def fetch_names(home):
    folder = folder_of(home, "names")
    folder.mkdir(parents=True, exist_ok=True)
    install(*NAMES["packages"])
    packed = folder / "packed.tar.bz2"
    with urllib.request.urlopen(NAMES["url"], timeout=60) as source:
        data = source.read()
    if hashlib.sha256(data).hexdigest() != NAMES["digest"]:
        raise ValueError("the model for names did not arrive as it should")
    packed.write_bytes(data)
    with tarfile.open(packed) as pack:
        for member in pack:
            file = Path(member.name).name
            if member.isfile() and file in NAMES["files"]:  # by their names only, wherever the archive wants them
                (folder / file).write_bytes(pack.extractfile(member).read())
    packed.unlink()
    (folder / "ready").write_text("")


def fetch(home, name):
    if name == "names":
        return fetch_names(home)
    model, folder = MODELS[name], folder_of(home, name)
    folder.mkdir(parents=True, exist_ok=True)
    install(model["package"])
    tell(done=0.05)
    pauses, url, size, digest = PAUSES
    download(url, folder.parent / pauses, size, digest)
    if name == "moonshine":
        import moonshine_voice

        said = [0.0]

        def progress(fraction, _):
            if fraction - said[0] > 0.02:
                said[0] = fraction
                tell(done=round(0.05 + 0.95 * fraction, 2))

        moonshine_voice.get_model_for_language("en", moonshine_voice.ModelArch.SMALL_STREAMING, cache_root=folder, on_progress=progress)
        if not moonshine_files(home):
            raise FileNotFoundError("the model did not arrive")
    total, came = sum(size for _, size in model["files"]) or 1, [0, 0.0]

    def tick(count):
        came[0] += count
        if came[0] / total - came[1] > 0.01:
            came[1] = came[0] / total
            tell(done=round(0.05 + 0.95 * came[1], 2))

    for file, size in model["files"]:
        download(PARAKEET + file, folder / file, size, tick=tick)
    (folder / "ready").write_text("")


if __name__ == "__main__":
    try:
        fetch(Path(sys.argv[1]), sys.argv[2])
        tell(status="ready")
    except Exception as error:
        tell(status="failed", message=f"{type(error).__name__}: {error}"[:300])
