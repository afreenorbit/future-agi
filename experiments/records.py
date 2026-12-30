"""Experiment 1: can we tell whether a death record belongs to someone else, on real people?

Data: 14,852 Indian people on Wikidata (public domain, CC0) with real English and Hindi names, parents or spouses,
birth years and birthplaces. A "pension record" is the English version; a "death record" is the Hindi version of a
person who has really died.
  same person  : a dead person's English record against their own Hindi record
  other person : a LIVING person's record against the three dead people with the most similar names, treated as
                 neighbours (same village on both records), because that is where real mix-ups happen
  brothers and sisters : a real person's record against a real brother's or sister's, who shares the father and, here, the village
Birth years are made unreliable on purpose, because village records are. That noise is ours, not Wikidata's.
Half the people teach the points and limits. The other half are the test. Only totals are saved, never names.

    python experiments/records.py [path/to/wikidata] [--save] [--all]
"""

import collections
import hashlib
import json
import math
import random
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import memory  # noqa: E402
from stillhere.match import Record, compare, score, verdict  # noqa: E402
from stillhere.names import parts, similarity  # noqa: E402


def people(folder):
    out = {}
    for f in sorted(Path(folder).glob("*.json")):
        for b in json.loads(f.read_text(encoding="utf-8"))["results"]["bindings"]:
            v = {k: x["value"] for k, x in b.items()}
            out.setdefault(v["p"], v)
    return [v for v in out.values() if v["b"][:4].isdigit()]


def half(v):
    return "train" if int(hashlib.md5(v["p"].encode()).hexdigest(), 16) % 2 else "test"


def blurred(year, rng):
    r = rng.random()
    if r < 0.5:
        return year
    if r < 0.8:
        return year + rng.choice([-3, -2, -1, 1, 2, 3])
    return 5 * round((year + rng.choice([-5, 0, 5])) / 5)


def pension(v, rng):
    return Record(v["en"], v.get("fen") or v.get("sen", ""), blurred(int(v["b"][:4]), rng), v.get("plen", ""), v.get("g", ""))


def death(v):
    rel = v.get("fhi") or v.get("fen") if v.get("fen") else v.get("shi") or v.get("sen", "")
    return Record(v["hi"], rel or "", int(v["b"][:4]), v.get("plhi") or v.get("plen", ""), v.get("g", ""))


def pairs(group, seed):
    rng = random.Random(seed)
    dead, living = [v for v in group if "d" in v], [v for v in group if "d" not in v]
    same = [(pension(v, rng), death(v)) for v in dead]
    index = collections.defaultdict(list)
    for v in dead:
        for w in set(parts(v["hi"])):
            index[w[:3]].append(v)
    other = []
    for v in living:
        near = {d["p"]: d for w in set(parts(v["en"])) for d in index.get(w[:3], ())}
        ranked = sorted(near.values(), key=lambda d: -similarity(v["en"], d["hi"]))[:3]
        for d in ranked:                                    # treat them as neighbours: same village on both records
            mine = pension(v, rng)
            other.append((mine, replace(death(d), place=mine.place)))
    return same, other


def siblings(group, seed):
    """Real brothers and sisters: the same father's name on both, and birth years at most 25 apart. Both are treated as living in one village."""
    rng, by_father = random.Random(seed), collections.defaultdict(list)
    for v in group:
        if v.get("fen"):
            by_father[v["fen"]].append(v)
    out = []
    for family in by_father.values():
        for a in family:
            for b in family:
                if a["p"] != b["p"] and "d" in b and abs(int(a["b"][:4]) - int(b["b"][:4])) <= 25:
                    mine = pension(a, rng)
                    out.append((mine, replace(death(b), place=mine.place)))
    return out


ORDER = ["exact", "close", "alike", "weak", "near", "5", "10", "far", "no"]


def ordered(raw, a, b, f):
    """A closer match must never earn fewer points than a looser one: average neighbours that break the order."""
    blocks = []
    for k in [k for k in ORDER if k in raw]:
        n = sum(x[f] == k for x in a) + sum(x[f] == k for x in b)
        blocks.append([raw[k], n, [k]])
        while len(blocks) > 1 and blocks[-2][0] < blocks[-1][0]:
            v2, n2, k2 = blocks.pop()
            v1, n1, k1 = blocks.pop()
            blocks.append([(v1 * n1 + v2 * n2) / (n1 + n2), n1 + n2, k1 + k2])
    return {k: v for v, _, ks in blocks for k in ks}


def learn(same, other):
    a, b = [compare(*p) for p in same], [compare(*p) for p in other]
    points = {}
    for f in a[0]:
        ca, cb = collections.Counter(x[f] for x in a), collections.Counter(x[f] for x in b)
        levels = [k for k in ca | cb if k != "missing"]
        na, nb = sum(ca[k] for k in levels), sum(cb[k] for k in levels)
        raw = {k: math.log2(((ca[k] + 1) / (na + len(levels))) / ((cb[k] + 1) / (nb + len(levels)))) for k in levels}
        points[f] = {k: round(max(-7, min(7, v)), 2) for k, v in ordered(raw, a, b, f).items()} | {"missing": 0.0}
    w = {"points": points}
    sa, sb = sorted(score(x, w) for x in a), sorted(score(x, w) for x in b)
    w["same_at"] = round(sb[int(len(sb) * 0.999)] + 0.05, 2)       # at most 1 in 1,000 others called "same"
    w["different_at"] = round(sa[int(len(sa) * 0.01)] - 0.05, 2)   # at most 1 in 100 true matches called "different"
    return w


def report(same, other, rule):
    a, b = collections.Counter(rule(*p) for p in same), collections.Counter(rule(*p) for p in other)
    return {"same_person": {"pairs": len(same), **a}, "other_person": {"pairs": len(other), **b}}


def main():
    everyone = people(next((a for a in sys.argv[1:] if not a.startswith("--")), str(memory.HOME / "data" / "wikidata")))
    split = {s: [v for v in everyone if half(v) == s] for s in ("train", "test")}
    w = learn(*pairs(split["train"], 1))
    same, other = pairs(split["test"], 2)
    kin = siblings(everyone, 3)                             # nobody learned from sibling pairs, so all of them can be used

    def ours(p, d):
        return verdict(p, d, w)

    def without_name_rule(p, d):
        s = score(compare(p, d), w)
        return "same" if s >= w["same_at"] else "different" if s <= w["different_at"] else "unsure"

    def by_name(limit):
        return lambda p, d: "same" if similarity(p.name, d.name) >= limit else "different"

    def name_and_year(p, d):
        return "same" if similarity(p.name, d.name) >= 0.85 and abs(p.birth_year - d.birth_year) <= 5 else "different"

    result = {
        "people": len(everyone), "test_people": len(split["test"]),
        "names_shared_by_several_people": sum(n > 1 for n in collections.Counter(v["en"].lower() for v in everyone).values()),
        "ours": report(same, other, ours),
        "ours_when_father_or_spouse_is_known": report(*[[x for x in g if x[0].relation_name and x[1].relation_name]
                                                        for g in (same, other)], ours),
        "brothers_and_sisters": {"pairs": len(kin), "ours": collections.Counter(ours(*p) for p in kin), "before_the_name_rule": collections.Counter(without_name_rule(*p) for p in kin)},
        "before_the_name_rule": report(same, other, without_name_rule),
        "same_name_only": report(same, other, by_name(0.995)),
        "similar_name_only": report(same, other, by_name(0.85)),
        "similar_name_and_age_within_5": report(same, other, name_and_year),
    }
    print(f"{len(everyone):,} real people from Wikidata. {len(other):,} pairs of a living person and a dead person with a similar name\n")
    print(f"{'method':<40}{'living person blamed':>22}{'sent to a human':>18}{'real matches found':>20}")
    for k, t in (("similar_name_only", "similar name"), ("similar_name_and_age_within_5", "similar name, age within 5 years"), ("same_name_only", "exactly the same name"), ("ours", "Still Here")):
        a, b = result[k]["same_person"], result[k]["other_person"]
        print(f"{t:<40}{b.get('same', 0):>22,}{b.get('unsure', 0):>18,}{a.get('same', 0) / a['pairs']:>20.0%}")
    b = result["brothers_and_sisters"]
    print(f"\n{b['pairs']:,} pairs of real brothers and sisters, one of them dead: taken for the same person {b['before_the_name_rule'].get('same', 0):,} times without the name rule, {b['ours'].get('same', 0):,} with it")
    if "--all" in sys.argv:
        print(json.dumps({"weights": w, "result": result}, ensure_ascii=False, indent=1))
    if "--save" in sys.argv:
        (ROOT / "stillhere/weights.json").write_text(json.dumps(w, indent=1), encoding="utf-8")
        (ROOT / "results/records.json").write_text(json.dumps(result, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
