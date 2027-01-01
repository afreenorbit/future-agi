"""A job: "check these people", for a whole list at once.

The work itself is run by Omega, in ../omega/desk.ts. It keeps one saved workflow for each pensioner and decides what happens when.
This file is what Omega talks to. Every step here can safely be asked for twice, because after a stop Omega asks for its last step again.

Omega is only ever given case numbers. Names, phone numbers and what people said stay in this program.
"""

from __future__ import annotations

import os
import random
import time
from datetime import datetime, timedelta
from html import escape
from uuid import uuid4

from fastapi import HTTPException

from . import record
from .agent import ADVICE, private_words
from .families import WORLD
from .second_look import FORM, SETTLED, ask, doubt
from .task import ask_agent, read_task, sentence, who

ACTIVE = ("reading", "ready", "running", "paused")
DECIDED = {"keep": "Stays on the list", "found_living": "Found living", "close": "Closed", "visit": "Somebody is going to the house"}


def made_up(case: dict) -> dict:
    """Families for an imported practice list. The computer makes up who is living and what each of them will say."""
    rng = random.Random(case["id"] + case["name"])
    living = rng.random() < 0.6
    contacts = {}
    for c in case["contacts"]:
        r = rng.random()
        persona = "wrong" if rng.random() < WORLD["wrong_number"] else "alive" if living or r < WORLD["family_hides_a_death"] else "dead"
        contacts[c["id"]] = {**c, "persona": persona, "misses": int(rng.random() > WORLD["answers"]) + int(rng.random() > 0.9)}
    died = (case.get("death_record") or {}).get("date") or (datetime.fromisoformat(case["added"]) - timedelta(days=90)).date().isoformat()
    return {"truth": {"living": living, "died": died, "mixup": bool(living and case.get("death_record"))}, "contacts": contacts}


class Jobs:
    def __init__(self, desk):
        self.desk, self.store = desk, desk.store
        self.worker, self.seen = uuid4().hex, 0.0               # only the Omega process we started last may work. An older one, left over from a stop, is sent away
        self.process = 0
        self.pace, self.spoke = float(os.environ.get("STILLHERE_PACE", "1.2")), 0.0
        self.handed: dict[int, int] = {}                        # when the checker got a call to read
        desk.agent.place = self.place
        self.note_a_stop()

    def all(self, *status) -> list[dict]:
        return [j for j in self.store.jobs() if not status or j["status"] in status]

    def one(self, job: int) -> dict:
        found = next((j for j in self.store.jobs() if j["id"] == job), None)
        if not found:
            raise HTTPException(404, "There is no job with that number.")
        return found

    def moment(self, job: dict, kind: str, text: str) -> None:
        """What happened to the job, in real time. The practice clock may be days ahead."""
        self.store.set_job(job["id"], moments=self.one(job["id"])["moments"] + [{"kind": kind, "text": text, "at": datetime.now().isoformat(timespec="seconds")}])

    # ---- one job is one trace in Future AGI: the officer's words, everybody in it, every call, and every stop ----
    def place(self, case_id: str) -> tuple[str, str] | None:
        """What a step on this case belongs to: the job that is going on, and this person in it."""
        job = next((j for j in self.all("running", "paused") if case_id in j["cases"] and j.get("trace")), None) if record.tracing() else None
        return (job["trace"], record.span_of(job["trace"], case_id)) if job else None

    def parent(self, job: dict, what: str = "job") -> dict | None:
        """The same place, in the words of Omega. Without Future AGI there is none."""
        return {"traceId": job["trace"], "spanId": record.span_of(job["trace"], what), "sampled": True} if job.get("trace") and record.tracing() else None

    def tell(self, job: dict, name: str, start: int, given: str, result: str, kind: str = "CHAIN", under: str = "job", me: str = "", end: int = 0, **attrs) -> None:
        """Names are taken out. When there is one real person on the desk, no words are sent at all: an officer may write down anything."""
        if not (record.tracing() and job.get("trace")):
            return
        cases, trace = self.store.cases(), job["trace"]
        made = all(c.get("demo") for c in cases)
        hide = record.Run(None, "", private_words(cases)).hidden if made else lambda _: "[a real job: the words stay in the office]"
        record.send(name, kind, start, end or time.time_ns(), hide(given), hide(result), place=None if me == "job" else (trace, record.span_of(trace, under)), me=(trace, record.span_of(trace, me)) if me else None,
                    **{"session.id": under if under != "job" else me if me and me != "job" else f"job-{trace[:8]}", "stillhere.version": self.desk.agent.version, **{f"stillhere.{k}": v for k, v in attrs.items()}})

    def tell_the_whole(self, job: int) -> None:
        """Sent when a job is over. First each person in it, then the job itself."""
        j = self.one(job)
        if not (record.tracing() and j.get("trace")):
            return
        now, files = time.time_ns(), [self.store.case(c) for c in j["cases"]]
        for c in files if j.get("started") else []:
            calls = self.store.calls(c["id"])
            self.tell(j, "one_person", j["started"], f"Case {c['id']}: check the records, phone the family, and put the file in front of an officer.", c["advice_why"] or "The records are checked. Nobody was phoned.", "AGENT", me=c["id"], end=j.get("filed", {}).get(c["id"], now), advice=c["advice"] or "", calls=len(calls))
        self.tell(j, "one_job", j["began"], j["words"], "\n".join([j.get("sentence") or j.get("problem") or "", *(m["text"] for m in j["moments"])]).strip(), "AGENT", me="job", status=j["status"], people=len(files), stops=sum(m["kind"] == "went_on" for m in j["moments"]), seconds=round((now - j["began"]) / 1e9))

    def note_a_stop(self) -> None:
        alive = self.store.get("alive")
        for job in self.all("running"):
            talking = next((r for r in self.store.live() if r["case_id"] in job["cases"]), None)
            gap = max(0, round(time.time() - alive)) if alive else None
            self.moment(job, "went_on", "Stopped" + (f" for {_long(gap)}" if gap is not None else "") + ", and went on" + (f" in the middle of the call about {self.store.case(talking['case_id'])['name']}" if talking else "") + ".")
            self.tell(job, "stopped_and_went_on", int((alive or time.time()) * 1e9), "The program was stopped from outside. Nobody pressed anything after it was started again.", self.one(job["id"])["moments"][-1]["text"])

    # ---- what the officer does ----
    def add(self, words: str, only: list[str] | None = None) -> dict:
        if self.all(*ACTIVE):
            raise HTTPException(409, "One job is still open. Finish it, or put it away, before you give a new one.")
        job = self.store.add_job("reading", {"words": words.strip(), "only": only, "cases": [], "moments": [], "trace": uuid4().hex, "began": time.time_ns()}, datetime.now().replace(microsecond=0))
        return self.one(job)

    def start(self, job: int) -> dict:
        with self.store.together():
            j = self.one(job)
            if j["status"] not in ("ready", "paused") or not j["cases"]:
                return j                                            # the button was pressed twice
            self.store.set_job(job, "running", started=j.get("started") or time.time_ns())
            if j["status"] == "ready":
                self.tell(j, "wait_for_the_officer", j.get("understood") or time.time_ns(), j.get("sentence") or "", "An officer looked at the names and pressed Start.", people=len(j["cases"]))
            self.moment(j, "started" if j["status"] == "ready" else "resumed", "Started." if j["status"] == "ready" else "An officer pressed Go on.")
        return self.one(job)

    def people(self, job: int, cases: list[str], calls: bool) -> dict:
        """The officer changed who is meant, or whether to phone, before the start. What the officer ticks always counts more than what we read."""
        with self.store.together():
            j = self.one(job)
            if j["status"] != "ready":
                raise HTTPException(409, "This job has already started.")
            here = [c for c in dict.fromkeys(cases) if self.store.case(c)["status"] not in ("decided", "visit")]
            read = j.get("read") or j["cases"]                      # kept, so that what we misread can be found later
            changed = sorted(set(here) ^ set(read))
            task = j["task"] | {"calls": calls, "changed": bool(changed)}
            all_of_them = self.meant(j)
            self.store.set_job(job, cases=here, read=read, changed=changed, task=task, sentence=sentence(task, [c for c in all_of_them if c["id"] in here], len(all_of_them), all_of_them, j["only"] is not None))
        return self.one(job)

    def pause(self, job: int) -> dict:
        with self.store.together():
            if self.one(job)["status"] == "running":
                self.store.set_job(job, "paused")
                self.moment(self.one(job), "paused", "An officer pressed Pause. A call that is going on is finished first.")
        return self.one(job)

    def put_away(self, job: int) -> dict:
        with self.store.together():
            if (was := self.one(job)["status"]) in ("reading", "ready", "unclear", "paused"):
                self.store.set_job(job, "put_away")
                if was != "unclear":                                # that one was over when it was read
                    self.tell_the_whole(job)
        return self.one(job)

    # ---- what Omega asks for ----
    def may_work(self, worker: str) -> None:
        if worker != self.worker:
            raise HTTPException(410, "Another process does this work now.")
        self.seen = time.monotonic()

    def open(self) -> dict:
        """Everything Omega needs to know to decide who is next. In the order of the desk: whoever may be in danger or without money comes first."""
        jobs = self.all("reading", "ready", "running")
        running = [j for j in jobs if j["status"] == "running"]
        calls = {c for j in running if j["task"]["calls"] for c in j["cases"]}
        mine = {c for j in running for c in j["cases"]}
        rows = [r for r in self.desk.queue() if r["id"] in mine] if mine else []
        real = any(s["practice"] is None for s in self.desk.live.values())            # the model has one thing to do first: answer a person who is waiting on the phone
        look = None if real else next(iter(self.unread()), None)
        return {"now": self.desk.now().isoformat(), "model": self.desk.reader_address(), "look": look and look["id"], "look_parent": next((self.parent(j, look["case_id"]) for j in running if look and look["case_id"] in j["cases"]), None), "line_free": not self.desk.live, "talking": [s["case"] for s in self.desk.live.values()], "jobs": [{"job": j["id"], "status": j["status"], "all_seen": self.all_seen(j), "parent": self.parent(j)} for j in jobs],
                "cases": [{"case": r["id"], "status": r["status"], "calls": len(self.store.calls(r["id"])), "answered": self.can_be_phoned(r["id"]), "may_call": r["id"] in calls, "parent": next((self.parent(j, r["id"]) for j in running if r["id"] in j["cases"]), None)} for r in rows]}

    def can_be_phoned(self, case_id: str) -> bool:
        """By the made-up family in a practice case, or by the person with the phone page."""
        return self.practice(case_id) or self.desk.phone_near()

    def practice(self, case_id: str) -> bool:
        return case_id in self.desk.truth and not self.desk.phone_near()

    def all_seen(self, job: dict) -> bool:
        if job["status"] != "running":
            return False
        want = ("ready", "decided", "visit") if job["task"]["calls"] else ("open", "waiting", "ready", "decided", "visit")
        return all(self.store.case(c)["status"] in want for c in job["cases"]) and not any(c["case_id"] in job["cases"] for c in self.unread())

    # ---- the checker ----
    def unread(self) -> list[dict]:
        """Finished calls that the checker has not read yet. The light version has no language model, and so no checker."""
        if not self.desk.reader_address():
            return []
        looked = set(self.store.get("looked", []))
        return [c for c in self.store.settled(*SETTLED) if c["id"] not in looked]

    def finished_call(self, call: int) -> dict:
        found = next((c for c in self.store.settled(*SETTLED) if c["id"] == call), None)
        self.handed[call] = time.time_ns()
        turns = next(k["turns"] for k in self.store.calls(found["case_id"]) if k["id"] == call) if found else []
        return {"ask": ask(turns), "form": FORM, "model": self.desk.reader_address()}

    def second_look(self, call: int, reading: str | None) -> dict:
        """What the checker answered. Without an answer the call stays as it was."""
        with self.store.together():
            found = next((c for c in self.unread() if c["id"] == call), None)
            if not found:
                return {"doubt": False}
            case = self.store.case(found["case_id"])
            if why := doubt(reading, case["name"]):
                self.desk.agent.second_look(case["id"], call, why, self.desk.now(), plan=not any(s["case"] == case["id"] for s in self.desk.live.values()))
                for j in self.all("running"):
                    if case["id"] in j["cases"]:
                        self.moment(j, "doubt", f"Read the call about {case['name']} once more and had a doubt, so that call alone does not count.")
            self.store.put("looked", self.store.get("looked", []) + [call])
            if job := next((j for j in self.all("running", "paused") if case["id"] in j["cases"]), None):
                self.tell(job, "second_agent_reads_the_call", self.handed.pop(call, time.time_ns()), "Who was speaking in this call?", f"A doubt: {why}" if why else "No doubt." if reading else "It did not answer.", "AGENT", under=case["id"], doubt=bool(why))
        return {"doubt": bool(why)}

    def for_agent(self, job: int) -> dict:
        """What Omega's second reader gets to see: the officer's words and the form to fill in. Not who is on the list."""
        j = self.one(job)
        return {**(j.get("form") or ask_agent(j["words"], self.meant(j), self.desk.now().date())), "model": self.desk.reader_address()}

    def meant(self, j: dict) -> list[dict]:
        """The cases that this job may be about: the open ones, or only those of the list that the officer opened."""
        return [c for c in self.store.cases() if c["status"] not in ("decided", "visit") and (j["only"] is None or c["id"] in j["only"])]

    def settle(self, job: int, reading: str | None) -> dict:
        """Who does the task mean? `reading` is the form that Omega's agent filled in. The people themselves are always looked up here."""
        j = self.one(job)
        if j["status"] != "reading":
            return {"status": j["status"], "people": len(j["cases"])}
        cases = self.meant(j)
        task = read_task(j["words"], cases, self.desk.now().date(), reading)
        people = who(task, cases, self.desk.now().date()) if not task["problem"] else []
        problem = task["problem"] or ("" if people else "Nobody on this list fits all of that.")
        self.store.set_job(job, "unclear" if problem else "ready", task=task, problem=problem, sentence=sentence(task, people, len(cases), cases, j["only"] is not None), cases=[c["id"] for c in people], understood=time.time_ns())
        j = self.one(job)
        self.tell(j, "read_the_job", j.get("began") or time.time_ns(), j["words"], "\n".join([problem or j["sentence"], *task["doubts"]]), people=len(people), doubts=len(task["doubts"]), second_reader=bool(reading))
        if problem:
            self.tell_the_whole(job)
        return {"status": "unclear" if problem else "ready", "people": len(people)}

    def records(self, case_id: str) -> dict:
        if self.desk.case(case_id)["status"] == "new":
            self.desk.agent.check_records(case_id, self.desk.now())
        return {"checked": True}

    def next(self, case_id: str) -> dict:
        """`calls` is how many calls this case has had. Omega gives it back when it wants to ring, so one step can never ring twice."""
        c, calls = self.desk.case(case_id), len(self.store.calls(case_id))
        if c["status"] == "waiting" and self.desk.due(case_id):
            self.desk.agent.plan(case_id, self.desk.now())          # what we know may have changed since that plan was made
            c = self.desk.case(case_id)
        if c["status"] not in ("open", "waiting") and record.tracing() and (job := next((j for j in self.all("running", "paused") if case_id in j["cases"]), None)):
            self.store.set_job(job["id"], filed={**job.get("filed", {}), case_id: time.time_ns()})
        return {"step": "call" if c["status"] in ("open", "waiting") else "officer", "calls": calls, "decided": c["status"] == "decided"}

    def ring(self, case_id: str, calls: int) -> dict:
        c, live = self.desk.case(case_id), next((sid for sid, s in self.desk.live.items() if s["case"] == case_id), None)
        if live:
            return {"ringing": True}
        if len(self.store.calls(case_id)) > calls or c["status"] not in ("open", "waiting") or not self.desk.due(case_id):
            return {"ringing": False}                               # it was made already, or an officer was quicker. The next plan will tell
        if self.desk.live or not self.can_be_phoned(case_id):
            raise HTTPException(409, "The line is busy.")
        if self.practice(case_id):
            self.desk.open_call(case_id, practice=True)
        else:
            self.desk.ring(case_id)
        return {"ringing": True}

    def to_the_next_plan(self) -> dict:
        """Nothing can be done before tomorrow. In a practice job the clock jumps there. With real people the agent waits."""
        plans = [self.desk.full(c)["plan"] for j in self.all("running") if j["task"]["calls"] for c in j["cases"] if self.store.case(c)["status"] == "waiting"]
        if not plans or self.desk.live or any(p["due"] for p in plans):
            return {"moved": False}
        self.desk.move_clock(datetime.fromisoformat(min(p["at"] for p in plans)))
        return {"moved": True}

    def hand_over(self, job: int) -> dict:
        with self.store.together():
            j = self.one(job)
            if j["status"] == "running" and self.all_seen(j):
                self.store.set_job(job, "done")
                self.moment(j, "done", f"Done. {len(j['cases'])} case file{'s are' if len(j['cases']) != 1 else ' is'} ready for the officer." if j["task"]["calls"] else "Done. The records are checked, and nobody was phoned.")
                self.tell_the_whole(job)
        return {"done": self.one(job)["status"] == "done"}

    # ---- once in a while ----
    def tick(self) -> None:
        """Made-up families answer at the speed of a real talk, and a phone that is out of reach is given up after a minute."""
        now = time.monotonic()
        if self.all("running"):
            self.store.put("alive", round(time.time()))
        for sid, s in list(self.desk.live.items()):
            if s["practice"] is not None:
                if now - self.spoke >= self.pace:
                    self.spoke = now
                    self.desk.family_speaks(sid)
            elif sid == self.desk.phone["call"] and now - max(self.desk.phone["seen"], s.setdefault("since", now)) > 60:
                self.desk.hang_up(sid)

    # ---- the page and the paper ----
    def view(self) -> dict:
        jobs = self.all()
        last = jobs[-1] if jobs else None
        out = {"works": time.monotonic() - self.seen < 6, "process": self.process, "job": None}
        if last and last["status"] != "put_away":
            rows = {r["id"]: r for r in self.desk.queue()}
            mine = [rows[c] for c in last["cases"] if c in rows]
            busy = next((s for s in self.desk.live.values() if s["case"] in last["cases"]), None)
            talk = busy and {"case": busy["case"], "name": rows[busy["case"]]["name"], "who": next(c["name"] for c in self.store.case(busy["case"])["contacts"] if c["id"] == busy["contact"]), "lines": len(busy["call"].turns), "practice": busy["practice"] is not None,
                             "ringing": busy["practice"] is None and not self.desk.phone["answered"], "last": [{"who": t.who, "text": t.text, "english": t.english} for t in busy["call"].turns[-2:]]}
            out["job"] = {**{k: last.get(k) for k in ("id", "status", "words", "sentence", "problem", "moments", "at", "changed")}, "calls": (last.get("task") or {}).get("calls", True), "unused": (last.get("task") or {}).get("unused", []), "doubts": (last.get("task") or {}).get("doubts", []),
                          "people": [{k: r[k] for k in ("id", "name", "village", "status", "advice")} for r in mine], "done": sum(r["status"] in ("ready", "decided", "visit") for r in mine), "on_the_phone": talk, "checking": next((rows[c["case_id"]]["name"] for c in self.unread() if c["case_id"] in last["cases"] and c["case_id"] in rows), None) if last["status"] == "running" else None,
                          "needs_phone": last["status"] == "running" and not self.desk.phone_near() and any(c not in self.desk.truth for c in last["cases"])}
        return out

    def report(self, job: int) -> str:
        """One page for the officer. Everything on it is read from the case files."""
        j, e = self.one(job), lambda x: escape(str(x or ""))  # noqa: E731
        people = [self.desk.full(c) for c in j["cases"]]
        rows = ""
        for advice, text in [*ADVICE.items(), (None, "Not finished yet.")]:
            here = [p for p in people if (p["advice"] or None) == advice or advice is None and p["advice"] not in ADVICE]
            if here:
                rows += f"<h2>{e(text)} <small>({len(here)})</small></h2><table>" + "".join(
                    f"<tr><td>{e(p['id'])}</td><td><b>{e(p['name'])}</b><br>{e(p['village'])}</td><td>{e(p['advice_why'] or (p['plan'] or {}).get('why'))}</td><td>{len(p['calls'])} call{'s' if len(p['calls']) != 1 else ''}</td><td>{e(DECIDED.get((p['decisions'] or [{}])[-1].get('decision'), 'Not decided'))}</td></tr>" for p in here) + "</table>"
        moments = "".join(f"<li>{e(m['at'][11:16])} {e(m['text'])}</li>" for m in j["moments"])
        practice = any(p.get("demo") for p in people)
        return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Job {j['id']}</title>
<style>@font-face{{font-family:Hind;src:url(/static/fonts/Hind-Regular.ttf)}}@font-face{{font-family:Hind;font-weight:600;src:url(/static/fonts/Hind-SemiBold.ttf)}}
body{{font:16px/1.5 Hind,sans-serif;color:#17212b;max-width:880px;margin:32px auto;padding:0 24px}}h1{{font-size:24px;margin:20px 0 4px}}h2{{font-size:18px;margin:28px 0 6px}}h2 small{{font-weight:400}}
table{{border-collapse:collapse;width:100%}}td{{border-top:1px solid #c9d2da;padding:8px 10px 8px 0;vertical-align:top}}td:nth-child(3){{width:50%}}li{{margin:2px 0}}button{{font:inherit;padding:8px 16px}}@media print{{button{{display:none}}}}</style>
<button onclick="print()">Print this page</button><h1>What the agent did</h1><p>The task: “{e(j['words'])}”<br>{e(j.get('sentence'))}</p>
{'<p><b>Practice: these people and their families are made up.</b></p>' if practice else ''}<p>The agent only gives advice. An officer decides about every pension.</p>{rows}<h2>What happened on the way</h2><ul>{moments}</ul></html>"""


def _long(seconds: int) -> str:
    return f"{seconds} second{'s' * (seconds != 1)}" if seconds < 90 else f"{round(seconds / 60)} minutes" if seconds < 5400 else f"{round(seconds / 3600)} hours"
