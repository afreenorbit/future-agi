"""Every Hindi sentence that the project says or prints, on one sheet, for a native speaker to check.

    python experiments/hindi_sheet.py          writes docs/hindi-sentences.csv (opens in Excel or Google Sheets)
"""

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import letter, listener, visits  # noqa: E402,F401
from stillhere.call import SAY  # noqa: E402

URGENT = ("safe_harm", "safe_despair", "a_harm", "a_harm_secret", "a_harm_private", "a_harm_noted", "a_harm_caller", "a_hungry", "a_bribe", "a_pressure", "end_missing", "a_loss", "confirm_died", "write_died", "a_secret", "a_private")      # wrong words hurt most here
HINDI = re.compile("[\u0900-\u097f]")


def rows():
    for k in [*URGENT, *(k for k in SAY if k not in URGENT)]:
        if k in SAY:
            yield "on the phone", "read this first" if k in URGENT else "", k, SAY[k][0].strip(), SAY[k][1].strip()
    for where, module in (("the family's letter", letter), ("the officer's visit list", visits)):
        source = Path(module.__file__).read_text(encoding="utf-8")
        for m in re.finditer(r'"((?:[^"\\]|\\.)*)"', source):
            if HINDI.search(m[1]):
                yield where, "", "", "", re.sub(r"<[^>]+>", " ", m[1]).strip()
    cards = json.loads((ROOT / "data/role_cards.json").read_text(encoding="utf-8"))
    yield "the volunteers' note", "", "", cards["consent"]["en"], cards["consent"]["hi"]
    for c in cards["cards"]:
        for part in ("title", "you", "true", "how"):
            yield "a role card", "", c["id"], c[part]["en"], c[part]["hi"]


if __name__ == "__main__":
    out, n = ROOT / "docs/hindi-sentences.csv", 0
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["No.", "Where", "First?", "Name in the code", "What it should mean", "The Hindi sentence", "Natural? (yes / no)", "Polite enough? (yes / no)", "How you would say it"])
        for n, r in enumerate(rows(), 1):  # noqa: B007
            w.writerow([n, *r, "", "", ""])
    print(f"{out.name}: {n} sentences. {{name}} and {{of}} stand for the pensioner's name and village.")
