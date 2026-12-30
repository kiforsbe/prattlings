# Spoken replies

A Claude Code plugin that speaks Claude's replies aloud on Windows, with a local
[Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) voice. Claude Haiku picks what is worth
saying and shortens it, and the voice says less when you are looking at something else.
If you like, a small character on your desktop says it, with feeling.

<p align="center">
  <img src="docs/images/avatars.png" alt="Sprocket the robot, Quill the owl, Baron Soot the black cat and Biscuit the tabby" width="700" />
</p>

Made for the Code tab of the Claude desktop app. Not affiliated with Anthropic.

## What you hear

- Claude's first line to a new message, at once and as written.
- A one to three sentence version of each finished answer.
- Questions and permission requests that wait on you.
- If you like, the lines Claude writes between steps.

A new message from you stops the voice. Subagents are never spoken.

## Controls

The row above the message box has **Replies**, **Avatar**, **Settings** and **Read all**.

| Menu | Choices |
|---|---|
| **Replies** | **Off**. **Basic**: no Haiku; short answers are read in full, long ones give their first sentence and closing question. **Smart**: Haiku picks what is worth saying and shortens it. |
| **Avatar** | A character, who brings his own voice. Or one of the entries named **Voice**: just that voice, without a character. |

**Settings** opens a panel beside the conversation; Escape or **Done** closes it. At its top:

- **Global**: the settings of every session, open or new, that has none of its own.
- **This session**: what you change here, in the row or in the avatar's right-click menu counts for
  this session only. **Reset to global** drops all of it.

It has those two menus and:

| Setting | Choices |
|---|---|
| **Thoughts** | For the lines between steps. **Off**. **All**: word for word. **Smart**: Haiku judges each one. |
| **When** | **Always**. **Critical**: everything while this session is in view, otherwise only what Haiku finds critical. **Away**: only when it is not in view. **Front**: only when it is. |
| **Models for Smart** | Which Claude model words the answers, and which judges the thoughts. Haiku costs least and is the default; Sonnet costs at least 20 times as much, Opus 40 and Fable 80. If the chosen one fails, Haiku words the answer. |
| **Voice** | The avatar's mumbling, his human voice, or any other. |
| **Speed** | How fast it speaks. |
| **Show** | Voice, bubbles, both, or silent thoughts. |

**Read all** reads the whole last answer; it turns into **Stop** while speaking.

A session is *in view* when it is the one selected in the app, and the Claude window is in front
or at least half uncovered. Direct replies to your last message, questions, permission requests
and failures are critical. Lines spoken as written are not judged, so they are only spoken in view.

When several sessions
have something to say, they take turns, each with its whole answer; the character on the desktop
changes with them.

## Avatars

| | Character | Mumbles in | Human voice |
|---|---|---|---|
| **Sprocket** | An eager little robot who sees the world as a machine | Beep-speak | Puck |
| **Quill** | A scholarly owl with dry wit and good manners | Hoot-talk | George |
| **Baron Soot** | A sarcastic black cat with stalled plans for world domination | Sinister purring | Onyx |
| **Biscuit** | A cuddly tabby who loves you, naps and dinner | Mrrps and meows | Bella |

Each has his own lines, noises and gestures, and Haiku words your summaries the way he would talk.
They mumble, one sound for each syllable, until you give them their human voice in the right-click
menu. The words appear in a bubble that fits them: a speech bubble for answers, a thought bubble for the lines between steps. With **Smart**,
Haiku also picks a feeling for every sentence: happy, surprised, sorry, proud, curious, sheepish,
determined, worried or calm.

- Hold Ctrl and drag him anywhere.
- Click him to stop him talking. Click him when he is quiet and he feels it: he may be ticklish,
  grumpy or flattered, and if you keep going something special happens.
- Every session with an avatar has its own head. They stand in one stack, and whoever speaks comes
  to the front. Right-click and untick **Stack the avatars** to give each a place of his own.
- Right-click him to give him another voice, to choose voice, bubbles or both (or silent thoughts), move him to a corner, make him larger, mirror him, hang him upside down, keep
  him on top or not, let clicks go through him (hold Ctrl to reach him again), or hide him. Choosing
  an avatar in the menu brings him back.
- A cloud with dots over his head: Claude is working. With an hourglass: it has answered, but something
  still runs in the background. When nothing happens for 5 minutes he falls asleep, after 15 he
  leaves, and he comes back when something does. **Settings** has the time, and **Send to sleep** in his right-click menu does it now.
- He keeps out of the way of full-screen games and films, and leaves when Claude is closed.

An avatar is a folder with a JSON file and a picture. [Make your own](avatars/README.md).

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
- What an avatar says is passed on in memory and never written to disk.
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
