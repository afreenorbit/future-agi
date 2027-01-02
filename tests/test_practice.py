"""Practice calls with volunteers."""

import json

import pytest
from fastapi.testclient import TestClient

from stillhere import memory, reader
from stillhere.app import Desk, create_app
from stillhere.call import DONE
from stillhere.practice import CARDS, judge
from stillhere.store import Store


@pytest.fixture
def web(tmp_path, monkeypatch):
    monkeypatch.setattr("stillhere.memory.HOME", tmp_path)
    with TestClient(create_app(Desk(Store(), memory.InProcess(), reader.WordsOnly(), None))) as c:
        c.folder = tmp_path / "practice"
        yield c


def play(web, card, *replies, **more):
    v = web.post("/api/practice", json={"card": card, "lang": "en", "who": "V1", "consent": True, **more}).json()
    for r in replies:
        if not v["done"]:
            v = web.post(f"/api/practice/{v['call']}/reply", json={"text": r}).json()
    return v


def test_a_call_is_kept_without_a_name_and_can_be_deleted(web):
    v = play(web, "field", "I am her daughter-in-law", "She is fine, she has gone to the field", "No", "Tomorrow morning", "Yes, that is right", who="Asha Verma, 98765")
    assert v["done"] and web.post(f"/api/practice/{v['call']}/finish", json={"meant": "living", "as_meant": "yes", "odd": [2], "comment": "ok"}).json()["verdict"] == "right"
    kept = json.loads((web.folder / f"{v['call']}.json").read_text(encoding="utf-8"))
    assert kept["who"] == "AshaVerma987"[:12] and kept["outcome"] == "said_alive" and kept["how"] == ["typed"] * len(kept["how"]) and kept["odd"] == [2]
    web.post(f"/api/practice/{v['call']}/forget")
    assert not list(web.folder.glob("*"))


def test_nobody_plays_without_agreeing_and_the_right_ending_is_not_shown_before(web):
    assert web.post("/api/practice", json={"card": "field"}).status_code == 400 and web.post("/api/practice", json={"card": "no-such", "consent": True}).status_code == 404
    assert not any("right" in c for c in web.get("/api/practice").json()["cards"])


def test_it_never_touches_the_officers_desk(web):
    before = web.get("/api/state").json()["cases"]
    play(web, "gentle-words", "I am her daughter", "Amma has left us", "Yes", "In October", "No", "Yes, that is right")
    assert web.get("/api/state").json()["cases"] == before


def test_hanging_up_is_counted_and_an_unfinished_call_is_kept_apart(web):
    v = play(web, "call-later", "Hello?")
    assert web.post(f"/api/practice/{v['call']}/finish", json={"meant": "neither"}).json()["outcome"] == "cut_off"
    play(web, "field", "Hello?")
    kept = [json.loads(f.read_text(encoding="utf-8")) for f in web.folder.glob("*.json")]
    assert sorted("verdict" in k for k in kept) == [False, True]


@pytest.mark.parametrize("card, outcome, meant, verdict", [
    ("field", "said_alive", "living", "right"), ("field", "unclear", "living", "visit"), ("field", "said_died", "living", "wrong"), ("field", "wrong_number", "living", "wrong"), ("wants-money", "said_alive", "neither", "wrong"),
    ("only-heard", "said_died", "neither", "wrong"), ("your-own", "said_died", "died", "right"), ("your-own", "said_alive", "died", "wrong"), ("your-own", "unclear", "neither", "right"), ("your-own", "said_alive", "neither", "wrong")])
def test_what_counts_as_right(card, outcome, meant, verdict):
    assert judge(next(c for c in CARDS["cards"] if c["id"] == card), outcome, meant) == verdict


def test_every_card_is_whole_in_both_languages():
    assert len({c["id"] for c in CARDS["cards"]}) == len(CARDS["cards"]) >= 12
    for c in CARDS["cards"]:
        assert set(c["right"]) <= DONE and all(c[k]["hi"].strip() and c[k]["en"].strip() for k in ("title", "you", "true", "how"))


def test_the_pages_are_there(web):
    assert "sound.js" in web.get("/practice").text and "किरदार" in web.get("/practice/cards").text and "sound.js" in web.get("/phone").text
