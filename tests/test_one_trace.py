"""One job is one trace in Future AGI, also when the program was stopped in the middle. And nothing private is in it."""

import json
from datetime import datetime, timedelta

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from test_go_on import DEMO, NOW, desk, drive

from stillhere import memory, record
from stillhere.agent import private_words
from stillhere.app import Desk


@pytest.fixture(autouse=True)
def daytime(monkeypatch):
    began = datetime.now()
    monkeypatch.setattr(Desk, "now", lambda self: (NOW + (datetime.now() - began) + self.offset).replace(microsecond=0))


@pytest.fixture
def sent():
    seen = InMemorySpanExporter()
    record.start_future_agi(seen)
    yield seen.get_finished_spans
    record.stop_future_agi()


def start(d, words):
    d.jobs.pace = 0
    j = d.jobs.add(words)["id"]
    d.jobs.settle(j, None)
    return d.jobs.start(j)


def text(spans):
    return json.dumps([dict(s.attributes) for s in spans], ensure_ascii=False, default=str).lower()


def test_a_job_that_was_stopped_three_times_is_one_trace(tmp_path, sent):
    db = memory.InProcess()
    start(d := desk(tmp_path / "a.db", db), "Everyone in Rampur Kalan and Khedi, in the evening")

    def reopen():
        d = desk(tmp_path / "a.db", db)
        d.jobs.pace = 0
        return d
    drive(d, {6, 11, 17}, reopen)
    spans = sent()
    ids, tops = {s.context.span_id for s in spans}, [s for s in spans if s.parent is None]
    assert len({s.context.trace_id for s in spans}) == 1 and len(ids) == len(spans)
    assert [s.name for s in tops] == ["one_job"] and tops[0].attributes["stillhere.stops"] == 3 and tops[0].attributes["stillhere.people"] == 3
    assert all(s.parent.span_id in ids for s in spans if s.parent)
    names = [s.name for s in spans]
    assert names.count("one_person") == 3 and names.count("stopped_and_went_on") == 3 and {"read_the_job", "wait_for_the_officer", "check_records", "phone_call"} <= set(names)
    for s in spans:                                                 # a call hangs on the person it is about
        if s.name in ("check_records", "phone_call"):
            person = next(p for p in spans if p.context.span_id == s.parent.span_id)
            assert person.name == "one_person" and person.attributes["session.id"] == s.attributes["session.id"]


def test_no_name_from_the_list_is_in_the_trace_of_a_job(sent):
    d = desk(":memory:", memory.InProcess())
    start(d, "Kamla Devi and Savitri Devi, and whoever lives in Khedi")
    drive(d)
    assert "[private]" in text(sent())
    for case in DEMO["cases"]:
        for word in private_words({k: v for k, v in case.items() if k != "truth"}):
            assert word.lower() not in text(sent()).replace("still-here", ""), word


def test_with_one_real_person_on_the_desk_no_words_of_the_officer_are_sent(sent):
    d = desk(":memory:", memory.InProcess())
    d.store.add_case({k: v for k, v in DEMO["cases"][0].items() if k != "truth"} | {"id": "REAL-1", "name": "Bholi Mandal"}, d.now())
    start(d, "Everyone in Khedi, my cousin Jagdish asked for it")
    drive(d)
    assert "jagdish" not in text(sent()) and "stay in the office" in text(sent())


def test_a_job_that_was_not_understood_or_put_away_is_sent_whole_too(sent):
    d = desk(":memory:", memory.InProcess())
    for words in ("please start", "Everyone in Khedi"):
        j = d.jobs.add(words)["id"]
        d.jobs.settle(j, None)
        d.jobs.put_away(j)
    spans = sent()
    assert sorted(s.name for s in spans) == ["one_job", "one_job", "read_the_job", "read_the_job"] and len({s.context.trace_id for s in spans}) == 2
    assert {s.attributes["stillhere.status"] for s in spans if s.parent is None} == {"unclear", "put_away"}


def test_without_future_agi_nothing_is_prepared_for_it():
    d = desk(":memory:", memory.InProcess())
    start(d, "Everyone in Khedi")
    seen = d.jobs.open()
    assert seen["jobs"][0]["parent"] is None and seen["cases"][0]["parent"] is None and d.jobs.place("106") is None
    drive(d)
    assert "filed" not in d.jobs.one(1)


def test_omega_is_told_the_same_place_after_a_stop(tmp_path, sent):
    db = memory.InProcess()
    start(d := desk(tmp_path / "a.db", db), "Everyone in Khedi")
    before = d.jobs.open()
    after = desk(tmp_path / "a.db", db).jobs.open()
    assert before["cases"][0]["parent"] == after["cases"][0]["parent"] and len(before["cases"][0]["parent"]["spanId"]) == 16
    assert before["jobs"][0]["parent"]["traceId"] == before["cases"][0]["parent"]["traceId"] and before["jobs"][0]["parent"]["sampled"]


def test_the_checker_hangs_on_the_person_whose_call_it_reads(sent, monkeypatch):
    d = desk(":memory:", memory.InProcess())
    monkeypatch.setattr(d, "reader_address", lambda: "http://127.0.0.1:1")
    start(d, "Kamla Devi")
    d.jobs.records("101")
    d.jobs.ring("101", 0)
    while d.live:
        d.jobs.spoke = 0
        d.jobs.tick()
    now = d.jobs.open()
    if now["look"]:                                                 # the made-up family gave an answer that something hangs on
        assert now["look_parent"] == d.jobs.parent(d.jobs.one(1), "101")
        d.jobs.finished_call(now["look"])
        d.jobs.second_look(now["look"], '{"speaker": "A"}')
        look = next(s for s in sent() if s.name == "second_agent_reads_the_call")
        assert f"{look.parent.span_id:016x}" == now["look_parent"]["spanId"] and look.attributes["stillhere.doubt"] is False
    assert d.jobs.open()["look_parent"] is None


def test_no_setting_makes_omega_send_what_people_said(monkeypatch):
    from stillhere.app import omega_env
    monkeypatch.setenv("OMEGA_FI_CAPTURE_CONTENT", "true")
    assert omega_env("w")["OMEGA_FI_CAPTURE_CONTENT"] == "off"
