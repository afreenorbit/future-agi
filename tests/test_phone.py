"""A call to a second screen: it rings, is answered, speaks, listens, and ends in the case file. The voice and ears here are stand-ins."""

import io
import json
import wave
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stillhere import app as A
from stillhere import memory, reader, voice
from stillhere.call import Call, Person
from stillhere.store import Store

DEMO = json.loads((Path(__file__).resolve().parents[1] / "data/demo_cases.json").read_text(encoding="utf-8"))


def recording(samples, rate=16000, channels=1):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples)
    return out.getvalue()


class Mouth:
    def __init__(self):
        self.said, self.ready = [], []

    def say(self, sentence):
        self.said.append(sentence)
        return b"RIFF" + sentence.encode()

    def prepare(self, lines):
        self.ready = lines


class Ears:
    """Hears whatever the test says next."""

    next = ""

    def load(self):
        pass

    def hear(self, sound):
        with wave.open(io.BytesIO(sound)):
            return self.next


@pytest.fixture
def desk():
    d = A.Desk(Store(), memory.InProcess(), reader.WordsOnly(), DEMO)
    d.offset = datetime(2026, 12, 23, 11) - datetime.now()
    d.voice, d.ears = Mouth(), Ears()
    return d


@pytest.fixture
def web(desk):
    with TestClient(A.create_app(desk)) as c:
        c.post("/api/cases/101/start")
        yield c


def test_it_does_not_ring_when_no_phone_is_there(web):
    assert web.post("/api/cases/101/ring").status_code == 409
    assert not web.get("/api/state").json()["phone"]


def test_a_whole_spoken_call(web, desk):
    assert web.get("/api/phone").json() == {"call": "", "answered": False, "voice": True, "ears": True}
    assert web.get("/api/state").json()["phone"]
    sid = web.post("/api/cases/101/ring").json()["call"]
    assert desk.voice.said and desk.voice.ready             # it can speak the moment somebody answers
    assert web.get("/api/phone").json()["call"] == sid
    assert not web.get(f"/api/calls/{sid}").json()["answered"]
    web.post("/api/phone/answer")
    call = web.get(f"/api/calls/{sid}").json()
    assert call["answered"] and call["on_phone"]
    first = web.get(f"/api/calls/{sid}/voice/0/0")
    assert first.status_code == 200 and "नमस्ते" in first.content.decode()
    assert web.get(f"/api/calls/{sid}/voice/0/99").status_code == 204
    for text in ("मैं उनकी बहू हूँ", "वो तो ठीक हैं, खेत पर गई हैं", "नहीं", "कल शाम को", "हाँ, सही है"):
        desk.ears.next = text
        call = web.post(f"/api/calls/{sid}/heard", content=recording(b"\0\0" * 1600)).json()
    assert call["done"] and call["outcome"] == "said_alive"
    last = len(call["turns"]) - 1
    assert web.get(f"/api/calls/{sid}/voice/{last}/0").status_code == 200       # the goodbye is still spoken
    assert web.get(f"/api/calls/{sid}/voice/{last - 1}/0").status_code == 204   # what the family said is not
    assert web.get("/api/phone").json()["call"] == ""
    assert any(e["kind"] == "said_alive" for e in web.get("/api/cases/101").json()["evidence"])


def test_silence_is_asked_again_and_never_becomes_an_answer(web, desk):
    web.get("/api/phone")
    sid = web.post("/api/cases/101/ring").json()["call"]
    desk.ears.next = ""
    for _ in range(9):
        call = web.post(f"/api/calls/{sid}/heard", content=recording(b"")).json()
        if call["done"]:
            break
    assert call["done"] and call["outcome"] not in ("said_died", "said_alive", "spoke_to_them")


def test_declining_the_call_counts_as_no_answer(web):
    web.get("/api/phone")
    sid = web.post("/api/cases/101/ring").json()["call"]
    web.post(f"/api/calls/{sid}/no-answer")
    assert web.get(f"/api/calls/{sid}").json()["outcome"] == "no_answer"
    assert not any(e["kind"].startswith("said") for e in web.get("/api/cases/101").json()["evidence"])


def test_what_is_not_a_recording_is_refused_and_the_call_goes_on(web):
    web.get("/api/phone")
    sid = web.post("/api/cases/101/ring").json()["call"]
    assert web.post(f"/api/calls/{sid}/heard", content=b"not a sound").status_code == 400
    assert web.post(f"/api/calls/{sid}/heard", content=b"0" * 1_000_001).status_code == 413
    assert not web.get(f"/api/calls/{sid}").json()["done"]
    assert web.post("/api/calls/none/heard", content=recording(b"")).status_code == 409


def test_without_the_voice_the_phone_still_rings(web, desk):
    desk.voice = desk.ears = None
    assert web.get("/api/phone").json()["voice"] is False
    sid = web.post("/api/cases/101/ring").json()["call"]
    assert web.get(f"/api/calls/{sid}/voice/0/0").status_code == 204
    assert web.post(f"/api/calls/{sid}/heard", content=recording(b"")).status_code == 409
    assert web.post(f"/api/calls/{sid}/reply", json={"text": "मैं उनकी बहू हूँ"}).status_code == 200


def test_every_sentence_it_can_say_is_made_before_the_call():
    lines = Call.every_line(Person("Kamla Devi", "husband", "Ram Prasad", 1946, "कमला देवी", "F"), "hi")
    made = {s for line in lines for s in voice.parts(line)}
    call = Call(Person("Kamla Devi", "husband", "Ram Prasad", 1946, "कमला देवी", "F"), reader.WordsOnly(), datetime(2026, 12, 23, 11), "hi", "", "daughter-in-law", False)
    for text in ("मैं उनकी बहू हूँ", "वो तो ठीक हैं, खेत पर गई हैं", "नहीं"):
        call.reply(text)
    said = [s for t in call.turns if t.who == "agent" for s in voice.parts(t.text)]
    assert len([s for s in said if s not in made]) <= 1     # only a sentence that repeats their own words back


def test_a_recording_is_cut_at_pauses():
    np = pytest.importorskip("numpy")
    t = np.arange(16000) / 16000
    word, quiet = (0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32), np.zeros(16000, np.float32)
    assert len(voice.pieces(np.concatenate([quiet, word, quiet, word, quiet]))) == 2
    assert len(voice.pieces(np.concatenate([word, quiet[:3200], word]))) == 1    # a short breath does not cut a sentence
    assert voice.pieces(quiet) == [] and voice.pieces(quiet[:10]) == []
    assert voice.pieces(np.random.default_rng(1).normal(0, 0.001, 32000).astype(np.float32)) == []      # a quiet room


def test_sentences_are_split_without_losing_a_word():
    text = "नमस्ते। मैं पेंशन दफ़्तर से कंप्यूटर बोल रहा हूँ। क्या आप कमला देवी हैं?"
    assert voice.parts(text) == ["नमस्ते।", "मैं पेंशन दफ़्तर से कंप्यूटर बोल रहा हूँ।", "क्या आप कमला देवी हैं?"]
