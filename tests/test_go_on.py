"""The program is stopped at the worst moment. Nothing may be lost, and nothing may happen twice."""

import json
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi import HTTPException

from stillhere import memory, reader
from stillhere.app import Desk
from stillhere.call import Call, Person
from stillhere.carry_on import Outbox, freeze, thaw
from stillhere.store import Store

ROOT = Path(__file__).resolve().parents[1]
DEMO = json.loads((ROOT / "data/demo_cases.json").read_text(encoding="utf-8"))
CALLS = [json.loads(line) for line in (ROOT / "data/blind_calls.jsonl").read_text(encoding="utf-8").splitlines()]
NOW = datetime(2026, 12, 28, 10, 30)
MODEL = reader.WordsOnly()


@pytest.fixture(autouse=True)
def daytime(monkeypatch):
    """The agent phones nobody at night, and the tests must give the same result at any hour."""
    began = datetime.now()
    monkeypatch.setattr(Desk, "now", lambda self: (NOW + (datetime.now() - began) + self.offset).replace(microsecond=0))


def facts(call):
    return [(f.kind, f.supports, f.text, f.turn, f.detail) for f in call.facts], [(t.who, t.text, t.state, t.read, t.english) for t in call.turns], call.outcome, call.callback, call.speaker


@pytest.mark.parametrize("part", range(8))
def test_a_call_written_down_after_every_sentence_goes_on_as_if_nothing_had_happened(part):
    """384 calls that were really held, each played twice: once in one go, and once with a stop after every single sentence."""
    for row in CALLS[part::8]:
        who = Person("Kamla Devi", "husband", "Ram Prasad", 1946, "कमला देवी", "F", "Rampur Kalan")
        again = dict(expecting="son", suspect_mixup=True, second="if_unsure", known_numbers=("0000012345",), names=("Vimla Devi",))
        whole, stopped = Call(who, MODEL, NOW, "hi", "", **again), Call(who, MODEL, NOW, "hi", "", **again)
        for said, text in row["call"]:
            if said != "agent" and not whole.done:
                whole.reply(text)
                stopped = thaw(freeze(stopped), MODEL)
                stopped.reply(text)
        assert facts(thaw(freeze(stopped), MODEL)) == facts(whole), row["id"]


def desk(path, db):
    return Desk(Store(str(path)), db, MODEL, DEMO)


def test_the_call_goes_on_at_the_same_sentence(tmp_path):
    db = memory.InProcess()
    d = desk(tmp_path / "c.db", db)
    d.agent.check_records("101", d.now())
    sid, _ = d.open_call("101")
    d.reply(sid, "I am her daughter-in-law")
    before = d.view(sid)

    d = desk(tmp_path / "c.db", db)                             # the old one is simply gone
    assert d.view(sid) == before
    d.reply(sid, "Yes, she is living, she is at home")
    assert d.full("101")["live"] == sid or d.store.calls("101")


def test_what_they_said_while_we_were_stopped_in_the_middle_of_understanding_it(tmp_path, monkeypatch):
    db = memory.InProcess()
    d = desk(tmp_path / "c.db", db)
    d.agent.check_records("101", d.now())
    sid, s = d.open_call("101")

    def power_cut(_text):
        raise KeyboardInterrupt
    monkeypatch.setattr(s["call"], "reply", power_cut)
    with pytest.raises(KeyboardInterrupt):
        d.reply(sid, "I am her daughter-in-law")
    d = desk(tmp_path / "c.db", db)
    assert [t["text"] for t in d.view(sid)["turns"] if t["who"] == "family"] == ["I am her daughter-in-law"]


def test_a_page_that_sends_its_reply_again_is_heard_once(tmp_path):
    d = desk(tmp_path / "c.db", memory.InProcess())
    d.agent.check_records("101", d.now())
    sid, _ = d.open_call("101")
    one = d.reply(sid, "I am her daughter-in-law", seen=1)
    assert d.reply(sid, "I am her daughter-in-law", seen=1) == one
    assert sum(t["who"] == "family" for t in one["turns"]) == 1


class PowerCut(BaseException):
    pass


def snapshot(store):
    return {t: [tuple(r) for r in store.db.execute(f"SELECT * FROM {t}")] for t in ("cases", "evidence", "calls", "log", "decisions", "live", "outbox")}


@pytest.mark.parametrize("at", range(1, 36))
def test_a_stop_at_any_write_leaves_all_of_a_step_or_none_of_it(tmp_path, monkeypatch, at):
    """The power goes at the 1st, 2nd, 3rd ... write to the case file, while the records are checked and a whole call is made."""
    db, path = memory.InProcess(), tmp_path / "c.db"
    d, writes, run = desk(path, db), [0], Store._run

    def cut(self, sql, args=()):
        writes[0] += 1
        if writes[0] == at:
            raise PowerCut
        return run(self, sql, args)

    def work(d):
        for _ in range(3):
            if d.store.case("104")["status"] == "new":
                d.agent.check_records("104", d.now())
            if not d.store.calls("104"):
                sid = next(iter(d.live), None) or d.open_call("104", practice=True)[0]
                while sid in d.live:
                    d.family_speaks(sid)
    monkeypatch.setattr(Store, "_run", cut)
    died = False
    try:
        work(d)
    except PowerCut:
        died = True
        d.store.db.rollback()                                   # what SQLite does with an open transaction at the next start
    monkeypatch.setattr(Store, "_run", run)
    d.store.db.close()
    d = desk(path, db)
    work(d)
    assert died or at > 30

    calm = desk(tmp_path / "calm.db", (quiet := memory.InProcess()))
    work(calm)
    see = lambda s: ([(e["kind"], e["text"]) for e in s.evidence("104")], [[(t["who"], t["state"], t["read"]) for t in c["turns"]] for c in s.calls("104")], s.case("104")["status"], s.live(), s.queued())  # noqa: E731
    assert see(d.store) == see(calm.store)
    assert sorted((m["user_id"], m["attributes"]["kind"]) for m in {m["memory_id"]: m for m in db.rows}.values()) == sorted((m["user_id"], m["attributes"]["kind"]) for m in quiet.rows)


class Flaky(memory.InProcess):
    """A TrajectDB that is away for a while, and that sometimes got the message although we never heard back."""
    away = lost_answer = False

    def ingest_spans(self, spans):
        if self.away:
            raise ConnectionRefusedError
        super().ingest_spans(spans)
        if self.lost_answer:
            raise TimeoutError

    def query(self, sql):
        trace = sql.split("trace_id = '")[1].split("'")[0]
        return {"rows": [{"n": sum(s["trace_id"] == trace for s in self.spans)}]}


def test_nothing_is_lost_while_trajectdb_is_away_and_nothing_is_kept_twice(tmp_path):
    db, store = Flaky(), Store(str(tmp_path / "c.db"))
    box = Outbox(db, store)
    db.away = True
    box.ingest_spans([{"trace_id": "a", "span_id": "1"}])
    box.put_memory({"user_id": "p", "content": "after six", "valid_from_ns": 1})
    assert not db.spans and [r["memory"]["content"] for r in box.recall_memory(user_id="p", as_of_ns=5)] == ["after six"]      # the plan already knows it
    db.away, db.lost_answer = False, True
    box.send()
    assert len(db.spans) == 1 and store.queued()
    db.lost_answer = False
    box = Outbox(db, Store(str(tmp_path / "c.db")))             # started again
    assert len(db.spans) == 1 and len(db.rows) == 1 and not store.queued()


def test_a_message_that_trajectdb_refuses_is_not_hidden():
    class Refuses(memory.InProcess):
        def ingest_spans(self, spans):
            e = RuntimeError("bad span")
            e.status = 400
            raise e
    with pytest.raises(RuntimeError):
        Outbox(Refuses(), Store()).ingest_spans([{"trace_id": "a", "span_id": "1"}])


# ---- the job ----
def job(d, words="Check everyone"):
    j = d.jobs.add(words)["id"]
    d.jobs.settle(j, None)
    return d.jobs.start(j)


def drive(d, stop_at=None, reopen=None, steps=4000):
    """What Omega does, in a few lines, with every step asked for twice. Tests of Omega itself are in experiments/stops.py."""
    rng = random.Random(1)
    for n in range(steps):
        if stop_at and n in stop_at:
            d = reopen()
        o = d.jobs.open()
        if not o["jobs"]:
            return d
        if o["jobs"][0]["all_seen"]:
            d.jobs.hand_over(o["jobs"][0]["job"])
            continue
        if d.live:
            d.jobs.spoke = 0
            d.jobs.tick()
            continue
        c = next((c for c in o["cases"] if c["status"] == "new"), None)
        if c:
            d.jobs.records(c["case"])
            d.jobs.records(c["case"])
            continue
        c = next((c for c in o["cases"] if c["status"] == "open"), None)
        if not c:
            d.jobs.to_the_next_plan()
            continue
        p = d.jobs.next(c["case"])
        if p["step"] == "call":
            d.jobs.ring(c["case"], p["calls"])
            if rng.random() < 0.5:
                d.jobs.ring(c["case"], p["calls"])
    raise AssertionError("The job never came to an end.")


def test_a_job_that_is_stopped_all_the_time_ends_the_same(tmp_path):
    d, db = desk(tmp_path / "a.db", memory.InProcess()), memory.InProcess()
    d.jobs.pace = 0
    job(d)
    calm = drive(d)
    e = desk(tmp_path / "b.db", db)
    job(e)

    def reopen():
        d = desk(tmp_path / "b.db", db)
        d.jobs.pace = 0
        return d
    e.jobs.pace = 0
    e = drive(e, set(range(5, 4000, 7)), reopen)
    see = lambda d: {c["id"]: (c["status"], c["advice"], [(k["contact"], k["outcome"]) for k in d.store.calls(c["id"])]) for c in d.store.cases()}  # noqa: E731
    assert see(e) == see(calm)
    assert e.jobs.view()["job"]["status"] == "done" and any("went on" in m["text"] for m in e.jobs.view()["job"]["moments"])


def test_only_the_last_omega_may_work():
    d = desk(":memory:", memory.InProcess())
    d.jobs.may_work(d.jobs.worker)
    with pytest.raises(HTTPException) as e:
        d.jobs.may_work("an older one")
    assert e.value.status_code == 410


def test_a_ring_that_is_asked_for_again_after_the_call_does_not_ring_again():
    d = desk(":memory:", memory.InProcess())
    d.jobs.records("101")
    calls = d.jobs.next("101")["calls"]
    assert d.jobs.ring("101", calls)["ringing"]
    sid = next(iter(d.live))
    while sid in d.live:
        d.family_speaks(sid)
    assert not d.jobs.ring("101", calls)["ringing"] and len(d.store.calls("101")) == 1


def test_the_computer_never_plays_the_family_of_a_real_person_and_never_moves_their_clock():
    d = desk(":memory:", memory.InProcess())
    real = {k: v for k, v in DEMO["cases"][0].items() if k != "truth"} | {"id": "REAL-1"}
    d.store.add_case(real, d.now())
    d.jobs.records("REAL-1")
    assert not d.jobs.can_be_phoned("REAL-1")
    with pytest.raises(HTTPException):
        d.jobs.ring("REAL-1", 0)
    with pytest.raises(HTTPException):
        d.simulate("REAL-1")
    with pytest.raises(HTTPException):
        d.move_clock(d.now() + timedelta(days=1))
    assert not d.store.calls("REAL-1")


def test_omega_is_given_numbers_only():
    d = desk(":memory:", memory.InProcess())
    job(d)
    d.jobs.records("101")
    seen = json.dumps([d.jobs.open(), d.jobs.next("101"), d.jobs.ring("101", 0)], ensure_ascii=False)
    for c in DEMO["cases"]:
        assert c["name"] not in seen and c["village"] not in seen and all(k["number"] not in seen and k["name"] not in seen for k in c["contacts"])


def test_the_case_file_still_cannot_be_changed(tmp_path):
    d = desk(tmp_path / "c.db", memory.InProcess())
    d.agent.check_records("101", d.now())
    with pytest.raises(sqlite3.IntegrityError):
        d.store.db.execute("DELETE FROM evidence")


def test_the_officer_can_correct_who_is_meant_before_the_start_and_only_then():
    d = Desk(Store(), memory.InProcess(), MODEL, DEMO)
    j = d.jobs.add("Everyone in Rampur Kalan")["id"]
    d.jobs.settle(j, None)
    assert set(d.jobs.one(j)["cases"]) == {"101", "105"}
    d.jobs.people(j, ["101", "106"], False)                     # one taken off, one added, and no phone calls
    now = d.jobs.one(j)
    assert set(now["cases"]) == {"101", "106"} and set(now["read"]) == {"101", "105"} and set(now["changed"]) == {"105", "106"}
    assert not now["task"]["calls"] and "2 of 9 people: your own choice" in now["sentence"] and "phone nobody" in now["sentence"]
    d.jobs.start(j)
    with pytest.raises(HTTPException):
        d.jobs.people(j, ["102"], True)


def test_a_job_without_people_cannot_start():
    d = Desk(Store(), memory.InProcess(), MODEL, DEMO)
    j = d.jobs.add("Everyone in Khedi")["id"]
    d.jobs.settle(j, None)
    d.jobs.people(j, [], True)
    assert d.jobs.start(j)["status"] == "ready"
