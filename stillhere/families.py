"""Made-up cases and simulated families, for testing whole investigations and for the demo.

Nobody here is real. The truth about each person is hidden from the agent and used only for scoring.
How often things go wrong is set below, and stated in the results page. Where a published figure exists it is used.
"""

from __future__ import annotations

import random
import re
from datetime import datetime, timedelta

WOMEN = [("Kamla", "कमला"), ("Vimla", "विमला"), ("Shanti", "शांति"), ("Sushila", "सुशीला"), ("Munni", "मुन्नी"), ("Phoolmati", "फूलमती"), ("Savitri", "सावित्री"), ("Rampyari", "रामप्यारी"), ("Kalavati", "कलावती"), ("Gulab", "गुलाब"), ("Parvati", "पार्वती"), ("Dhanpati", "धनपति"), ("Lakshmi", "लक्ष्मी"), ("Basanti", "बसंती"), ("Durga", "दुर्गा")]
MEN = [("Ramesh", "रमेश"), ("Hariram", "हरिराम"), ("Mohan", "मोहन"), ("Bhagwan", "भगवान"), ("Lakhan", "लखन"), ("Girdhari", "गिरधारी"), ("Sohan", "सोहन"), ("Babulal", "बाबूलाल"), ("Nathu", "नाथू"), ("Dayaram", "दयाराम"), ("Prabhu", "प्रभु"), ("Kishan", "किशन"), ("Shivcharan", "शिवचरण"), ("Raghunath", "रघुनाथ"), ("Jagdish", "जगदीश")]
LAST_W = [("Devi", "देवी"), ("Bai", "बाई"), ("Kumari", "कुमारी")]
LAST_M = [("Lal", "लाल"), ("Singh", "सिंह"), ("Prasad", "प्रसाद"), ("Ram", "राम"), ("Das", "दास")]
VILLAGES = {"Rampur Kalan": "रामपुर कलाँ", "Bhojpura": "भोजपुरा", "Naya Gaon": "नया गाँव", "Sundarpur": "सुंदरपुर", "Khedi": "खेड़ी", "Mahua Tola": "महुआ टोला", "Piprauli": "पिपरौली", "Dhanwar": "धनवार"}

# How the made-up world behaves. SOURCE where a figure was published; otherwise it is our assumption.
WORLD = {
    "own_phone_woman": 0.48,        # SOURCE: NSO survey, 51.6% of rural women do not own a phone
    "own_phone_man": 0.75,
    "line_drops": 0.0,              # before each reply. investigations.py sets it for the newest cases
    "answers": 0.62, "wrong_number": 0.07, "asks_to_call_later": 0.12,
    "family_hides_a_death": 0.05,   # someone keeps drawing the pension
    "says_dead_falsely": 0.03,      # a quarrel, or a deliberate false mark
    "vague_first_answer": 0.25,
    "uses_buttons": 0.7,            # when the agent offers the phone's buttons; the others keep talking
    "asks_us_something": 0.0, "wants_no_calls": 0.0,       # switched on for the unseen cases, after Future AGI's evals showed we never tested them
}
ASKS_US = ["क्या आप रोबोट हैं?", "Is this a recording or a real person?", "मुझे कैसे पता ये फ्रॉड नहीं है?", "How do I know this is not a scam?", "पैसा कब आएगा?", "When will the pension start again?", "pension kab aayegi?", "किसलिए फ़ोन किया है?", "Why are you calling?"]
NO_CALLS = ["Please stop calling me.", "मुझे इस बारे में बात नहीं करनी", "phone mat karna dobara", "I don't want to talk about this", "दोबारा फ़ोन मत करना"]

SAYS = {   # {n} is the pensioner; H Hindi, L Hindi in Latin letters, E English
    "who_self": ["मैं ही {n} बोल रही हूँ", "main hi bol rahi hoon", "Yes, this is me, {n}", "मैं {n}"],
    "sure_self": ["हाँ जी, मैं ही हूँ", "haan, main hi", "Yes, that's right", "जी, सही है"],
    "who_family": {"son": ["मैं उनका बेटा बोल रहा हूँ", "main unka beta hoon", "I am her son"], "daughter": ["मैं उनकी बेटी हूँ", "main beti bol rahi hoon", "This is her daughter"],
                   "daughter-in-law": ["मैं उनकी बहू हूँ", "bahu bol rahi hoon", "I'm the daughter-in-law"], "neighbour": ["मैं पड़ोस में रहता हूँ", "main padosi hoon", "I am a neighbour"], "brother": ["मैं उनका भाई हूँ", "unka bhai bol raha hoon", "Her brother speaking"]},
    "alive": ["वो बिल्कुल ठीक हैं", "हाँ, घर पर ही हैं", "ज़िंदा हैं, अभी खाना खा रही हैं", "खेत पर गई हैं", "woh theek hain, so rahi hain", "bilkul zinda hain, kisne kaha", "She is fine, she is resting", "She is alive and well", "मंदिर गई हैं, आ जाएँगी", "बीमार रहती हैं पर घर पर हैं", "dawai lene gayi hain", "वो अभी आँगन में बैठी हैं"],
    "vague": ["क्यों पूछ रहे हैं?", "aap kaun?", "What is this about?", "अरे क्या बताऊँ भैया", "matlab?", "जी बोलिए"],
    "plain_alive": ["हाँ, जीवित हैं", "haan zinda hain", "She is living", "ज़िंदा हैं, बिल्कुल"],
    "plain_dead": ["उनका देहांत हो गया है", "unka dehant ho gaya", "She has passed away", "वो नहीं रहीं"],
    "dead": ["उनका तो देहांत हो गया", "वो गुज़र गईं", "unki mrityu ho gayi thi", "वो तो चल बसीं", "She passed away", "अब वो नहीं रहीं", "woh guzar gaye", "उनका निधन हो चुका है", "unko guzre saal ho gaya", "She is no more"],
    "not_dead": ["नहीं, ज़िंदा हैं", "nahi nahi, zinda hain", "No, she is alive"], "no_number": ["नहीं, और किसी का नंबर नहीं है", "nahi hai", "No, I don't have one"],
    "phone_yes": ["हाँ, रुकिए, देती हूँ", "ek minute, bulata hoon", "Yes, hold on"], "phone_no": ["अभी बाहर गई हैं", "nahi, abhi so rahi hain", "No, she is out"],
    "visit": ["कल सुबह आ जाइए", "kabhi bhi aa jaiye, ghar par rehti hain", "Any morning is fine", "शाम को मिल जाएँगी"],
    "other_no": ["नहीं, किसी का नहीं", "nahi ji", "No, nobody"],
    "confirm": ["जी हाँ, वही", "haan ji", "Yes, that is right", "हाँ, उन्हीं का"], "cert_yes": ["हाँ, बना हुआ है", "haan hai", "Yes, we have it"], "cert_no": ["नहीं बनवाया", "nahi hai", "No, we don't have one"],
    "wrong": ["गलत नंबर है", "wrong number hai", "Wrong number", "यहाँ कोई {n} नहीं रहती"],
    "later": ["अभी काम पर हूँ, शाम को फ़ोन करना", "baad mein phone karna, 6 baje", "I am busy, call me after 5"],
}


def _person(rng, sex):
    f, l = rng.choice(WOMEN if sex == "F" else MEN), rng.choice(LAST_W if sex == "F" else LAST_M)
    return f"{f[0]} {l[0]}", f"{f[1]} {l[1]}"


def _smudge(name, rng):
    """The same name as another office might spell it."""
    for a, b in rng.sample([("ee", "i"), ("sh", "s"), ("a ", " "), ("v", "w"), ("i", "ee"), ("Lakshmi", "Laxmi"), ("Prasad", "Parsad"), ("Devi", "Debi")], 8):
        if a in name:
            return name.replace(a, b, 1)
    return name


def make_case(i: int, rng: random.Random, living: bool, now: datetime) -> dict:
    sex = "F" if rng.random() < 0.6 else "M"
    name, hi = _person(rng, sex)
    rel_name, rel_hi = _person(rng, "M")
    born, village = rng.randint(1936, 1962), rng.choice(list(VILLAGES))
    died = now - timedelta(days=rng.randint(60, 700))
    household = []
    for r, s, gap in (("mother-in-law" if sex == "F" else "wife", "F", -24 if sex == "F" else 4), ("sister-in-law" if sex == "F" else "brother", "F" if sex == "F" else "M", 3)):
        if rng.random() < 0.6:
            n, h = _person(rng, s)
            household.append({"name": n, "name_hi": h, "relation": r, "birth_year": born + gap, "sex": s, "relation_name": _person(rng, "M")[0]})
    true_record = {"reg_no": f"D-{rng.randint(1000, 9999)}", "name": _smudge(name, rng), "relation_name": _smudge(rel_name, rng), "birth_year": born + rng.choice([-3, -1, 0, 0, 1, 2]), "village": village, "sex": sex, "date": died.date().isoformat()}
    record, x = None, rng.random()
    if living:
        if x < 0.18 and household:                                    # a relative's death was written against them
            m = rng.choice(household)
            record = {**true_record, "name": _smudge(m["name"], rng), "relation_name": m["relation_name"], "birth_year": m["birth_year"], "sex": m["sex"]}
        elif x < 0.30:                                                # a namesake in the village
            record = {**true_record, "relation_name": _person(rng, "M")[0], "birth_year": born + rng.choice([-17, -12, 11, 15])}
        elif x < 0.38:                                                # the certificate itself was printed in the wrong name
            record = {**true_record, "name": name}
    elif x < 0.7:
        record = true_record
    kind = "certificate" if record and rng.random() < 0.5 else "data_match" if record else rng.choice(["field_report", "field_report", "missed_check", "data_match"])
    activity = []
    if living and rng.random() < 0.35:
        activity.append({"date": (died + timedelta(days=rng.randint(20, 59))).date().isoformat(), "what": rng.choice(["Withdrew the pension at the bank with a fingerprint", "Collected ration with a fingerprint", "Was seen at the health centre"]), "in_person": True})
    elif rng.random() < 0.15:
        activity.append({"date": (died + timedelta(days=30)).date().isoformat(), "what": "The pension was credited to the account", "in_person": False})
    contacts = []
    if rng.random() < WORLD["own_phone_woman" if sex == "F" else "own_phone_man"]:
        contacts.append({"id": f"{i}-0", "who": "self", "name": name})
    for k, r in enumerate(rng.sample(["son", "daughter", "daughter-in-law", "brother", "neighbour"], rng.choice([1, 2, 2, 3])), 1):
        contacts.append({"id": f"{i}-{k}", "who": r, "name": _person(rng, "F" if r in ("daughter", "daughter-in-law") else "M")[0]})
    for c in contacts:
        c["number"], c["lang"] = f"00000{rng.randint(10000, 99999)}", "hi"
    return {"id": f"T{i:03d}", "name": name, "name_hi": hi, "sex": sex, "relation": "husband" if sex == "F" else "father", "relation_name": rel_name, "relation_name_hi": rel_hi, "birth_year": born, "village": village, "village_hi": VILLAGES[village], "amount": 1000,
            "flag": {"kind": kind, "by": f"Worker {rng.randint(1, 9)}" if kind == "field_report" else "Yearly check" if kind == "missed_check" else "Database link", "date": (died + timedelta(days=60)).date().isoformat(), "claimed_date": died.date().isoformat()},
            "death_record": record, "household": household, "activity": activity, "contacts": contacts,
            "truth": {"living": living, "died": died.date().isoformat(), "mixup": bool(living and record)}}


class Family:
    """Answers one contact's phone. `answer(state)` gives their next line; it never sees the agent's reasoning."""

    def __init__(self, case: dict, contact: dict, rng: random.Random, attempt: int = 0):
        self.case, self.c, self.rng = case, contact, rng
        t = case["truth"]
        if "persona" not in contact:
            r = rng.random()
            contact["persona"] = ("wrong" if rng.random() < WORLD["wrong_number"] else
                                  ("dead" if r < WORLD["says_dead_falsely"] and contact["who"] != "self" else "alive") if t["living"] else
                                  ("alive" if r < WORLD["family_hides_a_death"] else "dead"))
        self.says, self.attempt, self._vague = contact["persona"], attempt, rng.random() < WORLD["vague_first_answer"]
        self.picks_up = rng.random() < WORLD["answers"]
        self._later = attempt == 0 and rng.random() < WORLD["asks_to_call_later"]
        self._asks = WORLD["asks_us_something"] and rng.random() < WORLD["asks_us_something"]
        self._refuses = WORLD["wants_no_calls"] and rng.random() < WORLD["wants_no_calls"]
        self.speaks_self = contact["who"] == "self" and self.says == "alive"

    def next_number(self) -> str:
        """Another person's number, when this contact has one to give."""
        n = self.c.get("knows", {}).get("number", "") if self.says in ("alive", "unsure") else ""
        return " ".join(n) if n else ""

    def _say(self, key):
        lines = SAYS[key]
        text = self.rng.choice(lines).format(n=self.case["name_hi"])
        if self.case["sex"] == "M":                    # the lines above are written for a woman
            for a, b in (("रही हूँ", "रहा हूँ"), ("रही हैं", "रहे हैं"), ("गई हैं", "गए हैं"), ("बैठी", "बैठे"), ("गईं", "गए"), ("रहीं", "रहे"), ("बसीं", "बसे"), ("जाएँगी", "जाएँगे"), ("rahi", "rahe"), ("gayi", "gaye"), ("She", "He"), ("her ", "his "), ("Her ", "His "), ("रहती", "रहते"), ("उनकी बहू", "उनकी बहू")):
                text = text.replace(a, b)
        return text

    def _button(self, state: str) -> str:
        """The button they press, when the agent offers buttons."""
        if state == "who":
            return "1" if self.speaks_self else "3" if self.c["who"] == "neighbour" else "2"
        if state == "phone":
            self.handed = self.case["truth"]["living"] and self.rng.random() < 0.4
        yes = {"status": self.says == "alive", "sure_alive": self.says == "alive", "confirm_alive": self.says == "alive", "confirm_died": self.says == "dead", "phone": getattr(self, "handed", False),
               "self_sure": self.speaks_self or getattr(self, "handed", False), "certificate": bool(self.case["death_record"])}.get(state, True)
        return "1" if yes else "2"

    def answer(self, state: str, buttons: str = "") -> str:
        if self.says == "wrong":
            return self._say("wrong")
        if buttons and self.rng.random() < WORLD["uses_buttons"]:
            return self._button(state)
        if state == "who" and self._later:
            return self._say("later")
        who = self.c["who"]
        if state == "who":
            if self.speaks_self:
                return self._say("who_self")
            role = who if who != "self" else "son"
            text = self.rng.choice(SAYS["who_family"][role])
            return re.sub(r"\bHer\b", "His", re.sub(r"\bher\b", "his", text)) if self.case["sex"] == "M" else text
        if state == "status":
            if self._refuses:
                return self.rng.choice(NO_CALLS)
            if self._asks:
                self._asks = False
                ask = self.rng.choice(ASKS_US)
                return ask if self.rng.random() < 0.6 else f"{self._say(self.says)}. {ask}"      # a question alone, or an answer and a question
            if self._vague:
                self._vague = False
                return self._say("vague")
            asked = getattr(self, "_asked", False)
            self._asked = True
            return self._say(("plain_" if asked else "") + self.says)
        if state == "phone":
            self.handed = self.case["truth"]["living"] and self.rng.random() < 0.4
            return self._say("phone_yes" if self.handed else "phone_no")
        if state == "self_sure":
            if self.speaks_self or getattr(self, "handed", False):
                return self._say("sure_self")
            return self.rng.choice(SAYS["who_family"][who if who != "self" else "son"])
        if state == "grown_up":
            return self.rng.choice(["हाँ, मैं बड़ा हूँ", "Yes, I am 32", "haan"])
        if state in ("which", "safe"):                      # "do you know them?", and "is anybody hurting them?"
            return self.rng.choice(["हाँ, जानता हूँ", "Yes, I know them", "haan"] if state == "which" else ["नहीं नहीं, ऐसा कुछ नहीं है", "No, nobody", "nahi ji"])
        if state == "self_check":
            return self.case["relation_name_hi"] if self.rng.random() < 0.9 else "याद नहीं"
        if state == "self_year":
            return str(self.case["birth_year"] + self.rng.choice([0, 0, 1, -2, 4]))
        if state == "visit":
            return self._say("visit")
        if state == "other_death":
            r, t = self.case["death_record"], self.case["truth"]
            died = t.get("who_died") or (r["name"] if t["mixup"] and r and r["name"] != self.case["name"] else "")
            if died:
                return self.rng.choice(["हाँ, {n} का देहांत हुआ था", "haan, {n} guzar gayi thi", "Yes, {n} died"]).format(n=died)
            return self._say("other_no")
        if state == "sure_alive":
            return self._say("confirm") if self.says == "alive" else self._say("plain_dead")
        if state == "confirm_alive":
            return self._say("confirm") if self.says == "alive" else self._say("plain_dead")
        if state == "confirm_died":
            return self._say("confirm") if self.says == "dead" else self._say("not_dead")
        if state == "second":
            return self.next_number() or self._say("no_number")
        if state == "when_died":
            y, m = map(int, self.case["truth"]["died"].split("-")[:2])
            return self.rng.choice([f"{m}/{y}", f"{y} में", f"{['जनवरी','फ़रवरी','मार्च','अप्रैल','मई','जून','जुलाई','अगस्त','सितंबर','अक्टूबर','नवंबर','दिसंबर'][m - 1]} {y}"])
        if state == "certificate":
            return self._say("cert_yes" if self.case["death_record"] else "cert_no")
        return self._say("vague")
