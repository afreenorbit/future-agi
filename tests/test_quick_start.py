"""Reading its instructions takes the model more than half a minute. It keeps what it made of them, so that after a stop it is back in seconds.

Here the model is a small stand-in that remembers what it was asked. What the real one answers from a copy was compared by hand: see docs/tests.md."""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from stillhere import listener


class StandIn(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self._say({"status": "ok"})

    def do_POST(self):
        s, body = self.server, json.loads(self.rfile.read(int(self.headers["content-length"])))
        if self.path == "/completion":
            s.read.append(body["id_slot"])
            s.slots[body["id_slot"]] = body["prompt"]
            return self._say({})
        slot, do = int(self.path.split("/")[2].split("?")[0]), self.path.split("action=")[1]
        if do == "erase":
            s.slots.pop(slot, None)
        elif do == "save":
            (s.folder / body["filename"]).write_text(s.slots[slot], encoding="utf-8")
        else:
            text = (s.folder / body["filename"]).read_text(encoding="utf-8")
            if text == "broken":
                return self._say({"error": "could not restore"}, 400)
            s.slots[slot] = text
        self._say({"n_restored": 1, "n_saved": 1})

    def _say(self, what, code=200):
        data = json.dumps(what).encode()
        self.send_response(code)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture
def started(tmp_path, monkeypatch):
    """Start the listener as often as you like. It gives back the listener and what the model had to read for it."""
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / listener.MODEL).write_text("model")
    (tmp_path / "program").write_text("program")
    monkeypatch.setattr(listener, "HOME", tmp_path)
    monkeypatch.setattr(listener, "program", lambda: tmp_path / "program")
    running = []

    class Process:
        def __init__(self, command, **_):
            self.server = ThreadingHTTPServer(("127.0.0.1", int(command[command.index("--port") + 1])), StandIn)
            self.server.read, self.server.slots, self.server.folder = [], {}, listener._kept()
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
            running.append(self.server)

        def poll(self):
            return None

        def terminate(self):
            self.server.shutdown()
            self.server.server_close()

    monkeypatch.setattr(listener.subprocess, "Popen", Process)

    def start():
        ears = listener.Listener()
        seen = running[-1]
        ears.close()
        return ears, seen

    return start


def copies():
    return sorted((listener.HOME / "read").glob("*.bin"))


def test_the_second_start_reads_nothing(started):
    first, server = started()
    assert not first.read_before and server.read == [0, 1, 2, 3, 4] and len(copies()) == 5
    again, server2 = started()
    assert again.read_before and server2.read == [] and server2.slots == server.slots
    assert server2.slots == dict(enumerate([*again.head.values(), again.whole_head]))      # every question has its own instructions in front of it


def test_a_broken_copy_is_read_once_more(started):
    _, server = started()
    copies()[2].write_text("broken")
    ears, server2 = started()
    assert not ears.read_before and len(server2.read) == 1 and server2.slots == server.slots
    assert started()[0].read_before


def test_other_instructions_are_not_taken_from_an_old_copy(started, monkeypatch):
    started()
    old = copies()
    monkeypatch.setitem(listener.ORDERS, "who", (listener.WHO + " New.", listener.WHO_SHOTS, listener.ORDERS["who"][2]))
    ears, server = started()
    assert server.read == [2] and server.slots[2] == ears.head["who"] and "New." in ears.head["who"]
    assert len(copies()) == 5 and len(set(copies()) - set(old)) == 1           # and the old one is gone


def test_a_stop_while_saving_leaves_no_half_copy(started):
    started()
    half, fresh = (listener.HOME / "read" / f"{copies()[0].name}.{n}.part" for n in (1, 2))
    half.write_text("half")
    fresh.write_text("somebody else is saving this now")
    os.utime(half, (time.time() - 7200,) * 2)
    assert started()[0].read_before and not half.exists() and fresh.exists()


def test_nothing_a_family_says_is_kept(started):
    ears, _ = started()
    for f in copies():
        text = f.read_text(encoding="utf-8")
        assert text in [*ears.head.values(), ears.whole_head]
