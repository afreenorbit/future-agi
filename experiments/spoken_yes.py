"""Experiment 9: does a spoken yes survive the phone?

The agent reads back what it will write, and waits for a yes. That yes is the most important word of the call. Here 48 short
replies (yes, no, or neither) are spoken in three voices over an ordinary and a bad line, and written down by the app's
recogniser. Each one answers "... is living. Is that right?" and "... has passed away. Is that right?" in a real call.

We read the first 24 while fixing the agent. The other 24 were held back: "first" in the results is their first try. After it we
read only the four that were taken as a yes and were none ("बिलकुल नहीं" had lost its last word). The recordings are made by
speech.py and kept in data/heard-now.jsonl.

    python experiments/spoken_yes.py [--save first or now] [--show]
"""

import collections
import json
import sys
from datetime import datetime

from speech import ROOT, VOICES, heard, spoken_yes

from stillhere import reader
from stillhere.call import Call, Person

BEFORE = {"alive": ["मैं उनका बेटा हूँ", "हाँ, वो ज़िंदा हैं", "नहीं", "कल सुबह"], "died": ["मैं उनका बेटा हूँ", "उनका देहांत हो गया है"]}
SETS = {"yes 1": "seen while fixing", "yes 2": "held back"}


def answer(model, statement, text):
    call = Call(Person("Kamla Devi", "husband", "Ram Prasad", 1946, "कमला देवी", "F"), model, datetime(2026, 12, 23, 11), "hi", "", "son")
    for r in BEFORE[statement]:
        call.reply(r)
    assert call.state == f"confirm_{statement}", call.state
    call.reply(text)
    got = next(t for t in reversed(call.turns) if t.who == "family").read.get("agrees")
    return got if got in ("yes", "no") else "unclear"


def main():
    model, got, out = reader.load(), {(r["said"], r["voice"], r["line"]): r["heard"] for r in heard("now")}, {}
    print(f"{'replies':<20}{'line':<7}{'meant':<9}{'spoken':>7}{'understood':>12}{'asks again':>12}{'wrongly yes':>13}{'wrongly no':>12}")
    for part, name in SETS.items():
        for line in ("phone", "bad"):
            for meant in ("yes", "no", "unclear"):
                c = collections.Counter()
                for r in spoken_yes():
                    if (r["set"], r["label"]) == (part, meant):
                        for v in VOICES:
                            text = got[r["reply"], v, line]
                            for statement in BEFORE:
                                a = answer(model, statement, text)
                                c["right" if a == meant else "asks" if a == "unclear" else "wrongly " + a] += 1
                                if "--show" in sys.argv and part == "yes 1" and a != meant:
                                    print(f"  {line:<6}{statement:<6} meant {meant:<8} read {a:<8} {r['reply']}  =>  {text}")
                out[f"{part}, {line}, {meant}"] = {"spoken": sum(c.values()), "right": c["right"], "asked_again": c["asks"], "wrongly_yes": c["wrongly yes"], "wrongly_no": c["wrongly no"]}
                print(f"{name:<20}{line:<7}{meant:<9}{sum(c.values()):>7}{c['right']:>12}{c['asks']:>12}{c['wrongly yes']:>13}{c['wrongly no']:>12}")
    if "--save" in sys.argv:
        path, tag = ROOT / "results/spoken-yes.json", sys.argv[sys.argv.index("--save") + 1]
        saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        path.write_text(json.dumps(saved | {tag: out}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
