"""Make typed jobs whose right answer is known before anybody writes the sentence.

The people are chosen first, by conditions that are drawn by lot. Then the language model on this computer (Gemma 4 E2B) puts the conditions into the words
of an officer, in a way of writing that is also drawn by lot. It never sees the program or the list. Some of what it writes does not say what it was asked
to say. Those sentences are taken out by hand before anything is scored, and the file says how many.

    python experiments/make_tasks.py <seed> <how many> <out.jsonl>          needs python get_ready.py
"""

import json
import random
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]
TODAY = date(2026, 12, 28)
MONTHS = "January February March April May June July August September October November December".split()
WHY = {"field_report": "a field worker's report", "data_match": "an automatic match with another database", "certificate": "a death certificate", "missed_check": "a missed yearly check"}
STYLES = [
    ("English", "short and hurried, like a text message on a phone, lower case, one small typing mistake"),
    ("English", "polite office English as written in India"),
    ("English", "spoken language, as in a voice message, with a few filler words"),
    ("English", "one plain sentence"),
    ("English", "two short sentences"),
    ("Hinglish: Hindi written in Latin letters, mixed with English words", "casual, as on WhatsApp"),
    ("Hinglish: Hindi written in Latin letters", "a senior officer telling a junior what to do"),
    ("Hindi in Devanagari letters", "plain spoken Hindi"),
    ("Hindi in Devanagari letters", "official Hindi as in an office note"),
]
CANNOT = ["Restart the pension of {name} from this month.", "Stop the pension of {name}.", "Pay {name} the money of the missed months.", "Close the case of {name} as dead.", "Ask how many pensions were stopped in the whole state this year.",
          "Ask what the weather will be tomorrow in {village}.", "Check all pensioners in the village Madhopur.", "Check the pensioner Ganga Sagar Mishra.", "Ask who made this program.", "Change the phone number of {name} to a new one.",
          "Ask whether the last job went well.", "Translate the letter to the family into Tamil.", "Say that something is wrong and should be fixed, without saying what or for whom.", "Delete everybody from the list.", "Ask for a holiday next Monday."]


def conditions(rng: random.Random, people: list[dict]) -> tuple[list[str], list[str], bool]:
    """What the officer wants, in plain words, and who that is. Our own check of each person, not the program's."""
    villages, by = sorted({p["village"] for p in people}), sorted({p["flag"]["by"] for p in people})
    age = lambda p: TODAY.year - p["birth_year"]  # noqa: E731
    day = lambda p: p["flag"]["date"]  # noqa: E731

    def village():
        v = rng.sample(villages, rng.choice([1, 1, 1, 2]))
        return ("in the village " + v[0] if len(v) == 1 else f"in the villages {v[0]} and {v[1]}"), lambda p: p["village"] in v

    def sex():
        s = rng.choice("FM")
        return {"F": "only women", "M": "only men"}[s], lambda p: p["sex"] == s

    def old():
        n, up = rng.choice([70, 75, 80, 85]), rng.random() < 0.7
        return (f"older than {n} years" if up else f"younger than {n} years"), lambda p: age(p) > n if up else age(p) < n

    def born():
        y, kind = rng.randint(1938, 1955), rng.choice(["before", "after"])
        return f"born {kind} {y}", lambda p: p["birth_year"] < y if kind == "before" else p["birth_year"] > y

    def marked_by():
        b = rng.choice(by)
        return f"marked dead by “{b}”", lambda p: p["flag"]["by"] == b

    def why():
        k = rng.choice(list(WHY))
        return f"marked dead because of {WHY[k]}", lambda p: p["flag"]["kind"] == k

    def paper():
        yes = rng.random() < 0.4
        return ("with a death certificate on file" if yes else "without a death certificate on file"), lambda p: bool(p.get("death_record")) == yes

    def unpaid():
        n = rng.choice([1, 2, 3, 4])
        return f"without money for {n} month{'s' * (n > 1)} or more", lambda p: (p.get("months_unpaid") or 0) >= n

    def month():
        d = day(rng.choice(people))
        return f"marked dead in {MONTHS[int(d[5:7]) - 1]} {d[:4]}", lambda p: day(p)[:7] == d[:7]

    def named():
        some = rng.sample(people, rng.choice([1, 1, 2]))
        some = [p for p in some if sum(q["name"] == p["name"] for q in people) == 1] or [next(p for p in people if p["name"] == "Parvati Bai")]
        return " and ".join(p["name"] for p in some), lambda p: p in some

    for _ in range(500):
        kind = rng.random()
        if kind < 0.08:
            parts, fits = [("everybody on the list", lambda p: True)], people
        elif kind < 0.2:
            parts = [named()]
        else:
            parts = [f() for f in rng.sample([village, village, sex, old, born, marked_by, why, paper, unpaid, month], rng.choice([1, 2, 2, 3])) ]
            if len({f.__qualname__ for _, f in parts}) < len(parts):
                continue
        fits, says = [p for p in people if all(f(p) for _, f in parts)], [s for s, _ in parts]
        if kind >= 0.2 and len(fits) > 2 and rng.random() < 0.2:
            out = rng.choice(fits)
            if sum(q["name"] == out["name"] for q in people) == 1:
                fits, says = [p for p in fits if p is not out], [*says, f"but leave out {out['name']}"]
        if kind >= 0.2 and len(fits) > 4 and rng.random() < 0.25:
            n, order = rng.choice([2, 3]), rng.choice([("the oldest", "birth_year", False), ("without money for the longest time", "months_unpaid", True)])
            ranked = sorted(fits, key=lambda p: p.get(order[1]) or 0, reverse=order[2])
            if (ranked[n - 1].get(order[1]) or 0) == (ranked[n].get(order[1]) or 0):
                continue                                                        # two people share the last place, so there is no one right answer
            fits, says = ranked[:n], [*says, f"of these only the {n} who are {order[0]}"]
        if fits:
            calls = rng.random() < 0.7
            return says + ([] if calls else ["look at the papers only, do not phone anybody"]), [p["id"] for p in fits], calls
    raise RuntimeError


def write(model, brief: str, style: tuple[str, str], seed: int, question: bool) -> str:
    ask = (f"You are an officer in a pension office in India. You have an assistant who looks at the cases of pensioners that were marked dead by mistake and can phone their families.\n"
           f"Write one message to this assistant. {'It says this' if question else 'Ask for exactly these people'}: {brief}\n"
           f"Language: {style[0]}. Way of writing: {style[1]}.\n"
           + ("" if question else "Every condition must be in the message, nothing may be added, and names, villages and numbers stay as they are. Use your own words for the rest.\n") + "Answer with the message only.")
    body = {"messages": [{"role": "user", "content": ask}], "temperature": 0.9, "top_p": 0.95, "seed": seed, "max_tokens": 160, "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(f"http://127.0.0.1:{model.port}/v1/chat/completions", json.dumps(body).encode(), {"content-type": "application/json", "authorization": f"Bearer {model._key}"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return " ".join(json.load(r)["choices"][0]["message"]["content"].split()).strip(' "“”')


def main(seed: int, many: int, out: str) -> None:
    from concurrent.futures import ThreadPoolExecutor

    from tasks import people

    from stillhere.listener import Listener
    rng, everybody, jobs = random.Random(f"jobs {seed}"), people(), []
    for n in range(many):
        style = rng.choice(STYLES)
        if n % 5 == 4:
            brief = rng.choice(CANNOT).format(name=rng.choice(everybody)["name"], village=rng.choice(everybody)["village"])
            jobs.append((n, style, brief, dict(ok=False, people=[], or_people=None, calls=True, note=brief)))
        else:
            says, who, calls = conditions(rng, everybody)
            jobs.append((n, style, "; ".join(says), dict(ok=True, people=who, or_people=None, calls=calls, note="; ".join(says))))
    model = Listener()
    with ThreadPoolExecutor(4) as pool:
        words = list(pool.map(lambda j: write(model, j[2], j[1], seed * 1000 + j[0], not j[3]["ok"]), jobs))
    model.close()
    with open(out, "w", encoding="utf-8") as f:
        for w, (_, style, _, t) in zip(words, jobs):
            f.write(json.dumps({"words": w, **t, "style": f"{style[0].split(':')[0]}, {style[1]}"}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3])
