"""Each app has a TrajectDB of its own. It must never end up in somebody else's memory, and never stop somebody else's program."""

import os
import subprocess
import sys
from datetime import datetime

import pytest

from stillhere import memory
from stillhere.carry_on import Outbox
from stillhere.store import Store

NOW = datetime(2026, 12, 28, 10, 30)
pytestmark = pytest.mark.skipif(not memory.program(), reason="TrajectDB is not installed")


def slow_start(folder):
    """The real TrajectDB, which begins a second late, as on a computer that is busy."""
    if os.name == "nt":
        file = folder / "slow.cmd"
        file.write_text(f'@ping -n 2 127.0.0.1 >nul\n@"{memory.program()}" %*\n')
    else:
        file = folder / "slow.sh"
        file.write_text(f'#!/bin/sh\nsleep 1\nexec "{memory.program()}" "$@"\n')
        file.chmod(0o755)
    return file


@pytest.fixture
def first(tmp_path):
    db, p = memory.start(tmp_path / "first", 16618 + os.getpid() % 50 * 20)
    yield db, p, int((tmp_path / "first.log").read_text().split("listening on http://127.0.0.1:")[1].split()[0])
    p.kill()
    p.wait()


def test_two_apps_that_want_the_same_port_never_share_a_memory(first, tmp_path):
    db, _, port = first
    memory.Memory(db).remember("p_1", "refused", "said to the first app", NOW)
    assert memory._start(slow_start(tmp_path), tmp_path / "second", port) is None
    other, p = memory.start(tmp_path / "second", port)          # it takes the next port, with a memory of its own
    try:
        assert memory.Memory(other).recall("p_1", NOW) == [] and len(memory.Memory(db).recall("p_1", NOW)) == 1
    finally:
        p.kill()
        p.wait()


def test_a_leftover_of_our_own_is_stopped(first, tmp_path):
    _, p, _ = first
    memory.stop_leftover(tmp_path / "first")
    assert p.wait(10) is not None and not (tmp_path / "first.pid").exists()


def test_a_number_that_now_belongs_to_another_program_is_left_alone(tmp_path):
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        (tmp_path / "gone.pid").write_text(str(other.pid))
        memory.stop_leftover(tmp_path / "gone")
        assert other.poll() is None and not (tmp_path / "gone.pid").exists()
    finally:
        other.kill()
        other.wait()


def test_what_a_family_said_never_goes_to_the_app_that_took_the_port(first, tmp_path):
    """Found by killing TrajectDB alone while three apps were working: one app lost an entry, and its neighbour had it twice."""
    db, p, port = first
    box = Outbox(db, Store())
    mine = memory.Memory(box)
    mine.remember("p_1", "answered", "before", NOW)
    p.kill()
    p.wait()
    other, q = memory.start(tmp_path / "second", port)
    try:
        assert f":{port}" in (tmp_path / "second.log").read_text()              # the neighbour has our port now
        mine.remember("p_1", "refused", "asked not to be called again", NOW)
        with pytest.raises(ConnectionError):
            box._patiently(lambda: db.recall_memory("", user_id="p_1", as_of_ns=memory._ns(NOW)), 0)
        db.program = None                                                       # even if we had not noticed that ours is gone, the neighbour does not know our key
        box.send()
        assert memory.Memory(other).recall("p_1", NOW) == [] and len(box.store.queued()) == 1
        box.db, r = memory.start(tmp_path / "first", port)
        try:
            box.send()
            assert [m["text"] for m in mine.recall("p_1", NOW)] == ["before", "asked not to be called again"] and not box.store.queued()
        finally:
            r.kill()
            r.wait()
    finally:
        q.kill()
        q.wait()
