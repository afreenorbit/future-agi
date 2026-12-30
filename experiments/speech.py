"""Experiment 8: what happens when the words come through a phone and a speech recogniser?

Every other test gives the agent typed text. Here the phrases are spoken aloud in three Hindi voices, sent through a phone
line, and written down by a recogniser. The agent reads that. Two recognisers heard the same sound:

  before : Whisper small (OpenAI), which knows a hundred languages and makes many mistakes in Hindi
  now    : Whisper small trained further on Hindi at IIT Madras. This is what the app uses, see stillhere/voice.py

  phone : 300 to 3400 Hz, 8-bit telephone sound
  bad   : the same, with other people talking close by and two short gaps where the sound drops out

  made up  : the phrases our made-up families use, and the practice replies. The word list was written from these
  exam     : replies never used to improve anything
  people   : 100 recordings of real people reading Hindi sentences (Google FLEURS, test part, CC BY 4.0). They show how many
             mistakes a recogniser makes on a human voice, and none of them is about a pensioner. Neither recogniser was
             trained on this part. phone_calls.py does the same with real phone calls

Then whole calls: a made-up family answers every question of the agent, and each answer goes through the same line. When the
agent offers the phone's buttons, 7 in 10 people press one (our guess) and the rest keep talking. A button is never misheard,
so the same calls are also made with nobody pressing any.

What was heard is kept in data/heard-before.jsonl and data/heard-now.jsonl, so this takes minutes and needs no sound tools:

    python experiments/speech.py [--save] [--show]

To make the recordings again: pip install piper-tts faster-whisper, put three Hindi Piper voices in a folder, then
    python experiments/speech.py make <before or now> <voices folder> <fleurs folder>
"""

import collections
import json
import random
import re
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import memory, reader  # noqa: E402

CALL = {"who": ["मैं उनका बेटा बोल रहा हूँ", "मैं उनकी बेटी हूँ", "मैं उनकी बहू हूँ", "मैं पड़ोस में रहता हूँ", "मैं उनका भाई हूँ"], "phone": ["अभी बाहर गई हैं", "नहीं, अभी नहीं आ सकतीं"], "visit": ["कल सुबह आ जाइए", "शाम को मिल जाएँगी"],
        "confirm_died": ["जी हाँ, वही", "हाँ, उन्हीं का"], "when_died": ["नवंबर में", "पिछले साल"], "certificate": ["हाँ, बना हुआ है", "नहीं बनवाया"],
        "confirm_alive": ["हाँ, सही है", "जी, यही लिख दीजिए"], "second": ["नहीं, और कोई नहीं", "नहीं, नंबर नहीं है"], "other_death": ["नहीं, और किसी का नहीं"], "vague": ["क्यों पूछ रहे हैं?", "अरे क्या बताऊँ भैया"]}
VOICES = ("priyamvada", "pratham", "rohan")


def file(which):
    return ROOT / f"data/heard-{which}.jsonl"


def spoken_yes():
    """Yes, no or neither, for spoken_yes.py."""
    return [json.loads(x) for x in (ROOT / "data/replies_yes.jsonl").read_text(encoding="utf-8").splitlines()]


def phrases():
    from garble import MORE
    from stillhere.families import SAYS

    def replies(name):
        return [(name, r["label"], r["reply"]) for r in map(json.loads, (ROOT / f"data/replies_{name}.jsonl").read_text(encoding="utf-8").splitlines())]
    rows = [("made up", "alive", s) for s in SAYS["alive"] + SAYS["plain_alive"]] + [("made up", "died", s) for s in SAYS["dead"] + SAYS["plain_dead"] + MORE]
    rows += [("made up", y, s) for _, y, s in replies("practice")] + replies("exam") + [("call", state, s) for state, x in CALL.items() for s in x]
    rows += [(r["set"], r["label"], r["reply"]) for r in spoken_yes()]
    seen = {}
    for part, y, s in rows:
        if re.search("[\u0900-\u097F]", s) and not re.search("[A-Za-z]", s):         # the voices speak Hindi only
            seen.setdefault(s, (part, y, s))
    return list(seen.values())


# ---- making the recordings --------------------------------------------------------------------------------------

def make(which, voices, fleurs):
    import io
    import tarfile

    import ctranslate2
    import numpy as np
    import soundfile as sf
    from faster_whisper import WhisperModel
    from faster_whisper.tokenizer import Tokenizer
    from piper import PiperVoice

    def to(a, sr, want):
        n = int(len(a) * want / sr)
        return np.interp(np.arange(n) * sr / want, np.arange(len(a)), a).astype(np.float32)

    def phone(a):
        f = np.fft.rfft(a)
        hz = np.fft.rfftfreq(len(a), 1 / 16000)
        f[(hz < 300) | (hz > 3400)] = 0
        a = to(np.fft.irfft(f, len(a)), 16000, 8000)
        a = a / (np.abs(a).max() + 1e-9)
        a = np.sign(a) * np.log1p(255 * np.abs(a)) / np.log(256)                       # the 8 bits a phone line keeps
        a = np.round(a * 127) / 127
        return to(np.sign(a) * (256 ** np.abs(a) - 1) / 255, 8000, 16000)

    def bad(a, rng):
        other = rng.choice(crowd)
        start = rng.randrange(max(1, len(other) - len(a)))
        o = np.resize(other[start:start + len(a)], len(a))
        a = a + o * (np.sqrt((a ** 2).mean() / ((o ** 2).mean() + 1e-9)) * 10 ** (-8 / 20))    # 8 dB below the speaker
        for _ in range(2):
            n, at = int(16000 * rng.uniform(.08, .15)), rng.randrange(len(a))
            a[at:at + n] = 0
        return phone(a)

    lines = {r[1]: r[2] for r in (x.split("\t") for x in (Path(fleurs) / "test.tsv").read_text(encoding="utf-8").splitlines())}
    people = []
    with tarfile.open(Path(fleurs) / "test.tar.gz") as t:
        for m in t:
            name = m.name.split("/")[-1]
            if m.isfile() and name in lines:
                a, sr = sf.read(io.BytesIO(t.extractfile(m).read()), dtype="float32")
                people.append((lines[name], to(a, sr, 16000) if sr != 16000 else a))
    random.Random(5).shuffle(people)
    crowd, people = [a for _, a in people[140:]], [(s, a) for s, a in people[:140] if len(a) < 28 * 16000][:100]

    jobs = [("people", "none", s, "a person", line, a) for s, a in people for line in ["phone"]]
    jobs += [(p, y, s, v, line, None) for p, y, s in phrases() for v in VOICES for line in ("phone", "bad")]
    done = {(r["said"], r["voice"], r["line"]) for r in heard(which)}
    jobs = [j for j in jobs if (j[2], j[3], j[4]) not in done]
    for v in VOICES:                                                                    # one voice in memory at a time
        say = PiperVoice.load(Path(voices) / f"{v}.onnx")
        for i, (p, y, s, voice, line, a) in enumerate(jobs):
            if voice == v:
                c = list(say.synthesize(s))
                jobs[i] = (p, y, s, v, line, to(np.concatenate([x.audio_float_array for x in c]), c[0].sample_rate, 16000))
    del say
    if which == "now":
        from stillhere.voice import Ears

        def listen(a):
            out = io.BytesIO()
            with wave.open(out, "wb") as f:
                f.setnchannels(1), f.setsampwidth(2), f.setframerate(16000)
                f.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
            return ears.hear(out.getvalue())                    # exactly what the app does with the phone's microphone
        ears = Ears()
    else:
        w = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=4)
        tok = Tokenizer(w.hf_tokenizer, True, task="transcribe", language="hi")

        def listen(a):
            x = np.zeros(480000, np.float32)
            x[4000:4000 + len(a)] = a[:476000]
            sound = ctranslate2.StorageView.from_array(np.ascontiguousarray(w.feature_extractor(x)[:, :3000][None]))
            return tok.decode(w.model.generate(sound, [tok.sot_sequence + [tok.no_timestamps]], beam_size=5, max_length=200)[0].sequences_ids[0]).strip()
    with open(file(which), "a", encoding="utf-8") as out:
        for p, y, s, v, line, a in jobs:
            a = phone(a) if line == "phone" else bad(a, random.Random(s + v))
            out.write(json.dumps({"set": p, "meant": y, "said": s, "voice": v, "line": line, "heard": listen(a)}, ensure_ascii=False) + "\n")
            out.flush()


def heard(which="now"):
    return [json.loads(x) for x in file(which).read_text(encoding="utf-8").splitlines()] if file(which).exists() else []


# ---- reading what was heard -------------------------------------------------------------------------------------

def tokens(text):
    return re.sub(r"[^\w\u0900-\u097F ]", " ", reader.plain(text)).split()


def mistakes(said, heard):
    """How many words are wrong, missing or added."""
    a, b = tokens(said), tokens(heard)
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1], len(a)


def one_call(model, rng, living, hear, presses=0.7, slips=0.0):
    """A made-up daughter-in-law, son or neighbour answers the phone. `hear` turns what they say into what the agent gets.
    `presses` is the share who use a button when they are offered one, and `slips` the share of those who press a wrong one."""
    from stillhere.call import Call, Person
    from stillhere.families import SAYS

    hindi = {k: [s for s in SAYS[k] if re.search("[\u0900-\u097F]", s)] for k in ("alive", "dead", "plain_alive", "plain_dead")}
    side, call, asked = "alive" if living else "dead", Call(Person("Kamla Devi", "husband", "Ram Prasad", 1946, "कमला देवी", "F"), model, datetime(2026, 12, 23, 11), "hi", "", "son"), 0
    who = rng.choice(CALL["who"])
    while not call.done and len(call.turns) < 40:
        state, buttons = call.state, call.buttons
        if buttons and rng.random() < presses:
            yes = {"who": None, "status": living, "sure_alive": living, "confirm_alive": living, "confirm_died": not living, "certificate": True}.get(state, False)
            key = ("3" if "पड़ोस" in who else "2") if state == "who" else "1" if yes else "2"
            call.reply(rng.choice([b for b in buttons if b != key]) if slips and rng.random() < slips else key)
            continue
        if state == "status":
            say = rng.choice(CALL["vague"] if not asked and rng.random() < 0.25 else hindi[side if not asked else "plain_" + side])
            asked += 1
        elif state in ("who", "self_sure"):
            say = who
        elif state in ("self_check", "self_year", "sure_alive") or state in (("confirm_died", "when_died", "certificate") if living else ("confirm_alive", "phone", "visit")):
            say = rng.choice(hindi["plain_" + side])            # the agent has misunderstood, so they say it again
        else:                                               # "are you over 18?" and "do you know them?" also get a yes, "is anybody hurting them?" a no
            say = rng.choice(CALL[{"grown_up": "confirm_alive", "which": "confirm_alive", "safe": "phone"}.get(state, state)])
        call.reply(hear(say))
    right = {"said_alive", "spoke_to_them"} if living else {"said_died"}
    wrong = {"said_died"} if living else {"said_alive", "spoke_to_them"}
    return ("right" if call.outcome in right else "wrong" if call.outcome in wrong else "visit"), call


def job(args):
    """Whole calls of one kind. Each process loads its own readers."""
    which, line, presses, living, n = args
    got, model, c, asked, rng, wrong = {(r["said"], r["voice"], r["line"]): r["heard"] for r in heard(which)}, reader.load(), collections.Counter(), 0, random.Random(41), []
    for i in range(n):
        end, call = one_call(model, rng, living, (lambda s: s) if line == "typed" else lambda s: got[s, VOICES[i % 3], line], presses)
        c[end] += 1
        asked += sum(t.who == "agent" for t in call.turns) - 1
        if end == "wrong":
            wrong.append(" | ".join(f"{t.who[0]}:{t.text}" for t in call.turns if t.who == "family"))
    return {"calls": n, "right": c["right"], "officer_visits": c["visit"], "wrong": c["wrong"], "questions": round(asked / n, 1)}, wrong


def main():
    model, out, n = reader.load(), {"readers": "the word list and the language model"}, 60 if "--quick" in sys.argv else 300
    print(f"{'recogniser':<12}{'':<11}{'line':<7}{'meant':<9}{'spoken':>7}{'heard: died':>13}{'heard: living':>15}{'would ask again':>17}{'words wrong':>13}")
    for which in ("before", "now"):
        rows, out[which] = [r for r in heard(which) if r["set"] in ("made up", "exam", "people")], {}
        with ThreadPoolExecutor(4) as pool:
            for r, got in zip(rows, pool.map(lambda r: reader.about_life(model, r["heard"]).answer, rows)):
                r["read"] = got
        for part, line, meant in [(p, x, m) for p in ("made up", "exam", "people") for x in ("phone", "bad") for m in ("died", "alive", "unclear", "none")]:
            if g := [r for r in rows if (r["set"], r["line"], r["meant"]) == (part, line, meant)]:
                c = collections.Counter(r["read"] if r["read"] in ("died", "alive") else "asks" for r in g)
                bad, all_ = map(sum, zip(*(mistakes(r["said"], r["heard"]) for r in g)))
                out[which][f"{part}, {line}, {meant}"] = {"spoken": len(g), "read_died": c["died"], "read_alive": c["alive"], "asked_again": c["asks"], "words_wrong": round(bad / all_, 2)}
                print(f"{which:<12}{part:<11}{line:<7}{meant:<9}{len(g):>7}{c['died']:>13}{c['alive']:>15}{c['asks']:>17}{bad / all_:>13.0%}")
        if "--show" in sys.argv:
            for r in rows:
                if r["set"] != "exam" and r["read"] in ("died", "alive") and r["read"] != r["meant"]:
                    print(f"  meant {r['meant']:<8} read {r['read']:<6} {r['said']}  =>  {r['heard']}")
    kinds = [("now", "typed", 0.7)] + [(which, line, presses) for which in ("before", "now") for line in ("phone", "bad") for presses in (0, 0.7)]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(job, [(*k, living, n) for k in kinds for living in (True, False)]))
    print(f"\nWhole calls\n{'recogniser':<12}{'line':<9}{'buttons':<10}{'she is':<9}{'calls':>7}{'right answer':>14}{'officer visits':>16}{'wrong answer':>14}{'questions asked':>17}")
    for i, (which, line, presses) in enumerate(kinds):
        for living, (r, wrong) in zip((True, False), got[2 * i:2 * i + 2]):
            name, she = {0: "nobody", 0.7: "7 in 10"}[presses], "living" if living else "died"
            out[which][f"calls, {line}, {name}, {she}"] = r
            print(f"{which:<12}{line:<9}{name:<10}{she:<9}{n:>7}{r['right']:>14}{r['officer_visits']:>16}{r['wrong']:>14}{r['questions']:>17.1f}")
            for w in wrong if "--show" in sys.argv else ():
                print("  WRONG", w)
    if "--save" in sys.argv:
        (ROOT / "results/speech.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:2] == ["make"]:
        make(*sys.argv[2:5])
    else:
        main()
