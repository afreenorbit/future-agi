"""Make data/practice_list.csv: 24 made-up people, in the columns an office would use. Anybody can bring this list in on the desk.

    python experiments/make_practice_list.py
"""

import csv
import random
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from stillhere.app import COLUMNS  # noqa: E402
from stillhere.families import make_case  # noqa: E402


def row(c: dict, n: int) -> dict:
    f, d = c["flag"], c["death_record"] or {}
    out = {"id": f"P-{n:02d}", **{k: c[k] for k in ("name", "name_hi", "sex", "relation", "relation_name", "birth_year", "village")}, "marked_by": f["by"], "marked_how": f["kind"], "marked_on": f.get("date", "")[:10],
           "death_date": d.get("date", ""), "record_no": d.get("reg_no", ""), "record_name": d.get("name", ""), "record_relation_name": d.get("relation_name", ""), "record_birth_year": d.get("birth_year", "")}
    for i, k in enumerate(c["contacts"][:3], 1):
        out |= {f"contact{i}_who": k["who"], f"contact{i}_name": k["name"], f"contact{i}_phone": f"00000{n:02d}{i}{random.Random(n * 10 + i).randint(10, 99)}"}
    return out


if __name__ == "__main__":
    rng, now = random.Random(28), datetime(2026, 12, 28, 10)
    with open(ROOT / "data/practice_list.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        for n in range(1, 25):
            w.writerow({k: v for k, v in row(make_case(n, rng, rng.random() < 0.6, now), n).items() if k in COLUMNS})
    print("data/practice_list.csv")
