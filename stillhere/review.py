"""Learning from mistakes, through TrajectDB.

An officer who reads a call can say "this was heard wrong". Then:

  1. the whole call is set aside in the case file, and the family is asked again       agent.py
  2. TrajectDB hands back the conversation as it stood at that reply                    restore
  3. today's agent goes through the same conversation once more                         read_again
  4. the new reading is stored as its own trace, forked from the old one, and scored    so versions can be compared

TrajectDB 1.12.0 cannot write into a branch, so a fork here is a new trace that points back to the old one (docs/trajectdb.md).
"""

from __future__ import annotations

import time
from uuid import uuid4

from .record import PROJECT, readers

MEANT = {"alive": "living", "died": "passed away", "unclear": "not clear"}
METRIC, FLAG = "not_misheard", "heard_wrong"


def took(read: dict) -> str | None:
    """What the agent took a reply to say about the pensioner. None if that reply was about something else."""
    if "key" in read:
        return None                                         # a button cannot be heard wrong
    if "agrees" in read:                                    # an answer to "is she living now?", or to what we read back
        return {("alive", "yes"): "alive", ("alive", "no"): "died", ("died", "yes"): "died"}.get((read["statement"], read["agrees"]), "unclear")
    if read.get("themselves") == "yes":
        return "alive"                                      # it believed the pensioner was on the phone
    if "speaker" in read or "can_come" in read or "visit" in read:
        return read.get("read") if read.get("read") in ("alive", "died") else None
    return read["read"] if read.get("read") in ("alive", "died") else "unclear" if "read" in read else None


def asked_again(states: list[str], i: int) -> bool:
    """Did the agent put the same question once more after the family's reply number i? `states` are the questions they answered."""
    return i + 1 < len(states) and states[i + 1] == states[i]


def restore(db, trace: str, step: int) -> list[str]:
    """What the family had said, up to and including this reply."""
    return [m["content"] for m in db.create_replay_plan(trace, step)["reconstructed_messages"] if m["role"] == "user"]


def read_again(db, call, trace: str, step: int, meant: str, version: str) -> dict:
    """Put a fresh call through the restored conversation. Returns how the reply is taken now."""
    item, said, started = f"{trace}:{step}", restore(db, trace, step), time.time_ns()
    for reply in said:
        if not call.done:
            call.reply(reply)
    turn = [t for t in call.turns if t.who == "family"][-1]
    now = took(turn.read) or "unclear"
    fork, name = uuid4().hex, f"version {version}"
    db.ingest_spans([{"trace_id": fork, "span_id": uuid4().hex[:16], "name": "read_again", "kind": "LLM", "model": readers(call.model), "step_index": step, "start_ns": started, "end_ns": time.time_ns(), "status": "OK",
                      "agent_name": PROJECT, "agent_version": version, "experiment_id": name, "dataset_item_id": item, "forked_from_trace": trace, "forked_from_step": step,
                      "input_messages": [{"role": "user", "content": s} for s in said], "output_messages": [{"role": "assistant", "content": now}], "attributes": {"version": version, "forked_from": trace, "taken_as": now, "meant": meant}}])
    ok = now in (meant, "unclear")                          # asking again is safe; hearing the wrong thing is not
    db.log_score(fork, METRIC, int(ok), experiment_id=name, dataset_item_id=item, rationale=f"taken as {now}, meant {meant}")
    return {"reply": said[-1], "now": now, "ok": ok, "version": version, "trace": fork}


def flag(db, trace: str, step: int, meant: str, version: str) -> None:
    """Keep the misheard reply, and score the version that misheard it."""
    item = f"{trace}:{step}"
    db.log_score(trace, FLAG, 1, dataset_item_id=item, rationale=meant)
    db.log_score(trace, METRIC, 0, experiment_id=f"version {version}", dataset_item_id=item, rationale=f"an officer says it meant {meant}")


# Each question below is asked in SQL, and shown next to its answer on the "Agent's record" page.
QUESTIONS = {
    "calls": "SELECT attributes.outcome AS outcome, COUNT(*) AS calls FROM spans WHERE name = 'phone_call' GROUP BY attributes.outcome ORDER BY calls DESC",
    "replies": "SELECT COUNT(*) AS replies, SUM(attributes.again) AS asked_again FROM spans WHERE name = 'understand_reply'",
    "rules": "SELECT COUNT(*) AS calls, SUM(attributes.broken) AS broken FROM spans WHERE name = 'check_call_rules'",
    "visits": "SELECT conversation_id AS case_id, argMax(attributes.advice, start_ns) AS advice FROM spans WHERE kind = 'AGENT' GROUP BY conversation_id",
    "sources": "SELECT user_id AS source, attributes.found AS found, COUNT(*) AS people FROM memories WHERE user_id LIKE 's_%' GROUP BY user_id, attributes.found",
    "wrong": f"SELECT dataset_item_id AS item, experiment_id AS version, value_num AS ok, rationale, created_ns FROM scores WHERE name = '{METRIC}' ORDER BY created_ns",
    "found": "SELECT rationale AS advice, value_cat AS found, COUNT(*) AS people FROM scores WHERE name = 'officer_found' GROUP BY rationale, value_cat",
}


def ask(db, name: str) -> list[dict]:
    return db.query(QUESTIONS[name])["rows"]


def steps(db, case_id: str) -> list[dict]:
    """Everything the agent did on one case, in order, read back from TrajectDB."""
    safe = case_id.replace("'", "''")
    runs = db.query(f"SELECT trace_id, start_ns FROM spans WHERE kind = 'AGENT' AND conversation_id = '{safe}' ORDER BY start_ns")["rows"]
    out = []
    for r in runs:
        root = db.trace_tree(r["trace_id"])["roots"][0]
        out.append({"trace": r["trace_id"], "at": root["span"]["start_ns"] // 1_000_000, "name": root["span"]["name"], "version": root["span"].get("agent_version"),
                    "steps": [{"n": c["span"]["step_index"], "kind": c["span"]["kind"], "name": c["span"]["name"], "ms": round(c["span"]["duration_ms"], 1), "ok": c["span"]["status"] == "OK", "result": c["span"].get("attributes", {}).get("output", "")}
                              for c in sorted(root["children"], key=lambda c: c["span"]["step_index"])]})
    return out

