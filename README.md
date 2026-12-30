# Spoken replies

Speaks Claude's answers, questions and permission requests aloud on Windows, with
a local Kokoro voice. Each finished answer goes to Claude Haiku 5.5 once, which
either stays silent (routine notes) or words a one to three sentence version.
Claude's first line to a new message is spoken at once, as written, without Haiku.

Four menus sit above the message box, with
"Read all", or stop while speaking, on the right:

- Replies. Off; Basic (no Haiku calls: short answers are read in full, long ones give their
  first sentence and question); or Smart (Haiku picks what is worth saying
  and shortens it).
- Thoughts, for the lines Claude writes between steps. Off; All (word for word); or
  Smart (Haiku judges each note, one call per note, and says it or keeps it internal).
- When to speak, by whether you can see the Claude window: it is in front, or at least half of
  it is uncovered. Always; Critical (everything while you can see it, only critical things
  otherwise, judged by Haiku); Away (only when you cannot see it); or Front (only when you can). Direct replies to your last message, questions and permission requests are critical.
- Voice: which voice speaks.

Hidden and off by default: Reasons (one sentence on why), Thinking text, and thoughts drawn
from Claude's thinking itself. The desktop app did not send that text as of 2026-12-30.
The plugin setting `thinkingFeatures` brings them back.

Speaking speed is in the plugin's settings.

Needs `~/.claude-speech` with a Python environment (`venv`, holding `kokoro-onnx`
and `sounddevice`), `kokoro-v1.0.int8.onnx` and `voices-v1.0.bin`.
Timings and faults, never message text, go to `~/.claude-speech/speech.log`.
