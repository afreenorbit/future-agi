"""The investigator. It looks at one case, decides what is still unknown, and takes the next step to find out.

  1. Look at the records  : is there proof, is it about this person, does anything show they were alive afterwards?
  2. Plan                 : who should be phoned next, when, and why. Memory changes this plan.
  3. Phone                : call.py holds the conversation.
  4. Stop                 : when an officer has what they need, or when phoning cannot settle it.

It ends with ADVICE to an officer. It has no way to stop, restart or change a pension.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from functools import wraps

from .call import Call, Person
from .match import Record, match
from .memory import Memory, key
from .names import similarity
from .record import Run, readers
from .review import MEANT, asked_again, flag, read_again, took

ADVICE = {
    "urgent": "Do not stop this pension. Somebody there may be in danger. A person should go today.",
    "keep": "Do not stop this pension. Meet them once to confirm.",
    "visit": "Do not stop this pension yet. Phone calls could not settle it. Send someone to the house.",
    "ask_proof": "The family says they have died, but there is no matching death certificate. Ask for it before closing.",
    "papers_agree": "Two people and the death record agree. See the certificate, and ask the registrar’s office to confirm its number, before you close this case.",
}
FLAGS = {"field_report": "a field worker's report", "data_match": "an automatic match with another database", "certificate": "a death certificate", "missed_check": "a missed yearly check"}
SAID = {"said_alive": "They said the pensioner is living.", "spoke_to_them": "They gave the right answers.", "said_died": "They said the pensioner has died."}
VERSION = "4"                             # 2: phone buttons, two people to close. 3: asks "is she living now?", helplines. 4: reads it back before writing it down
URGENT = {"needs_help", "harm", "harm_caller"}
DAY, NIGHT, TRIES = 9, 20, 3
SLOTS = (11, 18, 14)                      # when nobody answers, try a different part of the day
CLOSE = {"self", "son", "daughter", "husband", "wife", "daughter-in-law", "son-in-law", "grandchild", "brother", "sister", "mother-in-law", "relative"}


@dataclass
class Plan:
    action: str                           # call or finish
    why: str
    contact: dict | None = None
    at: datetime | None = None
    advice: str = ""
    remembered: list[str] = field(default_factory=list)      # what we knew from earlier calls that changed this plan


def record_of(p: dict) -> Record:
    return Record(p.get("name", ""), p.get("relation_name", ""), p.get("birth_year"), p.get("village", ""), p.get("sex", ""))


def person_of(case: dict) -> Person:
    return Person(case["name"], case.get("relation", "father"), case.get("relation_name", ""), case.get("birth_year"), case.get("name_hi", ""), case.get("sex", ""), case.get("village") or "", case.get("village_hi") or "", case.get("relation_name_hi") or "")

def _told_us(call) -> str:
    """One sentence to remember about this call."""
    kinds = {f.kind for f in call.facts}
    return SAID.get(call.outcome) or ("They said that nobody knows where the pensioner is." if "missing" in kinds else "They do not know." if "not_sure" in kinds else "It was not clear what they meant.")


def whole(step):
    """Everything a step finds is written into the case file together, or not at all. A stop in the middle never leaves half of it."""
    @wraps(step)
    def run(self, *args, **more):
        with self.store.together():
            return step(self, *args, **more)
    return run


class Investigator:
    def __init__(self, store, memory: Memory, model=None, version: str = VERSION, experiment: str = ""):
        self.store, self.memory, self.model, self.version, self.experiment = store, memory, model, version, experiment
        self.place = lambda case_id: None                       # which job a case belongs to right now. jobs.py knows

    def run_for(self, case: dict, name: str = "plan_next_step", about: str = "", trace: str | None = None) -> Run:
        return Run(self.memory.db, case["id"], private_words(case), self.version, self.experiment, trace, name,
                   f"Case {case['id']}, marked dead because of {FLAGS[case['flag']['kind']]}. {about}".strip(), bool(case.get("demo") or self.experiment), readers(self.model), self.place(case["id"]))

    # ---- 1. records ------------------------------------------------------------------------------------------
    @whole
    def check_records(self, case_id: str, now: datetime) -> Plan:
        case = self.store.case(case_id)
        run = self.run_for(case, "check_records", "Check the records, then decide who to ask.")
        found = []
        for name, check in (("check_proof", self._proof), ("compare_death_record", self._compare), ("look_in_household", self._household),
                            ("check_activity", self._activity), ("check_source", self._source)):
            with run.step("TOOL", name, {"case": case_id}) as s:
                rows = check(case, now)
                s.result = [{"supports": r[1], "finding": r[2]} for r in rows]
            found += rows
        for kind, supports, text, detail in found:
            self.store.add_evidence(case_id, kind, supports, text, now, **detail)
        self.store.add_log(case_id, "records", f"Checked the records: {len(found)} finding{'' if len(found) == 1 else 's'}", now)
        self.store.set_status(case_id, "open")
        return self._plan(case, run, now)

    def _proof(self, case, now):
        f, d = case["flag"], case.get("death_record")
        how = FLAGS[f["kind"]]
        out = [("proof", "nothing", f"Marked dead because of {how}. A death record is attached: {d.get('reg_no') or 'no number'}.", {}) if d else
               ("no_proof", "doubt", f"Marked dead because of {how}. There is no death certificate behind it.", {})]
        if f["kind"] == "field_report" and not f.get("reported_by") and not any(c.get("reported_death") for c in case["contacts"]):
            out.append(("no_reporter", "nothing", "The list does not say who told the field worker about the death. Check that it was not one of the people we phone.", {}))
        return out

    def _compare(self, case, now):
        d = case.get("death_record")
        if not d:
            return []
        m = match(record_of(case), record_of(d))
        detail = {"points": m.points, "fields": m.fields}
        if m.verdict == "same":
            return [("record_match", "died", "The death record fits this pensioner.", detail)]
        no = [f"{f['field'].lower()} ({f['pension']} / {f['death']})" for f in m.against()]
        if m.verdict == "different":
            return [("record_other", "doubt", "The death record looks like a different person's. These do not fit: " + "; ".join(no) + ".", detail)]
        return [("record_unsure", "doubt", "The death record may or may not be this pensioner's" + (". These do not fit: " + "; ".join(no) if no else "; too little is recorded to tell") + ".", detail)]

    def _household(self, case, now):
        d = case.get("death_record")
        if not d or match(record_of(case), record_of(d)).verdict == "same":
            return []
        out = []
        for m in case.get("household", []):
            who = Record(m["name"], m.get("relation_name", ""), m.get("birth_year"), case.get("village", ""), m.get("sex", ""))
            fit = match(who, record_of(d))
            if fit.verdict == "same":
                out.append(("household_match", "doubt", f"The death record fits {m['name']}, the pensioner's {m['relation']} in the same household.", {"member": m["name"]}))
            elif fit.verdict == "unsure" and all(f["points"] > 3 for f in fit.fields if f["field"] in ("Father or husband", "Year of birth")):
                out.append(("household_match", "doubt", f"The age and the {'father’s or husband’s name' if d.get('relation_name') else 'family'} on the death record fit {m['name']}, the pensioner's {m['relation']} in the same household. The name on it may be a mistake.", {"member": m["name"]}))
        return out

    def _activity(self, case, now):
        died = (case.get("death_record") or {}).get("date") or case["flag"].get("claimed_date")
        out = []
        for a in case.get("activity", []):
            if died and a["date"] > died and a.get("in_person"):
                out.append(("activity", "living", f"{a['what']} on {_day(a['date'])}, after the reported death on {_day(died)}. This needed the person to be there.", {"date": a["date"]}))
        return out

    def _source(self, case, now):
        h = self.memory.source_history(case["flag"]["by"], now)
        if h["checked"] >= 3 and h["living"] * 2 >= h["checked"]:
            return [("source", "doubt", f"Of the last {h['checked']} death marks from {case['flag']['by']} that officers checked, {h['living']} people were living.", h)]
        return []

    # ---- 2. plan ---------------------------------------------------------------------------------------------
    @whole
    def plan(self, case_id: str, now: datetime) -> Plan:
        case = self.store.case(case_id)
        return self._plan(case, self.run_for(case), now)

    def _plan(self, case: dict, run: Run, now: datetime) -> Plan:
        with run.step("CHAIN", "plan_next_step", {"case": case["id"], "time": now.isoformat(timespec="minutes")}) as s:
            p = self._next(case, now, run)
            s.result = {"action": p.action, "why": p.why, "contact": p.contact and p.contact["id"], "at": p.at and p.at.isoformat(timespec="minutes"), "advice": p.advice, "remembered": p.remembered}
        if p.action == "finish":
            self.store.set_status(case["id"], "ready", p.advice, p.why)
            self.store.add_log(case["id"], "advice", p.why, now, advice=p.advice, trace=run.trace_id)
        else:
            self.store.set_status(case["id"], "waiting" if p.at > now else "open")
            self.store.add_log(case["id"], "plan", p.why, now, contact=p.contact["id"], at=p.at.isoformat(), remembered=p.remembered)
        run.finish(s.result, source=case["flag"]["by"], action=p.action, advice=p.advice)
        return p

    def _next(self, case: dict, now: datetime, run: Run) -> Plan:
        ev = standing(self.store.evidence(case["id"]))
        kinds = {e["kind"] for e in ev}
        spoke = "spoke_to_them" in kinds
        living, died = _tellers(ev, "said_alive"), _tellers(ev, "said_died")
        sure = set(living) - (wary := {e["detail"]["contact"] for e in ev if e["kind"] == "second_look"})        # the checker doubts who was speaking on the others
        fits = "record_match" in kinds
        done = lambda advice, why: Plan("finish", why, advice=advice)  # noqa: E731

        if kinds & URGENT:                                  # a computer should not ring them again
            return done("urgent", "On the phone, somebody said something that needs a person, not a computer. It is at the top of the case file. No more automatic calls will be made about this case.")
        if "rules_broken" in kinds:                         # our own safeguard. A person takes over from here
            return done("visit", "The agent broke one of its own rules on a call, so it has stopped. Nothing it heard on that call counts as a death. A person should read the call.")
        if spoke:
            return done("keep", "We spoke to a person who gave the right answers for this pensioner.")
        if living and died:
            return done("visit", "People who know them told us different things.")
        if len(living) >= 2 and sure:
            return done("keep", "Two people, asked separately, said they are living.")
        if sure and kinds & {"explains_mark", "namesake_died"}:
            return done("keep", "Their family says they are living, and that the death on the record is another person's.")
        if len(died) >= 2 and any(e["detail"].get("speaker") == "self" for e in ev):
            return done("visit", f"Two people say they have died, but somebody answered the phone as {case['name']}. Meet the family before closing.")
        if sure and not fits:
            return done("keep", "Their family says they are living, and no record shows otherwise.")
        need = ("Somebody said they are living, but a second reading of that call raised a doubt about who was speaking. Somebody else should be asked." if living and not sure else
                "Their family says they are living, but the death record fits them. A second person should be asked." if living else
                "Their family says they have died, but no matching death record was found. A second person should be asked." if died and not fits else "")
        given = {c["id"]: c["given_by"] for c in case["contacts"] if c.get("given_by")}
        if len(died) >= 2 and any(given.get(c) in died for c in died):
            return done("visit", "Two people say they have died, but the first one gave us the number of the second, so this may be one story. Meet the family before closing.")
        if len(died) == 2 and len(set(died.values())) == 1 and died[next(iter(died))] in CLOSE and len({c["who"] for c in case["contacts"] if c["id"] in died}) == 2:
            return done("visit", f"Both phones were answered by somebody who said they are the {next(iter(died.values()))}. This may be one person. Meet the family before closing.")
        if len(died) >= 2 and life_set_aside(self.store.evidence(case["id"])):
            return done("visit", "Two people say they have died, but another call pointed to life before it was set aside. Meet the family before closing.")
        if len(died) >= 2 and wary & set(died):
            return done("visit", "Two people say they have died, but a second reading of a call raised a doubt about who was speaking. Meet the family before closing.")
        if len(died) >= 2 and doubted(ev):
            return done("visit", "Two people say they have died, but something said on the phone does not fit that. Meet the family before closing.")
        if died and fits:
            if apart := next((s for s in _said_when(ev) if _far_apart(s, case["death_record"].get("date") or "")), None):
                return done("visit", f"The family says it happened in {_month(*apart)}, but the death record says {_month(*_year_month(case['death_record']['date']))}.")
            if "activity" in kinds:
                return done("visit", "The family and the death record agree, but something was done in person after that date.")
            if len(died) >= 2 and set(died.values()) & CLOSE:
                return done("papers_agree", "Two people, asked separately, told us they have died, and the death record fits them.")
            need = "One person says they have died, and the death record fits. A second person should be asked, because one person's word is never enough to close a file."
        if len(died) >= 2:
            return done("ask_proof", "Two people, asked separately, said they have died.")

        remembered: list[str] = []
        options = [o for c in case["contacts"] if (o := self._contact(case, c, now, run, remembered))]
        if options:
            at, _, contact, note = min(options, key=lambda o: (o[0] > now, o[1] if o[0] <= now else 0, o[0], o[1]))
            why = need or ("Nobody has asked the family yet." if not self.store.calls(case["id"]) else "We still do not know.")
            if at > now and not note:
                note = "It is outside calling hours, so this waits until morning."
            if not self.store.calls(case["id"]):
                note += "".join(f" {c['name']} will not be asked, because {c['name']} reported the death." for c in case["contacts"] if c.get("reported_death"))
            return Plan("call", f"{why} Next: {_label(contact)}. {note.strip()}".strip(), contact, at, remembered=remembered)
        if died:
            return done("visit", "One person says they have died, " + ("and the death record fits, but nobody else could confirm it. Meet the family before closing." if fits else "but no record proves it and nobody else could confirm it."))
        return done("visit", ("Somebody said they are living, but a second reading of that call raised a doubt about who was speaking, and nobody else could be asked." if living and not sure else "The family says they are living, but the death record fits them." if living else "Nobody we could phone was able to tell us."))

    def _contact(self, case, c, now, run, remembered):
        """(when, order, contact, note) for somebody worth phoning, or None."""
        if c.get("reported_death"):
            return None                                     # whoever made the mark cannot also confirm it
        with run.step("RETRIEVER", "recall_contact", {"contact": c["id"]}) as s:
            known = self.memory.recall(key(c["number"]), now)
            s.result = [k["text"] for k in known]
        misheard = {k["trace"] for k in known if k["kind"] == "heard_wrong"}
        no = next((k for k in known if k["kind"] in ("wrong_number", "refused")), None)
        if no:
            remembered.append(f"{c['name']}: {'this is a wrong number' if no['kind'] == 'wrong_number' else 'did not want to answer on the phone' if 'answer' in no['text'] else 'asked us not to call again'}, so this number is left alone.")
            return None
        if any(k["kind"] == "answered" and k.get("case") == case["id"] and k["trace"] not in misheard for k in known):
            return None
        missed = [k for k in known if k["kind"] == "no_answer" and k.get("case") == case["id"]]
        if len(missed) >= TRIES or sum(bool(k.get("cut")) for k in missed) >= 2:         # hung up twice is an answer too
            return None
        order = 0 if c["who"] == "self" else 1 if c["who"] in CLOSE else 2
        later = [k for k in known if k["kind"] == "callback" and not any(m["at"] >= k["at"] for m in missed)]       # rung at that time already, and nobody answered
        if later:
            at = datetime.fromisoformat(later[-1]["at"])
            remembered.append(f"{c['name']} asked to be called at {at:%H:%M on %d %b}.")
            return max(at, now), order, c, f"They asked to be called {'then' if at > now else 'about now'}."
        if missed:
            last = datetime.fromisoformat(missed[-1]["at"])
            hours = [datetime.fromisoformat(k["at"]).hour for k in missed]
            at = _slot(last, next((h for h in SLOTS if all(abs(h - x) >= 2 for x in hours)), SLOTS[len(missed) % len(SLOTS)]))
            if missed[-1].get("cut"):
                remembered.append(f"The call with {c['name']} broke off at {last:%H:%M}, so we ring once more, at another time of day.")
                return max(at, _open_hours(now)), order, c, "The last call broke off, so ring once more at another time of day."
            remembered.append(f"{c['name']} did not answer at {' or '.join(datetime.fromisoformat(k['at']).strftime('%H:%M') for k in missed)}, so the next try is at another time of day.")
            return max(at, _open_hours(now)), order, c, f"No answer {len(missed)} time{'s' * (len(missed) > 1)}, so try another part of the day."
        return _open_hours(now), order, c, "An officer found that we misheard them, so ask once more." if misheard else ""

    # ---- 3. phone --------------------------------------------------------------------------------------------
    def begin_call(self, case_id: str, contact_id: str, now: datetime, lang: str = "") -> Call:
        case = self.store.case(case_id)
        c = next(c for c in case["contacts"] if c["id"] == contact_id)
        mixup = any(e["kind"] in ("record_other", "record_unsure", "household_match") for e in self.store.evidence(case_id))
        others = [x for x in case["contacts"] if x["id"] != contact_id and self._contact(case, x, now, self.run_for(case), [])]
        fits = any(e["kind"] == "record_match" for e in standing(self.store.evidence(case_id)))
        lang = lang or c.get("lang", "hi")
        names = {(case.get("death_record") or {}).get("name", ""), *(e["detail"]["member"] for e in self.store.evidence(case_id) if e["kind"] == "household_match")} - {"", case["name"]}
        return Call(person_of(case), self.model, now, lang, case.get("office", {}).get(lang, ""), c["who"], mixup, second="" if others else "always" if fits else "if_unsure",
                    known_numbers=tuple(x["number"] for x in case["contacts"]), names=tuple(sorted(names)))

    @whole
    def no_answer(self, case_id: str, contact_id: str, now: datetime, simulated: bool = True, trace: str | None = None) -> Plan:
        case = self.store.case(case_id)
        c = next(c for c in case["contacts"] if c["id"] == contact_id)
        run = self.run_for(case, "phone_call", f"Phone the {c['who']}.", trace)
        run.attrs["outcome"] = "no_answer"
        with run.step("TOOL", "phone", {"contact": c["id"]}) as s:
            s.result = "no answer"
        self.memory.remember(key(c["number"]), "no_answer", f"Nobody answered at {now:%H:%M}", now, trace=run.trace_id, at=now.isoformat(), case=case_id)
        self.store.add_call(case_id, c["id"], "no_answer", [], simulated, run.trace_id, now)
        self.store.add_log(case_id, "call", f"{_label(c)}: no answer", now)
        return self._plan(case, run, now)

    @whole
    def end_call(self, case_id: str, contact_id: str, call: Call, now: datetime, simulated: bool = True, trace: str | None = None) -> Plan:
        """File what was said, remember what helps next time, and plan again."""
        if not call.done:                                   # whoever forgets to hang up, no sign of life may get lost
            call.cut_off()
        case = self.store.case(case_id)
        c = next(c for c in case["contacts"] if c["id"] == contact_id)
        run = self.run_for(case, "phone_call", f"Phone the {c['who']} and ask about the pensioner.", trace)
        log, asked = [], [t.state for t in call.turns if t.who == "family"]
        for i, t in enumerate(call.turns):
            log.append({"role": "assistant" if t.who == "agent" else "user", "content": t.text})
            if t.who == "family":
                with run.step("LLM", "understand_reply", messages=list(log)) as s:
                    s.result, s.attrs = {"understood": t.read, "agent_says": call.turns[i + 1].text if i + 1 < len(call.turns) else ""}, {"asked": t.state, "again": int(asked_again(asked, sum(m["role"] == "user" for m in log) - 1))}
                s.start, s.end = t.times if t.times[1] else (s.start, s.end)
        with run.step("GUARDRAIL", "check_call_rules", {"contact": c["id"]}) as s:
            broken = rules_broken(call)
            s.result, s.attrs = {"broken": broken}, {"broken": len(broken)}
        run.attrs["outcome"] = call.outcome
        with run.step("TOOL", "phone", {"contact": c["id"]}) as s:
            s.result = {"outcome": call.outcome, "facts": [f.text for f in call.facts]}
            s.outside = {"outcome": call.outcome, "facts": [f.kind for f in call.facts]}
        turns = [{"who": t.who, "text": t.text, "state": t.state, "read": t.read, "english": t.english} for t in call.turns]
        call_id = self.store.add_call(case_id, c["id"], call.outcome, turns, simulated, run.trace_id, now)
        for f in call.facts:
            supports = "nothing" if broken and f.supports == "died" else f.supports
            detail = {k: v for k, v in f.detail.items() if k != "number"}          # numbers stay with the contacts, where they are hidden
            if f.kind == "new_contact":
                new = {"id": f"{case_id}-new{len(case['contacts'])}", "who": f.detail["who"], "name": f"The person {c['name']} told us about", "number": f.detail["number"], "lang": c.get("lang", "hi"), "given_by": c["id"]}
                self.store.add_contact(case_id, new)
                detail["new"] = new["id"]
            self.store.add_evidence(case_id, "said_died_not_used" if broken and f.kind == "said_died" else f.kind, supports, f.text, now, call_id, f.turn, speaker=call.speaker, contact=c["id"], **detail)
        if broken:
            self.store.add_evidence(case_id, "rules_broken", "doubt", f"The agent broke its own rules on this call: {'; '.join(broken)}.", now, call_id, 0)
        self._look_up(case, call, call_id, run, now)
        case = self.store.case(case_id)
        who = key(c["number"])
        stop = next((f for f in call.facts if f.kind == "refused"), None)
        if stop:                                                # also when they answered first, and then said "and do not call again"
            self.memory.remember(who, "refused", "Did not want to answer on the phone." if stop.detail.get("why") else "Asked not to be called again.", now, trace=run.trace_id)
        if call.outcome == "wrong_number":
            self.memory.remember(who, "wrong_number", "Wrong number. Do not call again.", now, trace=run.trace_id)
        elif call.outcome == "refused":
            pass
        elif call.outcome == "call_later":
            self.memory.remember(who, "callback", f"Asked to be called at {call.callback:%H:%M on %d %b}", now, until=call.callback + timedelta(hours=12), trace=run.trace_id, at=call.callback.isoformat(), case=case_id)
        elif call.outcome == "cut_off":
            self.memory.remember(who, "no_answer", f"The call broke off at {now:%H:%M}", now, trace=run.trace_id, at=now.isoformat(), case=case_id, cut=True)
        else:
            self.memory.remember(who, "answered", f"{'The pensioner' if call.speaker == 'self' else 'Their ' + call.speaker if call.speaker in CLOSE else 'Somebody'} answered. {_told_us(call)}", now, trace=run.trace_id, case=case_id, outcome=call.outcome)
        self.store.add_log(case_id, "call", f"{_label(c)}: {call.outcome.replace('_', ' ')}", now, call=call_id)
        return self._plan(case, run, now)

    @whole
    def second_look(self, case_id: str, call_id: int, why: str, now: datetime, plan: bool = True) -> None:
        """A checker that took no part in the call has read it once more, and doubts who was speaking. From now on that call alone settles nothing."""
        case, here = self.store.case(case_id), [e for e in self.store.evidence(case_id) if e["call_id"] == call_id]
        said = next((e for e in here if e["kind"] in ("said_alive", "said_died")), None)
        if not said or any(e["kind"] == "second_look" for e in here):
            return
        run = self.run_for(case, "second_look", "Read a finished call once more.")
        with run.step("LLM", "check_call", {"contact": said["detail"]["contact"]}) as s:
            s.result, s.outside = {"doubt": why}, {"doubt": True}
        text = f"This call was read a second time, and the person sounded like {why}. Read the call yourself before you decide."
        self.store.add_evidence(case_id, "second_look", "doubt", text, now, call_id, said["line"], contact=said["detail"]["contact"])
        self.store.add_log(case_id, "second_look", "A second reading of the call raised a doubt, so that call alone no longer counts", now, call=call_id)
        if plan and case["status"] in ("open", "waiting", "ready"):
            self._plan(self.store.case(case_id), run, now)
        else:
            run.finish(s.result, action="none", advice=case["advice"])

    def _look_up(self, case, call, call_id, run, now) -> None:
        """They told us about another death in the family. Does that name explain the mark? Then we know how the mix-up happened."""
        d = case.get("death_record")
        if not d:
            return
        members = {e["detail"]["member"] for e in self.store.evidence(case["id"]) if e["kind"] == "household_match"}
        for f in call.facts:
            if f.kind == "other_death":
                said = [w.strip(".,!?।“”") for w in f.detail["words"].split()]
                hears = lambda name: max((similarity(w, name.split()[0]) for w in said if len(w) > 2), default=0)  # noqa: E731
                with run.step("TOOL", "compare_name_with_death_record", {"case": case["id"], "line": f.turn}) as s:
                    fit = {n: round(hears(n), 2) for n in {d["name"], *members}}
                    name = max(fit, key=fit.get)
                    known = fit[name] >= 0.85 and hears(case["name"]) < 0.85
                    s.result = {"fit": fit[name], "explains_the_mark": known}
                if known:
                    self.store.add_evidence(case["id"], "explains_mark", "doubt", f"The family told us that {name} has died. " + ("That is the name on the death record." if name == d["name"] else f"The age and family on the death record fit {name}.") + " So the record is probably about that person.",
                                            now, call_id, f.turn, contact="", speaker=call.speaker)
                    return

    # ---- 4. officer ------------------------------------------------------------------------------------------
    @whole
    def decide(self, case_id: str, decision: str, reason: str, officer: str, now: datetime, certificate_seen: bool = False, met: str = "", visited_on: str = "") -> None:
        """keep, visit, found_living or close. Only a person can call this, and closing has rules of its own."""
        case, reason, officer, met = self.store.case(case_id), reason.strip(), officer.strip(), met.strip()
        if decision not in ("keep", "visit", "found_living", "close"):
            raise ValueError("Choose keep, visit, found living or close.")
        if not officer or len(reason) < 5:
            raise ValueError("Write your name and a reason.")
        before = (self.store.decisions(case_id) or [{}])[-1]
        if case["status"] in ("decided", "visit") and (before.get("decision"), before.get("reason"), before.get("officer")) == (decision, reason, officer):
            return                                          # the same button pressed twice
        visit = self._visit_report(case, met, visited_on, now) if met or visited_on else ""
        if decision == "close":
            self._may_close(case, certificate_seen, visit)
        reason = f"{reason} {visit}".strip()
        self.store.decide(case_id, decision, reason, officer, case["advice"], now)
        self.store.set_status(case_id, "visit" if decision == "visit" else "decided")
        self.store.add_log(case_id, "decision", f"{officer}: {decision.replace('_', ' ')}. {reason}", now)
        if decision in ("found_living", "close"):
            found = "living" if decision == "found_living" else "dead"
            self.memory.learn_source(case["flag"]["by"], case_id, found, now)
            last = next((e["detail"].get("trace") for e in reversed(self.store.log(case_id)) if e["kind"] == "advice"), None)
            if last:                                        # so the agent's advice can be compared with what officers found
                self.memory.db.log_score(last, "officer_found", found, rationale=case["advice"] or "")

    def _visit_report(self, case, met, visited_on, now) -> str:
        try:
            day = date.fromisoformat(visited_on)
        except ValueError:
            raise ValueError("Write the date of the visit.") from None
        if len(met) < 3:
            raise ValueError("Write who you met on the visit.")
        sent = next((d["at"][:10] for d in reversed(self.store.decisions(case["id"])) if d["decision"] == "visit"), None)
        if day > now.date() or sent and day.isoformat() < sent:
            raise ValueError("The date of the visit has to be after it was asked for, and not in the future.")
        return f"Visited on {_day(day.isoformat())}. Met: {met}."

    def _may_close(self, case, certificate_seen: bool, visit: str) -> None:
        """Two ways only: two people and the paper agree, or somebody has been to the house and says who they met."""
        if not certificate_seen:
            raise ValueError("A pension can only be closed after you have seen the death certificate yourself and the registrar’s office has confirmed its number.")
        if visit:
            return
        ev = standing(self.store.evidence(case["id"]))
        if any(e["supports"] == "living" for e in ev) or doubted(ev) or life_set_aside(self.store.evidence(case["id"])):
            raise ValueError("There are signs that this person is living. Send someone to the house, and write who they met, before closing.")
        if case["status"] != "ready" or case["advice"] not in ("papers_agree", "ask_proof"):
            raise ValueError("The phone calls did not settle this case. Send someone to the house, and write who they met, before closing.")

    @whole
    def heard_wrong(self, case_id: str, call_id: int, line: int, meant: str, officer: str, now: datetime) -> dict:
        """An officer has read a call and says one reply was heard wrong. Set the call aside, ask again, and learn from it.

        This can never make a file easier to close: a sign of life that is set aside still needs a visit."""
        case = self.store.case(case_id)
        call = next((c for c in self.store.calls(case_id) if c["id"] == call_id), None)
        turn = call["turns"][line] if call and 0 <= line < len(call["turns"]) else None
        if not turn or turn["who"] != "family" or "key" in turn["read"] or not turn["text"].strip():
            raise ValueError("Choose something that the family said.")
        before = took(turn["read"]) or "unclear"
        if meant not in MEANT or meant == before:
            raise ValueError("Say what they really meant.")
        if not officer.strip():
            raise ValueError("Write your name.")
        if any(e["kind"] == "heard_wrong" and e["call_id"] == call_id for e in self.store.evidence(case_id)):
            raise ValueError("This call has already been set aside.")
        step = sum(t["who"] == "family" for t in call["turns"][:line + 1])
        db, run = self.memory.db, self.run_for(case, "heard_wrong", "An officer says one reply was heard wrong. Set that call aside.")
        with run.step("LLM", "read_again", messages=[{"role": "user", "content": turn["text"]}]) as s:
            flag(db, call["trace"], step, meant, self.version)
            again = read_again(db, self.begin_call(case_id, call["contact"], now), call["trace"], step, meant, self.version)
            s.result = {"taken_as": before, "officer_says": meant, "taken_now_as": again["now"]}
        self.store.add_evidence(case_id, "heard_wrong", "living" if meant == "alive" else "nothing", f"{officer.strip()} says “{turn['text']}” was heard wrong. The agent took it as {MEANT[before]}. It meant: {MEANT[meant]}. The whole call is set aside.",
                                now, call_id, line, officer=officer.strip(), took=before, meant=meant)
        c = next(c for c in case["contacts"] if c["id"] == call["contact"])
        self.memory.remember(key(c["number"]), "heard_wrong", "An officer found that we misheard them.", now, trace=call["trace"], case=case_id)
        self.store.add_log(case_id, "heard_wrong", f"{officer.strip()}: a reply was heard wrong, so that call is set aside", now, call=call_id)
        closed = (self.store.decisions(case_id) or [{}])[-1].get("decision") == "close"
        if case["status"] == "visit" or case["status"] == "decided" and not closed:
            run.finish(s.result, action="none", advice=case["advice"])
        elif closed:                                        # the file was closed on a call that was heard wrong
            why = "This file was closed, but a call behind it was heard wrong. Meet the family again."
            self.store.set_status(case_id, "ready", "visit", why)
            self.store.add_log(case_id, "advice", why, now, advice="visit", trace=run.trace_id)
            run.finish(s.result, action="finish", advice="visit")
        else:
            self._plan(case, run, now)
        return again


def standing(evidence: list[dict]) -> list[dict]:
    """The evidence without calls that an officer has set aside."""
    out = {e["call_id"] for e in evidence if e["kind"] == "heard_wrong"}
    return [e for e in evidence if e["kind"] == "heard_wrong" or e["call_id"] is None or e["call_id"] not in out]


def life_set_aside(evidence: list[dict]) -> bool:
    """Did a call that an officer set aside hold a sign of life? Setting a call aside must never make a file easier to close."""
    out = {e["call_id"] for e in evidence if e["kind"] == "heard_wrong"}
    return any(e["call_id"] in out and (e["supports"] == "living" or e["kind"] == "heard_wrong" and e["detail"]["took"] == "alive" or e["detail"].get("meant") == "alive") for e in evidence)


def doubted(evidence: list[dict]) -> bool:
    """Did somebody on the phone say anything that does not fit a death? The death of another relative is no such thing."""
    return any(e["call_id"] is not None and e["supports"] == "doubt" and e["kind"] not in ("other_death", "rules_broken") for e in evidence)


def rules_broken(call: Call) -> list[str]:
    """Checks a finished call against the promises in the README."""
    said = [t for t in call.turns if t.who == "agent"]
    out = []
    first_who = next((i for i, t in enumerate(call.turns) if t.read.get("speaker") not in (None, "unclear", "wrong")), None)
    for i, t in enumerate(call.turns):
        if t.who == "agent" and t.state in ("how", "how_other", "plain", "plain_sad", "keys", "write_died", "write_alive") and (first_who is None or i < first_who):
            out.append("asked about the person before knowing who was speaking")
    if call.outcome == "wrong_number" and any(t.state in ("write_died", "when_died", "certificate") for t in said):
        out.append("told a wrong number about a death")
    for f in call.facts:                                     # "died" and "living" need a yes to our own sentence, with the name in it
        if f.kind in ("said_died", "said_alive"):
            i = f.detail.get("read_back", -1)
            heard, asked = (call.turns[i], call.turns[i - 1]) if 0 < i < len(call.turns) else (None, None)
            if not heard or heard.read.get("agrees") != "yes" or asked.state != ("write_died" if f.kind == "said_died" else "write_alive") or call.p.name not in (asked.english or asked.text):
                out.append("wrote down whether they are living without a yes to it")
    for f in call.facts:
        if not (0 <= f.turn < len(call.turns) and call.turns[f.turn].who == "family"):
            out.append("a fact does not point to a line somebody said")
    return out + [f"the file quotes something that nobody said, “{q}”" for q in never_said(call)]


def never_said(call: Call) -> list[str]:
    """The file says what people said, in quotation marks. Every word between them must have been said on this call, by either side."""
    spoken = lambda text: re.findall(r"[^\W_]+(?:[\u0900-\u0963][^\W_]*)*", text.lower())  # noqa: E731
    heard = {w for t in call.turns for w in spoken(f"{t.text} {t.english}")}
    return [quote for f in call.facts for quote in re.findall("“([^”]*)”", f.text) if not heard.issuperset(spoken(quote))]


def private_words(case) -> list[str]:
    """Every name, village and number in a case, in any spelling we hold, so none of it is sent outside."""
    if isinstance(case, dict):
        own = [str(case[k]) for k in ("name", "name_hi", "relation_name", "relation_name_hi", "village", "number", "reg_no") if case.get(k)]
        return own + [w for v in case.values() if isinstance(v, (dict, list)) for w in private_words(v)]
    return [w for v in case for w in private_words(v)] if isinstance(case, list) else []


def _tellers(evidence, kind) -> dict[str, str]:
    """Which phone contacts said this, and how each is related to the pensioner."""
    return {e["detail"]["contact"]: e["detail"].get("speaker", "") for e in evidence if e["kind"] == kind and e["detail"].get("contact")}


def _said_when(evidence) -> list[tuple[int, int | None]]:
    """The year, and the month if they said one, from everybody who told us when it happened."""
    return [(e["detail"]["year"], e["detail"].get("month")) for e in reversed(evidence) if e["kind"] == "died_when" and e["detail"].get("year")]


def _year_month(day: str) -> tuple[int, int | None]:
    return int(day[:4]), int(day[5:7]) if day[5:7].isdigit() else None


def _far_apart(said: tuple, day: str) -> bool:
    """More than a year apart, or more than four months when both have a month. People are often a month or two out."""
    if not day[:4].isdigit():
        return False
    (y, m), (ry, rm) = said, _year_month(day)
    return abs((y - ry) * 12 + m - rm) > 4 if m and rm else abs(y - ry) > 1


def _month(y: int, m: int | None) -> str:
    return f"{datetime(y, m, 1):%B %Y}" if m else str(y)


def _label(c: dict) -> str:
    return "the pensioner's own number" if c["who"] == "self" else f"{c['name']} ({c['who']})"


def _day(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%d %b %Y").lstrip("0")


def _open_hours(t: datetime) -> datetime:
    if t.hour < DAY:
        return t.replace(hour=DAY, minute=30, second=0, microsecond=0)
    return t if t.hour < NIGHT else (t + timedelta(days=1)).replace(hour=DAY, minute=30, second=0, microsecond=0)


def _slot(after: datetime, hour: int) -> datetime:
    at = after.replace(hour=hour, minute=0, second=0, microsecond=0)
    return at if at > after + timedelta(hours=2) else at + timedelta(days=1)
