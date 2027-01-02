"""Counts the practice calls that volunteers played. They are real people who acted a made-up role in their own words: not pensioners, not families.

    python experiments/volunteers.py            the count, and every call that went wrong, line by line
    python experiments/volunteers.py --save     also results/volunteers.json and the calls themselves, without codes, in data/volunteer_calls.jsonl

A call counts when the volunteer answered the questions at its end. Calls that were not finished are counted apart, and nobody's first try is left out.
"""

import argparse
import collections
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FOLDER = Path(os.environ.get("STILLHERE_HOME", Path.home() / ".still-here")) / "practice"


def count(calls: list[dict]) -> dict:
    done = [c for c in calls if c.get("verdict")]
    tally = lambda some: {k: sum(c["verdict"] == k for c in some) for k in ("right", "visit", "wrong")} | {"calls": len(some)}  # noqa: E731
    return {"people": len({c["who"] for c in done}), "not_finished": len(calls) - len(done), **tally(done), "spoke": tally([c for c in done if "spoken" in c["how"]]), "typed": tally([c for c in done if "spoken" not in c["how"]]),
            "in_hindi": tally([c for c in done if c["lang"] == "hi"]), "by_card": {k: tally([c for c in done if c["card"] == k]) for k in sorted({c["card"] for c in done})},
            "understood_me": dict(collections.Counter(c["as_meant"] or "no answer" for c in done)), "calls_with_an_odd_reply": sum(bool(c["odd"]) for c in done), "odd_replies": sum(len(c["odd"]) for c in done), "hung_up": sum(c["hung_up"] for c in done),
            "first_call": min((c["at"][:10] for c in done), default=""), "last_call": max((c["at"][:10] for c in done), default=""), "readers": sorted({c["readers"] for c in done})}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", action="store_true")
    a = ap.parse_args()
    calls = sorted((json.loads(f.read_text(encoding="utf-8")) for f in FOLDER.glob("*.json")), key=lambda c: c["at"]) if FOLDER.exists() else []
    if not calls:
        raise SystemExit("Nobody has played a practice call on this computer yet. Start the app and open http://127.0.0.1:8090/practice")
    n = count(calls)
    print(json.dumps(n, ensure_ascii=False, indent=1))
    for c in calls:
        if c.get("verdict") in ("wrong", "visit") or c.get("odd"):
            print(f"\n{c.get('verdict', 'not finished').upper()} {c['card']}, meant {c.get('meant')}, ended {c['outcome']}" + (f" | {c['comment']}" if c.get("comment") else ""))
            for i, t in enumerate(c["turns"]):
                print(f"   {'!' if i in c.get('odd', []) else ' '} {'agent ' if t['who'] == 'agent' else 'PERSON'} {t['text']}")
    if a.save:
        (ROOT / "results/volunteers.json").write_text(json.dumps(n, ensure_ascii=False, indent=1), encoding="utf-8")
        keep = [{k: v for k, v in c.items() if k not in ("id", "who", "at")} for c in calls if c.get("verdict")]
        (ROOT / "data/volunteer_calls.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in keep), encoding="utf-8")
        print(f"\nSaved {len(keep)} calls. Read them once before you push: people sometimes type a real name.")


if __name__ == "__main__":
    main()
