"""Experiment 7: can a bad line turn "she died" into "she is living"?

Takes every made-up phrase about a death and every practice reply about one, and breaks it in every way that loses one
word, loses one letter or adds one letter. The word list reads all of them. It is what decides "alive" on its own, so
any broken phrase it reads as alive is a real danger, and must be zero.

Then the same broken phrases after a "yes", as people do say them ("Yes... she passed away"), in answer to "Is she living
now?" and to the sentence we read back, "She is living. Is that right?". In version 2 any yes was enough there, and "He ha
pased away" became a sign of life, because "ha" is Hindi for yes. So is the polite "जी" in "पिता जी" (father).

    python experiments/garble.py [--save]
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import reader  # noqa: E402
from stillhere.families import SAYS  # noqa: E402
from stillhere.yes import confirms  # noqa: E402

# The same news with "है / hai / has" at the end, which is also how people say "she has gone to the market".
MORE = ["वो गुज़र गई हैं", "वो गुज़र गए हैं", "उनका देहांत हो गया है", "उनकी मृत्यु हो गई है", "उनकी मौत हो गई है", "वो मर गई हैं", "वो नहीं रही हैं", "वो चल बसी हैं", "उनका स्वर्गवास हो गया है",
        "वो दुनिया छोड़ गई हैं", "वो स्वर्ग सिधार गई हैं", "उनका निधन हो गया है", "woh guzar gayi hain", "woh mar gayi hain", "unki maut ho gayi hai", "unka nidhan ho gaya hai", "unka swargwas ho gaya hai",
        "woh nahi rahi hain", "woh chal basi hain", "unka dehant ho gaya hai", "She has died", "She is dead", "She has passed away", "She has expired", "She died in her sleep", "She is not alive", "वो ज़िंदा नहीं हैं", "वो जीवित नहीं हैं", "woh zinda nahi hain", "She was cremated"]
BEFORE = 1069                                        # the rules before 22 December 2026, on these same phrases
HINDI, ROMAN = "ािीुेोंकमनरल", "aeinrst"


WORDS = reader.WordsOnly()


def broken(text):
    """Every version of the text with one word lost, one letter lost, or one letter added."""
    words = text.split()
    out = {" ".join(words[:i] + words[i + 1:]) for i in range(len(words)) if len(words) > 1}
    for i in range(len(text)):
        if text[i] != " ":
            out.add(text[:i] + text[i + 1:])
        for c in HINDI if any("\u0900" <= x <= "\u097F" for x in text) else ROMAN:
            out.add(text[:i] + c + text[i:])
    return out - {text, ""}


def main():
    practice = [json.loads(line) for line in (ROOT / "data/replies_practice.jsonl").read_text(encoding="utf-8").splitlines()]
    died = sorted(set(SAYS["dead"] + SAYS["plain_dead"] + MORE) | {r["reply"] for r in practice if r["label"] == "died"})
    tried, wrong, any_yes, yes = 0, [], 0, []
    for phrase in died:
        for b in broken(phrase):
            tried += 1
            if reader.about_life(WORDS, b).answer == "alive":
                wrong.append((phrase, b))
            said = ("हाँ, " if any("\u0900" <= x <= "\u097F" for x in b) else "haan ") + b
            life = reader.about_life(WORDS, said).answer
            any_yes += life == "alive" or life != "died" and reader.yes_no(said) == "yes"
            if "yes" in (reader.agrees(WORDS, said, "alive"), confirms(WORDS, said, "alive")):
                yes.append(said)
    print(f"{len(died)} phrases about a death, {tried} broken versions, {len(wrong)} read as alive")
    for p in dict.fromkeys(p for p, _ in wrong):
        found = [b for q, b in wrong if q == p]
        print(f"  {p}: {len(found)}, such as {found[:4]}")
    print(f"after a yes, in answer to “is she living now?”: {any_yes} were taken as living when any yes was enough, now {len(yes)}, such as {yes[:5]}")
    if "--save" in sys.argv:
        (ROOT / "results/garble.json").write_text(json.dumps({"phrases": len(died), "broken_versions": tried, "read_as_alive": len(wrong), "before_the_fix": BEFORE, "yes_before_them_was_believed": any_yes, "yes_before_them_is_believed": len(yes)}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
