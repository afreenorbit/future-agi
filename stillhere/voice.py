"""The agent's voice, and its ears, for a real call to a second phone. Both run on this computer.

  voice  Kokoro 82M (Apache-2.0) speaks Hindi. espeak-ng (GPL-3) tells it how the words are pronounced.
  ears   Whisper small, trained for Hindi by Vasista Lodagala at IIT Madras's Speech Lab (Apache-2.0), writes down what it hears.

This part is optional:  pip install -r requirements-voice.txt ; python get_ready.py --voice
Without it, the phone page still rings, shows the words and has buttons, and the browser's own voice reads them out.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import re
import threading
import wave
from pathlib import Path

HOME = Path(os.environ.get("STILLHERE_HOME", Path.home() / ".still-here")) / "voice"
EARS, SPEAKER, RATE = HOME / "whisper-hindi", "hf_beta", 24000
_NUMBERS = {"OTP": "ओ टी पी", "14416": "एक चार चार एक छह", "14567": "एक चार पाँच छह सात", "112": "एक एक दो"}


def can_speak() -> bool:
    return (HOME / "model_quantized.onnx").exists() and all(importlib.util.find_spec(m) for m in ("onnxruntime", "espeakng_loader", "numpy"))


def can_hear() -> bool:
    return (EARS / "model.bin").exists() and importlib.util.find_spec("faster_whisper") is not None


def parts(text: str) -> list[str]:
    """One sentence at a time, so that the first is heard while the next is still being made."""
    return [s.strip() for s in re.findall(r"[^।.?!]+[।.?!]*", text) if re.search(r"\w", s)]


class Voice:
    """Sentences are kept on disk. Most of what the agent says never changes, so on a real call it answers at once."""

    def __init__(self, folder: Path = HOME):
        self.folder, self._lock, self._session = folder, threading.Lock(), None

    def _file(self, sentence: str) -> Path:
        return self.folder / "said" / (hashlib.sha1(f"{SPEAKER}|{sentence}".encode()).hexdigest()[:20] + ".wav")

    def say(self, sentence: str) -> bytes:
        file = self._file(sentence)
        if not file.exists():
            with self._lock:
                if not file.exists():
                    file.parent.mkdir(parents=True, exist_ok=True)
                    part = file.with_suffix(".part")
                    part.write_bytes(self._make(sentence))
                    part.replace(file)
        return file.read_bytes()

    def _load(self) -> None:
        import ctypes

        import espeakng_loader
        import numpy as np
        import onnxruntime as rt

        self._np, self._ctypes = np, ctypes
        self._espeak = ctypes.CDLL(espeakng_loader.get_library_path())
        self._espeak.espeak_TextToPhonemes.restype = ctypes.c_char_p
        if self._espeak.espeak_Initialize(2, 0, str(espeakng_loader.get_data_path()).encode(), 0) < 0 or self._espeak.espeak_SetVoiceByName(b"hi"):
            raise RuntimeError("espeak-ng could not be started.")
        self._letters = json.loads((self.folder / "tokenizer.json").read_text(encoding="utf-8"))["model"]["vocab"]
        self._style = np.fromfile(self.folder / f"{SPEAKER}.bin", np.float32).reshape(-1, 1, 256)
        o = rt.SessionOptions()
        o.intra_op_num_threads = 4
        self._session = rt.InferenceSession(str(self.folder / "model_quantized.onnx"), o, providers=["CPUExecutionProvider"])

    def _sounds(self, sentence: str) -> str:
        """The sentence in the phonetic alphabet the voice was trained on."""
        for a, b in _NUMBERS.items():
            sentence = re.sub(rf"(?<!\w){a}(?!\w)", b, sentence)
        c, out = self._ctypes, []
        text = c.create_string_buffer(sentence.strip(" ।.?!").encode())      # kept in a name, or the memory is reused while espeak reads it
        left = c.pointer(c.c_void_p(c.addressof(text)))
        while left.contents.value:                          # espeak stops at every comma
            if got := self._espeak.espeak_TextToPhonemes(left, 1, 2):
                out.append(got.decode())
        sounds = re.sub(r"\([a-z-]+\)", "", ", ".join(out))
        if not sounds.strip(" ,"):
            raise RuntimeError(f"No sounds were found for “{sentence}”.")
        return sounds.replace("tʃ", "ʧ").replace("dʒ", "ʤ") + ("?" if "?" in sentence else ".")

    def _make(self, sentence: str) -> bytes:
        if not self._session:
            self._load()
        np = self._np
        ids = [self._letters[x] for x in self._sounds(sentence) if x in self._letters][:509]
        sound = self._session.run(None, {"input_ids": np.array([[0, *ids, 0]], np.int64), "style": self._style[len(ids)], "speed": np.array([0.95], np.float32)})[0].ravel()
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((np.clip(sound, -1, 1) * 32767).astype(np.int16).tobytes())
        return out.getvalue()

    def prepare(self, lines: list[str]) -> None:
        """Make these lines now, quietly, so that nobody has to wait for them later."""
        def work():
            for s in dict.fromkeys(s for line in lines for s in parts(line)):
                self.say(s)
        threading.Thread(target=work, daemon=True).start()


class Ears:
    def __init__(self, folder: Path = EARS, threads: int = 4):
        self.folder, self.threads, self._model, self._lock = folder, threads, None, threading.Lock()

    def load(self) -> None:
        from faster_whisper import WhisperModel
        from faster_whisper.tokenizer import Tokenizer

        with self._lock:
            if not self._model:
                self._model = WhisperModel(str(self.folder), device="cpu", compute_type="int8", cpu_threads=self.threads)
                self._words = Tokenizer(self._model.hf_tokenizer, True, task="transcribe", language="hi")

    def hear(self, sound: bytes) -> str:
        """What was said in this recording (16,000 samples a second, one channel). Empty when nobody spoke or it is too unsure."""
        import numpy as np

        with wave.open(io.BytesIO(sound)) as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 16000):
                raise ValueError("The recording must have one channel, 16 bits and 16,000 samples a second.")
            a = np.frombuffer(w.readframes(16000 * 25), np.int16).astype(np.float32) / 32768
        self.load()
        return " ".join(x for x in (self._write(p) for p in pieces(a)) if x)

    def _write(self, a) -> str:
        import ctranslate2
        import numpy as np

        x = np.zeros(480000, np.float32)
        x[4000:4000 + len(a)] = a
        sound = self._model.feature_extractor(x)
        for need in (max(500, len(a) // 160 + 100), 3000):  # it was made for 30 seconds. On 5 it is 4 times faster and nearly as good, so only unsure ones are heard in full
            with self._lock:
                got = self._model.model.generate(ctranslate2.StorageView.from_array(np.ascontiguousarray(sound[:, :need][None])), [self._words.sot_sequence + [self._words.no_timestamps]], beam_size=5, max_length=440, return_scores=True)[0]
            if got.scores[0] > -0.25:
                break
        text = re.sub(r"#\w+", "", self._words.decode(got.sequences_ids[0])).strip()
        return "" if got.scores[0] < -1.5 or re.search(r"(\S+)(?:\s+\1){4,}", text) else text       # it makes words up when there is only noise


def pieces(a, rate: int = 16000, gap: float = 0.45) -> list:
    """Cut at pauses: this Whisper stops writing after the first sentence it hears."""
    import numpy as np

    step = rate // 50
    if len(a) < step * 5:
        return []
    loud = np.sqrt((a[:len(a) // step * step].reshape(-1, step) ** 2).mean(1) + 1e-12)
    voice = loud > max(0.004, 0.12 * np.percentile(loud, 95))
    if not voice.any() or loud.max() < 0.006:
        return []
    out, start, quiet = [], None, 0
    for i, v in enumerate([*voice, *[False] * (int(gap * 50) + 1)]):
        if v:
            start, quiet = i if start is None else start, 0
        elif start is not None:
            quiet += 1
            if quiet > gap * 50:
                if i - quiet - start >= 8:                  # shorter than 0.16 seconds is a click, not a word
                    out.append(a[max(0, start * step - rate // 8):(i - quiet) * step + rate // 5])
                start = None
    return out
