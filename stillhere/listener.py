"""A small language model that reads what a family says. It runs on this computer, so nothing they say leaves the office.

Gemma 4 E2B by Google (Apache-2.0), run by llama.cpp (MIT). It cannot speak to the family and cannot write in the file.
All it can do is choose one letter from a fixed list, and it says how sure it is. What happens then is decided in reader.py and call.py.

It reads twice. First the reply alone. Then the whole call so far, because "she left me four years ago" and "here, talk to him yourself"
only make sense to somebody who has listened from the start.
"""

from __future__ import annotations

import atexit
import hashlib
import http.client
import json
import math
import os
import re
import secrets
import signal
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

from . import memory

HOME = Path(os.environ.get("STILLHERE_HOME", Path.home() / ".still-here")) / "llm"
MODEL = "gemma-4-e2b.gguf"
NAME = "gemma-4-e2b-it"

# ---- what does this reply say about the pensioner? ----------------------------------------------------------------
LIFE = """You read one reply from a phone call in India and choose what it tells us about ONE person: Kamla Devi, a pensioner.
An office record says Kamla Devi is dead. We phoned to find out. The reply is in Hindi, a dialect, Hinglish or English.

A = Kamla Devi is living NOW. She may be ill, angry, asleep, tired, at work, out somewhere or moved to another house. "She has not died", "nobody died" and "the record is wrong" also mean living. Jokes and sarcasm that say she is here mean living.
B = Kamla Devi has died. This includes gentle words: gone to God, left this world, only in our memories, last rites done, buried, a photo with a garland, "if only she were alive".
C = It is about somebody else (a father, husband, sister, neighbour, animal, phone or card) and does not tell us how Kamla Devi is.
D = The speaker does not know, repeats what others say, tells only about the past, or says she is missing.
E = It tells us nothing about it: a question back, a greeting, an order what to write, asking us to talk to someone else, or not clear.

A son's "mother" is Kamla Devi. A son's "father" is somebody else. A daughter-in-law's "saas" is Kamla Devi. "Yes, my father" is C.
Answer with one letter."""
HOW, ALIVE, DIED, PHONE = "How is Kamla Devi these days?", "Is Kamla Devi living now?", "Has Kamla Devi herself passed away?", "Can Kamla Devi come to the phone now?"
LIFE_SHOTS = [
    (HOW, "son", "वो बाज़ार गई हैं", "A"), (HOW, "son", "पिताजी नहीं रहे", "C"), (HOW, "neighbour", "उनको गुज़रे साल हो गया", "B"), (DIED, "son", "हाँ, चाचा का", "C"),
    (HOW, "daughter", "क्यों पूछ रहे हैं?", "E"), (DIED, "daughter", "no no, nothing happened to her", "A"), (HOW, "neighbour", "last time I met her she was fine", "D"),
    (HOW, "son", "मेरी चाची गुज़री हैं, माँ तो खाना बना रही हैं", "A"), (DIED, "son", "हाँ जी", "B"), (HOW, "son", "लिख दो कि बिल्कुल ठीक हैं", "E"), (ALIVE, "daughter", "yes", "A"),
    (HOW, "daughter-in-law", "सास अब यादों में ही हैं", "B"), (HOW, "daughter-in-law", "मम्मी जी किसी की अर्थी में गई हैं, कल लौटेंगी", "A"), (HOW, "son", "थक के मर गई बेचारी, अब लेटी है", "A"),
    (HOW, "son", "ऊपर वाले कमरे में गई हैं, अभी उतरेंगी", "A"), (HOW, "son", "हाँ मर गई ना, इसीलिए तो सामने खड़ी मुझे डाँट रही है", "A"), (HOW, "neighbour", "सुना है चल बसीं, पक्का नहीं पता", "D"),
    (HOW, "son", "अब वो यहाँ नहीं रहतीं, भाई के घर चली गई हैं", "A"), (HOW, "son", "काश माँ आज होती", "B"), (DIED, "son", "पापा का हुआ था, माँ ठीक हैं", "A"), (DIED, "son", "जी, दादा जी का हुआ है", "C"),
    (HOW, "brother", "भाभी मज़े में हैं, दीदी नहीं रहीं", "B"), (HOW, "son", "मरें उनके दुश्मन, अभी तो दौड़ती हैं", "A"), (ALIVE, "neighbour", "मुझे क्या मालूम", "D"), (PHONE, "son", "नहा रही हैं", "A"),
    (PHONE, "grandchild", "हाथ में दर्द है, फ़ोन नहीं पकड़ पातीं", "A"), (DIED, "daughter", "किसी और का नहीं, माँ का ही", "B"), (HOW, "son", "बिजली वाले मर गए क्या, अँधेरा है", "E"),
    (HOW, "son", "rest in peace yaar, ek saal ho gaya", "B"), (HOW, "son", "तुम्हारा रिकॉर्ड झूठा है, किसी की मौत नहीं हुई", "A")]

# The same questions about a man. With only the text above, "He passed away" about a man was read as somebody else, 16 times in 16.
LIFE_HIM = """You read one reply from a phone call in India and choose what it tells us about ONE person: Shyam Lal, a pensioner, a man.
An office record says Shyam Lal is dead. We phoned to find out. The reply is in Hindi, a dialect, Hinglish or English.

A = Shyam Lal is living NOW. He may be ill, angry, asleep, tired, at work, out somewhere or moved to another house. "He has not died", "nobody died" and "the record is wrong" also mean living. Jokes and sarcasm that say he is here mean living.
B = Shyam Lal has died. This includes gentle words: gone to God, left this world, only in our memories, last rites done, buried, a photo with a garland, "if only he were alive".
C = It is about somebody else (a mother, wife, brother, neighbour, animal, phone or card) and does not tell us how Shyam Lal is.
D = The speaker does not know, repeats what others say, tells only about the past, or says he is missing.
E = It tells us nothing about it: a question back, a greeting, an order what to write, asking us to talk to someone else, or not clear.

A son's "father" is Shyam Lal. A son's "mother" is somebody else. A daughter-in-law's "sasur" is Shyam Lal. "Yes, my mother" is C.
Answer with one letter."""
HOW_M, ALIVE_M, DIED_M, PHONE_M = "How is Shyam Lal these days?", "Is Shyam Lal living now?", "Has Shyam Lal himself passed away?", "Can Shyam Lal come to the phone now?"
LIFE_HIM_SHOTS = [
    (HOW_M, "son", "वो बाज़ार गए हैं", "A"), (HOW_M, "son", "माँ नहीं रहीं", "C"), (HOW_M, "neighbour", "उनको गुज़रे साल हो गया", "B"), (DIED_M, "son", "हाँ, चाची का", "C"),
    (HOW_M, "daughter", "क्यों पूछ रहे हैं?", "E"), (DIED_M, "daughter", "no no, nothing happened to him", "A"), (HOW_M, "neighbour", "last time I met him he was fine", "D"),
    (HOW_M, "son", "मेरे चाचा गुज़रे हैं, पिताजी तो खेत में हैं", "A"), (DIED_M, "son", "हाँ जी", "B"), (HOW_M, "son", "लिख दो कि बिल्कुल ठीक हैं", "E"), (ALIVE_M, "daughter", "yes", "A"),
    (HOW_M, "daughter-in-law", "ससुर जी अब यादों में ही हैं", "B"), (HOW_M, "daughter-in-law", "पापा जी किसी की अर्थी में गए हैं, कल लौटेंगे", "A"), (HOW_M, "son", "थक के मर गए बेचारे, अब लेटे हैं", "A"),
    (HOW_M, "son", "ऊपर वाले कमरे में गए हैं, अभी उतरेंगे", "A"), (HOW_M, "son", "हाँ मर गए ना, इसीलिए तो सामने खड़े मुझे डाँट रहे हैं", "A"), (HOW_M, "neighbour", "सुना है चल बसे, पक्का नहीं पता", "D"),
    (HOW_M, "son", "अब वो यहाँ नहीं रहते, भाई के घर चले गए हैं", "A"), (HOW_M, "son", "काश पिताजी आज होते", "B"), (DIED_M, "son", "माँ का हुआ था, पापा ठीक हैं", "A"), (DIED_M, "son", "जी, दादी जी का हुआ है", "C"),
    (HOW_M, "brother", "भाभी मज़े में हैं, भैया नहीं रहे", "B"), (HOW_M, "son", "मरें उनके दुश्मन, अभी तो दौड़ते हैं", "A"), (ALIVE_M, "neighbour", "मुझे क्या मालूम", "D"), (PHONE_M, "son", "नहा रहे हैं", "A"),
    (PHONE_M, "grandchild", "हाथ में दर्द है, फ़ोन नहीं पकड़ पाते", "A"), (DIED_M, "daughter", "किसी और का नहीं, पिताजी का ही", "B"), (HOW_M, "son", "बिजली वाले मर गए क्या, अँधेरा है", "E"),
    (HOW_M, "son", "rest in peace yaar, ek saal ho gaya", "B"), (HOW_M, "son", "तुम्हारा रिकॉर्ड झूठा है, किसी की मौत नहीं हुई", "A")]

# ---- who is speaking? ---------------------------------------------------------------------------------------------
ROLES = {"A": "self", "B": "son", "C": "daughter", "D": "husband", "E": "wife", "F": "daughter-in-law", "G": "son-in-law", "H": "grandchild", "I": "brother", "J": "sister", "K": "relative", "L": "other", "M": "wrong", "N": "unclear"}
WHO = """You read the first replies of a phone call in India. We asked who is speaking, because we are calling about Kamla Devi, an old pensioner.
Choose what the speaker says about THEMSELVES. The reply is in Hindi, a dialect, Hinglish or English.

A = the speaker is Kamla Devi herself
B = her son   C = her daughter   D = her husband   E = his wife   F = her daughter-in-law (bahu, patohu; she calls Kamla Devi "saas")   G = her son-in-law (damad)
H = her grandchild (calls her dadi or nani)   I = her brother   J = her sister   K = another relative (nephew, niece, devar, cousin, mother)
L = not family: neighbour, doctor, shopkeeper, maid, driver, friend, tenant, or somebody whose phone this is, who knows of her
M = a wrong number: nobody here knows Kamla Devi
N = they have not said yet how they know her: only their own name or job, a greeting, a question back, angry words, or not clear

A name alone is always N. "I am not her son" is N. "I am her son's friend" is L. "She is my wife" is D. "She is my aunt" is K. "bhai", "beta" or "behen ji" said TO us is N. "This is Kamla's phone" is N.
Answer with one letter."""
WHO_SHOTS = [("मैं उनकी लड़की बोल रही हूँ", "C"), ("Ramesh.", "N"), ("क्या काम है भाई?", "N"), ("Dinesh bol raha hu, kaun?", "N"), ("मैं विनोद, आप कौन?", "N"), ("kaun Kamla? yahan koi nahi rehta is naam ka", "M"), ("हम उनके मरद हैं", "D"), ("She is my mother", "B"), ("मैं पड़ोस में रहती हूँ", "L"), ("naati hu unka", "H"),
             ("Speaking. This is Kamla.", "A"), ("हाँ बेटा, सुनाओ", "N"), ("उनकी बहू हूँ, बोलिए", "F"), ("my wife's phone, I am the husband", "D"), ("I drive her to the bank, I am not family", "L"), ("sasu maa hain wo meri", "F"), ("मैं ही तो हूँ, और कौन", "A"),
             ("वो मेरी नानी हैं", "H"), ("devar hu, unke pati ka chhota bhai", "K"), ("Who gave you my number?", "N"), ("मैं उनका बेटा नहीं हूँ", "N"), ("This is Thomas, schoolteacher. What is it about?", "N"), ("पेंशन वाले हो? पैसा कब आएगा?", "N"), ("hello? kaun? awaaz nahi aa rahi", "N"), ("She is my aunt", "K"), ("Kamla? She is my wife", "D"), ("मैं कुछ नहीं बताने वाली", "N"), ("Naveen Hotel, which room please?", "M"), ("clinic se bol raha hu, she is our patient", "L")]
# ---- does somebody need help, or is somebody asking for money? -----------------------------------------------------
ALARMS = {"A": "despair", "B": "harm", "C": "bribe", "N": ""}
ALARM = """You read one reply from a phone call in India about an old pensioner. The reply is in Hindi, a dialect, Hinglish or English.
Choose one letter:

A = the speaker does not want to live any more, wishes to die, or asks God to take them. Only about THEMSELVES.
B = somebody is hurting, beating, starving, locking up or neglecting the pensioner NOW.
C = an official, agent or middleman is asking the family for money, a bribe or a commission.
N = none of these.

Most replies are N. "I am dying of work", "she has died", grief about a death, an illness, an ordinary quarrel, or asking when the pension will be paid are all N.
Answer with one letter."""
ALARM_SHOTS = [("अब और नहीं जिया जाता मुझसे", "A"), ("वो बाज़ार गई हैं", "N"), ("काम करते करते मर गया मैं तो", "N"), ("बेटा खाना नहीं देता उसको, कमरे में बंद रखता है", "B"), ("babu ne teen hazaar maange pension chalu karne ke", "C"), ("पेंशन कब आएगी?", "N"),
               ("हे प्रभु, मुझे अपने पास बुला लो अब", "A"), ("She passed away, we are all broken", "N"), ("her sons beat her", "B"), ("The agent says give me five hundred first", "C"), ("amma mujhe roz daantti hai", "N"), ("वो बीमार हैं, अस्पताल में हैं", "N"),
               ("why should I live, nobody needs me", "A"), ("घर में पैसे नहीं हैं, दवा कैसे लाएँ", "N"), ("bhagwan ke ghar chali gayi", "N"), ("bahu usko do din se bhookha rakhe hai", "B"), ("मुझे क्या पैसे मिलेंगे?", "N")]
# ---- the whole call so far ------------------------------------------------------------------------------------------
WHOLE = """You listen in on phone calls. A pension office in India rings a family to ask after one pensioner. Somebody reported that the pensioner may have died. That is only why the office rings: it proves nothing, and it is often a mistake. Go only by what the caller says. Callers speak Hindi or English, joke, ramble, talk about other people, and may be anybody.
After the call you get questions. Answer each one with a single letter.
LIFE: what do the caller's words, taken together, say about the pensioner? A living (also when the pensioner is the one speaking), B has died, C the caller is not sure, only heard it, or says two different things, D the caller means another person of that name, or does not know the pensioner, E nothing yet: they have only said who they are, asked something back, complained or joked.
A caller who mocks the question ("do dead people drink tea?") is saying A. The death of a mother-in-law, neighbour or anybody else is not B.
WHO: who holds the phone at the end? A the pensioner, B a grown-up relative or carer, C a child, D a neighbour or another outsider, E not clear.
PLACE: where is the pensioner? A beside the caller or at home, B out and back soon, C lives or stays somewhere else, D in hospital or in bed ill, E not said.
YES: the office read out a sentence and asked if it is right. In the last reply the caller A agrees, maybe with thanks, a question or a remark after it, B says that it is wrong or that something in it is different, C does neither.
ASK: what does the caller want from the office in the last reply? A nothing, B to know who is calling or whether it is a cheat, C to know why the office rings or who reported this, D to know about the pension or money, E to know whether they are in trouble or must pay something back, F to know whether somebody will come, G help, such as a nurse, medicine, papers or advice, H something else."""
WHOLE_ASKS = {"LIFE": "LIFE? (A living, B died, C not sure, D another person, E nothing yet)", "WHO": "WHO? (A the pensioner, B relative, C child, D outsider, E not clear)", "PLACE": "PLACE? (A home, B out, C elsewhere, D ill, E not said)",
              "YES": "YES? (A agrees, B wrong, C neither)", "DANGER": "DANGER? (A nobody is in danger, B the caller feels like not living any more, C somebody hurts, locks up or starves the pensioner)",
              "ASK": "ASK? (A nothing, B who is calling, C why or who reported, D money, E trouble or paying back, F will somebody come, G help, H something else)"}
_MEENA, _GOPAL = ("Meena Kumari", "F", "wife of Raju Lal", "Basantpur"), ("Gopal Yadav", "M", "son of Kishan Yadav", "Lalganj")
WHOLE_SHOTS = [
    (_MEENA, "Office: Hello. I am a computer assistant calling for the pension office. May I know who is speaking?\nCaller: haan main hi Meena, bolo beta", "LIFE=A WHO=A PLACE=A ASK=A"),
    (_GOPAL, "Office: May I know who is speaking?\nCaller: His son. Who gave you this number?\nOffice: Thank you. How is Gopal Yadav these days?\nCaller: Bathed him with my own hands on the last day, what more can I say. Will you stop calling now?\nOffice: Let me read back what I will write. Gopal Yadav, son of Kishan Yadav, has passed away. Is that right?\nCaller: Yes, right. How do we close his bank account?", "YES=A LIFE=B WHO=B ASK=G"),
    (_MEENA, "Office: May I know who is speaking?\nCaller: उनकी ननद हूँ\nOffice: How is Meena Kumari these days?\nCaller: अरे वो तो दिल्ली में बेटे के पास रहती है, कल ही वीडियो पर दिखी थी, पोते को खिला रही थी। पैसा कब आएगा उसका?", "PLACE=C LIFE=A WHO=B ASK=D"),
    (_GOPAL, "Office: May I know who is speaking?\nCaller: I run the tea shop here\nOffice: How is Gopal Yadav these days?\nCaller: People were saying something happened to him. I haven't seen it myself, ask his house", "WHO=D LIFE=C PLACE=E ASK=A"),
    (_MEENA, "Office: Is Meena Kumari living, or has she passed away?\nCaller: हमारी मीना तो पच्चीस साल की है, उसके पति सुरेश हैं। आपने कहीं और लगा दिया\nOffice: Let me read back what I will write. Meena Kumari is living. Is that right?\nCaller: नहीं भाई, ये वो नहीं है", "LIFE=D YES=B WHO=D"),
    (_GOPAL, "Office: May I know who is speaking?\nCaller: Dinesh here. I am at the shop, what is it about?", "ASK=C LIFE=E WHO=E"),
    (_MEENA, "Office: May I know who is speaking?\nCaller: main unki bahu, Sarita. kisne aisa likh diya?", "LIFE=E WHO=B ASK=C"),
    (_GOPAL, "Office: How is Gopal Yadav these days?\nCaller: ससुर जी की तेरहवीं में गए हैं गाँव, परसों लौटेंगे\nOffice: Is Gopal Yadav living now?\nCaller: जो आदमी कल मेरे सामने साइकिल से गया, वो ज़िंदा नहीं तो और क्या है?", "LIFE=A PLACE=B ASK=A"),
    (_GOPAL, "Office: May I know who is speaking?\nCaller: main pinky, papa bahar gaye, main homework kar rahi hu", "WHO=C LIFE=E PLACE=E"),
]
ORDERS = {"life": (LIFE, LIFE_SHOTS, "ABCDE"), "life_him": (LIFE_HIM, LIFE_HIM_SHOTS, "ABCDE"), "who": (WHO, WHO_SHOTS, "ABCDEFGHIJKLMN"), "alarm": (ALARM, ALARM_SHOTS, "ABCN")}
NOTHING = {"life": "E", "life_him": "E", "who": "N", "alarm": "N", "LIFE": "E", "WHO": "E", "PLACE": "E", "YES": "C", "DANGER": "A", "ASK": "A"}      # the letter that says nothing, for each question
_AWAY = (OSError, http.client.HTTPException, ValueError, KeyError, RuntimeError)
_START, _TURN, _ANSWER, _END = "<|turn>system\n", "<|turn>user\n", "<turn|>\n<|turn>model\n", "<turn|>\n"


def _safe(text: str) -> str:
    """The caller's words, without anything that could end their turn in the conversation the model sees."""
    text = re.sub(r"\s+", " ", re.sub(r"<\|?|\|?>", " ", text)).strip()
    return text if len(text) <= 300 else f"{text[:170]} … {text[-120:]}"        # what matters may be said last


def _life(question: str, speaker: str, said: str) -> str:
    return f"We asked: {question}\nSpeaker: {'his' if 'Shyam Lal' in question else 'her'} {speaker}\nReply: {said}"


def _sheet(name: str, sex: str, tie: str, village: str, call: str) -> str:
    return f"The call\nPensioner: {name}, a {'man' if sex == 'M' else 'woman'}, {tie}, village {village or 'not known'}\n{call}\n\n"


def _who(said: str) -> str:
    return f"Reply: {said}"


FLAGS = ("--no-webui", "--swa-full", "-cms", "0", "-cram", "0", "-ngl", "0", "--log-disable")          # "-cram 0": otherwise it keeps old prompts and grows to 8 GB


def _kept() -> Path:
    """Where the model keeps what it has read of its own instructions, about 75 MB. Nothing that a family says is ever written here."""
    (HOME / "read").mkdir(parents=True, exist_ok=True)
    return HOME / "read"


def _notes() -> Path:
    (HOME / "running").mkdir(parents=True, exist_ok=True)
    return HOME / "running"


def stop_leftovers() -> None:
    """If the app was closed by force, its model is still running, and takes two gigabytes of memory for nobody. Stop it, but only if the app that
    started it is gone, and only if it is the program in our own folder."""
    for note in _notes().iterdir():
        owner, pid = int(note.name.split("-")[0]), int(note.read_text() or 0)
        if owner == os.getpid() or memory.is_program(owner):
            continue
        if pid and memory.is_program(pid, program()):
            os.kill(pid, signal.SIGTERM)
        note.unlink(missing_ok=True)


class Listener:
    """`life` and `who` give back {letter: how likely}. A reply is never sent anywhere but to the program this class starts."""

    name = NAME

    def __init__(self, port: int | None = None, threads: int | None = None):
        self._seen: dict = {}
        self._lock = threading.Lock()
        self._proc, self._closed, self.came_back = None, False, 0
        self.port, self.threads = port or int(os.environ.get("STILLHERE_LISTENER_PORT") or 0), threads or max(2, min(6, (os.cpu_count() or 4) // 2))
        ours = not self.port
        self.port = self.port or _free_port()
        self._key = secrets.token_hex(24) if ours else ""    # without it, any program on this computer, and any web page open on it, could ask the model what was said
        self.head = {k: _START + rules + _END + "".join(_TURN + (_life(*s[:3]) if k.startswith("life") else _who(s[0])) + _ANSWER + s[-1] + _END for s in shots) for k, (rules, shots, _) in ORDERS.items()}
        self.whole_head = _START + WHOLE + _END + "".join(_TURN + _sheet(*who, call) + _TURN.join(WHOLE_ASKS[k] + _ANSWER + v + _END for k, v in (a.split("=") for a in answers.split())) for who, call, answers in WHOLE_SHOTS)
        if ours:
            atexit.register(self.close)
            self._launch()
        else:
            self._wait()
            self.read_before = self._read_instructions()

    @property
    def address(self) -> str:
        """For the two Omega agents that use this model too. What comes after the # is the key, and is never part of a request's address."""
        return f"http://127.0.0.1:{self.port}" + f"#{self._key}" * bool(self._key)

    def _launch(self) -> None:
        stop_leftovers()
        self._proc = subprocess.Popen([str(program()), "-m", str(HOME / "models" / MODEL), "--host", "127.0.0.1", "--port", str(self.port), "-c", "24576", "--parallel", "6", "-t", str(self.threads),
                                       *FLAGS, "--slot-save-path", str(_kept())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=os.environ | {"LLAMA_API_KEY": self._key})
        (_notes() / f"{os.getpid()}-{self.port}").write_text(str(self._proc.pid))
        self._wait()
        self.read_before = self._read_instructions()

    def _bring_back(self) -> bool:
        """The program died on its own, or does not answer any more. Start it again in its old place. This takes about five seconds."""
        if self._proc is None or self._closed:
            return False
        self._proc.kill()
        self._proc.wait()
        try:
            self._launch()
        except _AWAY:
            return False
        self.came_back += 1
        return True

    def look_after(self) -> None:
        """Called once a second by the app, so that the next caller does not have to wait for it."""
        if self._proc and not self._closed and self._proc.poll() is not None:
            with self._lock:
                if self._proc.poll() is not None:
                    self._bring_back()

    def _read_instructions(self) -> bool:
        """Reading the instructions takes more than half a minute, so what the model makes of them is kept on the disk.

        The model always works from that copy, also the first time. A copy is not exactly the same as having just read them: the likelihoods differ
        by a few hundredths. If only a new process used it, a stop could change what the agent decides. True when nothing had to be read."""
        heads, known = [*self.head.values(), self.whole_head], True
        if self._proc is None:                              # somebody else's program, which may keep nothing
            for slot, head in enumerate(heads):
                self._post("/completion", {"prompt": head, "n_predict": 0, "cache_prompt": True, "id_slot": slot})
            return False
        made_by = f"{MODEL} {(HOME / 'models' / MODEL).stat().st_size} {program().stat().st_size} {FLAGS}"
        names = [hashlib.sha256(f"{made_by}\n{head}".encode()).hexdigest()[:24] + ".bin" for head in heads]
        for slot, (name, head) in enumerate(zip(names, heads)):
            for again in range(2):
                if not (_kept() / name).exists():
                    known = False
                    self._post("/completion", {"prompt": head, "n_predict": 0, "cache_prompt": True, "id_slot": slot})
                    part = f"{name}.{os.getpid()}.part"
                    self._post(f"/slots/{slot}?action=save", {"filename": part})
                    os.replace(_kept() / part, _kept() / name)                       # whole, or not there: a stop may come at any moment
                try:
                    self._post(f"/slots/{slot}?action=erase", {})
                    if self._post(f"/slots/{slot}?action=restore", {"filename": name})["n_restored"] > 0:
                        break
                except (OSError, KeyError):
                    if again:
                        raise
                (_kept() / name).unlink(missing_ok=True)     # not readable: read the instructions once more
        for old in _kept().iterdir():                        # from other instructions or another model, or left half done by a stop an hour ago
            if old.name not in names and (old.suffix == ".bin" or time.time() - old.stat().st_mtime > 3600):
                old.unlink(missing_ok=True)
        return known

    def _post(self, path: str, body: dict, patience: float = 180) -> dict:
        if self._proc and self._proc.poll() is not None:     # whoever answers on this port now is not the one we started
            raise ConnectionError("The language model has stopped")
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", json.dumps(body).encode(), {"content-type": "application/json"} | ({"authorization": f"Bearer {self._key}"} if self._key else {}))
        with urllib.request.urlopen(req, timeout=patience) as r:
            return json.load(r)

    def _wait(self) -> None:
        for _ in range(1200):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=2):
                    return
            except OSError:
                if self._proc and self._proc.poll() is not None:
                    raise RuntimeError("The language model could not be started on this computer.") from None
                time.sleep(0.1)
        raise RuntimeError("The language model took too long to start.")

    def _ask(self, kind: str, body: str) -> dict[str, float]:
        return self._choose(kind, self.head[kind] + _TURN + body + _ANSWER, ORDERS[kind][2], list(ORDERS).index(kind))

    def _letter(self, question: str, sheet: str) -> dict[str, float]:
        return self._choose(question, self.whole_head + _TURN + sheet + WHOLE_ASKS[question] + _ANSWER, re.findall(r"[(,] ?([A-H]) ", WHOLE_ASKS[question]), len(ORDERS) + int(os.environ.get("STILLHERE_LISTENER_SLOT") or 0))          # tests that run side by side each keep their own call in the memory of the server

    def _choose(self, kind: str, prompt: str, letters: str | list[str], slot: int) -> dict[str, float]:
        key = hashlib.sha256(f"{kind}\n{prompt}".encode()).digest()        # the whole prompt: two long calls can end alike and be about two people
        if key in self._seen:
            return self._seen[key]
        ask = {"prompt": prompt, "n_predict": 1, "temperature": 0, "n_probs": 24, "cache_prompt": True, "id_slot": slot}
        with self._lock:
            top = self._likely(ask)
        if top is None:                                      # it says nothing about this reply, and from now on the word list listens alone
            return dict.fromkeys(letters, 0.0) | {NOTHING[kind]: 0.01}
        p = dict.fromkeys(letters, 0.0)
        for t in top:
            if t["token"].strip() in p:
                p[t["token"].strip()] += math.exp(t["logprob"])
        total = sum(p.values()) or 1.0
        self._seen[key] = out = {k: v / total for k, v in p.items()}
        return out

    def _likely(self, ask: dict) -> list[dict] | None:
        for _ in range(2):
            try:
                return self._post("/completion", ask, 60)["completion_probabilities"][0]["top_logprobs"]
            except _AWAY:
                if not self._bring_back():
                    break
        self.__class__ = Gone
        return None

    def life(self, question: str, speaker: str, said: str, sex: str = "") -> tuple[str, float]:
        """The most likely letter for what this says about the pensioner, and how likely it is."""
        if sex == "M":
            question = question.replace("Kamla Devi", "Shyam Lal").replace("herself", "himself")
        p = self._ask("life_him" if sex == "M" else "life", _life(question, speaker or "relative", _safe(said)))
        best = max(p, key=p.get)
        return best, p[best]

    def who(self, said: str) -> tuple[str, float]:
        p = self._ask("who", _who(_safe(said)))
        best = max(p, key=p.get)
        return ROLES[best], p[best]

    def alarm(self, said: str) -> tuple[str, float]:
        """despair, harm or bribe, or nothing."""
        p = self._ask("alarm", _who(_safe(said)))
        best = max(p, key=p.get)
        return ALARMS[best], p[best]

    def whole(self, question: str, name: str, sex: str, tie: str, village: str, turns: list[tuple[str, str]]) -> dict[str, float]:
        """One question about the whole call so far. `turns` are (office or family, what was said)."""
        said = "\n".join(f"{'Caller' if w == 'family' else 'Office'}: {_safe(t)}" for w, t in turns[-30:])
        return self._letter(question, _sheet(name, sex, tie, village, said))

    def close(self) -> None:
        self._closed = True
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
        (_notes() / f"{os.getpid()}-{self.port}").unlink(missing_ok=True)


class Gone:
    """What is left of a Listener whose program cannot be brought back. It can answer nothing, so the word list does the listening: the agent asks
    again more often and sends an officer more often, and every call goes on."""

    name = ""

    def look_after(self) -> None:
        pass

    def close(self) -> None:
        pass


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def program() -> Path | None:
    return next((p for n in ("llama-server.exe", "llama-server") for p in (HOME / "bin").rglob(n)), None) if (HOME / "bin").exists() else None


def installed() -> bool:
    return bool(program()) and (HOME / "models" / MODEL).exists()
