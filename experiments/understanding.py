"""Experiment 2: does the agent understand real people's answers?

  A. Hindi sentences written by volunteers (Tatoeba, via OPUS, CC BY 2.0) that say somebody died, or show they are living.
     The label comes from the human English translation, which the readers never see.
  B. 60 replies written for this test and never used to improve anything.

"Asked again" is not a mistake: the agent then puts the question in plainer words. A mistake here is not yet in the file
either, because the agent first reads back what it will write.

    python experiments/understanding.py [path/to/data] [--save]
"""

import collections
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import memory, reader  # noqa: E402

DEAD = re.compile(r"\b(died|passed away|is dead|was dead|are dead|is no longer alive|has been dead|breathed (his|her) last)\b", re.I)
NOT_FACT = re.compile(r"\b(if|might|may|could|would|thought|think|said|say|almost|nearly|will|wish|not|n't|heard|told|nobody|no one|before|until|every|people|many|all|dog|cat|fish|bird|king|battery|"
                      r"phone|line|soldiers?|men|flowers?|tree|animals?|which|who|because|killed|than|as though)\b|n't|\?", re.I)
PERSON = r"(she|he|tom|mary|my (grand)?(mother|father)|(his|her) (mother|father|uncle|aunt|wife|husband|son|daughter|brother|sister)|my (uncle|aunt|wife|husband|son|daughter|brother|sister))"
LIVING = re.compile(rf"^{PERSON}('s| is| lives| goes| works| eats| likes| looks| wants| plays| speaks| loves| drinks| gets| walks| has gone| can)\b", re.I)


def hindi(folder):
    z = zipfile.ZipFile(Path(folder) / "pairs/en-hi.zip")
    rows = {}
    for e, h in zip(z.read("Tatoeba.en-hi.en").decode().splitlines(), z.read("Tatoeba.en-hi.hi").decode().splitlines()):
        if NOT_FACT.search(e):
            continue
        y = "died" if DEAD.search(e) else "alive" if LIVING.search(e) and not re.search("dea|die|grave|funeral", e, re.I) else None
        if y and re.search("[\u0900-\u097F]", h):
            rows.setdefault(h.strip(), (y, e))
    return [(h, y, e) for h, (y, e) in rows.items()]


def replies(name):
    return [json.loads(line) for line in (ROOT / f"data/replies_{name}.jsonl").read_text(encoding="utf-8").splitlines()]


def table(model, rows, show=False):
    """What the agent takes a reply for on its own, before it reads anything back to the family."""
    c, out = collections.defaultdict(collections.Counter), {}
    for text, y in rows:
        r = reader.about_life(model, text)
        for k, got in (("agreed", r.answer), ("words", r.words), ("model", r.model)):
            c[k][y, got if got in ("alive", "died") else "asks"] += 1
        if show and r.answer != y:
            print(f"  {y:8}->{r.answer:12} words={r.words:12} model={r.model:12} {r.sure} {text}")
    for k, n in c.items():
        out[k] = {y: {"replies": sum(n[y, g] for g in ("alive", "died", "asks")), "read_died": n[y, "died"], "read_alive": n[y, "alive"], "asked_again": n[y, "asks"]} for y in ("died", "alive", "unclear") if any(a == y for a, _ in n)}
    return out


def short(title, result):
    print(f"\n{title}\n  {'what they meant':<18}{'replies':>8}{'heard: died':>14}{'heard: living':>16}{'would ask again':>18}")
    for k, v in result["agreed"].items():
        print(f"  {k:<18}{v['replies']:>8}{v['read_died']:>14}{v['read_alive']:>16}{v['asked_again']:>18}")


def main():
    data = next((a for a in sys.argv[1:] if not a.startswith("--")), str(memory.HOME / "data"))
    model, show = reader.load(), "--show" in sys.argv
    out = {"model": model.name}
    short("practice replies, which the word list was written from", table(model, [(r["reply"], r["label"]) for r in replies("practice")], show))
    out["hindi_sentences"] = table(model, [(h, y) for h, y, _ in hindi(data)], show)
    short("Hindi sentences by volunteers (Tatoeba)", out["hindi_sentences"])
    out["exam_replies"] = table(model, [(r["reply"], r["label"]) for r in replies("exam")], show)
    short("exam replies, never used to improve anything", out["exam_replies"])
    if "--save" in sys.argv:
        (ROOT / "results/understanding.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
