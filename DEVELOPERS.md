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
requests but makes no sound. `tests/test_mcp.py` is for the MCP server, and
`tests/test_make_avatar.py` for the skill: some of it needs Pillow, and is skipped without:
`uv run --with pillow --with numpy python -m unittest tests/test_make_avatar.py`. To hear two sessions take turns, with timings:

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

`/reload-plugins` starts the plugin again only when its code changed. The host that runs stays, and the
avatars with it, unless the plugin's is newer: raise `BUILD` in `host/host.py` with every change in
`host/`, and the next relay replaces it. While you work, ending it is enough, as the relays start it
again:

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
- With `SPOKEN_REPLIES_MICROPHONE` set to a WAV file (16 kHz, one channel, 16 bits) the host listens to that in
  place of the microphone.
- Another speech folder gets a host and avatars of its own, on another port, so that tests do not disturb
  those on the screen: `python host/host.py <folder>`.
- The avatars' windows are see-through in one colour, so everything drawn on them needs hard edges.
  With the environment variable `SPOKEN_REPLIES_BACKDROP` set to a colour they get a plain
  background, for pictures.
- Diagrams in [ARCHITECTURE.md](ARCHITECTURE.md) are Mermaid. GitHub draws them; most editors need an
  extension.

## Writing a client

[docs/CLIENTS.md](docs/CLIENTS.md) is the guide for programs that want an avatar, with every message and
event, and `examples/` has two that work. When you change what the host understands:

- Add, do not change: clients ignore what they do not know. Only a change that breaks them
  raises `PROTOCOL` in `host/host.py`.
- Handle it in `Host.COMMANDS`. Raise `Refused` with a short code for anything a client gets wrong.
- Never trust it: check each value as `choices.py` does, and give what can pile up a limit.
- Test it in `tests/test_host.py` through a real request, and describe it in the guide.

The Claude plugin is a client like any other, except that it goes through `claude/connect.py` and may change
the settings of all sessions.

## Adding an avatar

[avatars/README.md](avatars/README.md) describes the format, and `tools/art/ideas` holds samples of
characters that wait for their turn.

Ask Claude for an avatar: the skill in `skills/make-avatar` leads you through it. To put the result in the project, copy it from
`~/.claude-speech/avatars` to `avatars`. To draw one of those here anew:

1. Copy his `character.json` from `tools/art/source/<name>` to a folder of its own and change it. Draw him with `draw.py` and put
   the pictures together with `sheet.py`, both in `skills/make-avatar/scripts`.
2. `python tools/art/put-in.py <folder> <name>` brings the picture into his avatar and keeps his words. The drawings themselves,
   some 25 MB for each, are not in Git. The cat is older: `tools/art/make-painted-avatars.py` makes his sheet.
3. Write his `avatar.json`. The tests check that he has enough lines, shares none with the others, and
   uses only faces, sounds and shows that exist.
4. The tests cannot tell whether he is any good. Try his `manner` and `examples` in a real session
   with a long answer, bad news and a question.

## Ideas for later

- Let Haiku write what an avatar says when he is poked or moved, from his `manner`, instead of only
  the lines in his `avatar.json`. It would cost a call for each, so it needs a switch.

## Releasing

Update `version` in `.claude-plugin/plugin.json` and move the Unreleased entries in the changelog.
