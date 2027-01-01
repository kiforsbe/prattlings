"""The MCP server, with old and new clients, against a host that only listens."""
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEW = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}, "io.modelcontextprotocol/clientInfo": {"name": "new-ai"}}


class Mcp(unittest.TestCase):
    def setUp(self):
        self.said = said = []

        class Host(BaseHTTPRequestHandler):
            def do_POST(self):
                words = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                said.append((self.path, words))
                ok = words["text"].strip()
                self.send_response(200 if ok else 409)
                self.end_headers()
                self.wfile.write(json.dumps({"how": "waiting"} if ok else {"error": "nothing to say"}).encode())

            def log_message(self, *_):
                pass

        host = HTTPServer(("127.0.0.1", 0), Host)
        threading.Thread(target=host.serve_forever, daemon=True).start()
        place = tempfile.TemporaryDirectory()
        (Path(place.name) / "host.json").write_text(json.dumps({"port": host.server_port}))
        self.folder = place.name
        me = Path(place.name) / "avatars" / "me"  # stands for the person, so no AI is to hear of him
        me.mkdir(parents=True)
        (me / "avatar.json").write_text(json.dumps({"format": 1, "name": "Me", "person": True}))
        self.server = subprocess.Popen(
            [sys.executable, str(ROOT / "ai" / "mcp_server.py"), "--folder", place.name, "--avatar", "tabby"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        )
        for clean in (place.cleanup, host.server_close, host.shutdown, self.server.stdout.close, self.server.wait, self.server.stdin.close):
            self.addCleanup(clean)

    def send(self, line):
        self.server.stdin.write(line + b"\n")
        self.server.stdin.flush()

    def ask(self, method, **params):
        self.send(json.dumps({"jsonrpc": "2.0", "id": method, "method": method, "params": params}).encode())
        answer = json.loads(self.server.stdout.readline())
        self.assertEqual((answer["jsonrpc"], answer["id"]), ("2.0", method))
        return answer.get("result") or answer["error"]

    def test_a_client_from_before(self):
        hello = self.ask("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "old-ai", "version": "1"})
        self.assertEqual((hello["protocolVersion"], hello["capabilities"]), ("2025-06-18", {"tools": {}}))
        self.send(b'{"jsonrpc": "2.0", "method": "notifications/initialized"}')  # gets no answer
        tool = self.ask("tools/list")["tools"][0]
        self.assertEqual((tool["name"], tool["inputSchema"]["properties"]["avatar"]["enum"]), ("say", ["cat", "octopus", "owl", "robot", "tabby"]))
        result = self.ask("tools/call", name="say", arguments={"text": "Det är klart!", "mood": "proud", "avatar": "owl", "other": 1})
        self.assertFalse(result["isError"])
        self.assertEqual(self.said, [("/v1/say", {"text": "Det är klart!", "mood": "proud", "avatar": "owl", "client": "old-ai", "wait": False})])

    def test_a_client_of_today(self):
        found = self.ask("server/discover", _meta=NEW)
        self.assertEqual((found["resultType"], found["supportedVersions"][0]), ("complete", "2026-07-28"))
        listed = self.ask("tools/list", _meta=NEW)
        self.assertLessEqual({"resultType", "ttlMs", "cacheScope", "tools"}, set(listed))
        result = self.ask("tools/call", name="say", arguments={"text": "Done."}, _meta=NEW)
        self.assertEqual((result["resultType"], result["isError"]), ("complete", False))
        self.assertEqual((self.said[0][1]["client"], self.said[0][1]["avatar"]), ("new-ai", "tabby"))

    def test_the_script_of_the_skill(self):
        speak = [sys.executable, str(ROOT / "ai" / "speak-aloud" / "speak.py"), "--client", "Codex", "--folder", self.folder]
        run = lambda *more: subprocess.run([*speak, *more], capture_output=True, text=True)
        done = run("--mood", "proud", "It's klart, på riktigt!")
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "waiting"))
        self.assertEqual(self.said, [("/v1/say", {"text": "It's klart, på riktigt!", "client": "Codex", "mood": "proud", "wait": False})])
        self.assertEqual((run(" ").returncode, run(" ").stdout.strip()), (1, "Not said: nothing to say"))
        (Path(self.folder) / "host.json").unlink()
        self.assertEqual(run("Hello?").stdout.strip(), "Not said: the host does not run and could not be started")

    def test_what_is_wrong_is_answered(self):
        self.assertTrue(self.ask("tools/call", name="say", arguments={"text": " "})["isError"])
        self.assertEqual(self.ask("tools/call", name="shout")["code"], -32602)
        self.assertEqual(self.ask("resources/list")["code"], -32601)
        self.assertEqual(self.ask("tools/list", _meta={**NEW, "io.modelcontextprotocol/protocolVersion": "1900-01-01"})["code"], -32022)
        for line, code in ((b"{", -32700), (b"[]", -32600)):
            self.send(line)
            self.assertEqual(json.loads(self.server.stdout.readline())["error"]["code"], code)


if __name__ == "__main__":
    unittest.main()
