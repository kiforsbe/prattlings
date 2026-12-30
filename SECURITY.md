# Security policy

## Reporting a vulnerability

Do not put credentials, private conversation text or exploit details in a public issue.

On GitHub, use **Security > Report a vulnerability** if private reporting is enabled. If it is not,
a public issue may ask for a private contact route without describing the problem. There is no
promised response time.

## Boundaries

- The speech program reads its own input pipe only. It opens no network port.
- Text leaves the computer only for the Claude model chosen in the settings, Haiku unless changed,
  through Claude Code's own sign-in, and only with Replies or Thoughts on Smart.
- Claude's text is given to the model as material to summarize, with an instruction never to follow it.
  The model has no tools there: the worst a hostile text can do is change what is spoken.
- What is being said is shared with the avatar in memory that other programs of the same user could
  read. It is not written to disk.
- An avatar is data only: a JSON file, pictures and sounds inside its own folder. It cannot run code.
  Its `manner` and `examples` become part of the instructions to the model, so an avatar from someone
  else can change what you hear. Read its `avatar.json` before you use it.
- The files in `~/.claude-speech` hold choices, what each session is doing and the name of its project
  folder, but no conversation text.
- The window check reads which program owns each window and what covers Claude's. It takes no
  screenshots and reads no titles or contents.
- `speech.log` holds timings, faults and whether Claude was in view, never text.
- `scripts/setup.ps1` downloads pinned package versions from PyPI, and model files from GitHub that
  are checked by size, not by signature.
