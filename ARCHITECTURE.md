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
