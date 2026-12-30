# Architecture

```
Claude's reply ─► hooks/register.tsx ─► Haiku (Smart only) ─► speaker/speaker.py ─► sound
                        │
                        └─► in view?  the app's layout report + speaker/window.py
```

| File | Responsibility |
|---|---|
| `hooks/register.tsx` | Events, what is spoken when, the controls, the link to the speech program |
| `hooks/haiku.ts` | The instructions to Haiku |
| `hooks/text.ts` | Markdown to speakable text, sentence splitting |
| `hooks/layout.ts` | Reads the app's layout report: is this session the selected one? |
| `hooks/settings.ts` | Changes one line of Claude's settings (hidden feature) |
| `speaker/speaker.py` | Text to sound with Kokoro, and playback |
| `speaker/bleep.py` | The bleep voice: rhythm, tune and sound |
| `speaker/avatar.py` | The characters on the desktop, one program for all sessions: `Crowd` holds a `Head` for each |
| `speaker/voices.py` | What was chosen in the avatar's menu: his voice (`avatar-voices.json`), and voice, bubbles or both (`avatar-show.json`); for one session, `avatar-own-<session>.json` |
| `speaker/stage.py` | Shared memory: what is being said right now |
| `hooks/avatars.ts`, `avatars/` | Finds avatars; the avatars themselves |
| `speaker/thing.py` | What a cat pushes off the edge: a small window that falls down the screen |
| `speaker/sounds/`, `tools/make-sounds.py` | Sound effects for poked avatars, and the program that makes them |
| `tools/art/` | Turns generated pictures into the avatars' sheets |
| `speaker/window.py` | Is the Claude window in front, visible, covered or minimized? |

## A reply

1. A new message stops the voice and loads the speech program while Claude is thinking.
2. Text before a tool call is a *note*, and the first note is Claude's opening line. The app can hand
   notes over as thinking, so text of that kind counts too.
3. Text of a step without tool calls is the *answer*. With Smart, one Haiku call decides whether it
   is worth saying and words it; sentences are spoken as they arrive.
4. If Haiku cannot be reached, the answer's own first sentence and closing question are spoken.

## In view

`occasion()` decides before each thing to say: speak, stay silent, or let Haiku judge whether it is
critical. A session that is not selected counts the same as a hidden window. When either check fails,
the session is taken to be in view, so a fault makes the voice say more, not less.

## The speech program

One process per session, started when first needed, gone after five idle minutes or when its input
closes. It takes one JSON object per line: `say`, `stop` or `log`. A lock file makes sessions take
turns. Its errors are logged and never reach the reply.

## The avatar

One process for all sessions, started by whichever session needs it and kept single by a lock file.

- Speech programs put each sentence in shared memory with its letters, mouth movements, feeling and
  the avatar's folder. The real voices' mouth movements are read off their sound; the bleeps know
  theirs.
- The plugin writes what Claude is doing to `avatar-now-<session>.json`: working, waiting for an answer,
  idle. No text goes there.
- A click raises a counter in the shared memory, which stops the program that is speaking. When
  nobody speaks it is a poke: the head answers with the next of the `pokes` in its `avatar.json`,
  through a speech program of its own that leaves after 15 seconds of silence.
- A head leaves when its session switches it off or ends, or when the session's process is gone.
- `avatar-place.json` holds the place and options of the stack, and of each session's head when they are split; `avatar-hidden.json` says he was hidden,
  `avatar-usual.json` which avatar is the global one.
