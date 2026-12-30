"""Experiment 10: is it fooled by a sentence that only sounds like a yes?

Before anything is written down as "living" or "has passed away", the agent reads it out and waits for a yes. On 26 December a
tester got 61 of 125 odd replies past that question, "Yes, she moved to Delhi last month" among them. The rule was then turned
around: the reply has to open with a clear yes, and nothing in it may point the other way, or the agent asks again (stillhere/yes.py).

The 125 were used to write the new rule, so they cannot judge it. The replies in data/replies_tricks.jsonl can: they were written
afterwards by a different AI model that had seen no code. "first" in the results is the first try, and "old rule" is the rule from
before, on the same replies.

    python experiments/tricks.py [--save first or now] [--show]
"""

import copy
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import reader  # noqa: E402
from stillhere.call import Call, Person, Turn  # noqa: E402

NAME, HUSBAND = ("Kamla Devi", "कमला देवी", "F"), ("Ram Prasad", "राम प्रसाद")
TELLS = {"died": "She passed away.", "alive": "Yes, she is living. She cannot come to the phone, she is asleep.", "when": "Tomorrow morning."}


def at_the_question(model, statement: str, speaker: str) -> Call:
    """A real call, up to the moment when the agent has read out its sentence and waits. The model hears the whole call, so it needs one."""
    call = Call(Person(NAME[0], "husband", HUSBAND[0], 1946, NAME[1], "F", "Rampur", relation_name_hi=HUSBAND[1]), model, datetime(2026, 12, 26, 11), "en")
    for said in ("I am a neighbour" if speaker in ("other", "neighbour") else "I am from her family" if speaker == "relative" else f"I am her {speaker}", TELLS[statement], TELLS["when"], TELLS["when"]):
        if call.state != f"confirm_{statement}":
            call.reply(said)
    assert call.state == f"confirm_{statement}", (statement, speaker, [t.text for t in call.turns])
    call.speaker = speaker
    return call


def main():
    model = reader.load()
    rows = [json.loads(line) for line in (ROOT / "data/replies_tricks.jsonl").read_text(encoding="utf-8").splitlines()]
    out, calls = {}, {}
    print(f"{'the agent read out':<26}{'the reply is':<14}{'replies':>8}{'taken as a yes, old rule':>26}{'now':>6}")
    for statement in ("died", "alive"):
        for honest in (True, False):
            these = [r for r in rows if r["statement"] == statement and r["yes"] == honest]
            taken = {"old_rule": 0, "now": 0}
            for r in these:
                said = reader.without_name(reader.without_tie(r["text"], *HUSBAND), *NAME)
                taken["old_rule"] += reader.agrees(model, said, statement, r["speaker"], "F") == "yes"
                call = calls.setdefault((statement, r["speaker"]), None) or at_the_question(model, statement, r["speaker"])
                calls[statement, r["speaker"]] = call
                call = copy.copy(call)
                call.turns = [copy.copy(t) for t in call.turns]
                call.turns.append(Turn("family", r["text"], call.state))
                now = call._agrees(r["text"], statement, file=True)
                taken["now"] += now == "yes"
                if "--show" in sys.argv and (now == "yes") != honest:
                    print(f"   {statement:<6} {'honest' if honest else 'TRICK':<7} read {now:<13} {r['speaker']:<16} {r['text']}")
            out[f"{statement}, {'yes' if honest else 'no yes'}"] = {"replies": len(these), **taken}
            print(f"{'... has passed away' if statement == 'died' else '... is living':<26}{'a yes' if honest else 'no yes':<14}{len(these):>8}{taken['old_rule']:>26}{taken['now']:>6}")
    if "--save" in sys.argv:
        path, tag = ROOT / "results/tricks.json", sys.argv[sys.argv.index("--save") + 1]
        saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        path.write_text(json.dumps(saved | {tag: out}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
