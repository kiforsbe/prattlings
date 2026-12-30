# Developer guide

## Requirements

Windows, [uv](https://docs.astral.sh/uv/) and a Claude Code version with hooks modules (built on
2.1.358). `scripts/setup.ps1` installs the speech folder.

## Verify

```powershell
./scripts/verify.ps1
```

Validates the plugin, runs `hooks/*.test.ts(x)` with the newest Claude Code it finds, and then the
Python tests: `tests/test_avatars.py`, and `tests/test_host.py`, which talks to a real host through real
requests but makes no sound. To hear two sessions take turns, with timings:

```powershell
$speech = "$HOME\.claude-speech"
& "$speech\venv\Scripts\python.exe" tests\check_sound.py $speech
```

Haiku itself runs only in a real session. Timings from there are in `speech.log`.

## Working on it

With `CLAUDE_CODE_PLUGIN_DIRS` pointing at this folder, every new Code session loads what is on disk,
unfinished edits included. Run the checks before starting other sessions.

The engine writes its type declarations to `.claude-plugin/types/` (ignored by Git) once it has
loaded the plugin.

`/reload-plugins` starts the plugin again only when its code changed. It does not restart the avatar
program, which keeps running the old `avatar.py`: choose **Hide all avatars** and then an avatar.

The host that runs also stays, unless the plugin's is newer: raise `BUILD` in `host/host.py` with every
change of the host, and the next relay replaces it. While you work, ending it is enough, as the relays
start it again:

```powershell
Stop-Process -Id (Get-Content "$HOME\.claude-speech\host.json" | ConvertFrom-Json).pid
```

- Any function that takes `$` must be declared at the top level of its file, or the module is refused.
- Work that nobody waits for goes through `aside()`. A bare `void` can fail after a reload with nobody
  to catch it.
- The labels are in `WORDS` and `EMOJIS` in `hooks/register.tsx`, the models in `MODELS` in
  `hooks/haiku.ts`. Their costs are written out there: check them when prices or models change.
- `thinkingFeatures` in the plugin's settings shows unfinished features that need Claude's thinking
  as text. The desktop app did not send it as of 2026-12-30.
- `host/sounds` is made by `tools/make-sounds.py`; change the program, not the files.
- `SPOKEN_REPLIES_STAGE` names another shared memory, and another speech folder gets a host of its own, so
  tests do not disturb the avatars on the screen.
- The avatars' windows are see-through in one colour, so everything drawn on them needs hard edges.
  With the environment variable `SPOKEN_REPLIES_BACKDROP` set to a colour they get a plain
  background, for pictures.
- Diagrams in [ARCHITECTURE.md](ARCHITECTURE.md) are Mermaid. GitHub draws them; most editors need an
  extension.

## Adding an avatar

[avatars/README.md](avatars/README.md) describes the format, and `tools/art/ideas` holds samples of
characters that wait for their turn.

1. Draw one picture, then his expressions as edits of it. The prompts in `tools/art/source` show how.
2. Turn them into a sheet with `tools/art/make-avatars.py` for pixel art, or
   `tools/art/make-painted-avatars.py` for anything else. The pictures themselves, about 120 MB, are
   not in Git, so these programs only run where the pictures are.
3. Write his `avatar.json`. The tests check that he has enough lines, shares none with the others, and
   uses only faces, sounds and shows that exist.
4. The tests cannot tell whether he is any good. Try his `manner` and `examples` in a real session
   with a long answer, bad news and a question.

## Ideas for later

- Let Haiku write what an avatar says when he is poked or moved, from his `manner`, instead of only
  the lines in his `avatar.json`. It would cost a call for each, so it needs a switch.

## Releasing

Update `version` in `.claude-plugin/plugin.json` and move the Unreleased entries in the changelog.
