"""The officer's desk, and the chat endpoint Future AGI's simulator talks to.

    python run.py            then open http://127.0.0.1:8090

Runs on this computer only. TrajectDB is started with it and stopped with it.
"""

from __future__ import annotations

import csv
import io
import json
import os
import random
import re
import shutil
import subprocess
import threading
import time
import traceback
import uuid
import wave
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import memory as mem
from . import reader, record, review
from .carry_on import Outbox, freeze, thaw
from .agent import ADVICE, FLAGS, URGENT, Investigator, person_of, standing
from .call import DONE, Call
from .families import Family
from .jobs import Jobs, made_up
from .practice import Practice, printed
from .letter import letter
from .visits import visit_list
from .names import similarity
from .store import Store
from .voice import Ears, Voice, can_hear, can_speak, parts

ROOT = Path(__file__).resolve().parents[1]
COLUMNS = ["id", "name", "name_hi", "sex", "relation", "relation_name", "birth_year", "village", "marked_by", "marked_how", "marked_on", "death_date", "reported_by_name", "reported_by_phone", "list_published_on",
           "record_no", "record_name", "record_relation_name", "record_birth_year", "contact1_who", "contact1_name", "contact1_phone", "contact2_who", "contact2_name", "contact2_phone", "contact3_who", "contact3_name", "contact3_phone"]
EXAMPLE = {"id": "EXAMPLE-1", "name": "Kamla Devi", "name_hi": "कमला देवी", "sex": "F", "relation": "husband", "relation_name": "Ram Prasad", "birth_year": "1946", "village": "Rampur Kalan", "marked_by": "Worker 7", "marked_how": "field_report", "marked_on": "10/12/2026",
           "death_date": "20/11/2026", "reported_by_name": "Mahesh", "list_published_on": "14/12/2026", "contact1_who": "daughter-in-law", "contact1_name": "Sunita", "contact1_phone": "0000001011", "contact2_who": "neighbour", "contact2_name": "Mahesh", "contact2_phone": "0000001012"}
OBJECT_WITHIN = timedelta(days=15)        # NSAP Guidelines (2014), para 3.1.2: objections to a published list within 15 days


class PracticeStart(BaseModel):
    card: str
    lang: str = "hi"
    who: str = ""
    consent: bool = False
    hindi_at_home: bool | None = None


class PracticeEnd(BaseModel):
    meant: str
    as_meant: str = ""
    odd: list[int] = []
    comment: str = ""


class Say(BaseModel):
    text: str = Field(max_length=600)
    seen: int | None = None


class People(BaseModel):
    cases: list[str] = Field(max_length=5000)
    calls: bool


class Task(BaseModel):
    words: str = Field(min_length=1, max_length=600)
    only: list[str] | None = None


class Decision(BaseModel):
    decision: str
    reason: str = Field(max_length=1000)
    officer: str = Field(max_length=100)
    certificate_seen: bool = False
    met: str = Field(default="", max_length=200)
    visited_on: str = Field(default="", max_length=10)


class HeardWrong(BaseModel):
    call_id: int
    line: int = Field(ge=0)
    meant: str
    officer: str = Field(max_length=100)


class Message(BaseModel):
    session_id: str = Field(min_length=1, max_length=200)
    message: str = Field(default="", max_length=2000)
    case_id: str | None = None


class Desk:
    """Everything the screens need, in one place."""

    def __init__(self, store: Store, db, model, demo: dict | None = None, status: dict | None = None):
        self.memory, self.model = mem.Memory(Outbox(db, store)), model
        self.agent = Investigator(store, self.memory, model)
        self.store, self.status = store, status or {}
        self.live: dict[str, dict] = {}
        self.offset, self.lock = timedelta(seconds=store.get("clock", 0)), threading.RLock()
        self.voice, self.ears = None, None                  # only when they are installed, see voice.py
        self.phone = {"seen": 0.0, "call": "", "answered": False} | store.get("phone", {})       # the second screen that rings
        self.over: dict[str, dict] = {}                     # calls that just ended, so the phone can still say goodbye
        self.truth: dict[str, dict] = {}
        for c in (demo or {}).get("cases", []):
            self.truth[c["id"]] = {"truth": c["truth"], "contacts": {k["id"]: dict(k) for k in c["contacts"]}}
            clean = {k: v for k, v in c.items() if k != "truth"} | {"contacts": [{k: v for k, v in x.items() if k not in ("persona", "knows")} for x in c["contacts"]], "demo": True}
            store.add_case(clean, self.now())
        for source, case, found in (demo or {}).get("history", []):
            if not any(m.get("case") == case for m in self.memory.recall("s_" + source, self.now())):
                self.memory.learn_source(source, case, found, self.now() - timedelta(days=30))
        for case in store.cases():                          # an imported practice list has families too, made up by the computer
            if case.get("demo") and case["id"] not in self.truth:
                self.truth[case["id"]] = made_up(case)
        self.jobs = Jobs(self)
        self.go_on()

    def now(self) -> datetime:
        return (datetime.now() + self.offset).replace(microsecond=0)

    def move_clock(self, to: datetime) -> None:
        """For practice only. With one real case on the desk, the clock stays right."""
        if any(not c.get("demo") and c["status"] != "decided" for c in self.store.cases()):
            raise HTTPException(409, "There are real cases on this desk, so the clock cannot be moved.")
        self.offset += max(to - self.now(), timedelta(0)) + timedelta(minutes=1)
        self.store.put("clock", self.offset.total_seconds())

    def go_on(self) -> None:
        """Calls that were going on when the program stopped are taken up again, at the same sentence."""
        for row in self.store.live():
            self.live[row["sid"]] = {"case": row["case_id"], "contact": row["contact"], "trace": row["trace"], "call": thaw(row["call"], self.model), "practice": row["practice"]}
            if row["heard"] is not None:                    # they had said this, and we stopped before we had understood it
                self.reply(row["sid"], row["heard"])

    def keep(self, sid: str) -> None:
        s = self.live[sid]
        self.store.keep_live(sid, s["case"], s["contact"], s["trace"], freeze(s["call"]), s["practice"])

    def on_phone(self, **changed) -> None:
        self.phone.update(changed)
        self.store.put("phone", {k: self.phone[k] for k in ("call", "answered")})

    def case(self, case_id: str) -> dict:
        case = self.store.case(case_id)
        if not case:
            raise HTTPException(404, "There is no case with that number.")
        return case

    def brief(self, c: dict) -> dict:
        ev = standing(self.store.evidence(c["id"]))
        count = {k: sum(e["supports"] == k for e in ev) for k in ("living", "doubt", "died")}
        return {"id": c["id"], "name": c["name"], "name_hi": c.get("name_hi"), "village": c.get("village"), "status": c["status"], "advice": c["advice"], "months_unpaid": c.get("months_unpaid", 0),
                "how": FLAGS[c["flag"]["kind"]], "by": c["flag"]["by"], "counts": count, "objections_until": until(c), "urgent": any(e["kind"] in URGENT for e in ev) and c["status"] != "decided", "demo": c.get("demo", False), "decision": (self.store.decisions(c["id"]) or [{}])[-1].get("decision")}

    def due(self, case_id: str) -> bool:
        last = next(e for e in reversed(self.store.log(case_id)) if e["kind"] == "plan")
        return datetime.fromisoformat(last["detail"]["at"]) <= self.now()

    def queue(self) -> list[dict]:
        """Anybody in danger, then signs of life, then people already going without money, then the rest."""
        rows = [self.brief(c) for c in self.store.cases()]
        for r in rows:
            if r["status"] == "waiting" and self.due(r["id"]):
                r["status"] = "open"
        order = {"ready": 0, "open": 1, "waiting": 1, "new": 1, "visit": 2, "decided": 3}
        today = self.now().date().isoformat()
        soon = lambda r: r["objections_until"] if (r["objections_until"] or "") >= today else "9999"  # noqa: E731
        return sorted(rows, key=lambda r: (not r["urgent"], order.get(r["status"], 1), -(r["counts"]["living"] > 0), -r["months_unpaid"], soon(r), -r["counts"]["doubt"], r["id"]))

    def full(self, case_id: str) -> dict:
        c = self.case(case_id)
        plan = None
        if c["status"] in ("open", "waiting"):
            last = next(e for e in reversed(self.store.log(case_id)) if e["kind"] == "plan")
            contact = next(x for x in c["contacts"] if x["id"] == last["detail"]["contact"])
            plan = {"remembered": last["detail"].get("remembered", []), "why": last["text"], "contact": public(contact), "at": last["detail"]["at"], "due": datetime.fromisoformat(last["detail"]["at"]) <= self.now()}
        known = [{"contact": x["name"], "who": x["who"], **m} for x in c["contacts"] for m in self.memory.recall(mem.key(x["number"]), self.now())
                 if m.get("case") in (None, case_id)]        # one phone can belong to two cases. What was said about another person stays in their file
        evidence, calls = self.store.evidence(case_id), self.store.calls(case_id)
        kept = {e["id"] for e in standing(evidence)}
        for e in evidence:
            e["set_aside"] = e["id"] not in kept
        for k in calls:
            for t in k["turns"]:
                t["took"] = review.took(t["read"]) if t["who"] == "family" else None
                if t["who"] == "family" and not t["took"] and "key" not in t["read"] and t["text"].strip() and k["outcome"] == "wrong_number":
                    t["took"] = "unclear"                   # "You marked the wrong man dead" is easily heard as "wrong number"
        live = next((sid for sid, s in self.live.items() if s["case"] == case_id), None)
        return {**c, "contacts": [public(x) for x in c["contacts"]], "live": live, "live_practice": bool(live and self.live[live]["practice"] is not None), "objections_until": until(c), "how": FLAGS[c["flag"]["kind"]], "advice_text": ADVICE.get(c["advice"] or ""), "plan": plan, "evidence": evidence,
                "calls": calls, "log": self.store.log(case_id), "decisions": self.store.decisions(case_id), "memory": known, "now": self.now().isoformat()}

    # ---- what TrajectDB knows ----
    def record(self) -> dict:
        """The answers behind the "Agent's record" page. Names come from our own file, never from TrajectDB."""
        db = self.agent.memory.db
        if not hasattr(db, "query"):
            return {"available": False}
        a = {name: review.ask(db, name) for name in review.QUESTIONS}
        cases = {c["id"]: c for c in self.store.cases()}
        visits = [{"case": i, "name": cases[i]["name"], "village": cases[i].get("village") or "Village not recorded", "why": cases[i]["advice_why"], "urgent": r["advice"] == "urgent", "sent": cases[i]["status"] == "visit"}
                  for r in a["visits"] if r["advice"] in ("visit", "urgent") and (i := r["case_id"]) in cases and cases[i]["status"] in ("ready", "visit")]
        sources: dict[str, dict] = {}
        for r in a["sources"]:
            sources.setdefault(r["source"][2:], {"living": 0, "dead": 0})[r["found"]] = r["people"]
        wrong: dict[str, dict] = {}
        for r in a["wrong"]:                                # oldest first, so the last score of each version stands
            wrong.setdefault(r["item"], {})[r["version"]] = {"ok": bool(r["ok"]), "note": r["rationale"]}
        said = {f"{c['trace']}:{sum(t['who'] == 'family' for t in c['turns'][:e['line'] + 1])}": (c["turns"][e["line"]]["text"], e["detail"], cid)
                for cid in cases for e in self.store.evidence(cid) if e["kind"] == "heard_wrong" for c in self.store.calls(cid) if c["id"] == e["call_id"]}
        return {"available": True, "demo": any(c.get("demo") for c in cases.values()), "version": self.agent.version, "calls": a["calls"], "replies": a["replies"][0], "rules": a["rules"][0], "visits": sorted(visits, key=lambda v: (not v["urgent"], v["village"], v["case"])),
                "sources": sorted(({"source": k, **v} for k, v in sources.items()), key=lambda r: -r["living"]), "found": a["found"], "questions": review.QUESTIONS,
                "wrong": [{"item": k, "reply": said[k][0], "took": said[k][1]["took"], "meant": said[k][1]["meant"], "case": said[k][2], "versions": v} for k, v in wrong.items() if k in said]}

    def read_all_again(self) -> list[dict]:
        """Put this version of the agent through every reply that an officer said was heard wrong."""
        out = []
        for c in self.store.cases():
            calls = {k["id"]: k for k in self.store.calls(c["id"])}
            for e in self.store.evidence(c["id"]):
                if e["kind"] == "heard_wrong":
                    k = calls[e["call_id"]]
                    step = sum(t["who"] == "family" for t in k["turns"][:e["line"] + 1])
                    out.append(review.read_again(self.agent.memory.db, self.agent.begin_call(c["id"], k["contact"], self.now()), k["trace"], step, e["detail"]["meant"], self.agent.version))
        return out

    # ---- calls ----
    def open_call(self, case_id: str, lang: str = "", practice: bool = False) -> tuple[str, dict]:
        full = self.full(case_id)
        if full["live"]:                                    # the page was reloaded in the middle of a call
            return full["live"], self.live[full["live"]]
        if not full["plan"]:
            raise HTTPException(409, "No call is planned for this case.")
        if not full["plan"]["due"]:
            raise HTTPException(409, "This call is planned for later.")
        contact = full["plan"]["contact"]["id"]
        trace = uuid.uuid4().hex                            # the call's number in TrajectDB is known before it starts, so an ended call can be found by it
        sid = trace[:12]
        self.live[sid] = {"case": case_id, "contact": contact, "trace": trace, "call": self.agent.begin_call(case_id, contact, self.now(), lang), "practice": [] if practice else None}
        self.keep(sid)
        return sid, self.live[sid]

    def reader_address(self) -> str:
        """Where the language model on this computer listens, for Omega's reading agent. Empty in the light version."""
        return os.environ.get("STILLHERE_READER_URL") or getattr(self.model, "address", "")

    def phone_near(self) -> bool:
        return time.monotonic() - self.phone["seen"] < 5

    def view(self, sid: str) -> dict:
        if sid in self.over:
            return self.over[sid]
        if sid not in self.live:
            return self.ended(sid)
        s = self.live[sid]
        call: Call = s["call"]
        return {"call": sid, "case": s["case"], "state": call.state, "buttons": "" if call.done else call.buttons, "done": call.done, "outcome": call.outcome, "lang": call.lang, "turns": [{"who": t.who, "text": t.text, "read": t.read, "english": t.english} for t in call.turns]}

    def ended(self, sid: str) -> dict:
        """A call that ended before the program was started again. The page may still ask for it."""
        k = self.store.call_by(sid)
        if not k:
            raise HTTPException(404, "This call has ended.")
        return {"call": sid, "case": k["case_id"], "state": "ended", "buttons": "", "done": True, "outcome": k["outcome"], "lang": "hi", "turns": k["turns"]}

    def reply(self, sid: str, text: str, seen: int | None = None) -> dict:
        """`seen` is how many lines the page has. A page that sends the same reply again after a break is not heard twice."""
        if sid not in self.live or seen is not None and seen < len(self.live[sid]["call"].turns):
            return self.view(sid)
        self.store.heard(sid, text, self.live[sid]["practice"])                         # written down first, understood after that
        self.live[sid]["call"].reply(text)
        view = self.view(sid)
        if view["done"]:
            self.finish(sid)
        else:
            self.keep(sid)
        return view

    def ring(self, case_id: str) -> dict:
        """Ring the phone page."""
        if not self.phone_near():
            raise HTTPException(409, "No phone is connected. Open the phone page on a second screen first.")
        with self.lock:
            person = person_of(self.case(case_id))
            sid, s = self.open_call(case_id, "hi")
        if self.voice:
            for part in parts(s["call"].opening):               # it must be able to say hello before it rings
                self.voice.say(part)
            self.voice.prepare(Call.every_line(person))
        if self.ears:
            threading.Thread(target=self.ears.load, daemon=True).start()
        self.on_phone(call=sid, answered=False)
        return self.view(sid) | {"on_phone": True, "answered": False}

    def hang_up(self, sid: str) -> None:
        """Nobody picked up, or the line went dead."""
        if sid not in self.live:
            raise HTTPException(404, "This call has ended.")
        s, view = self.live[sid], self.view(sid)
        if any(t.who == "family" for t in s["call"].turns):
            s["call"].cut_off()
            self.finish(sid)
        else:
            with self.store.together():
                self.agent.no_answer(s["case"], s["contact"], self.now(), s["practice"] is not None, s["trace"])
                self.store.end_live(sid)
            self.live.pop(sid)
        self.over[sid] = view | {"done": True, "cut": True, "outcome": s["call"].outcome or "no_answer"}

    def finish(self, sid: str) -> None:
        """The call becomes part of the case file, and stops being a call that is going on: both, or neither."""
        view, s = self.view(sid), self.live[sid]
        with self.store.together():
            self.agent.end_call(s["case"], s["contact"], s["call"], self.now(), s["practice"] is not None, s["trace"])
            self.store.end_live(sid)
        self.live.pop(sid)
        self.over[sid] = view
        while len(self.over) > 5:
            self.over.pop(next(iter(self.over)))

    def told_about(self, case_id: str, contact_id: str) -> dict:
        """Somebody in the made-up family gave us this person's number."""
        number = next(c["number"] for c in self.store.case(case_id)["contacts"] if c["id"] == contact_id)
        known = next(c["knows"] for c in self.truth[case_id]["contacts"].values() if c.get("knows", {}).get("number") == number)
        return {**known, "id": contact_id, "lang": "hi"}

    def simulate(self, case_id: str) -> dict:
        """A made-up family answers. Only possible for demo cases, whose hidden truth is known."""
        if case_id not in self.truth:
            raise HTTPException(409, "Only the made-up demo cases can be answered by a simulated family. Answer this call yourself.")
        sid, _ = self.open_call(case_id, practice=True)
        while sid in self.live:
            self.family_speaks(sid)
        return self.view(sid)

    def family_speaks(self, sid: str) -> None:
        """The made-up family says its next line. What it was asked is kept with the call, so after a stop it is the same family, in the same mood."""
        s = self.live[sid]
        call, fam = s["call"], s.get("family") or self.family(s)
        s["family"] = fam
        if fam is None or sum(t.who == "family" for t in call.turns) >= 20:         # nobody picks up, or they talk without end
            return self.hang_up(sid)
        s["practice"].append([call.state, call.buttons])
        self.reply(sid, fam.answer(call.state, call.buttons))

    def family(self, s: dict) -> Family | None:
        case_id, t = s["case"], self.truth[s["case"]]
        contact = t["contacts"].get(s["contact"]) or self.told_about(case_id, s["contact"])
        attempt = sum(c["contact"] == contact["id"] for c in self.store.calls(case_id))
        persona = contact["persona"]
        if persona == "silent" or attempt < contact.get("misses", 0):
            return None
        case = self.store.case(case_id)
        case |= {"relation_name_hi": case.get("relation_name_hi") or case.get("relation_name") or "पता नहीं", "name_hi": case.get("name_hi") or case["name"], "birth_year": case.get("birth_year") or 1948, "truth": t["truth"]}
        fam = Family(case, {**contact, "persona": "alive" if persona == "later" else persona}, random.Random(f"{case_id}{contact['id']}{attempt}"), attempt)
        fam._later = persona == "later" and attempt == 0
        for state, buttons in s["practice"]:
            fam.answer(state, buttons)
        return fam


def public(contact: dict) -> dict:
    return {**{k: v for k, v in contact.items() if k != "number"}, "phone": "•••• " + contact["number"][-3:]}


def until(case: dict) -> str | None:
    """The last day to object to the published list, when the office has given its date."""
    day = case["flag"].get("list_published")
    return (date.fromisoformat(day) + OBJECT_WITHIN).isoformat() if day else None


def template() -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, COLUMNS, lineterminator="\r\n")
    w.writeheader()
    w.writerow(EXAMPLE)
    return out.getvalue()


def read_date(text: str) -> str | None:
    """20/11/2026, 20-11-2026, 20 Nov 2026 or 2026-11-20. Indian offices write the day first, so 12/11/2026 is 12 November."""
    text = reader.digits(text.strip())
    if not text:
        return None
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T].*)?", text):
        y, mo, d = map(int, m.groups())
    elif m := re.fullmatch(r"(\d{1,2})[/.\- ](\d{1,2})[/.\- ](\d{4})", text):
        d, mo, y = map(int, m.groups())
    else:
        for form in ("%d %b %Y", "%d %B %Y", "%d-%b-%Y"):
            try:
                return datetime.strptime(text, form).date().isoformat()
            except ValueError:
                pass
        raise ValueError(f"“{text}” is not a date we can read. Write it as day/month/year, like 20/11/2026.")
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        raise ValueError(f"“{text}” is not a date we can read. Write it as day/month/year, like 20/11/2026.") from None


SEX = {"f": "F", "female": "F", "woman": "F", "महिला": "F", "स्त्री": "F", "m": "M", "male": "M", "man": "M", "पुरुष": "M", "": ""}
RELATION = {"": "father", "husband": "husband", "father": "father", "wife": "wife", "mother": "mother", "h/o": "wife", "w/o": "husband", "s/o": "father", "d/o": "father", "पति": "husband", "पिता": "father", "पत्नी": "wife", "माता": "mother"}


def read_csv(text: str) -> list[dict]:
    """An office's own list, one person a row. The columns are in the template on the desk. Every mistake is named with its row."""
    rows, out = list(csv.DictReader(io.StringIO(text.lstrip("\ufeff")))), []
    if not rows:
        raise ValueError("The file has no rows.")
    missing = [c for c in ("id", "name", "marked_how", "marked_by") if c not in rows[0]]
    if missing:
        raise ValueError("These columns are missing: " + ", ".join(missing))
    for n, r in enumerate(rows, 2):
        g = lambda k: re.sub(r"\s+", " ", r.get(k) or "").strip()  # noqa: E731
        if g("id") == EXAMPLE["id"]:
            continue
        try:
            out.append(_row(g))
        except ValueError as e:
            raise ValueError(f"Row {n}: {e}") from None
    if not out:
        raise ValueError("The file has only the example row.")
    return out


def _row(g) -> dict:
    def pick(column, table):
        if g(column).lower() not in table:
            raise ValueError(f"{column} cannot be “{g(column)}”. Use one of: {', '.join(k for k in table if k and k.isascii())}.")
        return table[g(column).lower()]

    def phone(column):
        digits = re.sub(r"^(?:91|0)(?=\d{10}$)", "", re.sub(r"\D", "", reader.digits(g(column))))
        if g(column) and len(digits) != 10:
            raise ValueError(f"{column} needs ten digits.")
        return digits

    def year(column):
        text = reader.digits(g(column))
        if text and not re.fullmatch(r"(?:18|19|20)\d\d", text):
            raise ValueError(f"{column} needs a year, like 1946.")
        return int(text) if text else None

    if not g("id") or not g("name"):
        raise ValueError("an id and a name are needed.")
    how = pick("marked_how", {k: k for k in FLAGS})
    told, told_phone = g("reported_by_name"), phone("reported_by_phone")
    contacts = []
    for i in (1, 2, 3):
        if (number := phone(f"contact{i}_phone")) and number not in {c["number"] for c in contacts}:       # the same phone twice is one person to ask, not two
            c = {"id": f"{g('id')}-{i}", "who": g(f"contact{i}_who").lower().replace(" ", "-") or "relative", "name": g(f"contact{i}_name") or f"Contact {i}", "number": number, "lang": "hi"}
            if told_phone and number == told_phone or told and similarity(c["name"], told) >= 0.9:
                c["reported_death"] = True                  # whoever said it first cannot also confirm it
            contacts.append(c)
    died = read_date(g("death_date"))
    rec = {"reg_no": g("record_no"), "name": g("record_name"), "relation_name": g("record_relation_name"), "birth_year": year("record_birth_year"), "village": "", "sex": "", "date": died} if g("record_name") else None
    return {"id": g("id"), "name": g("name"), "name_hi": g("name_hi"), "sex": pick("sex", SEX), "relation": pick("relation", RELATION), "relation_name": g("relation_name"), "birth_year": year("birth_year"), "village": g("village"),
            "flag": {"kind": how, "by": g("marked_by"), "date": read_date(g("marked_on")), "claimed_date": died, "reported_by": bool(told or told_phone), "list_published": read_date(g("list_published_on"))},
            "death_record": rec, "household": [], "activity": [], "contacts": contacts}


def create_app(desk: Desk | None = None) -> FastAPI:
    @asynccontextmanager
    async def life(app):
        app.state.proc = None
        if desk is None:
            record.load_env()
            record.start_future_agi()
            app.state.desk, app.state.proc = open_desk()
            app.state.desk.voice, app.state.desk.ears = Voice() if can_speak() else None, Ears() if can_hear() else None
        else:
            app.state.desk = desk
        stop = threading.Event()
        threading.Thread(target=keep_time, args=(app.state.desk, stop), daemon=True).start()
        if desk is None:
            threading.Thread(target=keep_omega, args=(app.state.desk, stop), daemon=True).start()
            threading.Thread(target=keep_helpers, args=(app.state, stop), daemon=True).start()
        yield
        stop.set()
        record.stop_future_agi()
        if app.state.proc:
            app.state.proc.terminate()

    app = FastAPI(title="Still Here", lifespan=life)
    chats: dict[str, Call] = {}

    @app.exception_handler(ValueError)
    async def bad_value(_req, e):
        return JSONResponse({"detail": str(e)}, 422)

    def d() -> Desk:
        return app.state.desk

    @app.get("/health")
    def health():
        return {"ok": True, **d().status}

    @app.get("/api/state")
    def state():
        return {"now": d().now().isoformat(), "clock_moved": bool(d().offset), "phone": d().phone_near(), **d().status, "cases": d().queue(), "demo": any(c.get("demo") for c in d().store.cases()), "template": template()}

    @app.get("/api/cases/{case_id}")
    def one(case_id: str):
        return d().full(case_id)

    @app.post("/api/cases/{case_id}/start")
    def start(case_id: str):
        with d().lock:
            if d().case(case_id)["status"] != "new":
                raise HTTPException(409, "This case has already been started.")
            d().agent.check_records(case_id, d().now())
            return d().full(case_id)

    @app.post("/api/cases/{case_id}/call")
    def call(case_id: str):
        with d().lock:
            d().case(case_id)
            return d().view(d().open_call(case_id)[0])

    @app.post("/api/cases/{case_id}/simulate")
    def simulate(case_id: str):
        with d().lock:
            d().case(case_id)
            return d().simulate(case_id)

    @app.post("/api/calls/{sid}/reply")
    def reply(sid: str, body: Say):
        with d().lock:
            return d().reply(sid, body.text, body.seen)

    @app.get("/api/calls/{sid}")
    def open_call(sid: str):
        return d().view(sid) | {"on_phone": d().phone["call"] == sid, "answered": d().phone["answered"]}

    # ---- a real call to a second screen, such as a phone on a cable ----
    @app.get("/api/phone")
    def phone():
        """The phone page asks this every second. While it does, the desk can ring it."""
        p = d().phone
        p["seen"] = time.monotonic()
        return {"call": p["call"] if p["call"] in d().live else "", "answered": p["answered"], "voice": bool(d().voice), "ears": bool(d().ears)}

    @app.post("/api/cases/{case_id}/ring")
    def ring(case_id: str):
        return d().ring(case_id)

    @app.post("/api/phone/answer")
    def answer():
        if d().phone["call"] not in d().live:
            raise HTTPException(404, "This call has ended.")
        d().on_phone(answered=True)
        return d().view(d().phone["call"])

    @app.get("/api/calls/{sid}/voice/{turn}/{part}")
    def say(sid: str, turn: int, part: int):
        """One sentence of the agent, spoken. 204 means there is nothing more to say."""
        turns = d().view(sid)["turns"]
        if not d().voice or not 0 <= turn < len(turns) or turns[turn]["who"] != "agent" or not 0 <= part < len(found := parts(turns[turn]["text"])):
            return Response(status_code=204)
        return Response(d().voice.say(found[part]), media_type="audio/wav")

    @app.post("/api/calls/{sid}/heard")
    async def heard(sid: str, request: Request, seen: int | None = None):
        """What the phone's microphone recorded. It is written down here, then handled like any other reply. The sound is not kept."""
        sound = await request.body()
        if not d().ears or sid not in d().live:
            raise HTTPException(409, "This call has ended." if d().ears else "Listening is not set up on this computer.")
        if len(sound) > 1_000_000:
            raise HTTPException(413, "That was too long to understand.")
        try:
            text = await run_in_threadpool(d().ears.hear, sound)
        except (ValueError, EOFError, wave.Error) as e:
            raise HTTPException(400, "That was not a sound recording.") from e

        def go():
            with d().lock:
                return d().reply(sid, text, seen)
        return await run_in_threadpool(go)

    @app.post("/api/calls/{sid}/no-answer")
    def no_answer(sid: str):
        with d().lock:
            d().hang_up(sid)
            return {"ok": True}

    @app.post("/api/cases/{case_id}/skip")
    def skip(case_id: str):
        """Demo only: move the clock forward to the planned call."""
        with d().lock:
            plan = d().full(case_id)["plan"]
            if plan and not plan["due"]:
                d().move_clock(datetime.fromisoformat(plan["at"]))
                d().agent.plan(case_id, d().now())
            return d().full(case_id)

    @app.post("/api/cases/{case_id}/decide")
    def decide(case_id: str, body: Decision):
        with d().lock:
            d().case(case_id)
            d().agent.decide(case_id, body.decision, body.reason, body.officer, d().now(), body.certificate_seen, body.met, body.visited_on)
            return d().full(case_id)

    @app.post("/api/cases/{case_id}/heard-wrong")
    def heard_wrong(case_id: str, body: HeardWrong):
        with d().lock:
            d().case(case_id)
            return d().agent.heard_wrong(case_id, body.call_id, body.line, body.meant, body.officer, d().now())

    @app.get("/api/cases/{case_id}/steps")
    def steps(case_id: str):
        d().case(case_id)
        db = d().agent.memory.db
        return {"runs": review.steps(db, case_id) if hasattr(db, "query") else [], "available": hasattr(db, "query")}

    @app.get("/api/record")
    def agent_record():
        return d().record()

    @app.post("/api/record/again")
    def again():
        with d().lock:
            return {"read": d().read_all_again(), "version": d().agent.version}

    @app.post("/api/import")
    async def bring_in(request: Request, practice: bool = False):
        """`practice` means that everybody on the list is made up. Only then may the computer play their families."""
        raw = await request.body()
        if len(raw) > 2_000_000:
            raise HTTPException(413, "The file is larger than 2 MB.")
        cases = read_csv(raw.decode("utf-8", errors="replace"))
        with d().lock:
            new = [c for c in cases if d().store.add_case(c | ({"demo": True} if practice else {}), d().now())]
            for c in new if practice else ():
                d().truth[c["id"]] = made_up(d().store.case(c["id"]))
        return {"added": len(new), "already_here": len(cases) - len(new), "cases": [c["id"] for c in new]}

    # ---- a job for many people at once. Omega runs it, see jobs.py and ../omega/desk.ts ----
    @app.get("/api/job")
    def job():
        with d().lock:
            return d().jobs.view()

    @app.post("/api/job")
    def new_job(body: Task):
        with d().lock:
            d().jobs.add(body.words, body.only)
            return d().jobs.view()

    @app.post("/api/job/{job}/people")
    def job_people(job: int, body: People):
        with d().lock:
            d().jobs.people(job, body.cases, body.calls)
            return d().jobs.view()

    @app.post("/api/job/{job}/{button}")
    def press(job: int, button: str):
        if button not in ("start", "pause", "put_away"):
            raise HTTPException(404, "There is no such button.")
        with d().lock:
            getattr(d().jobs, button)(job)
            return d().jobs.view()

    @app.get("/api/job/{job}/report", response_class=HTMLResponse)
    def what_was_done(job: int):
        with d().lock:
            return d().jobs.report(job)

    @app.post("/api/desk/{step}")
    def desk_step(step: str, body: dict, x_worker: str = Header("")):
        """One step for Omega. Each can be asked for twice without anything happening twice."""
        jobs = d().jobs
        steps = {"open": jobs.open, "job": lambda: jobs.for_agent(body["job"]), "settle": lambda: jobs.settle(body["job"], body.get("reading")), "records": lambda: jobs.records(body["case"]), "next": lambda: jobs.next(body["case"]),
                 "ring": lambda: jobs.ring(body["case"], body["calls"]), "clock": jobs.to_the_next_plan, "hand-over": lambda: jobs.hand_over(body["job"]),
                 "call": lambda: jobs.finished_call(body["call"]), "second-look": lambda: jobs.second_look(body["call"], body.get("reading"))}
        if step not in steps:
            raise HTTPException(404, "There is no such step.")
        with d().lock:
            jobs.may_work(x_worker)
            return steps[step]()

    @app.get("/api/cases/{case_id}/letter", response_class=HTMLResponse)
    def for_family(case_id: str):
        # A printed letter carries the real date, even when the demo's clock was moved ahead.
        return letter(d().full(case_id) | {"now": datetime.now().isoformat()})

    @app.get("/api/visits", response_class=HTMLResponse)
    def for_the_road():
        with d().lock:
            ids = [c["id"] for c in d().store.cases() if c["status"] in ("ready", "visit") and (c["advice"] in ("visit", "urgent") or c["status"] == "visit")]
            return visit_list([d().full(i) for i in ids], datetime.now().isoformat())

    @app.get("/api/reported")
    def reported():
        return json.loads((ROOT / "data/reported.json").read_text(encoding="utf-8"))

    @app.get("/api/results")
    def results():
        return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "results").glob("*.json"))}

    # ---- practice calls with volunteers, see practice.py. They never touch the desk ----
    def practice() -> Practice:
        if not getattr(app.state, "practice", None):
            app.state.practice = Practice(mem.HOME / "practice", d().model, json.loads((ROOT / "data/demo_cases.json").read_text(encoding="utf-8"))["cases"])
        return app.state.practice

    @app.get("/api/practice")
    def practice_cards():
        return practice().cards() | {"voice": bool(d().voice), "ears": bool(d().ears)}

    @app.post("/api/practice")
    def practice_start(body: PracticeStart):
        with d().lock:
            return practice().start(body.card, body.lang, body.who, body.consent, body.hindi_at_home)

    @app.post("/api/practice/{sid}/reply")
    def practice_reply(sid: str, body: Say):
        with d().lock:
            return practice().reply(sid, body.text, "typed")

    @app.post("/api/practice/{sid}/heard")
    async def practice_heard(sid: str, request: Request):
        sound = await request.body()
        if not d().ears or len(sound) > 1_000_000:
            raise HTTPException(409, "Listening is not set up on this computer." if not d().ears else "That was too long to understand.")
        try:
            text = await run_in_threadpool(d().ears.hear, sound)
        except (ValueError, EOFError, wave.Error) as e:
            raise HTTPException(400, "That was not a sound recording.") from e

        def go():
            with d().lock:
                return practice().reply(sid, text, "spoken")
        return await run_in_threadpool(go)

    @app.get("/api/practice/{sid}/voice/{turn}/{part}")
    def practice_voice(sid: str, turn: int, part: int):
        turns = practice().view(sid)["turns"]
        if not d().voice or not 0 <= turn < len(turns) or turns[turn]["who"] != "agent" or not 0 <= part < len(found := parts(turns[turn]["text"])):
            return Response(status_code=204)
        return Response(d().voice.say(found[part]), media_type="audio/wav")

    @app.post("/api/practice/{sid}/finish")
    def practice_finish(sid: str, body: PracticeEnd):
        with d().lock:
            return practice().finish(sid, body.meant, body.as_meant, body.odd, body.comment)

    @app.post("/api/practice/{sid}/forget")
    def practice_forget(sid: str):
        return practice().forget(sid)

    @app.get("/practice/cards", response_class=HTMLResponse)
    def practice_printed():
        return printed()

    @app.post("/chat")
    def chat(m: Message):
        """One member of the family, played by a simulator. The first message only opens the call."""
        with d().lock:
            c = chats.get(m.session_id)
            if not c:
                case = d().case(m.case_id or os.environ.get("STILLHERE_CASE", "101"))
                if len(chats) >= 1000:
                    chats.pop(next(iter(chats)))
                c = chats[m.session_id] = Call(person_of(case), d().model, d().now(), os.environ.get("STILLHERE_LANG", "en"), suspect_mixup=bool(case.get("death_record")))
                return {"reply": c.opening, "state": c.state, "done": False}
            return {"reply": c.reply(m.message) or "The call has ended. Goodbye.", "state": c.outcome or c.state, "done": c.outcome in DONE}

    web = ROOT / "web"
    if web.exists():
        app.mount("/static", StaticFiles(directory=web), name="static")

        @app.get("/")
        def home():
            return FileResponse(web / "index.html")

        @app.get("/practice")
        def practice_page():
            return FileResponse(web / "practice.html")

        @app.get("/phone")
        def phone_page():
            return FileResponse(web / "phone.html")

    return app


def keep_time(desk: Desk, stop: threading.Event) -> None:
    while not stop.wait(0.05):
        try:
            with desk.lock:
                desk.jobs.tick()
        except Exception:                                   # one bad call must not end the work on all the others
            traceback.print_exc()
            stop.wait(2)


OMEGA = ROOT / "omega"


def omega_ready() -> str:
    """The Node program that can run Omega, or nothing. Without it, each case can still be worked by hand."""
    node = shutil.which("node")
    if not node or not (OMEGA / "node_modules/@future-agi/omega-core").is_dir():
        return ""
    major, minor = (subprocess.run([node, "-v"], capture_output=True, text=True).stdout.strip().lstrip("v") + ".0.0").split(".")[:2]
    return node if (int(major or 0), int(minor or 0)) >= (22, 18) else ""


def omega_program() -> Path:
    """Omega in one file (get_ready.py makes it) starts about five times sooner. It counts only while nothing it was made from is newer."""
    one, parts = OMEGA / "node_modules/.still-here/desk.mjs", [*OMEGA.glob("*.ts"), OMEGA / "package-lock.json"]
    return one if one.exists() and one.stat().st_mtime >= max(p.stat().st_mtime for p in parts) else OMEGA / "desk.ts"


def omega_env(worker: str) -> dict:
    """Two of Omega's agents read what people said. Whatever is set on this computer, Omega may send none of that out, only the names of its steps, the times and the tokens."""
    return os.environ | {"STILLHERE_URL": f"http://127.0.0.1:{os.environ.get('PORT', '8090')}", "STILLHERE_WORKER": worker, "STILLHERE_RUNS": str(mem.HOME / "omega.sqlite"),
                         "NODE_NO_WARNINGS": "1", "FI_PROJECT_NAME": record.PROJECT, "OMEGA_FI_CAPTURE_CONTENT": "off"}


def keep_omega(desk: Desk, stop: threading.Event) -> None:
    """Runs Omega next to the app, and starts it again whenever it is gone. It goes on where it was: its own file says where."""
    node = omega_ready()
    if not node or os.environ.get("STILLHERE_OMEGA") == "0":
        return
    env = omega_env(desk.jobs.worker)
    p = None
    with open(mem.HOME / "omega.log", "a", encoding="utf-8") as log:
        while not stop.wait(0.3):
            if p is None or p.poll() is not None:
                if p is not None:
                    time.sleep(1)
                p = subprocess.Popen([node, str(omega_program())], cwd=OMEGA, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
                desk.jobs.process = p.pid
    if p and p.poll() is None:
        p.terminate()


def keep_helpers(state, stop: threading.Event) -> None:
    """Looks after the other two programs, the language model and TrajectDB. Either of them may die on its own, and then it is started again."""
    while not stop.wait(1):
        try:
            getattr(state.desk.model, "look_after", lambda: None)()
            if state.desk.status.get("readers", "").endswith("model") and not hasattr(state.desk.model, "life"):
                state.desk.status["readers"] = "word list only"
            if state.proc and state.proc.poll() is not None and not stop.is_set():
                state.desk.agent.memory.db.db, state.proc = mem.start()
                with state.desk.lock:
                    state.desk.agent.memory.db.send()           # what could not be passed on while it was away
        except Exception:                                       # it will be tried again in a second
            traceback.print_exc()


def open_desk() -> tuple[Desk, object]:
    """The real thing: a case file on disk, TrajectDB for memory, language models from this computer."""
    path = os.environ.get("STILLHERE_DB", str(mem.HOME / "cases.db"))
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    proc, first = None, ThreadPoolExecutor(1)
    model = first.submit(reader.load)                           # the slowest part, so it begins first
    if os.environ.get("STILLHERE_MEMORY") == "in-process":
        db, where = mem.InProcess(), "inside the app"
    else:
        db, proc = mem.start()
        where = "TrajectDB"
    demo = json.loads((ROOT / "data/demo_cases.json").read_text(encoding="utf-8")) if os.environ.get("STILLHERE_DEMO", "1") == "1" else None
    fa = bool(record._provider)
    model = model.result()
    return Desk(Store(path), db, model, demo, {"memory": where, "future_agi": fa, "readers": "word list only" if isinstance(model, reader.WordsOnly) else "word list and language model"}), proc


app = create_app()
