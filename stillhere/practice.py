"""Practice calls with volunteers: real people who play a made-up role, in their own words. Everybody knows that it is practice.

A card tells them who they are and what is true. What the right ending is was written down before anybody played it (data/role_cards.json), and the
volunteer sees it only after the call. Nothing here touches the officer's desk. Each call is one file in ~/.still-here/practice, without a name and
without sound, and the volunteer can delete it. experiments/volunteers.py counts the calls.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from html import escape
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from .agent import person_of
from .call import Call

ROOT = Path(__file__).resolve().parents[1]
CARDS = json.loads((ROOT / "data/role_cards.json").read_text(encoding="utf-8"))
SIDES = {"said_alive": "living", "spoke_to_them": "living", "said_died": "died"}         # everything else says neither
MEANT = ("living", "died", "neither")


def judge(card: dict, outcome: str, meant: str) -> str:
    """right, a visit (the agent did not know, and says so), or wrong (it wrote down something that is not so)."""
    right = card["right"] or [k for k, side in SIDES.items() if side == meant] or ["unclear", "refused", "call_later", "wrong_number"]
    if outcome in right:
        return "right"
    return "wrong" if outcome in SIDES or outcome == "wrong_number" else "visit"


class Practice:
    def __init__(self, folder: Path, model, cases: list[dict]):
        self.folder, self.model, self.cases, self.live = folder, model, {c["id"]: c for c in cases}, {}

    def cards(self) -> dict:
        """Without the right endings."""
        return {"consent": CARDS["consent"], "cards": [{k: v for k, v in c.items() if k != "right"} for c in CARDS["cards"]]}

    def start(self, card: str, lang: str, who: str, consent: bool, hindi_at_home: bool | None) -> dict:
        if not consent:
            raise HTTPException(400, "Please read the note and tick it first.")
        found = next((c for c in CARDS["cards"] if c["id"] == card), None)
        if not found:
            raise HTTPException(404, "There is no such card.")
        who = re.sub(r"[^A-Za-z0-9-]", "", who)[:12] or "V"      # a code, never a name
        case, sid, now = self.cases[found["case"]], uuid4().hex, datetime.now().replace(microsecond=0)
        call = Call(person_of(case), self.model, now, "en" if lang == "en" else "hi", suspect_mixup=bool(case.get("death_record")))
        self.live[sid] = {"id": sid, "card": card, "who": who, "lang": lang, "hindi_at_home": hindi_at_home, "at": now.isoformat(), "call": call, "how": []}
        return self.view(sid)

    def _one(self, sid: str) -> dict:
        if sid not in self.live:
            raise HTTPException(404, "This practice call is no longer open. Please start it again.")
        return self.live[sid]

    def view(self, sid: str) -> dict:
        s = self._one(sid)
        c = s["call"]
        return {"call": sid, "done": c.done, "buttons": c.buttons, "turns": [{"who": t.who, "text": t.text, "english": t.english} for t in c.turns]}

    def reply(self, sid: str, text: str, how: str) -> dict:
        s = self._one(sid)
        if not s["call"].done:
            s["call"].reply(text[:1000])
            s["how"].append(how)
            self._keep(s, {})
        return self.view(sid)

    def finish(self, sid: str, meant: str, as_meant: str, odd: list[int], comment: str) -> dict:
        """What the volunteer says about the call comes before they see what the agent wrote."""
        s = self._one(sid)
        c, card = s["call"], next(x for x in CARDS["cards"] if x["id"] == s["card"])
        if meant not in MEANT:
            raise HTTPException(422, "Please say what you wanted to tell the office.")
        hung_up = not c.done
        if hung_up:
            c.cut_off()
        after = {"meant": meant, "as_meant": as_meant if as_meant in ("yes", "partly", "no") else "", "odd": [n for n in odd if 0 <= n < len(c.turns)], "comment": comment.strip()[:600], "hung_up": hung_up, "verdict": judge(card, c.outcome, meant)}
        self._keep(s, after)
        return {"outcome": c.outcome, "verdict": after["verdict"], "facts": [f.text for f in c.facts], "right": card["right"]}

    def forget(self, sid: str) -> dict:
        self.live.pop(sid, None)
        if re.fullmatch(r"[0-9a-f]{32}", sid):
            (self.folder / f"{sid}.json").unlink(missing_ok=True)
        return {"deleted": True}

    def _keep(self, s: dict, after: dict) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        c, file = s["call"], self.folder / f"{s['id']}.json"
        body = {k: s[k] for k in ("id", "card", "who", "lang", "hindi_at_home", "at", "how")} | {"readers": getattr(self.model, "name", "") or "word list", "outcome": c.outcome, "facts": [{"kind": f.kind, "supports": f.supports, "text": f.text} for f in c.facts],
                "turns": [{"who": t.who, "text": t.text, "english": t.english, "state": t.state} for t in c.turns], **after}
        part = file.with_suffix(".part")
        part.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(part, file)


def printed() -> str:
    """All cards on paper, two to a row, with the note to agree to on top."""
    def card(c):
        return f"<section><h2>{escape(c['title']['hi'])}<small>{escape(c['title']['en'])}</small></h2>" + "".join(f"<p>{escape(c[k]['hi'])}<small>{escape(c[k]['en'])}</small></p>" for k in ("you", "true", "how")) + "</section>"
    return f"""<!doctype html><html lang="hi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Role cards</title>
<style>@font-face{{font-family:Hind;src:url(/static/fonts/Hind-Regular.ttf)}}@font-face{{font-family:Hind;font-weight:600;src:url(/static/fonts/Hind-SemiBold.ttf)}}
body{{font:17px/1.5 Hind,sans-serif;color:#17212b;max-width:900px;margin:28px auto;padding:0 20px}}main{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}section{{border:1px solid #8a97a3;padding:12px 16px;break-inside:avoid}}h1{{font-size:24px;margin:0}}h2{{font-size:20px;margin:0 0 6px}}p{{margin:0 0 8px}}small{{display:block;font-size:14px;font-weight:400;color:#4b5965}}button{{font:inherit;padding:8px 16px;margin:14px 0}}@media print{{button{{display:none}}}}@media(max-width:640px){{main{{grid-template-columns:1fr}}}}</style>
<h1>किरदार के कार्ड<small>Role cards. Say it in your own words. Do not read the card out.</small></h1><p>अपने शब्दों में बोलिए। कार्ड पढ़कर मत सुनाइए।</p><p><b>{escape(CARDS['consent']['hi'])}</b><small>{escape(CARDS['consent']['en'])}</small></p><button onclick="print()">Print</button><main>{''.join(card(c) for c in CARDS['cards'])}</main></html>"""
