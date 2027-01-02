"""Does it understand what an officer asks for?

Five sets of 60 instructions: data/blind_tasks_1.jsonl to _5. The first four were each written by an AI agent that had seen only the list of 33 made-up people,
never the program. For the fifth the people were chosen by lot first, and a language model put that into an officer's words (experiments/make_tasks.py).
Each set was scored once before anything was changed for it. Those first tries are in results/tasks.json. The words were then fixed, so a later score
on the same set is no fair number. About twelve of each sixty must not be started: they ask for what it cannot do, or name somebody who is not on the list.

    python experiments/tasks.py                 the word list alone, all five sets
    python experiments/tasks.py --round 5       one set
    python experiments/tasks.py --model         also the Omega agent on the language model (needs python get_ready.py), and both together
    python experiments/tasks.py --show          print what went wrong
"""

import argparse
import collections
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import memory, reader  # noqa: E402
from stillhere.app import Desk, read_csv  # noqa: E402
from stillhere.store import Store  # noqa: E402
from stillhere.task import ask_agent, read_task, who  # noqa: E402

TASKS: list[dict] = []
TODAY = datetime(2026, 12, 28).date()


def people() -> list[dict]:
    d = Desk(Store(), memory.InProcess(), reader.WordsOnly(), json.loads((ROOT / "data/demo_cases.json").read_text(encoding="utf-8")))
    for c in read_csv((ROOT / "data/practice_list.csv").read_text(encoding="utf-8-sig")):
        d.store.add_case(c, d.now())
    return d.store.cases()


def ask_the_model(address: str, cases: list[dict]) -> list[dict]:
    """The same Omega agent as in the app, four sentences at a time."""
    def some(k: int) -> list[dict]:
        lines = "\n".join(json.dumps({"words": t["words"], **ask_agent(t["words"], cases, TODAY), "model": address}, ensure_ascii=False) for t in TASKS[k::4])
        out = subprocess.run(["node", str(ROOT / "omega/reader.ts")], input=lines, capture_output=True, text=True, encoding="utf-8", env=os.environ | {"NODE_NO_WARNINGS": "1", "STILLHERE_READER_SLOT": str(2 + k)})
        if out.returncode:
            raise SystemExit(out.stderr[-1500:])
        return [json.loads(line) for line in out.stdout.splitlines()]
    with ThreadPoolExecutor(4) as pool:
        parts = list(pool.map(some, range(4)))
    return [parts[n % 4][n // 4] for n in range(len(TASKS))]


def verdict(t: dict, started: list[str] | None, calls: bool) -> str:
    """`started` is None when the program asks back or says no."""
    if not t["ok"]:
        return "right" if not started else "started what it should not"
    if not started:
        return "asked back for nothing"
    if set(started) not in (set(t["people"]), set(t["or_people"] or t["people"])):
        return "other people"
    return "right" if calls == t["calls"] else "phoning: wrong"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", action="store_true")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--save", default="")
    ap.add_argument("--round", type=int, default=0, help="1 to 5. Each round was written by somebody else, and scored before anything was changed")
    a = ap.parse_args()
    for n in (a.round,) if a.round else (1, 2, 3, 4, 5):
        TASKS.extend(json.loads(line) for line in (ROOT / f"data/blind_tasks_{n}.jsonl").read_text(encoding="utf-8").splitlines() if line.strip())
    cases = people()
    file = ROOT / "results/tasks_model.json"             # what the agent wrote for each sentence, so that a score can be repeated without it
    kept = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    if a.model:
        if not reader.available():
            raise SystemExit("This needs the language model: python get_ready.py")
        model = reader.load()                            # it stops together with this program
        kept |= {m["words"]: m for m in ask_the_model(model.address, cases)}
        file.write_text(json.dumps(kept, ensure_ascii=False, indent=0), encoding="utf-8")
    said = [kept.get(t["words"]) for t in TASKS]
    score, rows = collections.defaultdict(collections.Counter), []
    for t, m in zip(TASKS, said):
        task = read_task(t["words"], cases, TODAY, m and m["reading"])
        ways = {"words": read_task(t["words"], cases, TODAY)} | ({"both": task} if m else {})
        for name, w in ways.items():
            ids = None if w["problem"] else [c["id"] for c in who(w, cases, TODAY)]
            v = verdict(t, ids, w["calls"]) + (", but asked the officer to look again" if ids and w["doubts"] else "")
            score[name][v] += 1
            if v != "right":
                rows.append((name, v, t, ids, w))
    for name, c in score.items():
        print(f"{name:6} {dict(c)}")
    if a.show:
        for name, v, t, ids, w in rows:
            print(f"\n[{name}] {v}\n   {t['words']}\n   wanted {t['people'] or 'nothing started'} calls {t['calls']} ({t['note']})\n   got    {ids} calls {w['calls']} {w['problem']} " + str([("not " if c["not"] else "") + c["what"] + "=" + str(c["value"]) for c in w["conditions"]]) + f" doubts {w['doubts']} unused {w['unused']}")
    if a.save:
        out = ROOT / "results/tasks.json"
        old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
        out.write_text(json.dumps(old | {a.save: {"date": datetime.now().date().isoformat(), "sentences": len(TASKS), **{k: dict(v) for k, v in score.items()}}}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
