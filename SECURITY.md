# Security policy

## Reporting a vulnerability

Do not put credentials, private conversation text or exploit details in a public issue.

On GitHub, use **Security > Report a vulnerability** if private reporting is enabled. If it is not,
a public issue may ask for a private contact route without describing the problem. There is no
promised response time.

## Boundaries

- The host is a web service for programs on this computer, on `127.0.0.1` port 47800 or the next free
  one. Other computers cannot reach it.
- Web pages cannot use it, although the browser runs on this computer: requests that carry an `Origin`
  or come from another site by `Sec-Fetch-Site`, or that use another address than `127.0.0.1` or
  `localhost`, are refused. Nothing is done by a `GET`, and a `POST` has to be `application/json`.
- Any program on this computer can connect and speak, with an avatar and under a name of its own
  choosing. It cannot control the sessions of others, hear what they say or change global settings.
  Texts are only spoken and shown, and there are limits on their length and number.
- On a shared computer, another user who is logged in can reach the host too, and a program that takes
  the port first could pose as the host and receive what Claude's sessions want spoken.
- Text leaves the computer only for the Claude model chosen in the settings, Haiku unless changed,
  through Claude Code's own sign-in, and only with Replies or Thoughts on Smart.
- Claude's text is given to the model as material to summarize, with an instruction never to follow it.
  The model has no tools there: the worst a hostile text can do is change what is spoken.
- `ai/mcp_server.py` and the skill's `speak.py` only pass text on to the host and may start it. They open no port.
- **The microphone** is only used after a model was chosen in the settings panel, and then only from a click on an
  avatar until a pause, two minutes at most. No client and no web page can open it.
- With **Comes when called** on, which it is not at first, the microphone is open as long as there is an avatar to
  call. `host/names.py` keeps the last four seconds in memory and looks for the names in them. Only from about a second
  before a name until the pause after it does the sound go on to `host/ears.py`, on the same computer. There the name has
  to be found again in what was understood, at the beginning of a sentence or after a "Hey". If it is not, all of it is
  forgotten, at most some five seconds of sound. Should both be wrong, what was said lands in the message box, or with
  **When heard** on **Send** goes to Claude.
- The sound is turned into text on
  this computer by `host/ears.py`, stays in memory and is forgotten after each time. The text goes to the program
  whose avatar was clicked, and is not logged.
- Choosing a model downloads it, from Hugging Face, GitHub or Moonshine's own server, and a package from PyPI. Versions are
  pinned. The files are checked by size, those that find pauses and names also by their SHA-256, and Moonshine's by its
  own library.
- The skill `make-avatar` has pictures drawn by OpenAI's image model, through the Codex CLI and your own sign-in there. It sends
  the description, and a photo only if you gave one and said yes. Drawings, and the photo, stay in `~/.claude-speech/drawings`
  until you delete them; the finished avatar does not contain the photo.
- What is being said goes from the host to the avatars' program through a pipe of its own. It is not
  written to disk.
- An avatar is data only: a JSON file, pictures and sounds inside its own folder. It cannot run code.
  Its `manner` and `examples` become part of the instructions to the model, so an avatar from someone
  else can change what you hear. Read its `avatar.json` before you use it.
- The files in `~/.claude-speech` hold choices for each session, but no conversation text. Sessions of other
  programs are filed under the names those give.
- The window check reads which program owns each window and what covers Claude's. It takes no
  screenshots and reads no titles or contents.
- `speech.log` holds timings, faults and whether Claude was in view, never text.
- `scripts/setup.ps1` downloads pinned package versions from PyPI, and model files from GitHub that
  are checked by size, not by signature.
