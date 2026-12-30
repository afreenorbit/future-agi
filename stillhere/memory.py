"""What the agent remembers between calls, kept in TrajectDB.

  about a phone number : wrong number, "call after 6", who answered, when nobody picked up. Some of it expires.
  about a source       : how often this source's death marks turned out to be wrong, once an officer had checked.

The case file and the officer's decisions are NOT kept here. They are in the case database (store.py).
"""

from __future__ import annotations

import hashlib
import json
import os
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path(os.environ.get("STILLHERE_HOME", Path.home() / ".still-here"))
URL = os.environ.get("TRAJECTDB_URL", "http://127.0.0.1:14318")


def key(number: str) -> str:
    """Phone numbers never leave the case database; memory only sees this."""
    return "p_" + hashlib.sha256(number.encode()).hexdigest()[:14]


def _ns(t: datetime) -> int:
    return int(t.timestamp() * 1e9)


class Memory:
    """The same three verbs for both kinds of memory below: remember, recall, source_history."""

    def __init__(self, client):
        self.db = client

    def remember(self, who: str, kind: str, text: str, now: datetime, until: datetime | None = None, trace: str | None = None, **detail) -> None:
        m = {"user_id": who, "content": text, "tier": "episodic" if until else "semantic", "tags": [kind], "agent_name": "still-here",
             "valid_from_ns": _ns(now), "attributes": {"kind": kind, **detail}}
        if until:
            m["valid_until_ns"] = _ns(until)
        if trace:
            m["source_trace_id"] = trace
        self.db.put_memory(m)

    def recall(self, who: str, now: datetime) -> list[dict]:
        """Everything still true about this number at this moment, oldest first."""
        found = self.db.recall_memory("", user_id=who, as_of_ns=_ns(now), limit=100)
        rows = [r["memory"] for r in found]
        return [{"text": m["content"], "from": m["valid_from_ns"], "trace": m.get("source_trace_id"), **m.get("attributes", {})}
                for m in sorted(rows, key=lambda m: (m["valid_from_ns"], m["recorded_ns"]))]

    def source_history(self, source: str, now: datetime) -> dict:
        found = {r["case"]: r.get("found") for r in self.recall("s_" + source, now)}          # one case counts once, with the officer's latest finding
        return {"checked": len(found), "living": sum(f == "living" for f in found.values())}

    def learn_source(self, source: str, case: str, found: str, now: datetime) -> None:
        self.remember("s_" + source, "source", f"Case {case}: an officer found this person {found}", now, found=found, case=case)


class InProcess:
    """Stands in for TrajectDB in tests and in Future AGI's simulator, where no database can be started."""

    def __init__(self):
        self.rows: list[dict] = []
        self.spans: list[dict] = []
        self.scores: list[dict] = []

    def put_memory(self, m: dict) -> None:
        self.rows.append({"recorded_ns": len(self.rows), **m})

    def recall_memory(self, query="", *, user_id=None, as_of_ns=None, limit=10):
        ok = [m for m in self.rows if m["user_id"] == user_id and m["valid_from_ns"] <= as_of_ns < m.get("valid_until_ns", 1 << 63)]
        return [{"memory": m} for m in ok[-limit:]]

    def ingest_spans(self, spans: list[dict]) -> None:
        self.spans += spans

    def log_score(self, trace_id, name, value, **more) -> None:
        self.scores.append({"trace_id": trace_id, "name": name, "value": value, **more})

    def create_replay_plan(self, trace_id: str, step: int) -> dict:
        return {"reconstructed_messages": next(s["input_messages"] for s in self.spans if s["trace_id"] == trace_id and s["step_index"] == step)}


def program() -> Path | None:
    for name in ("trajectdb.exe", "trajectdb"):
        if (HOME / "trajectdb" / name).exists():
            return HOME / "trajectdb" / name
    return None


def client(url: str = URL):
    sys.path.insert(0, str(HOME / "trajectdb"))
    from trajectdb import TrajectClient           # one file from the TrajectDB repository, Apache-2.0

    return TrajectClient(url)


def _is_trajectdb(pid: int) -> bool:
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
    else:
        out = subprocess.run(["ps", "-p", str(pid), "-o", "comm="], capture_output=True, text=True).stdout
    return "trajectdb" in out.lower()


def stop_leftover(data: Path | None = None) -> None:
    """If the app was closed by force, its TrajectDB is still running. Stop that one, and only that one."""
    note = (data or HOME / "memory").with_suffix(".pid")
    if not note.exists():
        return
    pid = int(note.read_text() or 0)
    if pid and _is_trajectdb(pid):
        os.kill(pid, signal.SIGTERM)
        for _ in range(50):
            if not _is_trajectdb(pid):
                break
            time.sleep(0.1)
    note.unlink(missing_ok=True)


def _free(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)                  # Windows takes two seconds to say that nobody is listening
        return s.connect_ex(("127.0.0.1", port)) != 0


def start(data: Path | None = None, port: int = 14318):
    """Start our own TrajectDB, on this computer only. Returns (client, process). It never joins one it did not start."""
    exe = program()
    if not exe:
        raise FileNotFoundError("TrajectDB is not installed. Run: python get_ready.py --light")
    data = data or HOME / "memory"
    stop_leftover(data)
    data.mkdir(parents=True, exist_ok=True)
    for first in range(port, port + 200, 10):
        if all(_free(x) for x in (first, first - 1, first + 1114)) and (started := _start(exe, data, first)):
            return started
    raise RuntimeError(f"TrajectDB did not start. Its log is {data.with_suffix('.log')}")


def _start(exe: Path, data: Path, port: int):
    """On this port, or not at all: another program may take the port in the same moment, and then we try the next one."""
    log = open(data.with_suffix(".log"), "a")
    p = subprocess.Popen([str(exe), "serve", "--data", str(data), "--bind", f"127.0.0.1:{port}", "--grpc-bind", f"127.0.0.1:{port - 1}", "--pg-bind", f"127.0.0.1:{port + 1114}",
                          "--clickhouse-tcp-port", "0", "--workers", "4", "--wal-fsync-every", "1"], stdout=log, stderr=subprocess.STDOUT)
    data.with_suffix(".pid").write_text(str(p.pid))
    c = client(f"http://127.0.0.1:{port}")
    for _ in range(150):
        try:
            c.ready()
            time.sleep(0.3)                                 # if another program took this port a moment before us, ours has stopped by now
            if p.poll() is None:
                return c, p
            break
        except Exception:
            if p.poll() is not None:
                break
            time.sleep(0.1)
    p.kill()
    p.wait()
    return None


def sql(db, query: str) -> list[dict]:
    return db.query(query)["rows"]


def dumps(value) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)


def tomorrow(now: datetime, hour: int) -> datetime:
    return (now + timedelta(days=1)).replace(hour=hour, minute=0, second=0, microsecond=0)
