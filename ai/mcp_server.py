"""Gives an AI program a voice: an MCP server with one tool, "say", which passes it on to the host.

    python mcp_server.py [--client NAME] [--avatar ID] [--folder FOLDER]

It speaks MCP over stdin and stdout, both as of 2026-07-28 and with the greeting that came before. It needs no
packages. Not meant for Claude Code: the plugin does more there, and everything would be said twice.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "host"), str(HERE / "speak-aloud")]
import looks  # noqa: E402
from speak import say  # noqa: E402

MODERN, LEGACY = "2026-07-28", ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
META = "io.modelcontextprotocol/"
SERVER = {"name": "prattlings", "title": "Prattlings", "version": "1.0.0"}
MOODS = ["happy", "proud", "surprised", "curious", "sorry", "sheepish", "worried", "determined"]
KEPT = {"ttlMs": 3_600_000, "cacheScope": "private"}  # how long a client may keep the list of tools
INSTRUCTIONS = (
    "A character on the person's desktop can speak for you. Use say when a long task is finished or has failed, when you need "
    "an answer before you can go on, or when they ask you to speak. Everything you say is also to be in your written answer."
)
ABOUT = (
    "Says something to the person out loud, through a character on their desktop who also shows it in a bubble. They hear it "
    "while they look at something else. One or two short sentences in English, the result first, as you would call it across a "
    "room. No code, paths, links or markdown, and nothing private. Not for progress reports. Returns at once."
)


class Wrong(Exception):
    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.error = {"code": code, "message": message, **({"data": data} if data else {})}


class Server:
    def __init__(self, folder, client=None, avatar=None):
        self.folder, self.client, self.avatar = Path(folder), client, avatar
        self.greeted_as = None  # what an older client called itself

    def tool(self):
        avatars = {id: look for id, look in looks.find_all(self.folder).items() if not look.is_person}  # those speak for nobody
        who = " ".join(f"{look.id}: {look.manner.split('.')[0]}." for look in avatars.values())
        return {
            "name": "say", "title": "Say it aloud", "description": ABOUT,
            "inputSchema": {
                "type": "object", "required": ["text"], "additionalProperties": False,
                "properties": {
                    "text": {"type": "string", "description": "What to say, in plain English."},
                    "mood": {"type": "string", "enum": MOODS, "description": "The face that goes with it. Leave it out when none fits."},
                    "avatar": {
                        "type": "string", "enum": sorted(avatars),
                        "description": f"Who speaks for you. Keep to one. The person can choose another, and that counts. {who}",
                    },
                    "session": {"type": "string", "description": "Only when several of you work side by side: a short name for the task."},
                },
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False},
        }

    # --- MCP

    def answer(self, message):
        """What goes back, or None for a notification."""
        if not isinstance(message, dict) or not isinstance(message.get("method"), str):
            # An answer to something is not for us either, as we ask nothing.
            is_answer = isinstance(message, dict) and ("result" in message or "error" in message)
            return None if is_answer else {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}}
        if "id" not in message:
            return None
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        try:
            return {"jsonrpc": "2.0", "id": message["id"], "result": self.do(message["method"], params)}
        except Wrong as why:
            return {"jsonrpc": "2.0", "id": message["id"], "error": why.error}

    def do(self, method, params):
        meta = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
        version = meta.get(META + "protocolVersion")
        if method == "initialize":  # before 2026-07-28
            wanted = params.get("protocolVersion")
            self.greeted_as = self.name_in(params.get("clientInfo"))
            return {
                "protocolVersion": wanted if wanted in LEGACY else LEGACY[0], "capabilities": {"tools": {}},
                "serverInfo": SERVER, "instructions": INSTRUCTIONS,
            }
        if version is not None and version != MODERN and version not in LEGACY:
            raise Wrong(-32022, "Unsupported protocol version", {"supported": [MODERN, *LEGACY], "requested": version})
        if method == "server/discover":
            result = {"supportedVersions": [MODERN, *LEGACY], "capabilities": {"tools": {}}, "instructions": INSTRUCTIONS, **KEPT}
        elif method == "tools/list":
            result = {"tools": [self.tool()], **KEPT}
        elif method == "tools/call":
            if params.get("name") != "say":
                raise Wrong(-32602, f"Unknown tool: {params.get('name')}")
            given = params.get("arguments")
            result = self.say(given if isinstance(given, dict) else {}, self.name_in(meta.get(META + "clientInfo")))
        elif method == "ping":
            result = {}
        else:
            raise Wrong(-32601, f"Method not found: {method}")
        return {"resultType": "complete", **result, "_meta": {META + "serverInfo": SERVER}} if version == MODERN else result

    @staticmethod
    def name_in(info):
        name = info.get("title") or info.get("name") if isinstance(info, dict) else None
        return name if isinstance(name, str) else None

    # --- the host

    def say(self, given, name):
        words = {key: given[key] for key in ("text", "mood", "avatar", "session") if given.get(key)}
        if self.avatar:
            words.setdefault("avatar", self.avatar)
        words |= {"client": self.client or name or self.greeted_as or "AI", "wait": False}
        is_said, how = say(words, self.folder, HERE.parent / "host" / "host.py")
        text = "It will be said when it is your turn." if is_said else f"Not said: {how}. Go on in writing."
        return {"content": [{"type": "text", "text": text}], "isError": not is_said}


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--client", help="what the person sees as its name; otherwise what the program calls itself")
    options.add_argument("--avatar", help="who speaks, unless the AI or the person chooses another")
    options.add_argument("--folder", default=str(Path.home() / ".claude-speech"), help="the speech folder")
    given = options.parse_args()
    server = Server(given.folder, given.client, given.avatar)
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        try:
            answer = server.answer(json.loads(line))
        except ValueError:
            answer = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        if answer:
            sys.stdout.buffer.write(json.dumps(answer).encode() + b"\n")  # bytes, as Windows would end lines in its own way
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
