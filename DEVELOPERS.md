# Developer guide

## Requirements

Windows, [uv](https://docs.astral.sh/uv/) and a Claude Code version with hooks modules (built on
2.1.358). `scripts/setup.ps1` installs the speech folder.

## Verify

```powershell
./scripts/verify.ps1
```

Validates the plugin and runs `hooks/*.test.ts(x)` with the newest Claude Code it finds. To try the
speech program aloud, with timings:

```powershell
$speech = "$HOME\.claude-speech"
& "$speech\venv\Scripts\python.exe" tests\check_speaker.py "$speech\venv\Scripts\python.exe" speaker\speaker.py $speech
```

Haiku itself runs only in a real session. Timings from there are in `speech.log`.

## Working on it

With `CLAUDE_CODE_PLUGIN_DIRS` pointing at this folder, every new Code session loads what is on disk,
unfinished edits included. Run the checks before starting other sessions.

The engine writes its type declarations to `.claude-plugin/types/` (ignored by Git) once it has
loaded the plugin.

- Any function that takes `$` must be declared at the top level of its file, or the module is refused.
- The generated pictures behind the avatars (39 MB) are not in Git: `tools/art/source` holds their
  prompts, and `tools/art/make-avatars.py` needs the pictures beside them.
- The labels are in `WORDS` and `EMOJIS` in `hooks/register.tsx`.
- `thinkingFeatures` in the plugin's settings shows unfinished features that need Claude's thinking
  as text. The desktop app did not send it as of 2026-12-30.

## Ideas for later

- Let Haiku write what an avatar says when he is poked or moved, from his `manner`, instead of only
  the lines in his `avatar.json`. It would cost a call for each, so it needs a switch.

## Releasing

Update `version` in `.claude-plugin/plugin.json` and move the Unreleased entries in the changelog.
