# Spoken replies

A Claude Code plugin that speaks Claude's replies aloud on Windows, with a local
[Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) voice. Claude Haiku picks what is worth
saying and shortens it, and the voice says less when you are looking at something else.

Made for the Code tab of the Claude desktop app. Not affiliated with Anthropic.

## What you hear

- Claude's first line to a new message, at once and as written.
- A one to three sentence version of each finished answer.
- Questions and permission requests that wait on you.
- If you like, the lines Claude writes between steps.

A new message from you stops the voice. Subagents are never spoken.

## Controls

The row above the message box:

| Menu | Choices |
|---|---|
| **Replies** | **Off**. **Basic**: no Haiku; short answers are read in full, long ones give their first sentence and closing question. **Smart**: Haiku picks what is worth saying and shortens it. |
| **Thoughts** | For the lines between steps. **Off**. **All**: word for word. **Smart**: Haiku judges each one. |
| **When** | **Always**. **Critical**: everything while this session is in view, otherwise only what Haiku finds critical. **Away**: only when it is not in view. **Front**: only when it is. |
| **Voice** | The 28 English voices. |

**Read all** reads the whole last answer; it turns into **Stop** while speaking.

A session is *in view* when it is the one selected in the app, and the Claude window is in front
or at least half uncovered. Direct replies to your last message, questions, permission requests
and failures are critical. Lines spoken as written are not judged, so they are only spoken in view.

Speaking speed is in the plugin's settings.

## Setup

Needs Windows, a Claude Code version with hooks modules (built on 2.1.358) and
[uv](https://docs.astral.sh/uv/).

1. Clone this repository and run `scripts/setup.ps1`. It installs a Python environment and the
   Kokoro model in `~/.claude-speech`, about 230 MB. The folder is separate because Windows does
   not load the speech libraries from a very long path.
2. In `~/.claude/settings.json`, point Claude Code at the clone:

   ```json
   { "env": { "CLAUDE_CODE_PLUGIN_DIRS": "C:/path/to/spokenreplies" } }
   ```

3. Start a new Code session. Sessions already open need a full restart of the app.

## Cost and privacy

- Speech is generated on your computer. The program that speaks opens no network port.
- **Smart** sends your last message and Claude's reply or note to Claude Haiku 5.5, through Claude
  Code's own sign-in: one small call per spoken answer, and one per note with Thoughts on Smart.
  **Off** and **Basic** make no calls.
- To tell whether Claude is in view, the plugin checks which program owns each window and what
  covers Claude's. It takes no screenshots and reads no window titles or contents.
- `~/.claude-speech/speech.log` holds timings, faults and whether Claude was in view, never text.

## Help and feedback

See [SUPPORT.md](SUPPORT.md) when the voice is quiet, and [SECURITY.md](SECURITY.md) to report a
vulnerability.

## For developers and contributors

[Contributing](CONTRIBUTING.md) · [Developer guide](DEVELOPERS.md) ·
[Architecture](ARCHITECTURE.md) · [Changelog](CHANGELOG.md)

## License

[MIT](LICENSE). The model and Python packages that setup installs have their own licenses; see
[third-party components](THIRD_PARTY_NOTICES.md).
