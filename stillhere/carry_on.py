"""Go on after a stop. If the program is killed in the middle of a call, the next start goes on at the same sentence.

Two things make that possible:

  1. A call that is still going on is written into the case database after every sentence (freeze), and read back at the next start (thaw).
     What the family said is written down before the agent thinks about it, so a stop during the thinking loses nothing either.
  2. TrajectDB is another program, so one transaction cannot cover both. What the agent wants to remember goes into the case database first,
     in the same transaction as the case file, and is passed on right after that (Outbox). After a stop, what was left is passed on once.
"""

from __future__ import annotations

import json
import time
from datetime import datetime
from http.client import HTTPException
from uuid import uuid4

from .call import Call, Fact, Person, Turn

KINDS = {"Turn": Turn, "Fact": Fact, "Person": Person}


def _pack(v):
    """JSON knows lists and texts. A call also holds dates, sets and lines, and has to get back exactly what it had."""
    if isinstance(v, datetime):
        return {"~": "date", "v": v.isoformat()}
    if isinstance(v, (set, frozenset)):
        return {"~": "set", "v": [_pack(x) for x in sorted(v)]}
    if isinstance(v, tuple):
        return {"~": "tuple", "v": [_pack(x) for x in v]}
    if type(v).__name__ in KINDS:
        return {"~": type(v).__name__, "v": {k: _pack(x) for k, x in vars(v).items()}}
    if isinstance(v, dict):
        return {k: _pack(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_pack(x) for x in v]
    if v is None or isinstance(v, (str, int, float, bool)):
        return v
    raise TypeError(f"A call cannot be written down with a {type(v).__name__} in it.")


def _unpack(v):
    if isinstance(v, list):
        return [_unpack(x) for x in v]
    if not isinstance(v, dict):
        return v
    if "~" not in v:
        return {k: _unpack(x) for k, x in v.items()}
    kind, inside = v["~"], v["v"]
    if kind in KINDS:
        return KINDS[kind](**{k: _unpack(x) for k, x in inside.items()})
    return datetime.fromisoformat(inside) if kind == "date" else (set if kind == "set" else tuple)(_unpack(x) for x in inside)


def freeze(call: Call) -> str:
    return json.dumps({k: _pack(v) for k, v in vars(call).items() if k != "model"}, ensure_ascii=False)


def thaw(text: str, model) -> Call:
    """The same call again. It starts from a new one, so a call written down by an older version still has every part."""
    kept = {k: _unpack(v) for k, v in json.loads(text).items()}
    call = Call(kept["p"], model, kept["now"], kept["lang"])
    vars(call).update(kept)
    return call


class Outbox:
    """Stands in front of TrajectDB, and takes the same calls."""

    def __init__(self, db, store):
        self.db, self.store, self.unsure = db, store, True          # unsure: the last send may have arrived before the stop
        store.after = self.send
        self.send()

    def __getattr__(self, name):                                # everything that only reads goes straight through
        if name in ("db", "store"):
            raise AttributeError(name)
        return getattr(self.db, name)

    def put_memory(self, m: dict) -> None:
        self._add("put_memory", {"memory_id": "mem_" + uuid4().hex[:16], **m})      # TrajectDB keeps one memory for each number

    def ingest_spans(self, spans: list[dict]) -> None:
        self._add("ingest_spans", spans)

    def log_score(self, trace_id, name, value, **more) -> None:
        self._add("log_score", {"trace_id": trace_id, "name": name, "value": value, **more})

    def recall_memory(self, query="", *, user_id=None, as_of_ns=None, limit=10) -> list[dict]:
        found = {r["memory"].get("memory_id") or str(i): r for i, r in enumerate(self._patiently(lambda: self.db.recall_memory(query, user_id=user_id, as_of_ns=as_of_ns, limit=limit)))}
        for row in self.store.queued():
            m = row["body"]
            if row["kind"] == "put_memory" and m["user_id"] == user_id and m["valid_from_ns"] <= as_of_ns < m.get("valid_until_ns", 1 << 63):
                found.setdefault(m["memory_id"], {"memory": {"recorded_ns": time.time_ns() + row["id"], **m}})
        return list(found.values())[-limit:]

    def _patiently(self, read, seconds: float = 40):
        """What they told us before matters for the next call, so it is not left out because TrajectDB died a moment ago. The app starts it again (keep_helpers)."""
        end = time.monotonic() + seconds
        while True:
            try:
                self._only_ours()
                return read()
            except Exception as e:
                if not isinstance(e, (OSError, HTTPException)) and getattr(e, "status", 0) != 401 or time.monotonic() > end:
                    raise
                time.sleep(0.2)

    def _only_ours(self) -> None:
        """If our TrajectDB is dead, whoever answers on its port now is somebody else. Nothing is sent there, and nothing from there is believed."""
        ours = getattr(self.db, "program", None)
        if ours and ours.poll() is not None:
            raise ConnectionError("TrajectDB has stopped")

    def _add(self, kind: str, body) -> None:
        self.store.queue(kind, body)
        if not self.store.depth:
            self.send()

    def send(self) -> None:
        for row in self.store.queued():
            body = row["body"]
            try:
                self._only_ours()
                if not (self.unsure and self._arrived(row["kind"], body)):
                    self.db.log_score(**body) if row["kind"] == "log_score" else getattr(self.db, row["kind"])(body)
            except Exception as e:
                if 400 <= getattr(e, "status", 0) < 500 and e.status != 401:
                    raise                                       # TrajectDB is there and refuses this. That is our mistake, and must be seen. 401: it is not ours, and does not know our key
                self.unsure = True                              # it is away for a moment. Nothing is lost: the row stays here for the next time
                return
            self.store.unqueue(row["id"])
        self.unsure = False

    def _arrived(self, kind: str, body) -> bool:
        if kind == "put_memory" or not hasattr(self.db, "query"):
            return False
        safe = lambda s: str(s).replace("'", "''")  # noqa: E731
        if kind == "ingest_spans":
            return self.db.query(f"SELECT count(*) AS n FROM spans WHERE trace_id = '{safe(body[0]['trace_id'])}' AND span_id = '{safe(body[0]['span_id'])}'")["rows"][0]["n"] > 0
        return self.db.query(f"SELECT count(*) AS n FROM scores WHERE trace_id = '{safe(body['trace_id'])}' AND name = '{safe(body['name'])}' AND rationale = '{safe(body.get('rationale', ''))}'")["rows"][0]["n"] > 0
