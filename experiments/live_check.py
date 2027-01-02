"""Experiment: can the Agent Learning Kit check a finished file on this computer, before the officer sees it?

Question: does the file say only what the family said? The kit by Future AGI compares two texts: does this follow from that, or go against it?
It runs on this computer, so nothing that a family says leaves it. It may only add doubt: then that call alone settles nothing.

We asked it about every recorded call in data/blind_calls.jsonl that ended with "living" or "has died". How each of them should have ended was written
down before the call was made. Each right file is also turned around ("living" for "has died", and back), to see whether the kit notices a file that
says the opposite of what the family said. The limits are set on tests 1 to 6, and the result is counted on tests 7 to 9.

The kit needs an environment of its own (Python 3.10 to 3.13, about 1 GB):

    python -m venv check && check/bin/pip install "agent-learning-kit[nli]"
    check/bin/python experiments/live_check.py ask [en or any]    asks the kit, and writes what it said to data/live_check_<en or any>.json
    python experiments/live_check.py [--save]                     counts
"""

import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = {"en": None, "any": "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"}      # en: as the kit comes, for English. any: the same check with a model that reads Hindi too
CLAIMS = {"said_alive": "living", "said_died": "died"}
LEARN, COUNT = range(1, 7), range(7, 10)
HINDI = re.compile("[\u0900-\u097f]")


def calls() -> list[dict]:
    rows = [json.loads(x) for x in (ROOT / "data/blind_calls.jsonl").read_text(encoding="utf-8").splitlines()]
    return [r for r in rows if r["ended"] in CLAIMS]


def who(r: dict) -> str:
    """The name that the agent read back."""
    said = " ".join(t for w, t in r["call"] if w == "agent")
    m = re.search(r"(?:calling about|How is|Is|Has|about) ((?:[A-Z][a-z]+ ?){2,3})", said) or re.search(r"([\u0900-\u097f]+ [\u0900-\u097f]+) जी", said)
    return m[1].strip() if m else "The pensioner"


def texts(r: dict) -> dict[str, str]:
    """What the family said, in the two shapes that we try."""
    said = [t for w, t in r["call"] if w == "person" and re.search(r"[^\W\d_]{2}", t)]
    both, asked = [], ""
    for w, t in r["call"]:
        if w == "agent":
            asked = re.split(r"(?<=[.।]) ", t)[-1]
        elif re.search(r"[^\W\d_]{2}", t):
            both.append(f"{asked} {t}")
    return {"words": " ".join(said)[-1200:], "with questions": " ".join(both)[-1800:]}


def ask(which: str) -> None:
    import warnings

    import fi.evals.metrics.hallucination.nli as kit

    warnings.filterwarnings("ignore")
    if MODELS[which]:
        kit._NLI_MODEL = MODELS[which]
    kit.check_entailment("a", "b")
    if not kit._nli_pipeline:
        raise SystemExit("The kit has no language model here, only its comparison of words. Install agent-learning-kit[nli].")
    kit._nli_pipeline.model.float()                              # some models come in half precision. A processor needs 6 to 11 seconds for a question then, and well under one like this
    out, began = {}, time.time()
    rows = [r for r in calls() if which == "any" or not HINDI.search(who(r))]       # the kit's own model reads English, so it is asked about the calls in English only
    for n, r in enumerate(rows):
        name, got = who(r), {}
        hindi = which == "any" and HINDI.search(name)
        for shape, said in texts(r).items():
            for claim, text in (("living", f"{name} जीवित हैं।" if hindi else f"{name} is alive."), ("died", f"{name} का देहांत हो गया है।" if hindi else f"{name} has died.")):
                label, sure = kit.check_entailment(said, text)
                got[f"{shape}, {claim}"] = [label.value, round(sure, 3)]
        out[r["id"] + f"/{r['test']}"] = got
        if n % 10 == 0:
            print(n, "of", len(rows), f"{time.time() - began:.0f}s", flush=True)
    each = (time.time() - began) / len(rows) / 4
    (ROOT / f"data/live_check_{which}.json").write_text(json.dumps({"seconds_each": round(each, 2), "calls": out}, ensure_ascii=False, indent=0), encoding="utf-8")


def against(got: dict, shape: str, claim: str) -> float:
    """How strongly the kit is against this claim: it goes against what was said, or the opposite follows from it."""
    other = "died" if claim == "living" else "living"
    a, b = got[f"{shape}, {claim}"], got[f"{shape}, {other}"]
    return max(a[1] if a[0] == "contradiction" else 0, b[1] if b[0] == "entailment" else 0)


def main() -> None:
    rows, out = calls(), {"date": datetime.now().date().isoformat()}
    for which in MODELS:
        file = ROOT / f"data/live_check_{which}.json"
        if not file.exists():
            continue
        kept = json.loads(file.read_text(encoding="utf-8"))
        mine = [r for r in rows if f"{r['id']}/{r['test']}" in kept["calls"]]

        def count(tests, shape: str, limit: float) -> dict:
            c = dict(right=0, right_doubted=0, turned_round=0, turned_round_caught=0, wrong=0, wrong_caught=0)
            for r in mine:
                if r["test"] not in tests:
                    continue
                got, claim = kept["calls"][f"{r['id']}/{r['test']}"], CLAIMS[r["ended"]]
                doubt = against(got, shape, claim) >= limit
                if r["judged"] == "wrong":
                    c["wrong"] += 1
                    c["wrong_caught"] += doubt
                else:
                    c["right"] += 1
                    c["right_doubted"] += doubt
                    c["turned_round"] += 1
                    c["turned_round_caught"] += against(got, shape, "died" if claim == "living" else "living") >= limit
            return c

        # the setting that catches the most, as long as it doubts at most 1 right file in 20
        tried = [(shape, n / 100) for shape in ("words", "with questions") for n in range(50, 100, 3)]
        ok = [(t, c) for t in tried if (c := count(LEARN, *t))["right_doubted"] <= c["right"] * 0.05]
        best = max(ok, key=lambda x: (x[1]["turned_round_caught"] + 3 * x[1]["wrong_caught"], -x[1]["right_doubted"]))[0] if ok else None
        out[which] = {"seconds_each": kept["seconds_each"], "setting": best, "learned_on": count(LEARN, *best) if best else None, "counted_on": count(COUNT, *best) if best else None,
                      "at_half": {shape: count(range(1, 10), shape, 0.5) for shape in ("words", "with questions")}}
    print(json.dumps(out, indent=1))
    if "--save" in sys.argv:
        (ROOT / "results/live-check.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    ask(sys.argv[2] if len(sys.argv) > 2 else "any") if "ask" in sys.argv else main()
