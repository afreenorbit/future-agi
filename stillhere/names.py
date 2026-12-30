"""Compare Indian names across spellings and scripts.

"राजेन्द्र", "Rajendra" and "Rajinder" should look alike; "Kamla" and "Vimla" should not.
Hindi is first written in Latin letters, then both sides are folded to a rough sound key.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

_CONS = dict(zip(
    "क ख ग घ ङ च छ ज झ ञ ट ठ ड ढ ण त थ द ध न प फ ब भ म य र ल व श ष स ह ळ".split(),
    "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h l".split()))
_VOWEL = dict(zip("अ आ इ ई उ ऊ ऋ ए ऐ ओ औ ऑ ऍ".split(), "a aa i ee u oo ri e ai o au o e".split()))
_SIGN = dict(zip("ा ि ी ु ू ृ े ै ो ौ ॉ ॅ".split(), "aa i ee u oo ri e ai o au o e".split()))
_NUKTA = {"ज़": "z", "फ़": "f", "ड़": "d", "ढ़": "dh", "क़": "q", "ख़": "kh", "ग़": "g"}
_TITLES = set("""shri sri shree smt shrimati kumari km dr doctor late sh mr mrs ms md mohd maulana sir pandit pt
babu ustad justice prof professor swami maharaja raja rani lala sant captain colonel major general lt col""".split())


def latin(text: str) -> str:
    """Hindi script to plain Latin letters. Other text passes through without accents."""
    text = unicodedata.normalize("NFD", text)
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch in _CONS:
            sound = _CONS[ch]
            if text[i + 1:i + 2] == "़":
                sound = _NUKTA.get(unicodedata.normalize("NFC", ch + "़"), _NUKTA.get(ch + "़", sound))
                i += 1
            nxt = text[i + 1:i + 2]
            if nxt == "्":
                out.append(sound)
                i += 1
            elif nxt in _SIGN and nxt:
                out.append(sound + _SIGN[nxt])
                i += 1
            else:
                out.append(sound + "\0")  # an unwritten "a", which may be silent
        elif ch in _VOWEL:
            out.append(_VOWEL[ch])
        elif ch in "ंँ":
            out.append("n")
        elif ch == "ः":
            out.append("h")
        elif not unicodedata.combining(ch):
            out.append(ch)
        i += 1
    s = "".join(out)
    s = re.sub("\0(?![^\\W\\d_\0])", "", s)                         # silent at the end of a word
    s = re.sub("([aeiou])([^aeiou\\W]+)\0([^aeiou\\W\0]{1,2}[aeiou])", r"\1\2\3", s)  # and between: विमला, vimla
    return s.replace("\0", "a")


@lru_cache(maxsize=200_000)
def parts(name: str) -> tuple[str, ...]:
    """The words of a name as rough sound keys, without titles."""
    s = latin(name).lower()
    s = re.sub(r"\(.*?\)|'", "", s)
    words = [w for w in re.split(r"[^a-z]+", s) if w]
    kept = [w for w in words if w not in _TITLES] or words
    return tuple(_fold(w) for w in kept)


def _fold(w: str) -> str:
    for a, b in (("chh", "c"), ("ch", "c"), ("ksh", "x"), ("sh", "s"), ("ph", "f"), ("bh", "b"), ("dh", "d"),
                 ("gh", "g"), ("jh", "j"), ("kh", "k"), ("th", "t"), ("ee", "i"), ("oo", "u"), ("ou", "u"),
                 ("ck", "k"), ("w", "v"), ("z", "j"), ("q", "k"), ("y", "i"), ("au", "o"), ("ai", "e"), ("ei", "e")):
        w = w.replace(a, b)
    w = re.sub(r"(.)\1+", r"\1", w)
    return re.sub(r"(?<=..)a$", "", w) or w


def _jaro_winkler(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    reach = max(len(a), len(b)) // 2 - 1
    used = [False] * len(b)
    hits = []
    for i, ch in enumerate(a):
        for j in range(max(0, i - reach), min(len(b), i + reach + 1)):
            if not used[j] and b[j] == ch:
                used[j] = True
                hits.append(ch)
                break
    if not hits:
        return 0.0
    other = [ch for j, ch in enumerate(b) if used[j]]
    swaps = sum(x != y for x, y in zip(hits, other)) / 2
    m = len(hits)
    score = (m / len(a) + m / len(b) + (m - swaps) / m) / 3
    same = 0
    while same < min(4, len(a), len(b)) and a[same] == b[same]:
        same += 1
    return score + same * 0.1 * (1 - score)


@lru_cache(maxsize=400_000)
def _word(a: str, b: str) -> float:
    if len(a) == 1 or len(b) == 1:                      # an initial fits, but proves little
        return 0.75 if a[0] == b[0] else 0.0
    plain = _jaro_winkler(a, b)
    bones = _jaro_winkler(re.sub("[aeiou]", "", a) or a, re.sub("[aeiou]", "", b) or b)
    return 0.65 * plain + 0.35 * bones


def similarity(a: str, b: str) -> float:
    """0 to 1. Word order does not matter; words that only one side has cost a little."""
    x, y = parts(a), parts(b)
    if not x or not y:
        return 0.0
    if "".join(x) == "".join(y):
        return 1.0
    if len(x) > len(y):
        x, y = y, x
    left, total = list(y), 0.0
    for w in sorted(x, key=len, reverse=True):
        best = max(range(len(left)), key=lambda k: _word(w, left[k]))
        total += _word(w, left.pop(best)) * len(w)
    score = total / sum(map(len, x))
    extra = sum(map(len, left)) / (sum(map(len, y)) or 1)
    return max(score * (1 - 0.35 * extra), 0.97 * _jaro_winkler("".join(x), "".join(y)) if len(x) != len(y) else 0.0)
