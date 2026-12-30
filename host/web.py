"""The way in to the host: a web service for programs on this computer.

    POST /v1/connect    a "hello"; the answer stays open and carries events, one JSON object to a line
    POST /v1/say        opens a session, says "text" and answers when that is done
    POST /v1/messages   one message or a list of them, with "Authorization: Bearer <connection>"

Any program here may use it. Web pages may not, though the browser runs here too: see may_enter().
"""
import json
import queue
import select
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 47800
LARGEST = 64 * 1024
LOOK_EVERY, SIGN_OF_LIFE = 0.25, 15  # seconds


def may_enter(headers, port):
    """None, or (status, why not)."""
    if headers.get("Host", "").lower() not in (f"127.0.0.1:{port}", f"localhost:{port}"):
        return 403, "wrong address"  # a site whose name was made to point here
    # Browsers say which site a request comes from, "null" included; other programs do not.
    if "Origin" in headers or headers.get("Sec-Fetch-Site", "none") != "none":
        return 403, "websites are not allowed"
    return None


class Handler(BaseHTTPRequestHandler):
    timeout = 10  # for a client that does not finish what it sends
    server_version, sys_version = "SpokenReplies", ""

    def log_message(self, *_):
        pass  # requests are nobody's business

    def do_GET(self):
        self.answer(404, {"error": "nothing here"}) if self.enters() else None

    def do_OPTIONS(self):
        if self.enters():
            self.answer(405, {"error": "use POST"})

    def do_POST(self):
        if not self.enters():
            return
        if self.headers.get_content_type() != "application/json":  # what a page may send without asking is something else
            return self.answer(415, {"error": "send application/json"})
        try:
            length = int(self.headers.get("Content-Length", ""))
            if not 0 < length <= LARGEST:
                return self.answer(413, {"error": f"send 1 to {LARGEST} bytes"})
            given = json.loads(self.rfile.read(length))
        except (ValueError, OSError):
            return self.answer(400, {"error": "not JSON"})
        if self.path == "/v1/connect":
            self.connect(given)
        elif self.path == "/v1/say":
            how, refused = self.server.host.say_once(given)
            self.answer(409 if refused else 200, refused or {"how": how})
        elif self.path == "/v1/messages":
            self.messages(given)
        else:
            self.answer(404, {"error": "nothing here"})

    def enters(self):
        refused = may_enter(self.headers, self.server.server_port)
        if refused:
            self.answer(refused[0], {"error": refused[1]})
        return not refused

    def answer(self, status, content):
        data = json.dumps(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def messages(self, given):
        scheme, _, connection = self.headers.get("Authorization", "").partition(" ")
        client = self.server.host.client(connection) if scheme.lower() == "bearer" else None
        if not client:
            return self.answer(401, {"error": "connect first"})
        self.answer(200, {"errors": self.server.host.receive(client, given if isinstance(given, list) else [given])})

    def connect(self, given):
        client, refused = self.server.host.connect(given)
        if refused:
            return self.answer(409, refused)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            quiet = 0
            while not client.is_done:
                try:
                    self.wfile.write(json.dumps(client.events.get(timeout=LOOK_EVERY)).encode() + b"\n")
                    quiet = 0
                except queue.Empty:
                    quiet += LOOK_EVERY
                    if quiet >= SIGN_OF_LIFE:
                        self.wfile.write(b"\n")
                        quiet = 0
                if select.select([self.connection], [], [], 0)[0] and not self.connection.recv(1024):
                    break
        except OSError:
            pass
        finally:
            self.server.host.disconnect(client)


class WebService(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, host, port):
        self.host = host
        super().__init__(("127.0.0.1", port), Handler)

    def server_bind(self):
        # Windows would otherwise let another program listen on the same port and take the requests.
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        pass  # a client that left in the middle


def open_service(host, port=PORT):
    """On this port, or the next that is free."""
    for number in range(port, port + 50):
        try:
            return WebService(host, number)
        except OSError:
            continue
    raise OSError("no free port")
