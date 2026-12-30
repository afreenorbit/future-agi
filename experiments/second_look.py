"""Does a second reading of a finished call find the calls that the agent got wrong?

The checker (omega/checker.ts) reads the recorded calls of data/blind_calls.jsonl that ended in "living" or "has died". Calls that were written
down wrong should be doubted, and calls that were right should be left alone. The question it is asked was written after we had seen the wrong
calls of rounds 1 to 8, so for those rounds this is no fair number. Round 9 came later.

    python experiments/second_look.py --round 9 --save       needs python get_ready.py
    python experiments/second_look.py --show                 who was doubted
"""

import argparse
import collections
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import reader, second_look  # noqa: E402

FILE = ROOT / "results/second-look.json"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, action="append", help="1 to 9. Can be given more than once. Without it: all")
    ap.add_argument("--every", type=int, default=1, help="only every n-th of the calls that ended right, to be quicker. All the wrong ones are always read")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    calls = [json.loads(line) for line in (ROOT / "data/blind_calls.jsonl").read_text(encoding="utf-8").splitlines()]
    calls = [c for c in calls if c["ended"] in second_look.SETTLED and (not a.round or c["test"] in a.round)]
    wrong, right = [c for c in calls if c["judged"] == "wrong"], [c for c in calls if c["judged"] != "wrong"]
    calls = wrong + right[::a.every]
    address = os.environ.get("STILLHERE_READER_URL")
    if not address:
        if not reader.available():
            raise SystemExit("This needs the language model: python get_ready.py")
        model = reader.load()                               # it stops together with this program
        address = f"http://127.0.0.1:{model.port}"

    def some(k: int) -> list[dict]:
        lines = "\n".join(json.dumps({"id": f"{c['test']}/{c['id']}", "ask": second_look.ask([{"who": "family" if who == "person" else "agent", "text": text} for who, text in c["call"]]), "form": second_look.FORM, "model": address}, ensure_ascii=False) for c in calls[k::3])
        out = subprocess.run(["node", str(ROOT / "omega/checker.ts")], input=lines, capture_output=True, text=True, encoding="utf-8", env=os.environ | {"NODE_NO_WARNINGS": "1", "STILLHERE_READER_SLOT": str(3 + k)}) if lines else None
        if out and out.returncode:
            raise SystemExit(out.stderr[-1500:])
        return [json.loads(line) for line in out.stdout.splitlines()] if out else []
    with ThreadPoolExecutor(3) as pool:
        said = {x["id"]: x for part in pool.map(some, range(3)) for x in part}
    rows: dict = collections.defaultdict(collections.Counter)
    for c in calls:
        x = said[f"{c['test']}/{c['id']}"]
        why = second_look.doubt(x["reading"], "the pensioner")
        kind = "wrong" if c["judged"] == "wrong" else "right"
        rows[c["test"]][f"{kind}, doubted" if why else kind] += 1
        if x.get("error"):
            rows[c["test"]]["no answer"] += 1
        if a.show and (why or kind == "wrong"):
            print(f"{c['test']}/{c['id']} {kind:5} {c['ended']:10} {c['caller'][:60]:60} -> {why or 'no doubt'}")
    seconds = sorted(x["ms"] / 1000 for x in said.values())
    out = {str(k): dict(v) for k, v in sorted(rows.items())}
    total = sum(rows.values(), collections.Counter())
    print(json.dumps(out, indent=1), dict(total), f"half of them took {seconds[len(seconds) // 2]:.0f} seconds or less")
    if a.save:
        kept = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
        FILE.write_text(json.dumps(kept | out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
