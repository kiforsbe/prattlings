# Prattlings

**Claude talks. You talk back. A sarcastic cat has opinions.**

Prattlings are small characters on your Windows desktop who tell you what Claude is up to, out loud and each in his own way.
Call one by name, say what you want, and it goes to the right session. Voices and speech recognition run on your own computer.

It is a plugin for Claude Code, and other programs can use the characters too. Claude Haiku picks what is worth saying and
shortens it, and they say less when you are looking at something else. If you want no characters, a plain voice will do.

<p align="center">
  <img src="docs/images/avatars.png" alt="Sprocket the robot, Quill the owl, Baron Soot the black cat, Biscuit the tabby and Otto Levers the octopus" width="800" />
</p>

Made for the Code tab of the Claude desktop app. Not affiliated with Anthropic.

## What you hear

- Claude's first line to a new message, at once and as written, after a word or two of the avatar's own.
- A one to three sentence version of each finished answer.
- Questions and permission requests that wait on you.
- If you like, the lines Claude writes between steps.

A new message from you stops the voice. Subagents are never spoken.

## Controls

The row above the message box has **Replies**, **Claude**, **Settings** and **Read all**, which reads
the whole last answer and turns into **Stop** while speaking.

| Menu | Choices |
|---|---|
| **Replies** | **Off**: no voice, and no avatar. **Basic**: no Haiku; short answers are read in full, long ones give their first sentence and closing question. **Smart**: Haiku picks what is worth saying and shortens it. |
| **Claude** | Who speaks for Claude in this session: a character, who brings his own voice. Or one of the entries named **Voice**: just that voice, without a character. **Off** is the same as under **Replies**, and whoever you pick switches it on again. |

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
| **Show** | Voice, bubbles, both, or silent thoughts: answers are spoken, thoughts only appear in a bubble. |
| **Hides** | How long nothing must happen before the avatar leaves: 5, 15, 30 or 60 minutes, or never. |
| **Banter** | Off until you choose it. Idle avatars chat with each other by chance, about every four minutes or every minute, aloud or in bubbles only; one who is alone mutters. They stop the moment Claude works or speaks, or you talk to one of them, and stay silent during games and films. No credits. |

A session is *in view* when it is the one selected in the app, and the Claude window is in front
or at least half uncovered. Direct replies to your last message, questions, permission requests
and failures are critical. Lines spoken as written are not judged, so they are only spoken in view.

When several sessions have something to say, they take turns, each with its whole answer.

## Avatars

| | Character | Mumbles in | Human voice |
|---|---|---|---|
| **Sprocket** | An eager little robot who sees the world as a machine | Beep-speak | Puck |
| **Quill** | A scholarly owl with dry wit and good manners | Hoot-talk | George |
| **Baron Soot** | A sarcastic black cat with stalled plans for world domination | Sinister purring | Onyx |
| **Biscuit** | A cuddly tabby who loves you, naps and dinner | Mrrps and meows | Bella |
| **Otto Levers** | An over-eager octopus in a signal box, who pulls first and reads the label after | Bubble-talk | Lewis |

Each has his own lines, noises and gestures, and with **Smart**, Haiku words your summaries the way he
would talk and picks a feeling for every sentence. Facts, failures and questions stay as they are.
They mumble, one sound for each syllable, until you give them their human voice; only Otto starts with his. He also comes in two
**Styles**, clay and comic. The words appear in
a speech bubble for answers and a thought bubble for the lines between steps.

**What he shows you**

| | |
|---|---|
| A cloud with moving dots | Claude is working |
| A cloud with an hourglass | Claude has answered, but something still runs in the background |
| A curious look | Claude waits for you |
| Zs | Nothing has happened for 5 minutes |
| He leaves | Nothing has happened for 15 minutes, or as set under **Hides**; he comes back when something does |

**What you can do with him**

- Hold Ctrl and drag him anywhere.
- Click him to stop him talking. Click him when he is quiet and he feels it: he may be ticklish,
  grumpy or flattered, and if you keep going something special happens.
- Every session with an avatar has its own head. They stand in one stack, and whoever speaks comes
  to the front. Right-click and untick **Stack the avatars** to give each a place of his own.
- Right-click him for the rest: his voice, voice or bubbles, a corner to stand in, his size, mirroring,
  hanging upside down, staying on top, letting clicks through (Ctrl reaches him again), sending him
  to sleep, or making him the default for all sessions.
- **Hide all avatars** hides them until you choose one in the **Claude** menu.
- He keeps out of the way of full-screen games and films, and leaves when Claude is closed.

An avatar is a folder with a JSON file and a picture. [Make your own](avatars/README.md).

## Setup

Needs Windows, a Claude Code version with hooks modules (built on 2.1.358) and
[uv](https://docs.astral.sh/uv/).

1. Clone this repository and run its setup. It installs a Python environment and the Kokoro model in `~/.claude-speech`,
   about 230 MB. The folder is separate because Windows does not load the speech libraries from a very long path.

   ```powershell
   git clone https://github.com/kiforsbe/prattlings
   ```

   ```powershell
   ./prattlings/scripts/setup.ps1
   ```

2. Install the plugin. In a Code session, type:

   ```
   /plugin install prattlings --marketplace kiforsbe/prattlings
   ```

   Or run it from the clone, to change it: in `~/.claude/settings.json`, set
   `{ "env": { "CLAUDE_CODE_PLUGIN_DIRS": "C:/path/to/prattlings" } }`.

3. Start a new Code session. Sessions already open need a full restart of the app.

## Talking to Claude

Choose a model under **Talking to Claude** in the settings panel. It is downloaded once, and nothing you say leaves
your computer.

| | Moonshine | Parakeet |
|---|---|---|
| Languages | English | 25 European ones. Good in English, weaker in Swedish |
| Your words appear | While you speak | When you have finished |
| Download, and memory while in use | 160 MB, 350 MB | 660 MB, 1.5 GB |

Then click an avatar and speak. Everybody falls silent, and he shows what he hears. A pause of a second and a half
finishes, and another click does so at once. A right-click throws away what you said, and so does "ignore that" or "never
mind" at the end. Your words land in the message box of his session, or wait until you open it. With **When heard** on **Send** they go to Claude after half a second, unless you click him.

Switch on **Comes when called**, and you need no click: "Hey Baron Soot, run the tests again." The name also chooses the
session. For this the microphone is open all the time, and Windows shows it. A tiny model on your computer looks for the
names in what it hears, and the rest is forgotten at once. He misses his name now and then, and seldom comes for
nothing; "Hey" helps. Each also comes to nicknames:

| | Also comes to |
|---|---|
| Baron Soot | "Your Grumpiness", "Black Cat", "Hey Baron" |
| Quill | "Professor Quill", "Hey Professor" |
| Biscuit | "Kitty Cat", "Biscuit Cat", "Hey Cookie" |
| Sprocket | "Little Robot", "Hey Robot", "Sprocky" |
| Otto Levers | "Signal Man", "Hey Otto", "Mister Levers" |

**Shift** and click teases him, as a click does while no model is chosen.

## An avatar of your own

Ask Claude: "Make an avatar of my dog", with a picture, or describe an invented character. Choose a style, or
several to compare: ink, pixel art, clay, comic, flat, anime, crayon, plush, or your own idea. You see a preview first, as large as on
the desktop. Once you say yes, Claude draws thirteen faces and asks you about the character meanwhile: what it wants, how it talks, what it gets wrong.
Then it writes lines of its own for it, and puts it in the avatar menu.

![One wizard in eight styles](skills/make-avatar/styles.png)

- An avatar **of you** does not speak for Claude. He comes up across from the one you talk to when you speak, and shows what you
  say in his bubble. He turns so that the two look at each other, waits for the answer, and leaves a little after it. If it takes long he grows impatient, until he falls asleep or walks off. **Comes up** can also
  have him there when somebody else speaks, or always. **Sits** says where: across the screen, where one of you may pull up a megaphone, closer at a conference or
  dinner table, or side by side, with or without a podcast desk. Right-click either avatar and choose
  **Not in this session** to do without him there. Choose him and his style under **You** in the settings panel, or right-click
  him. Drag him with Ctrl.
- It needs the [Codex CLI](https://github.com/openai/codex), signed in. The fourteen pictures take five to ten minutes and count against
  your ChatGPT plan.
- A photo is sent to OpenAI's image model to be drawn after. Claude asks before it does that. A description works too.
- It stays on your computer, in `~/.claude-speech/avatars`.

## Avatars for your other programs

Any program or script on your computer can use them as well, while a Claude session is open:

```powershell
curl.exe http://127.0.0.1:47800/v1/say --json '{"client": "backup tool", "avatar": "robot", "text": "The backup is done."}'
```

[Writing your own client](docs/CLIENTS.md) shows the rest: avatars that work, wait and react to clicks, with
examples in Python and Node.

Other AIs can speak too: [a skill and an MCP server](ai/README.md) are ready to use.

## Cost and privacy

- Speech is generated on your computer. One program speaks for all sessions. It listens on this computer
  only: other computers cannot reach it, and websites are refused. [Security](SECURITY.md) has the
  details.
- **Smart** sends your last message, Claude's reply or note, and the avatar's character to the model
  chosen under **Models for Smart**, through Claude Code's own sign-in: one small call per spoken
  answer, and one per note with Thoughts on Smart. **Off** and **Basic** make no calls.
- A typical answer costs about 0.02 cents with Haiku, the default. That is an estimate at the list
  prices of December 2026; the other models cost at least 20 to 80 times as much.
- To tell whether Claude is in view, the plugin checks which program owns each window and what
  covers Claude's. It takes no screenshots and reads no window titles or contents.
- What an avatar says is never written to disk.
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
