"""The language model answers only to this app's key. Omega's own agents use the same model, so they have to have the key too."""

import json
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

OMEGA = Path(__file__).resolve().parents[1] / "omega"
pytestmark = pytest.mark.skipif(not shutil.which("node") or not (OMEGA / "node_modules/@future-agi/omega-core").is_dir(), reason="Omega is not installed")


class Model(BaseHTTPRequestHandler):
    """Answers like the language model: nobody gets in without the key."""

    def log_message(self, *a):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["content-length"]))
        self.server.asked.append((self.path, self.headers["authorization"]))
        ok = self.headers["authorization"] == "Bearer secret"
        piece = lambda delta, end=None: "data: " + json.dumps({"id": "1", "object": "chat.completion.chunk", "created": 1, "model": "gemma", "choices": [{"index": 0, "delta": delta, "finish_reason": end}]}) + "\n\n"  # noqa: E731
        data = (piece({"role": "assistant", "content": '{"wants": "yes"}'}) + piece({}, "stop") + "data: [DONE]\n\n" if ok else json.dumps({"error": {"message": "Invalid API Key", "code": 401}})).encode()
        self.send_response(200 if ok else 401)
        self.send_header("content-type", "text/event-stream" if ok else "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.mark.parametrize("program", ["reader.ts", "checker.ts"])
def test_omegas_agents_have_the_key(program):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    server.asked = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        at = f"http://127.0.0.1:{server.server_port}"
        one = {"id": "1", "words": "Check everyone", "ask": "Check everyone", "form": {"wants": ["yes", "no"]}, "model": f"{at}#secret"}
        done = subprocess.run(["node", str(OMEGA / program)], input=json.dumps(one), capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert done.returncode == 0, done.stderr
        assert '"yes"' in done.stdout.replace('\\"', '"') and {key for _, key in server.asked} == {"Bearer secret"}
        assert all("secret" not in path for path, _ in server.asked)
    finally:
        server.shutdown()
        server.server_close()
