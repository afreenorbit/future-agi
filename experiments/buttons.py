"""Experiment 11: what if fewer people press the phone's buttons than we guessed, or press the wrong one?

speech.py assumes that 7 in 10 people press a button when they are offered one, and that nobody slips. Both are guesses.
This tries every mix, on the same recordings of the same phrases, sent down an ordinary and a bad phone line.

    python experiments/buttons.py          the word list alone, two minutes, saved in results/buttons.json
    python experiments/buttons.py --quick  a fifth of the calls, not saved

A wrong answer here is what one call wrote down. It takes two people and a matching certificate before the agent says
that a file can be closed, so one slip cannot do it.
"""

import collections
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]
import speech  # noqa: E402
from stillhere import reader  # noqa: E402

PRESSES, SLIPS = (0, 0.3, 0.5, 0.7, 0.9), (0, 0.1, 0.2)


def job(args):
    line, presses, slips, living, n = args
    got = {(r["said"], r["voice"], r["line"]): r["heard"] for r in speech.heard()}
    rng, c = random.Random(41), collections.Counter()
    for i in range(n):
        v = speech.VOICES[i % 3]
        c[speech.one_call(reader.WordsOnly(), rng, living, lambda s: got[s, v, line], presses, slips)[0]] += 1
    return c


def main():
    n = 60 if "--quick" in sys.argv else 300
    grid = [(line, p, s) for line in ("phone", "bad") for p in PRESSES for s in (SLIPS if p else (0,))]
    with ProcessPoolExecutor(4) as pool:
        got = list(pool.map(job, [(*g, living, n) for g in grid for living in (True, False)]))
    out = [{"line": line, "presses": p, "slips": s, "calls": 2 * n, "right": a["right"] + b["right"], "officer_visits": a["visit"] + b["visit"], "living_heard_dead": a["wrong"], "dead_heard_living": b["wrong"]}
           for (line, p, s), a, b in zip(grid, got[::2], got[1::2])]
    print(f"{'line':<8}{'press a button':>15}{'press wrong':>13}{'calls':>7}{'right':>8}{'officer visits':>16}{'living, heard dead':>20}{'dead, heard living':>20}")
    for r in out:
        print(f"{r['line']:<8}{r['presses']:>15.0%}{r['slips']:>13.0%}{r['calls']:>7}{r['right'] / r['calls']:>8.0%}{r['officer_visits'] / r['calls']:>16.0%}{r['living_heard_dead']:>20}{r['dead_heard_living']:>20}")
    if "--quick" not in sys.argv:
        (ROOT / "results/buttons.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
