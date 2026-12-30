# For other AIs

Two ways to give an AI that is not Claude Code a voice and an avatar. Both need
[Spoken replies](../README.md) on the same computer, and start its host themselves when it does not run.

Claude Code needs neither: its plugin already speaks, and everything would be said twice.

## The skill, for an AI that can run commands

Copy the folder [`speak-aloud`](speak-aloud/SKILL.md) to where the AI looks for skills. For Codex, that is:

```powershell
Copy-Item -Recurse ai\speak-aloud "$HOME\.codex\skills\"
```

An AI without skills can be told in its instructions to read `SKILL.md`. Try it with "Say hello to me out loud".

## The MCP server, for programs that support MCP

[`mcp_server.py`](mcp_server.py) has one tool, `say`. Most programs take settings like these; use your own paths:

```json
{
  "mcpServers": {
    "spoken-replies": {
      "command": "C:/Users/you/.claude-speech/venv/Scripts/python.exe",
      "args": ["C:/path/to/spokenreplies/ai/mcp_server.py", "--avatar", "owl"]
    }
  }
}
```

| Option | Meaning |
|---|---|
| `--client` | What you see as its name; otherwise what the program calls itself |
| `--avatar` | Who speaks, unless the AI or you choose another |
| `--folder` | The speech folder, when it is not `~/.claude-speech` |

It follows the MCP version of 2026-07-28 and also works with older programs.

## In both

The AI decides when to speak, so it can forget to, or speak too often: tell it. What you choose in the avatar's
right-click menu counts for that AI from then on. What it says is spoken and shown on the screen, but not written
to disk.
