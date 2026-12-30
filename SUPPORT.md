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
| `silent; summary took ...` | Haiku found nothing worth saying |
| `no summary: ...` | Haiku could not be reached; a short version was spoken instead |
| `session: not selected`, `window: background` | Claude was not in view |
| `error ...` | The speech program failed; the text says how |

Running `scripts/setup.ps1` again repairs missing packages and model files.

## Keep reports safe

Remove conversation text, credentials and personal paths from logs and screenshots.
