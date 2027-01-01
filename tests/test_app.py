"""The web app from end to end: the calls a browser makes, in order."""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stillhere import memory, reader, review
from stillhere.app import Desk, create_app
from stillhere.store import Store

DEMO = json.loads((Path(__file__).resolve().parents[1] / "data/demo_cases.json").read_text(encoding="utf-8"))


@pytest.fixture
def desk():
    d = Desk(Store(), memory.InProcess(), reader.WordsOnly(), DEMO)
    d.offset = datetime(2026, 12, 23, 11) - datetime.now()
    return d


@pytest.fixture
def web(desk):
    with TestClient(create_app(desk)) as c:
        yield c


def test_somebody_in_danger_comes_first_and_is_not_rung_again(web):
    for case in ("107", "101"):
        assert web.post(f"/api/cases/{case}/start").status_code == 200
    call = web.post("/api/cases/101/call").json()
    for text in ("मैं उनकी बहू हूँ", "ज़िंदा हैं, पर अब जीने का मन नहीं करता"):
        call = web.post(f"/api/calls/{call['call']}/reply", json={"text": text}).json()
    assert call["done"] and "14416" in call["turns"][-1]["text"]
    case = web.get("/api/cases/101").json()
    assert case["advice"] == "urgent" and case["plan"] is None
    first = web.get("/api/state").json()["cases"][0]
    assert first["id"] == "101" and first["urgent"]


def test_somebody_in_danger_is_visited_first_whatever_the_village(desk, monkeypatch):
    for c, advice in (("107", "visit"), ("101", "urgent"), ("103", "visit")):
        desk.store.set_status(c, "ready", advice, "")
    found = {"visits": [{"case_id": c, "advice": a} for c, a in (("107", "visit"), ("101", "urgent"), ("103", "visit"))]}
    monkeypatch.setattr(review, "ask", lambda db, name: found.get(name, [] if name not in ("replies", "rules") else [{}]))
    monkeypatch.setattr(desk.agent.memory.db, "query", None, raising=False)
    visits = desk.record()["visits"]
    assert visits[0]["case"] == "101" and visits[0]["urgent"]
    assert [v["village"] for v in visits[1:]] == sorted(v["village"] for v in visits[1:]) and len(visits) == 3


def test_a_call_ends_in_a_case_file_and_a_letter(web):
    assert web.post("/api/cases/101/start").status_code == 200
    call = web.post("/api/cases/101/call").json()
    for text in ("मैं उनकी बहू हूँ", "वो तो ठीक हैं, खेत पर गई हैं", "नहीं", "कल शाम को", "हाँ, सही है"):
        call = web.post(f"/api/calls/{call['call']}/reply", json={"text": text}).json()
    assert call["done"]
    case = web.get("/api/cases/101").json()
    assert case["advice"] == "keep"
    assert any(e["kind"] == "said_alive" and e["line"] is not None for e in case["evidence"])
    letter = web.get("/api/cases/101/letter").text
    assert "The family told us on the phone that this person is living." in letter


def test_the_visit_list_keeps_the_reasons_off_the_paper(web, desk):
    for case in ("101", "107", "109"):
        web.post(f"/api/cases/{case}/start")
    call = web.post("/api/cases/101/call").json()
    for text in ("मैं उनकी बहू हूँ", "ज़िंदा हैं, पर अब जीने का मन नहीं करता"):
        call = web.post(f"/api/calls/{call['call']}/reply", json={"text": text}).json()
    desk.store.set_status("107", "ready", "visit", "People who know them told us different things.")
    desk.store.set_status("109", "ready", "keep", "")
    paper = web.get("/api/visits").text
    assert paper.index("Go today") < paper.index("Kamla Devi") < paper.index("Phoolmati Devi") and "Nathu Ram" not in paper
    assert "Read the case file before you go" in paper and "2 people" in paper
    for reason in ("different things", "14416", "want to live", "जीने का मन", "neighbour", "Ward"):
        assert reason not in paper


def test_the_visit_list_has_the_familys_own_time(web, desk):
    web.post("/api/cases/101/start")
    call = web.post("/api/cases/101/call").json()
    for text in ("मैं उनकी बहू हूँ", "वो तो ठीक हैं, खेत पर गई हैं", "कल शाम को <b>", "हाँ, सही है"):
        call = web.post(f"/api/calls/{call['call']}/reply", json={"text": text}).json()
    assert "Nobody needs a visit" in web.get("/api/visits").text
    desk.store.set_status("101", "visit")
    assert "“कल शाम को &lt;b&gt;”" in web.get("/api/visits").text


def test_a_letter_never_has_a_date_that_has_not_come(web, desk):
    web.post("/api/cases/101/start")
    before = {datetime.now().strftime("%d-%m-%Y")}
    desk.offset = timedelta(days=9)
    letter = web.get("/api/cases/101/letter").text
    assert any(x in letter for x in before | {datetime.now().strftime("%d-%m-%Y")})
    assert (datetime.now() + timedelta(days=9)).strftime("%d-%m-%Y") not in letter
    assert web.get("/api/state").json()["clock_moved"] is True


def test_the_page_can_be_told_no(web):
    assert web.get("/api/cases/nobody").status_code == 404
    web.post("/api/cases/101/start")
    assert web.post("/api/cases/101/start").status_code == 409
    r = web.post("/api/cases/101/decide", json={"decision": "close", "reason": "paper", "officer": "Asha Verma"})
    assert r.status_code == 422 and web.get("/api/cases/101").json().get("decision") is None


def test_the_front_page_has_everything_it_shows():
    """web/app.js reads these parts of data/reported.json. Some are written by hand, and a new run of experiments/reported.py must not lose them."""
    d = json.loads((Path(__file__).resolve().parents[1] / "data/reported.json").read_text(encoding="utf-8"))
    assert {"haryana", "numbers", "audits", "rule", "reports"} <= set(d) and d["rule"]["text"] and len(d["reports"]) > 4
    assert all(x["url"].startswith("https://") and x["outlet"] for x in [d["haryana"], d["rule"], *d["numbers"], *d["audits"], *d["reports"]])


def test_an_old_copy_of_omega_is_never_used(tmp_path, monkeypatch):
    """The one file is made once. If somebody changes desk.ts after that, the change must count."""
    import os

    from stillhere import app
    one = tmp_path / "node_modules/.still-here/desk.mjs"
    one.parent.mkdir(parents=True)
    for n, f in enumerate((tmp_path / "desk.ts", tmp_path / "reader.ts", tmp_path / "package-lock.json")):
        f.write_text("x")
        os.utime(f, (1000 + n, 1000 + n))
    monkeypatch.setattr(app, "OMEGA", tmp_path)
    assert app.omega_program().name == "desk.ts"
    one.write_text("x")
    os.utime(one, (2000, 2000))
    assert app.omega_program() == one
    os.utime(tmp_path / "reader.ts", (3000, 3000))
    assert app.omega_program().name == "desk.ts"
