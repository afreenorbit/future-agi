"""Reading its instructions takes the model more than half a minute. It keeps what it made of them, so that after a stop it is back in seconds.

Here the model is a small stand-in that remembers what it was asked. What the real one answers from a copy was compared by hand: see docs/tests.md."""

import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from stillhere import listener
from stillhere.call import Call, Person
from stillhere.carry_on import Outbox
from stillhere.store import Store


class StandIn(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self._say({"status": "ok"})

    def do_POST(self):
        s, body = self.server, json.loads(self.rfile.read(int(self.headers["content-length"])))
        s.keys.append(self.headers["authorization"])
        if self.path == "/completion" and body["n_predict"]:
            return self._say({"completion_probabilities": [{"top_logprobs": [{"token": "A", "logprob": 0.0}]}]})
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
        pid = 0

        def __init__(self, command, **_):
            self.server = ThreadingHTTPServer(("127.0.0.1", int(command[command.index("--port") + 1])), StandIn)
            self.server.read, self.server.keys, self.server.slots, self.server.folder, self.server.gone, self.server.die = [], [], {}, listener._kept(), False, self.kill
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
            running.append(self.server)

        def poll(self):
            return 1 if self.server.gone else None

        def kill(self):
            if not self.server.gone:
                self.server.gone = True
                self.server.shutdown()
                self.server.server_close()

        terminate = kill

        def wait(self):
            return 1

    monkeypatch.setattr(listener.subprocess, "Popen", Process)

    def start(stay=False):
        ears = listener.Listener()
        if not stay:
            ears.close()
        return ears, running[-1]

    yield start
    for server in running:
        server.die()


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


# ---- the program dies while the app goes on ----

def test_it_is_started_again_when_it_dies_in_the_middle_of_a_call(started, monkeypatch):
    ears, server = started(stay=True)
    assert ears.life("How is Kamla Devi these days?", "son", "वो ठीक हैं")[0] == "A"
    server.die()
    assert ears.life("How is Kamla Devi these days?", "son", "वो खेत पर हैं") == ("A", pytest.approx(1.0))
    assert ears.came_back == 1 and ears.read_before                      # from the copies, so the caller waits for seconds and not for a minute


def test_the_app_starts_it_again_before_anybody_needs_it(started):
    ears, server = started(stay=True)
    ears.look_after()
    assert ears.came_back == 0
    server.die()
    ears.look_after()
    assert ears.came_back == 1


def test_when_it_cannot_come_back_the_word_list_goes_on_alone(started, monkeypatch):
    ears, server = started(stay=True)
    call = Call(Person("Kamla Devi", relation_name="Ram Prasad", name_hi="कमला देवी", sex="F", village="Rampur Kalan"), ears, datetime(2027, 1, 2, 11), "en")
    call.reply("I am her son")
    server.die()
    monkeypatch.setattr(listener.subprocess, "Popen", lambda *a, **k: (_ for _ in ()).throw(OSError("no such program")))
    call.reply("She is living, she is in the field")
    assert not hasattr(ears, "life")
    for _ in range(8):
        if call.done:
            break
        call.reply({"visit": "Tomorrow morning", "phone": "No", "other_death": "No", "status": "She is living"}.get(call.state, "Yes, that is right"))
    assert call.outcome == "said_alive"
    ears.look_after()
    ears.close()


def test_no_reply_goes_to_another_program_that_took_the_port(started, monkeypatch):
    ears, model = started(stay=True)
    model.die()
    got = []

    class Stranger(StandIn):
        def do_POST(self):
            got.append(self.path)
            self._say({"completion_probabilities": [{"top_logprobs": [{"token": "B", "logprob": 0.0}]}]})

    stranger = ThreadingHTTPServer(("127.0.0.1", ears.port), Stranger)
    threading.Thread(target=stranger.serve_forever, daemon=True).start()
    try:
        monkeypatch.setattr(ears, "_bring_back", lambda: False)
        ears.life("How is she?", "son", "She died last year")
        assert got == [] and isinstance(ears, listener.Gone)
    finally:
        stranger.shutdown()
        stranger.server_close()


def test_the_model_answers_only_to_our_key(started):
    ears, model = started(stay=True)
    ears.life("How is she?", "son", "She is fine")
    assert len(ears._key) == 48 and set(model.keys) == {f"Bearer {ears._key}"}
    ears.close()


def test_memory_is_waited_for_when_it_died_a_moment_ago(tmp_path):
    class Away:
        tries = 0

        def recall_memory(self, *a, **k):
            self.tries += 1
            if self.tries < 4:
                raise ConnectionRefusedError
            return [{"memory": {"memory_id": "1", "text": "calls after six"}}]

    box = Outbox(db := Away(), Store())
    assert box.recall_memory(user_id="x", as_of_ns=1)[0]["memory"]["text"] == "calls after six" and db.tries == 4


def test_a_model_left_over_from_a_killed_app_is_stopped_and_no_other(tmp_path, monkeypatch):
    """Killing the app does not kill the model. Each leftover would hold two gigabytes."""
    monkeypatch.setattr(listener, "HOME", tmp_path)
    exe = Path(getattr(sys, "_base_executable", sys.executable))
    monkeypatch.setattr(listener, "program", lambda: exe)
    leftover, used, other = (subprocess.Popen([str(exe), "-c", "import time; time.sleep(60)"]) for _ in range(3))
    gone = subprocess.Popen([str(exe), "-c", ""])
    gone.wait()
    try:
        notes = listener._notes()
        (notes / f"{gone.pid}-1").write_text(str(leftover.pid))         # the app that started it is gone
        (notes / f"{other.pid}-2").write_text(str(used.pid))            # the app that started it is running
        listener.stop_leftovers()
        assert leftover.wait(10) is not None and used.poll() is None
        assert [f.name for f in notes.iterdir()] == [f"{other.pid}-2"]
        monkeypatch.setattr(listener, "program", lambda: tmp_path / "another program")
        (notes / f"{gone.pid}-3").write_text(str(used.pid))             # the computer gave the number to somebody else
        listener.stop_leftovers()
        assert used.poll() is None
    finally:
        for p in (leftover, used, other):
            p.kill()
