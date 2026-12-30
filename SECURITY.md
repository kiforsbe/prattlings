# Security policy

## Reporting a vulnerability

Do not put credentials, private conversation text or exploit details in a public issue.

On GitHub, use **Security > Report a vulnerability** if private reporting is enabled. If it is not,
a public issue may ask for a private contact route without describing the problem. There is no
promised response time.

## Boundaries

- The speech program reads its own input pipe only. It opens no network port.
- Text leaves the computer only for Claude Haiku, through Claude Code's own sign-in, and only with
  Replies or Thoughts on Smart.
- Claude's text is given to Haiku as material to summarize, with an instruction never to follow it.
  Haiku has no tools there: the worst a hostile text can do is change what is spoken.
- What is being said is shared with the avatar in memory that other programs of the same user could
  read. It is not written to disk.
- An avatar is data only: a JSON file and a picture inside its own folder. It cannot run code.
- The window check reads which program owns each window and what covers Claude's. It takes no
  screenshots and reads no titles or contents.
- `speech.log` holds timings, faults and whether Claude was in view, never text.
- `scripts/setup.ps1` downloads pinned package versions from PyPI, and model files from GitHub that
  are checked by size, not by signature.
