"""Is the person in this death record really the pensioner?

Each field gives points for or against. The points are learned from real people's public records
(experiments/records.py) and kept in weights.json, so every answer can be explained field by field.
The answer is "same", "different" or "unsure". Unsure is a proper answer: it sends the case to a human.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .names import parts, similarity

WEIGHTS = Path(__file__).with_name("weights.json")
LABELS = {"name": "Name", "relation_name": "Father or husband", "birth_year": "Year of birth",
          "place": "Village", "sex": "Sex"}


@dataclass(frozen=True)
class Record:
    name: str
    relation_name: str = ""
    birth_year: int | None = None
    place: str = ""
    sex: str = ""


@dataclass
class Match:
    verdict: str                 # same, different or unsure
    points: float
    fields: list[dict] = field(default_factory=list)

    def against(self) -> list[dict]:
        return [f for f in self.fields if f["points"] < -0.5]


def _text(a: str, b: str) -> str:
    if not a or not b:
        return "missing"
    s = similarity(a, b)
    return "exact" if s >= 0.995 else "close" if s >= 0.90 else "alike" if s >= 0.80 else "weak" if s >= 0.65 else "no"


def _year(a: int | None, b: int | None) -> str:
    if not a or not b:
        return "missing"
    d = abs(a - b)
    return "exact" if d == 0 else "near" if d <= 2 else "5" if d <= 5 else "10" if d <= 10 else "far"


def compare(a: Record, b: Record) -> dict[str, str]:
    return {
        "name": _text(a.name, b.name),
        "relation_name": _text(a.relation_name, b.relation_name),
        "birth_year": _year(a.birth_year, b.birth_year),
        "place": _text(a.place, b.place),
        "sex": "missing" if not a.sex or not b.sex else "exact" if a.sex == b.sex else "no",
    }


@lru_cache(maxsize=1)
def weights() -> dict:
    return json.loads(WEIGHTS.read_text(encoding="utf-8"))


def score(levels: dict[str, str], w: dict | None = None) -> float:
    w = w or weights()
    return sum(w["points"][f].get(level, 0.0) for f, level in levels.items())


def verdict(pension: Record, death: Record, w: dict | None = None) -> str:
    w = w or weights()
    levels = compare(pension, death)
    total = score(levels, w)
    if total <= w["different_at"]:
        return "different"
    return "same" if total >= w["same_at"] and levels["sex"] != "no" and same_first_name(pension.name, death.name) else "unsure"


def same_first_name(a: str, b: str) -> bool:
    """Sisters-in-law share a surname and a village, and sisters share a father too. "Kamla Devi" and "Vimla Devi" look alike as a whole,
    so the first name has to fit on its own. Otherwise a person has to look."""
    x, y = parts(a), parts(b)
    return bool(x and y) and similarity(a, b) >= 0.80 and similarity(x[0], y[0]) >= 0.80


def match(pension: Record, death: Record) -> Match:
    w = weights()
    levels = compare(pension, death)
    total = score(levels, w)
    rows = [{"field": LABELS[f], "pension": _show(getattr(pension, f)), "death": _show(getattr(death, f)),
             "level": level, "points": round(w["points"][f].get(level, 0.0), 1)} for f, level in levels.items()]
    return Match(verdict(pension, death, w), round(total, 1), rows)


def _show(value) -> str:
    return str(value) if value else "not recorded"
