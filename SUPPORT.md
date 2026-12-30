# Getting help

Start with the [README](README.md). Search existing issues before opening a new one; there is no
guaranteed response time.

## When the voice is quiet

1. Is there a row of menus above the message box? If not, the plugin is not loaded: check
   `CLAUDE_CODE_PLUGIN_DIRS`, and restart the app for sessions that were already open.
2. Is **Replies** off, or does **When** keep it quiet while you look at something else?
3. Look at the last lines of `~/.claude-speech/speech.log`:

| Line | Meaning |
|---|---|
| `silent; summary took ...` | The model found nothing worth saying |
| `no summary: ...` | The model could not be reached; Haiku or a short version took its place |
| `session: not selected`, `window: background` | Claude was not in view |
| `host: ...`, `relay: ...` | The program that speaks, or the connection to it, failed; the text says how |
| `avatar <name>: ...` | That avatar's `avatar.json` has a mistake; the text says which |
| `aside: ...` | Something was still going on when the plugin was reloaded; harmless |

Running `scripts/setup.ps1` again repairs missing packages and model files.

## When the avatar is not there

1. When nothing happened for a while he has left on purpose. Send a message, and he comes back.
2. After **Hide all avatars**, choose one in the Avatar menu.
3. He stays away while a game or film fills the screen.
4. The menu lists only voices? Send a message: new avatars are found then.
5. After an update, type `/reload-plugins` in sessions that are already open.

## Keep reports safe

Remove conversation text, credentials and personal paths from logs and screenshots.
