"""An officer says a reply was heard wrong. Each test runs on the stand-in memory and on the real TrajectDB, if installed."""

import json
import os
from datetime import datetime
from pathlib import Path

import pytest

from stillhere import memory, reader, review
from stillhere.agent import VERSION
from stillhere.app import Desk
from stillhere.store import Store

DEMO = json.loads((Path(__file__).resolve().parents[1] / "data/demo_cases.json").read_text(encoding="utf-8"))
LOST = "वो ज़िंदा हैं"                       # “वो ज़िंदा नहीं हैं” (she is not alive), after a bad line lost the word “not”


def make(db, history=()):
    d = Desk(Store(), db, reader.WordsOnly(), {"cases": DEMO["cases"], "history": list(history)})
    d.offset = datetime(2026, 12, 23, 11) - datetime.now()
    return d


@pytest.fixture
def trajectdb(tmp_path):
    if not memory.program():
        pytest.skip("TrajectDB is not installed")
    db, proc = memory.start(tmp_path / "data", 14618 + os.getpid() % 50 * 20)          # two test runs side by side must not meet
    yield db
    proc.kill()
    proc.wait()


@pytest.fixture(params=["stand-in", "TrajectDB"])
def d(request):
    return make(memory.InProcess() if request.param == "stand-in" else request.getfixturevalue("trajectdb"))


def phone(d, case, *replies):
    if d.case(case)["status"] == "new":
        d.agent.check_records(case, d.now())
    sid, s = d.open_call(case, practice=True)
    for r in replies:
        s["call"].reply(r)
    assert s["call"].done, s["call"].turns[-1].text
    d.finish(sid)
    return d.store.calls(case)[-1]


def line(call, text):
    return next(i for i, t in enumerate(call["turns"]) if t["text"] == text)


ALIVE = ("मैं उनकी बेटी हूँ", LOST, "नहीं", "कल सुबह", "हाँ")
DIED = ("I am her daughter", "She passed away", "Yes", "November 2026", "Yes")


def said_died(d, case="104"):
    """The next person on the list says he has died. Each one says who they are."""
    d.case(case)["status"] == "new" and d.agent.check_records(case, d.now())
    return phone(d, case, f"I am his {d.full(case)['plan']['contact']['who']}", *DIED[1:])


def test_the_family_is_asked_again(d):
    call = phone(d, "104", *ALIVE)
    assert any(e["kind"] == "said_alive" for e in d.store.evidence("104"))
    asked = call["contact"]
    seen = d.agent.heard_wrong("104", call["id"], line(call, LOST), "died", "Asha", d.now())
    assert seen["reply"] == LOST and seen["now"] == "alive" and not seen["ok"]          # this version still cannot hear it, and says so
    full = d.full("104")
    assert all(e["set_aside"] for e in full["evidence"] if e["call_id"] == call["id"] and e["kind"] != "heard_wrong")
    assert full["status"] in ("open", "waiting") and full["plan"]["contact"]["id"] == asked and "misheard" in full["plan"]["why"]


def test_a_set_aside_sign_of_life_still_needs_a_visit(d):
    """Otherwise "it was heard wrong" would be a way to close the file of a living person."""
    call = phone(d, "104", *ALIVE)
    d.agent.heard_wrong("104", call["id"], line(call, LOST), "died", "Asha", d.now())
    with pytest.raises(ValueError):
        d.agent.decide("104", "close", "The certificate is fine", "Asha", d.now(), True)
    while d.full("104")["plan"]:
        said_died(d)
    assert d.case("104")["advice"] == "visit"
    with pytest.raises(ValueError, match="signs that this person is living"):
        d.agent.decide("104", "close", "The certificate is fine", "Asha", d.now(), True)


def test_old_advice_cannot_close_a_file_after_a_call_is_set_aside(d):
    while not d.case("104")["advice"]:
        call = said_died(d)
    assert d.case("104")["advice"] == "papers_agree"
    d.agent.heard_wrong("104", call["id"], line(call, "Yes"), "unclear", "Asha", d.now())
    with pytest.raises(ValueError, match="did not settle"):
        d.agent.decide("104", "close", "The certificate is fine", "Asha", d.now(), True)


def test_a_closed_file_comes_back_if_a_call_behind_it_was_misheard(d):
    while not d.case("104")["advice"]:
        call = said_died(d)
    d.agent.decide("104", "close", "The certificate is theirs", "Asha", d.now(), True)
    d.agent.heard_wrong("104", call["id"], line(call, "Yes"), "alive", "Ravi", d.now())
    c = d.case("104")
    assert (c["status"], c["advice"]) == ("ready", "visit") and len(d.store.decisions("104")) == 1


@pytest.mark.parametrize("change", [{"meant": "alive"}, {"meant": "dead"}, {"line": 0}, {"line": 99}, {"call_id": 99}, {"officer": " "}])
def test_a_correction_must_make_sense(change):
    d = make(memory.InProcess())
    call = phone(d, "104", *ALIVE)
    with pytest.raises(ValueError):
        d.agent.heard_wrong(**{"case_id": "104", "call_id": call["id"], "line": line(call, LOST), "meant": "died", "officer": "Asha", "now": d.now()} | change)
    assert not any(e["kind"] == "heard_wrong" for e in d.store.evidence("104"))


def test_a_number_that_asked_for_no_calls_is_still_never_rung(d):
    call = phone(d, "104", "मैं उनकी बेटी हूँ", LOST, "Stop calling me")
    assert call["outcome"] == "refused"
    d.agent.heard_wrong("104", call["id"], line(call, LOST), "died", "Asha", d.now())
    plan = d.full("104")["plan"]
    assert not plan or plan["contact"]["id"] != call["contact"]


def test_versions_are_compared_in_trajectdb(trajectdb, monkeypatch):
    d = make(trajectdb)
    call = phone(d, "104", *ALIVE)
    d.agent.heard_wrong("104", call["id"], line(call, LOST), "died", "Asha", d.now())
    old = d.record()["wrong"]
    assert len(old) == 1 and old[0]["versions"][f"version {VERSION}"]["ok"] is False and old[0]["reply"] == LOST
    # A later version that has learned not to trust this sentence on its own.
    d.agent.version, words = "next", reader.words
    monkeypatch.setattr(reader, "words", lambda text, *a: "none" if LOST in text else words(text, *a))
    assert [r["ok"] for r in d.read_all_again()] == [True]
    assert {k: v["ok"] for k, v in d.record()["wrong"][0]["versions"].items()} == {f"version {VERSION}": False, "version next": True}
    assert trajectdb.query("SELECT COUNT(*) AS n FROM spans WHERE name = 'read_again' AND attributes.version = 'next'")["rows"][0]["n"] == 1


def test_the_record_page_counts_what_happened(trajectdb):
    d = make(trajectdb, [["Worker 7", "91", "living"], ["Worker 7", "92", "dead"]])
    call = phone(d, "104", ALIVE[0], "हाँ जी सुनाई दे रहा है", *ALIVE[1:])               # one reply that says nothing, so it asks again
    d.agent.no_answer("106", d.agent.check_records("106", d.now()).contact["id"], d.now())
    r = d.record()
    assert {x["outcome"]: x["calls"] for x in r["calls"]} == {"said_alive": 1, "no_answer": 1}
    assert r["replies"] == {"replies": 6, "asked_again": 1} and call["outcome"] == "said_alive" and r["rules"] == {"calls": 1, "broken": 0}
    assert {"source": "Worker 7", "living": 1, "dead": 1} in r["sources"]
    runs = review.steps(trajectdb, "104")
    assert [x["name"] for x in runs] == ["check_records", "phone_call"] and runs[0]["steps"][0]["name"] == "check_proof"
    assert "death certificate" in runs[0]["steps"][0]["result"] and all(s["result"] for x in runs for s in x["steps"])
    assert review.steps(trajectdb, "x' OR '1'='1") == []


def test_what_officers_find_is_kept_beside_the_advice(trajectdb):
    d = make(trajectdb)
    phone(d, "101", "मैं उनकी बहू हूँ", "वो तो ठीक हैं, खेत पर गई हैं", "नहीं", "कल सुबह", "हाँ")
    d.agent.decide("101", "found_living", "I met her at home", "Asha", d.now())
    assert d.record()["found"] == [{"advice": "keep", "found": "living", "people": 1}]
