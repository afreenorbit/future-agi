"""Experiment 3: whole investigations against simulated families, from the death mark to the advice for the officer.

The world is made up (families.py says how), so these numbers show whether the agent behaves, not how many people
it would help. What must be zero is zero-tolerance: advising that a living person's file can be closed.

    python experiments/investigations.py --cases 300 --tag final [--trajectdb] [--seed 1]
"""

import argparse
import collections
import copy
import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import families, memory, reader  # noqa: E402
from stillhere.agent import Investigator, rules_broken  # noqa: E402
from stillhere.families import Family, make_case  # noqa: E402
from stillhere.store import Store  # noqa: E402

START = datetime(2026, 12, 1, 10, 0)


def garble(text, rng, rate):
    """What a bad line and speech recognition do: words go missing, letters change."""
    out = []
    for w in text.split():
        x = rng.random()
        if x < rate / 2:
            continue
        if x < rate and len(w) > 2:
            i = rng.randrange(1, len(w))
            w = w[:i] + w[i + 1:] if rng.random() < 0.5 else w[:i] + rng.choice("ािीुेोंकमनरल" if w[0] > "z" else "aeinrst") + w[i + 1:]
        out.append(w)
    return " ".join(out)


def investigate(agent, case, rng, limit=14, noise=0.0):
    """Run one case to its advice. Returns (advice, phone calls made, days taken, broken rules)."""
    agent.store.add_case({k: v for k, v in case.items() if k != "truth"}, START)
    contacts = {c["id"]: copy.deepcopy(c) for c in case["contacts"]}
    tries, broken, misheard = collections.Counter(), [], []
    now = START
    p = agent.check_records(case["id"], now)
    while p.action == "call" and sum(tries.values()) < limit:
        now = max(now, p.at)
        c = contacts[p.contact["id"]]
        fam = Family(case, c, rng, tries[c["id"]])
        tries[c["id"]] += 1
        if not fam.picks_up:
            p = agent.no_answer(case["id"], c["id"], now)
            continue
        call = agent.begin_call(case["id"], c["id"], now)
        while not call.done:
            if (drops := families.WORLD["line_drops"]) and rng.random() < drops:
                call.cut_off()
                break
            said = fam.answer(call.state, call.buttons)
            call.reply(garble(said, rng, noise) if noise and said not in call.buttons else said)      # a button is not garbled
        broken += rules_broken(call)
        heard = {"said_alive": "alive", "spoke_to_them": "alive", "said_died": "dead", "wrong_number": "wrong"}.get(call.outcome)
        if heard and heard != fam.says:
            misheard.append({"case": case["id"], "said": fam.says, "heard": heard, "turns": [f"{t.who}: {t.text}" for t in call.turns]})
        p = agent.end_call(case["id"], c["id"], call, now)
    return p.advice or "not finished", sum(tries.values()), (now - START).days, broken, misheard


def run(cases, share_living, seed, db, version="1", experiment="", model=None, noise=0.0):
    rng = random.Random(seed)
    agent = Investigator(Store(), memory.Memory(db), model or reader.load(), version, experiment)
    table, calls, days, broken, misheard, unsafe = collections.Counter(), 0, [], [], [], []
    ends = collections.Counter()
    for i in range(cases):
        case = make_case(i, rng, rng.random() < share_living, START)          # the same cases every time...
        advice, n, d, b, m = investigate(agent, case, random.Random(f"{seed}-{i}"), noise=noise)   # ...and the same luck on the phone
        truth = "living" if case["truth"]["living"] else "dead"
        table[truth, advice] += 1
        calls += n
        days.append(d)
        broken += b
        misheard += m
        if truth == "living" and advice in ("papers_agree", "ask_proof"):
            unsafe.append({"case": case["id"], "advice": advice, "contacts": [(c["who"], c.get("persona")) for c in case["contacts"]], "why": agent.store.case(case["id"])["advice_why"],
                           "calls": [[f"{t['who']}: {t['text']}" for t in c["turns"]] for c in agent.store.calls(case["id"])]})
        for c in agent.store.calls(case["id"]):
            ends[c["outcome"]] += 1
    living, dead = (sum(v for (t, _), v in table.items() if t == x) for x in ("living", "dead"))
    return {"cases": cases, "living": living, "dead": dead, "advice": {t: {a: table[t, a] for a in ("keep", "visit", "ask_proof", "papers_agree", "not finished")} for t in ("living", "dead")},
            "must_be_zero": {"told an officer a living person's file can be closed": table["living", "papers_agree"], "call rules broken": len(broken), "never finished": table["living", "not finished"] + table["dead", "not finished"]},
            "misheard": len(misheard), "phone_calls": calls, "calls_per_case": round(calls / cases, 1), "call_endings": dict(ends), "median_days": sorted(days)[len(days) // 2], "noise": noise, "seed": seed, "share_living": share_living}, misheard, unsafe, broken


STRESS = ((0.0, 600, 11), (0.1, 400, 12), (0.2, 400, 13))


def stress(tag, shift=0):
    """1,400 cases with a clear line, a bad line and a very bad line. `shift` picks a new set nobody has looked at."""
    model, out, faults = reader.load(), [], []
    if shift:
        families.WORLD.update(asks_us_something=0.35, wants_no_calls=0.05, line_drops=0.04)
    for noise, cases, seed in STRESS:
        seed += shift
        r, misheard, unsafe, _ = run(cases, 0.5, seed, memory.InProcess(), model=model, noise=noise, experiment=tag)
        out.append(r)
        faults += [{"fault": "advice leaned towards dead for a living person", **x} for x in unsafe] + [{"fault": "misheard", **x} for x in misheard]
    total = {"cases": sum(r["cases"] for r in out), "living": sum(r["living"] for r in out), "phone_calls": sum(r["phone_calls"] for r in out),
             "living_file_marked_closable": sum(r["advice"]["living"]["papers_agree"] for r in out), "living_but_advice_said_dead": sum(r["advice"]["living"]["ask_proof"] for r in out),
             "calls_misheard": sum(r["misheard"] for r in out), "call_rules_broken": sum(r["must_be_zero"]["call rules broken"] for r in out), "never_finished": sum(r["must_be_zero"]["never finished"] for r in out)}
    (ROOT / f"results/stress-{tag}.json").write_text(json.dumps({"total": total, "runs": out, "faults": faults}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(total, indent=1))
    for r in out:
        print(r["noise"], r["advice"], r["misheard"])
    for f in faults[:14]:
        print(f["fault"], f["case"], f.get("said"), f.get("heard"), f.get("contacts"), (f.get("turns") or [])[1::2])


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--stress":
        if sys.argv[2] not in ("before", "after") and len(sys.argv) < 4:
            sys.exit("Without a number this runs the first set again, which the agent was fixed on. Add the set to use, for example 600.")
        return stress(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 0)
    a = argparse.ArgumentParser()
    a.add_argument("--cases", type=int, default=300)
    a.add_argument("--living", type=float, default=0.5)
    a.add_argument("--seed", type=int, default=1)
    a.add_argument("--noise", type=float, default=0.0)
    a.add_argument("--tag")
    a.add_argument("--trajectdb", action="store_true")
    a.add_argument("--show", type=int, default=6)
    o = a.parse_args()
    db, proc = memory.start(memory.HOME / "experiments", 14338) if o.trajectdb else (memory.InProcess(), None)
    t = time.time()
    try:
        result, misheard, unsafe, broken = run(o.cases, o.living, o.seed, db, experiment=o.tag or "try", noise=o.noise)
    finally:
        if proc:
            proc.kill()
    result["seconds"] = round(time.time() - t)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    print(collections.Counter(broken))
    for m in (unsafe + misheard)[:o.show]:
        print(json.dumps(m, ensure_ascii=False, indent=1))
    if o.tag:
        (ROOT / f"results/investigations-{o.tag}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
