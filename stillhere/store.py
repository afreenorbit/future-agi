"""The official case file, in SQLite. What happened can be added to, never changed or deleted.

Work that is still going on (calls, jobs, the outbox) is kept here too, so that it survives a stop. Those tables do change."""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'new', advice TEXT, advice_why TEXT, added TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS evidence (id INTEGER PRIMARY KEY, case_id TEXT NOT NULL, kind TEXT NOT NULL, supports TEXT NOT NULL, text TEXT NOT NULL, call_id INTEGER, line INTEGER, detail TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY, case_id TEXT NOT NULL, contact TEXT NOT NULL, outcome TEXT NOT NULL, turns TEXT NOT NULL, simulated INTEGER NOT NULL, trace TEXT, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS log (id INTEGER PRIMARY KEY, case_id TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL, detail TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisions (id INTEGER PRIMARY KEY, case_id TEXT NOT NULL, decision TEXT NOT NULL, reason TEXT NOT NULL, officer TEXT NOT NULL, advice TEXT, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS live (sid TEXT PRIMARY KEY, case_id TEXT NOT NULL, contact TEXT NOT NULL, trace TEXT NOT NULL, call TEXT NOT NULL, heard TEXT, practice TEXT);
CREATE TABLE IF NOT EXISTS outbox (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs (id INTEGER PRIMARY KEY, status TEXT NOT NULL, body TEXT NOT NULL, at TEXT NOT NULL);
"""
FROZEN = ("evidence", "calls", "log", "decisions")


class Store:
    def __init__(self, path: str = ":memory:"):
        self.lock, self.depth, self.after = threading.RLock(), 0, None
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        for t in FROZEN:
            for verb in ("UPDATE", "DELETE"):
                self.db.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_{verb.lower()} BEFORE {verb} ON {t} BEGIN SELECT RAISE(ABORT, 'the case file can only be added to'); END")
        self.db.commit()

    def _run(self, sql, args=()):
        with self.lock:
            cur = self.db.execute(sql, args)
            if not self.depth:
                self.db.commit()
            return cur

    @contextmanager
    def together(self):
        """All of it is written, or none of it. A stop in the middle leaves the file as it was before."""
        with self.lock:
            self.depth += 1
            try:
                yield
            except BaseException:
                self.depth -= 1
                if not self.depth:
                    self.db.rollback()
                raise
            self.depth -= 1
            if not self.depth:
                self.db.commit()
                if self.after:
                    self.after()

    def _rows(self, sql, args=()):
        with self.lock:
            return [_open(dict(r)) for r in self.db.execute(sql, args)]

    def add_case(self, case: dict, now: datetime) -> bool:
        return self._run("INSERT OR IGNORE INTO cases (id, body, added) VALUES (?,?,?)", (case["id"], json.dumps(case, ensure_ascii=False), now.isoformat())).rowcount == 1

    def add_contact(self, case_id: str, contact: dict) -> None:
        """Somebody on a call told us who else to ask."""
        with self.lock:
            body = self._rows("SELECT body FROM cases WHERE id=?", (case_id,))[0]["body"]
            body["contacts"].append(contact)
            self._run("UPDATE cases SET body=? WHERE id=?", (json.dumps(body, ensure_ascii=False), case_id))

    def case(self, case_id: str) -> dict | None:
        rows = self._rows("SELECT * FROM cases WHERE id=?", (case_id,))
        return rows[0] | rows[0].pop("body") if rows else None

    def cases(self) -> list[dict]:
        return [r | r.pop("body") for r in self._rows("SELECT * FROM cases ORDER BY id")]

    def set_status(self, case_id: str, status: str, advice: str | None = None, why: str | None = None) -> None:
        self._run("UPDATE cases SET status=?, advice=COALESCE(?,advice), advice_why=COALESCE(?,advice_why) WHERE id=?", (status, advice, why, case_id))

    def add_evidence(self, case_id, kind, supports, text, now, call_id=None, line=None, **detail) -> int:
        return self._run("INSERT INTO evidence (case_id,kind,supports,text,call_id,line,detail,at) VALUES (?,?,?,?,?,?,?,?)",
                         (case_id, kind, supports, text, call_id, line, json.dumps(detail, ensure_ascii=False), now.isoformat())).lastrowid

    def evidence(self, case_id) -> list[dict]:
        return self._rows("SELECT * FROM evidence WHERE case_id=? ORDER BY id", (case_id,))

    def add_call(self, case_id, contact, outcome, turns, simulated, trace, now) -> int:
        return self._run("INSERT INTO calls (case_id,contact,outcome,turns,simulated,trace,at) VALUES (?,?,?,?,?,?,?)",
                         (case_id, contact, outcome, json.dumps(turns, ensure_ascii=False), int(simulated), trace, now.isoformat())).lastrowid

    def calls(self, case_id) -> list[dict]:
        return self._rows("SELECT * FROM calls WHERE case_id=? ORDER BY id", (case_id,))

    def call_by(self, sid: str) -> dict | None:
        rows = self._rows("SELECT * FROM calls WHERE substr(trace,1,12)=?", (sid,))
        return rows[0] if rows else None

    def settled(self, *outcomes) -> list[dict]:
        """The calls with one of these endings, for every case that no officer has decided yet. Oldest first."""
        return self._rows(f"SELECT calls.id, calls.case_id FROM calls JOIN cases ON cases.id = calls.case_id WHERE cases.status != 'decided' AND calls.outcome IN ({','.join('?' * len(outcomes))}) ORDER BY calls.id", outcomes)

    def add_log(self, case_id, kind, text, now, **detail) -> None:
        self._run("INSERT INTO log (case_id,kind,text,detail,at) VALUES (?,?,?,?,?)", (case_id, kind, text, json.dumps(detail, ensure_ascii=False), now.isoformat()))

    def log(self, case_id) -> list[dict]:
        return self._rows("SELECT * FROM log WHERE case_id=? ORDER BY id", (case_id,))

    def decide(self, case_id, decision, reason, officer, advice, now) -> None:
        self._run("INSERT INTO decisions (case_id,decision,reason,officer,advice,at) VALUES (?,?,?,?,?,?)", (case_id, decision, reason, officer, advice, now.isoformat()))

    def decisions(self, case_id=None) -> list[dict]:
        return self._rows("SELECT * FROM decisions WHERE case_id=? ORDER BY id", (case_id,)) if case_id else self._rows("SELECT * FROM decisions ORDER BY id")

    # ---- work that is still going on ----
    def keep_live(self, sid: str, case_id: str, contact: str, trace: str, call: str, practice: list | None) -> None:
        self._run("INSERT OR REPLACE INTO live (sid,case_id,contact,trace,call,heard,practice) VALUES (?,?,?,?,?,NULL,?)", (sid, case_id, contact, trace, call, None if practice is None else json.dumps(practice)))

    def heard(self, sid: str, text: str, practice: list | None) -> None:
        self._run("UPDATE live SET heard=?, practice=? WHERE sid=?", (text, None if practice is None else json.dumps(practice), sid))

    def live(self) -> list[dict]:
        return self._rows("SELECT * FROM live ORDER BY rowid")

    def end_live(self, sid: str) -> None:
        self._run("DELETE FROM live WHERE sid=?", (sid,))

    def queue(self, kind: str, body) -> None:
        self._run("INSERT INTO outbox (kind,body) VALUES (?,?)", (kind, json.dumps(body, ensure_ascii=False, default=str)))

    def queued(self) -> list[dict]:
        return self._rows("SELECT * FROM outbox ORDER BY id")

    def unqueue(self, row: int) -> None:
        self._run("DELETE FROM outbox WHERE id=?", (row,))

    def add_job(self, status: str, body: dict, now: datetime) -> int:
        return self._run("INSERT INTO jobs (status,body,at) VALUES (?,?,?)", (status, json.dumps(body, ensure_ascii=False), now.isoformat())).lastrowid

    def jobs(self) -> list[dict]:
        return [r | r.pop("body") for r in self._rows("SELECT * FROM jobs ORDER BY id")]

    def set_job(self, job: int, status: str | None = None, **changed) -> None:
        with self.together():
            body = self._rows("SELECT body FROM jobs WHERE id=?", (job,))[0]["body"] | changed
            self._run("UPDATE jobs SET status=COALESCE(?,status), body=? WHERE id=?", (status, json.dumps(body, ensure_ascii=False), job))

    def get(self, name: str, otherwise=None):
        rows = self._rows("SELECT value FROM settings WHERE name=?", (name,))
        return json.loads(rows[0]["value"]) if rows else otherwise

    def put(self, name: str, value) -> None:
        self._run("INSERT OR REPLACE INTO settings (name,value) VALUES (?,?)", (name, json.dumps(value, ensure_ascii=False)))


def _open(row: dict) -> dict:
    for k in ("body", "detail", "turns", "practice"):
        if row.get(k):
            row[k] = json.loads(row[k])
    return row
