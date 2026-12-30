"""Experiment 12: how well does the app hear real people on real phones?

Gram Vaani is a phone service where people in villages of Bihar, Jharkhand and nearby states record their news. These are
their calls: ordinary phones, wind, traffic, regional Hindi. We take 100 recordings from the part its authors kept aside for
testing. Nothing here is about pensions, so it shows how many words are lost, not how well the agent understands a family.

  now    : the recogniser the app uses, trained on Hindi at IIT Madras. It learned from other calls of the same service, so
           it has an advantage here that it would not have on a new phone line
  before : OpenAI's Whisper of the same size, without that training

The recordings are the Gram Vaani ASR data (OpenSLR 118), free for research. We keep neither the sound nor the words in this
project, only the counts. To run it again, unpack GV_Eval_3h in ~/.still-here/data/gramvaani/eval, then

    python experiments/phone_calls.py hear <before or now>    about 15 minutes each
    python experiments/phone_calls.py [--save]                the counts
"""

import collections
import json
import random
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]
from speech import mistakes  # noqa: E402
from stillhere import memory, reader  # noqa: E402

FOLDER = memory.HOME / "data/gramvaani"
EVAL = FOLDER / "eval/GV_Eval_3h"


def sample(n=100):
    text = dict((k, v.strip()) for k, _, v in (line.partition(" ") for line in (EVAL / "text").read_text(encoding="utf-8").splitlines()))
    ids = sorted(k for k, v in text.items() if len(v.split()) >= 3)
    random.Random(26).shuffle(ids)
    return [(k, text[k]) for k in ids[:n]]


def sound(path):
    import numpy as np
    import soundfile as sf

    a, rate = sf.read(str(path), dtype="float32", always_2d=True)
    a = a.mean(1)
    if rate > 16000:                                        # drop what 16 kHz cannot carry, so that it does not fold back as noise
        f = np.fft.rfft(a)
        f[int(len(f) * 16000 / rate):] = 0
        a = np.fft.irfft(f, len(a)).astype(np.float32)
    n = int(len(a) * 16000 / rate)
    return np.interp(np.arange(n) * rate / 16000, np.arange(len(a)), a).astype(np.float32)


def hear(which):
    import ctranslate2
    import numpy as np
    from faster_whisper import WhisperModel
    from faster_whisper.tokenizer import Tokenizer

    from stillhere.voice import EARS

    w = WhisperModel(str(EARS) if which == "now" else "small", device="cpu", compute_type="int8", cpu_threads=4)
    words, out = Tokenizer(w.hf_tokenizer, True, task="transcribe", language="hi"), FOLDER / f"heard/{which}.jsonl"
    out.parent.mkdir(exist_ok=True)
    done = {json.loads(x)["id"] for x in out.read_text(encoding="utf-8").splitlines()} if out.exists() else set()
    with open(out, "a", encoding="utf-8") as f:
        for k, said in sample():
            if k in done:
                continue
            a, x, t = sound(EVAL / "Audio" / f"{k}.mp3"), np.zeros(480000, np.float32), time.time()
            x[4000:4000 + len(a)] = a[:476000]
            part = np.ascontiguousarray(w.feature_extractor(x)[:, :min(3000, max(500, len(a) // 160 + 100))][None])
            got = w.model.generate(ctranslate2.StorageView.from_array(part), [words.sot_sequence + [words.no_timestamps]], beam_size=5, max_length=440)[0]
            f.write(json.dumps({"id": k, "said": said, "heard": words.decode(got.sequences_ids[0]).strip(), "seconds": round(len(a) / 16000, 1), "took": round(time.time() - t, 1)}, ensure_ascii=False) + "\n")
            f.flush()


def main():
    out, clean = {}, lambda t: re.sub(r"#\w+", " ", t)      # noqa: E731
    print(f"{'recogniser':<12}{'calls':>7}{'words':>8}{'words wrong':>13}{'middle call':>13}{'said nothing of life or death':>31}{'heard as living':>17}{'heard as dead':>15}")
    for which in ("before", "now"):
        file = FOLDER / f"heard/{which}.jsonl"
        if not file.exists():
            continue
        rows, wrong, all_, each, life = [json.loads(x) for x in file.read_text(encoding="utf-8").splitlines()], 0, 0, [], collections.Counter()
        for r in rows:
            bad, n = mistakes(clean(r["said"]), clean(r["heard"]))
            wrong, all_ = wrong + bad, all_ + n
            each.append(bad / n)
            if reader.words(clean(r["said"])) not in ("alive", "died", "both"):
                life[reader.words(clean(r["heard"]))] += 1
        out[which] = {"calls": len(rows), "minutes": round(sum(r["seconds"] for r in rows) / 60, 1), "words": all_, "words_wrong": round(wrong / all_, 3), "middle_call": round(statistics.median(each), 3), "not_about_life": sum(life.values()), "heard_alive": life["alive"], "heard_died": life["died"]}
        print(f"{which:<12}{len(rows):>7}{all_:>8}{wrong / all_:>13.0%}{statistics.median(each):>13.0%}{sum(life.values()):>31}{life['alive']:>17}{life['died']:>15}")
    if "--save" in sys.argv:
        (ROOT / "results/phone-calls.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    hear(sys.argv[2]) if sys.argv[1:2] == ["hear"] else main()
