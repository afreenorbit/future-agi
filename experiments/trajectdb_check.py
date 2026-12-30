"""What works in this release of TrajectDB, and what does not. Starts an empty one, tries each feature, and says what happened.

    python experiments/trajectdb_check.py
"""

import json
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import memory  # noqa: E402

A, B = "a" * 32, "b" * 32


def span(trace, n, text="", **more):
    now = time.time_ns()
    return {"trace_id": trace, "span_id": f"{n:016x}", "name": "reply", "kind": "LLM", "step_index": n, "start_ns": now, "end_ns": now + 1000, "status": "OK",
            "input_messages": [{"role": "user", "content": text}], "attributes": {"asked": "status"}, **more}


def main():
    folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    db, proc = memory.start(Path(folder.name) / "check", 14718)
    port, out = db.base_url.rsplit(":", 1)[1].strip("/"), []

    def post(path, body, **headers):
        r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
        try:
            return urllib.request.urlopen(r, timeout=10).status
        except urllib.error.HTTPError as e:
            return e.code

    def says(name, ok, note=""):
        out.append(ok)
        print(f"  {'works         ' if ok else 'DOES NOT WORK '} {name}{': ' + note if note else ''}")

    try:
        print(subprocess.run([str(memory.program()), "--version"], capture_output=True, text=True).stdout.strip() + "\n\nUsed by Still Here")
        now = time.time_ns()
        db.put_memory({"user_id": "p1", "content": "Call after six", "valid_from_ns": now - 10**9, "valid_until_ns": now + 10**9})
        says("memory with an end date", len(db.recall_memory("", user_id="p1", as_of_ns=now)) == 1 and not db.recall_memory("", user_id="p1", as_of_ns=now + 2 * 10**9), "“call after six” is forgotten once the time has passed")
        db.ingest_spans([span(A, 1, "वो ज़िंदा हैं")])
        says("SQL over the agent's steps", db.query("SELECT attributes.asked AS asked, COUNT(*) AS n FROM spans GROUP BY attributes.asked")["rows"] == [{"asked": "status", "n": 1}])
        says("a call as a tree of steps", db.trace_tree(A)["roots"][0]["span"]["step_index"] == 1)
        says("giving back a conversation at one reply", db.create_replay_plan(A, 1)["reconstructed_messages"][-1]["content"] == "वो ज़िंदा हैं")
        db.ingest_spans([span(A, 2, experiment_id="v1", dataset_item_id="x"), span(B, 1, experiment_id="v2", dataset_item_id="x", forked_from_trace=A, forked_from_step=1)])
        says("a second trace forked from the first", db.trace_tree(B)["roots"][0]["span"].get("forked_from_trace") == A)
        db.log_score(A, "right", 0, experiment_id="v1", dataset_item_id="x")
        db.log_score(B, "right", 1, experiment_id="v2", dataset_item_id="x")
        d = db.diff_experiments("v1", "v2", "right")
        says("comparing two versions by score", (d["exp_a"]["mean_score"], d["exp_b"]["mean_score"], d["paired_items"]) == (0.0, 1.0, 1))
        says("datasets with versions", db.promote_dataset("w", [A])["version"] + 1 == db.promote_dataset("w", [A, B])["version"])
        says("checking its own files for damage", bool(db.verify_integrity()["healthy"]))

        print("\nNot used, because it does not work in this release")
        db.create_branch("fix")
        ways = {"POST /api/v1/branches/fix/spans": ("/api/v1/branches/fix/spans", {"spans": [span("1" * 32, 1)]}, {}), "?branch=fix": ("/api/v1/spans?branch=fix", span("2" * 32, 1), {}),
                "X-TrajectDB-Branch header": ("/api/v1/spans", span("3" * 32, 1), {"X-TrajectDB-Branch": "fix"}), '"branch" in the body': ("/api/v1/spans", {**span("4" * 32, 1), "branch": "fix"}, {})}
        for i, (name, (path, body, headers)) in enumerate(ways.items(), 1):
            code = post(path, body, **headers)
            in_branch = db.list_branches()["branches"][0]["overlay_span_count"]
            in_main = db.query(f"SELECT COUNT(*) AS n FROM spans WHERE trace_id = '{str(i) * 32}'")["rows"][0]["n"]
            says(f"writing into a branch, by {name}", in_branch > 0, f"answered {code}; {in_branch} in the branch" + (", but it was written to main" if in_main else ""))
        db.log_score(A, "same", 0, experiment_id="v1")
        db.log_score(A, "same", 1, experiment_id="v2")
        d = db.diff_experiments("v1", "v2", "same")
        says("comparing versions when both scores sit on one trace", d["exp_a"]["mean_score"] == 0.0, f"it reports {d['exp_a']['mean_score']} for the version that scored 0")
    finally:
        proc.kill()
        proc.wait()
    print(f"\n{sum(out)} work, {len(out) - sum(out)} do not.")


if __name__ == "__main__":
    main()
