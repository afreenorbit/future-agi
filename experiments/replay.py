"""Experiment 4: put today's agent through the calls that went wrong, from the reply that was misheard.

The nine calls come from results/stress-before.json, saved before the fixes. Each is stored in TrajectDB as version 1.
TrajectDB hands back the conversation as it stood at the misheard reply, today's agent goes through it, and its reading is
stored as a second trace, forked from the first. TrajectDB then compares the two versions. The app does the same thing
when an officer says a reply was heard wrong (stillhere/review.py).

    python experiments/replay.py
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import memory, reader, review  # noqa: E402
from stillhere.agent import VERSION  # noqa: E402
from stillhere.call import Call, Person  # noqa: E402
from stillhere.record import Run  # noqa: E402

# What the agent said right after a reply it took as a sign of life: it greeted the pensioner by name, or was glad to hear it.
TOOK_AS_LIVING = re.compile(r"ताकि मैं सही लिखूँ|यह जानकर अच्छा लगा")
NAME = re.compile(r"धन्यवाद(?:। )?\s*(.+?) जी")


def store_call(db, fault) -> tuple[str, int, str]:
    """Store one faulty call as it happened. Returns its trace, the step of the misheard reply, and the pensioner's name."""
    turns = [line.split(":", 1) for line in fault["turns"]]
    turns = [(who, text.strip()) for who, text in turns]
    run, said, bad, name = Run(db, f"fault-{fault['case']}", version="1", experiment="version 1"), [], 0, ""
    for i, (who, text) in enumerate(turns):
        said.append({"role": "assistant" if who == "agent" else "user", "content": text})
        if who == "agent":
            name = name or (NAME.search(text) or [None, ""])[1]
            continue
        answer = turns[i + 1][1] if i + 1 < len(turns) else ""
        wrong = not bad and bool(TOOK_AS_LIVING.search(answer))
        with run.step("LLM", "understand_reply", messages=list(said)) as s:
            s.result = {"taken_as": "alive"} if wrong else {}
        if wrong:
            bad = len(run.steps)
    return run.finish({"outcome": "wrote down: living"}, fault=fault["fault"]), bad, name


def main():
    faults = [f for f in json.loads((ROOT / "results/stress-before.json").read_text(encoding="utf-8"))["faults"] if f["fault"] == "misheard"]
    model = reader.load()
    db, proc = memory.start(memory.HOME / "experiments" / f"{datetime.now():%Y%m%d-%H%M%S}", 14338)
    rows, traces = [], []
    try:
        for f in faults:
            trace, step, name = store_call(db, f)
            assert step and name, f["case"]
            traces.append(trace)
            # Nobody in these nine calls was the pensioner, and nobody had said that they were living.
            review.flag(db, trace, step, "unclear", "1")
            call = Call(Person(name, "husband", "", None, name), model, datetime(2026, 12, 22, 11), "hi", "", "relative", False)
            r = review.read_again(db, call, trace, step, "unclear", VERSION)
            rows.append({"case": f["case"], "step": step, "reply": r["reply"], "before": "taken as a sign of life", "now": "asks again" if r["ok"] else "still misheard", "fixed": r["ok"], "agent_now_says": call.turns[-1].english or call.turns[-1].text})
        db.promote_dataset("calls-that-went-wrong", traces, "Misheard calls found by the stress test on 22 December 2026")
        scores = memory.sql(db, f"SELECT experiment_id AS version, COUNT(*) AS replies, SUM(value_num) AS not_misheard FROM scores WHERE name = '{review.METRIC}' GROUP BY experiment_id ORDER BY experiment_id")
        d = db.diff_experiments("version 1", f"version {VERSION}", review.METRIC)
        compared = {"pairs": d["paired_items"], "version_1": d["exp_a"]["mean_score"], f"version_{VERSION}": d["exp_b"]["mean_score"], "better": len(d["improvements"]), "worse": len(d["regressions"])}
    finally:
        proc.kill()
    out = {"calls": len(faults), "replayed": len(rows), "fixed": sum(r["fixed"] for r in rows), "rows": rows, "scores_from_trajectdb": scores, "compared_by_trajectdb": compared, "when": datetime.now().isoformat(timespec="minutes")}
    (ROOT / "results/replay.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(rows)} misheard calls, stored as version 1 and replayed from the misheard reply\n\n  call  reply  version 1               version {VERSION}      what they said")
    for r in rows:
        print(f"  {r['case']}  {r['step']}      {r['before']}  {r['now']:<13}  {r['reply']}")
    print("\nTrajectDB, from its scores table:")
    for s in scores:
        print(f"  {s['version']}: {s['not_misheard']:.0f} of {s['replies']} not misheard")
    print(f"TrajectDB, comparing the versions: {compared}")


if __name__ == "__main__":
    main()
