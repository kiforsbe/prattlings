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

The avatars' pictures were generated with an image model from the prompts in `tools/art`. Their noises
are computed by `tools/make-sounds.py`.

phonemizer and eSpeak NG are GPL. Anyone who distributes this plugin bundled with the installed
Python environment needs to follow the GPL for that bundle.

This list describes the packages as installed on 2026-12-30; it is not legal advice.
