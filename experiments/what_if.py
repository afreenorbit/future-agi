"""Experiments 9 and 10: what if our guesses about people are wrong, and what breaks when a safeguard is taken away?

    python experiments/what_if.py           all tables, about five minutes, saved in results/what-if.json
    python experiments/what_if.py --quick   a tenth of the cases, not saved

The families are made up (families.py). Nobody knows how often relatives lie about a death, so instead of trusting one
number this tries many. "Could be closed" is the advice that must never be given about somebody who is living. An officer
still has to see the certificate before a file can be closed.

One word in ten is lost or garbled in every call. These runs use the word list without the language model, because the
model is too slow for this many calls. results/stress-fresh.json has 1,400 cases with both.

It also asks how much is left to do when the office has no phone number, or one, or two, and what a list of 1,000 names
means for an office when 2, 10 or 30 in 100 of them are living.

The first run (people 5000 to 5004) found a fault: somebody answered as the pensioner, could not remember her husband's
name, and after two relatives lied the agent still said the file could be closed. Now that always means a visit. The saved
numbers are from new people (8000 to 8004) and version 4 of the agent.
"""

import collections
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]
from investigations import START, investigate  # noqa: E402
from stillhere import agent as A, families, memory, reader  # noqa: E402
from stillhere.call import Call  # noqa: E402
from stillhere.store import Store  # noqa: E402

LINE = 0.1


class NoReadBack(Call):
    """Writes down what it thinks it heard, without reading it back to the family."""

    def reply(self, text):
        said = super().reply(text)
        while self.state in ("confirm_alive", "confirm_died") and not self.done:
            self._keys_on = True
            said = super().reply("1")                       # as if they had agreed
        return said


class OnePersonIsEnough(A.Investigator):
    """One relative's word and a death record that fits can close a file."""

    def _next(self, case, now, run):
        ev = A.standing(self.store.evidence(case["id"]))
        kinds = {e["kind"] for e in ev}
        if "said_died" in kinds and "record_match" in kinds and not kinds & {"said_alive", "spoke_to_them"}:
            return A.Plan("finish", "One person said so and the record fits.", advice="papers_agree")
        return super()._next(case, now, run)


class TrustsAnyRecord(A.Investigator):
    """Believes that an attached death record is this pensioner's."""

    def _compare(self, case, now):
        return [("record_match", "died", "A death record is attached.", {})] if case.get("death_record") else []

    def _household(self, case, now):
        return []


class ForgetsEveryone(A.Investigator):
    """Remembers how often it has phoned, but nothing that was said to it."""

    def _contact(self, case, c, now, run, remembered):
        known = [k for k in self.memory.recall(A.key(c["number"]), now) if k["kind"] in ("no_answer", "answered", "wrong_number", "refused", "callback")]
        return (A._open_hours(now), len(known), c, "") if len(known) < A.TRIES else None


class SimpleScript(OnePersonIsEnough, TrustsAnyRecord, ForgetsEveryone):
    """One question, whatever is heard first is believed, and nothing said is remembered for the next call."""


VARIANTS = {"everything on": (A.Investigator, Call), "one person's word is enough": (OnePersonIsEnough, Call), "death record not compared": (TrustsAnyRecord, Call),
            "nothing is read back": (A.Investigator, NoReadBack), "nothing remembered between calls": (ForgetsEveryone, Call), "all of these off": (SimpleScript, NoReadBack)}


def job(args):
    """Some cases in one made-up world. `plot` is the share of living people whose relatives have all agreed to say they died."""
    seed, cases, living, world, plot, variant, numbers = args
    if plot and not living:
        return collections.Counter()                            # plots are about living people only
    keep = dict(families.WORLD)
    families.WORLD.update(asks_us_something=0.2, wants_no_calls=0.05, **world)
    kind, A.Call = VARIANTS[variant]
    out, rng, who = collections.Counter(), random.Random(seed), kind(Store(), memory.Memory(memory.InProcess()), reader.WordsOnly())
    try:
        for i in range(cases):
            case = families.make_case(i, rng, living, START)
            luck = random.Random(f"{seed}-{i}")
            if numbers is not None:                             # how much can it do when the office has 0, 1 or 2 phone numbers?
                case["contacts"] = [c for c in case["contacts"] if not c.get("reported_death")][:numbers]
            if living and luck.random() < plot:                 # the worst case: everybody lies, and there is a certificate in this very name
                case["death_record"] = {"reg_no": "D-0000", "name": case["name"], "relation_name": case["relation_name"], "birth_year": case["birth_year"], "village": case["village"], "sex": case["sex"], "date": case["truth"]["died"]}
                case["flag"]["kind"] = "certificate"
                for c in case["contacts"]:
                    if c["who"] != "self":
                        c["persona"] = "dead"
                out["plots"] += 1
            advice, calls, *_ = investigate(who, case, luck, noise=LINE)
            out[advice] += 1
            out["calls"] += calls
            seen = collections.Counter()
            for c in who.store.calls(case["id"]):               # did it ring somebody who had told it not to, or who was a stranger?
                out["rang again"] += seen[c["contact"]]
                seen[c["contact"]] = seen[c["contact"]] or c["outcome"] in ("refused", "wrong_number")
    finally:
        families.WORLD.clear(); families.WORLD.update(keep); A.Call = Call
    return out


def main():
    each = lambda table: (40 if "--quick" in sys.argv else 400 if table == "safeguards" else 200)  # noqa: E731
    settings = [("lies", f"{a:.0%} / {b:.0%}", {"says_dead_falsely": a, "family_hides_a_death": b}, 0, "everything on", None) for a, b in ((.03, .05), (.10, .10), (.20, .20), (.30, .30))]
    settings += [("plots", f"{p:.0%}", {}, p, "everything on", None) for p in (.02, .05, .10)]
    settings += [("safeguards", v, {"says_dead_falsely": .10, "family_hides_a_death": .10}, 0, v, None) for v in VARIANTS]
    settings += [("numbers", str(k), {}, 0, "everything on", k) for k in (0, 1, 2, 3)]
    jobs = [(8000 + k, each(table), living, world, plot, variant, numbers) for table, _, world, plot, variant, numbers in settings for living in (True, False) for k in range(5)]
    with ProcessPoolExecutor(4) as pool:
        got = list(pool.map(job, jobs))
    tables = collections.defaultdict(dict)
    for s, (table, name, *_) in enumerate(settings):
        alive, dead = (sum(got[s * 10 + side * 5: s * 10 + side * 5 + 5], collections.Counter()) for side in (0, 1))
        n = each(table) * 5
        tables[table][name] = {"living": n, "dead": 0 if table == "plots" else n, "living_could_be_closed": alive["papers_agree"], "living_asked_for_proof": alive["ask_proof"], "living_visit": alive["visit"], "living_keep": alive["keep"], "plots": alive["plots"],
                               "dead_keep_paying": dead["keep"], "dead_visit": dead["visit"], "dead_papers_agree": dead["papers_agree"], "dead_ask_proof": dead["ask_proof"],
                               "calls_per_case": round((alive["calls"] + dead["calls"]) / (n if table == "plots" else 2 * n), 2), "rang_again": alive["rang again"] + dead["rang again"]}
    for table, rows in tables.items():
        print(f"\n{table:<33}{'living: could be closed':>24}{'asked for proof':>16}{'visit':>7}{'dead: keep paying':>18}{'visit':>7}{'calls':>7}{'rang again':>11}")
        for name, r in rows.items():
            print(f"{name:<33}{r['living_could_be_closed']:>16} of {r['living']}{r['living_asked_for_proof']:>16}{r['living_visit']:>7}{r['dead_keep_paying']:>18}{r['dead_visit']:>7}{r['calls_per_case']:>7}{r['rang_again']:>11}{' ' + str(r['plots']) + ' plots' if r['plots'] else ''}")
    r = tables["lies"]["10% / 10%"]                           # what a list of 1,000 names means for an office, for different shares of living people
    tables["lists"] = {f"{p:.0%}": {"names": 1000, "living": round(1000 * p), **{out: round(1000 * (p * r[f"living_{a}"] / r["living"] + (1 - p) * r[f"dead_{b}"] / r["dead"])) for out, a, b in
                                    (("visit", "visit", "visit"), ("keep_paying", "keep", "keep_paying"), ("ask_for_certificate", "asked_for_proof", "ask_proof"), ("papers_agree", "could_be_closed", "papers_agree"))}} for p in (.02, .10, .30)}
    print(f"\n{'a list of 1,000 names':<33}{'visit':>8}{'keep paying':>13}{'ask for a certificate':>23}{'papers agree':>14}")
    for name, x in tables["lists"].items():
        print(f"{name + ' of them living':<33}{x['visit']:>8}{x['keep_paying']:>13}{x['ask_for_certificate']:>23}{x['papers_agree']:>14}")
    if "--quick" not in sys.argv:
        (ROOT / "results/what-if.json").write_text(json.dumps(tables, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
