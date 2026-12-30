# Third-party components

The source in this repository is licensed under [MIT](LICENSE). It contains none of the components
below; `scripts/setup.ps1` downloads them to the user's computer, under their own licenses.

| Component | License |
|---|---|
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) model and voices | Apache-2.0 |
| [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) 0.7.0 | MIT |
| [onnxruntime](https://github.com/microsoft/onnxruntime) | MIT |
| [sounddevice](https://github.com/spatialaudio/python-sounddevice) 0.5.6, with PortAudio | MIT |
| [phonemizer](https://github.com/bootphon/phonemizer) | GPL-3.0 |
| [eSpeak NG](https://github.com/espeak-ng/espeak-ng), through espeakng-loader | GPL-3.0 |
| numpy, protobuf, joblib, cloudpickle, pycparser | BSD-3-Clause and compatible |
| attrs, cffi, dlinfo, flatbuffers, packaging, typing_extensions | MIT, Apache-2.0, BSD or PSF |

Only when a model that listens is chosen in the settings panel, the host downloads these as well:

| Component | License |
|---|---|
| [Moonshine](https://github.com/moonshine-ai/moonshine) Small Streaming, English, and moonshine-voice 0.1.6 | MIT |
| [Parakeet TDT 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) by NVIDIA, in the [ONNX version](https://huggingface.co/istupakov/parakeet-tdt-0.6b-v3-onnx) by istupakov, made smaller (int8) | CC-BY-4.0 |
| [onnx-asr](https://github.com/istupakov/onnx-asr) 0.13.0 | MIT |
| [Keyword model](https://github.com/k2-fsa/sherpa-onnx/releases/tag/kws-models) zipformer-gigaspeech-3.3M, for calling by name, and [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 2.0.4 | Apache-2.0 |
| [sentencepiece](https://github.com/google/sentencepiece) 0.2.3, for the same | Apache-2.0 |
| [Silero VAD](https://github.com/snakers4/silero-vad) 6.2.1 | MIT |

The skill `make-avatar` uses the [Codex CLI](https://github.com/openai/codex) (Apache-2.0), which you install yourself, and lets uv fetch
[Pillow](https://github.com/python-pillow/Pillow) (MIT-CMU) and numpy.

The pictures of the avatars and tables were generated with OpenAI's image model from the descriptions in `tools/art`. The noises
are computed by `tools/make-sounds.py`.

phonemizer and eSpeak NG are GPL. Anyone who distributes this plugin bundled with the installed
Python environment needs to follow the GPL for that bundle.

This list describes the packages as installed on 2026-12-30; it is not legal advice.
