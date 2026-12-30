"""The strictest rule in the project: is this a yes to the sentence that we have just read out?

Nothing goes into a case file as "is living" or "has passed away" without it. On 26 December 2026 a tester showed that an older
rule took 61 of 125 odd replies for a yes to a death, "Yes, she moved to Delhi last month" among them. So the rule was turned
around. It does not look for what speaks against a yes. It asks that every word in the reply can be explained, and whatever
is left over is asked again. The language model may only stop a yes here. It can never make one.

One way round it was added on the same day, because "Yes, that is right. Will you ring again? I have nobody to talk to" was asked again and
again: see opens_with_yes() and Call._heard_yes()."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from .reader import (_SENDS_US, _AT_REST, _BESIDES, _CERT, _COUNT, _HALF_A_NO, _HOW_OFTEN, _L, _LIVING, _LIVING_WORD, _MONTHS, _NUM, _ONLY_SO, _RIGHT, _WHO_DIED, _any,
                     DIED, GENTLE, LIVES, NO, TELLS_WHEN, digits, UNSURE, YES, about_life, agrees, plain, whom, words)


def confirms(model, reply: str, statement: str, speaker: str = "", sex: str = "") -> str:
    """yes, no, someone_else, different or unclear, to "X is living, is that right?" ("alive") or "X has passed away, is that right?" ("died")."""
    text = plain(_HOW_OFTEN.sub(" ", reply))
    if _NOT_RIGHT.search(text) and not _RIGHT.search(_NOT_RIGHT.sub(" ", text)):
        return "no"
    if _HALF_A_NO.fullmatch(text):
        return "unclear"
    a = agrees(model, reply, statement, speaker, sex)
    if a == "someone_else" and _CERT.search(text) and not DIED.search(_CERT.sub(" ", text)) and not LIVES.search(text):
        return "unclear"                                    # "Yes, there is a certificate" is not about another person
    if a in ("no", "someone_else"):
        return a
    if plain_yes(model, text, statement, speaker, sex) or a == "yes" and _in_their_own_words(model, reply, text, statement, speaker, sex):
        return "yes"
    living = words(reply, speaker, sex) == "alive" and _LIVING_WORD.search(text) and not _NO_LONGER.search(_ours(text, speaker, sex)) and not WAITS.search(text)
    if statement == "alive" and living:                     # "Haan bhai, zinda hain, khet mein hain"
        return "yes" if about_life(model, reply, speaker, sex, "sure_alive").answer == "alive" and not NO.search(text) else "unclear"
    return "no" if living else "unclear"


_CLEARLY_RIGHT_WORDS = r"(?:right|correct|true|सही|सच|sahi|sach)"


def opens_with_yes(reply: str, statement: str, speaker: str, sex: str) -> bool:
    """The reply begins with a clear yes, and no word after it speaks against the sentence we read out. Not enough on its own: call.py also asks the model."""
    text = _TOLD_YOU.sub(" ", _HAILS_US.sub(r"\1", plain(_HOW_OFTEN.sub(" ", reply))))
    clear = says_yes_first(reply, statement, speaker, sex)
    if clear:                                               # after "Yes, that is right." they may ask for a correction, or wish us well
        first, *others = re.split(r"(?<=[.!?।])\s+", text.strip())
        text = " ".join([first, *(s for s in others if not _TO_US.search(s) or any(x.search(s) for x in (DIED, GENTLE, LIVES, _LIVING_WORD, _MISTAKE)))])
    parts = [p.strip() for p in re.split(r"[.!?।,;…]+", text) if re.search(rf"[{_L}]", p)]
    if not parts:
        return False
    first, opening = parts[0], ". ".join(parts[:2])
    if re.match(r"[^.!।]*\?", reply) or _RIGHT_THING.search(plain(reply)):        # "Yes, this is the right number"
        return False                                        # "Is that right? She was fine yesterday"
    right = _CLEARLY_RIGHT.search(first) or YES.match(first) and len(first.split()) <= 3 and len(parts) > 1 and _CLEARLY_RIGHT.search(parts[1])
    if not YES.match(first) and not _CLEARLY_RIGHT.search(first) or NO.search(first) or _HALF_A_NO.fullmatch(first) or _WHAT_WHO.search(first):
        return False
    if _BUT.search(text) or _GO_ON.search(text) or UNSURE.search(text) or WAITS.search(opening) or _MISTAKE.search(opening if right else text):
        return False
    sentences = re.split(r"(?<=[.!?।])\s+", text)
    n = 1 + next((i for i, s in enumerate(sentences) if _CLEARLY_RIGHT.search(s)), 0)
    if any(elsewhere for _, elsewhere in whom(" ".join(sentences[:n]), speaker, sex)):
        return False                                        # "Yes, that is right about my aunt"
    for p, elsewhere in whom(" ".join(sentences[n:]), speaker, sex):       # "Yes, that is right. My aunt is alone now" says something new. "It was my aunt" does not
        p = _CERT.sub(" ", p)
        if (elsewhere or _MY_SOMEBODY.search(p)) and (len(p.split()) < 4 or _IT_WAS.search(p) or any(x.search(p) for x in (DIED, GENTLE, LIVES, _LIVING_WORD))):
            return False
    said = words(" ".join(s for s in re.split(r"(?<=[.!?।])\s+", reply) if not (_CERT.search(plain(s)) and ("?" in s or re.match(r"(?i)\W*(?:what|how|where|who)\b", s)))), speaker, sex)       # "What do I do for the death certificate?" says nothing about who has died
    if statement == "alive":
        return said in ("alive", "none") and not (_NOT_NOW_ANY_MORE if clear else _NO_LONGER).search(text)      # "Yes, living. That is right. She was crying about it"
    # A death needs more than "yes": the word "right", or their own word for the death
    if said != "died" and any(_PAY.search(p) for p in re.split(r"(?<=[.!?।])\s+|,\s*", reply) if not p.rstrip().endswith("?")):
        return False                                        # "That's right, our pension has been stopped"
    return said in ("died", "none") and not _WELL_NOW.search(text) and not _LIVING_WORD.search(text) and bool(right or said == "died")


# a correction for the paper, or a word for us
_TO_US = _any(r"spell\w*", r"(?:please|kindly) (?:write|correct|change|note)[\w ]*", r"get (?:it|this|that) (?:corrected|fixed|done)", r"take care[\w ]*", r"god bless[\w ]*", r"तू|तेर[ीेा]|तुम|तुम्हार\S*", r"(?:tu|ter[iea]|tum|tumha+r\w*)")
# what still speaks against "is living" when a clear yes came first
_NOT_NOW_ANY_MORE = _any(r"used to|till|until|no longer|in (?:our|my) (?:hearts?|memor\w+)|gone|left us|burn\w*|buried|cremat\w*|ashes|(?:was|were) (?:alive|living|here|fine|well|good|healthy)|had been|once|last (?:year|month|week)", r"तक|याद\S*|माला|ऊपर\s*से|दिल\S*\s*में|जला\S*|थ[ीेा]|थीं", r"tak|ya+d\w*|ma+la|upar\s*se|jala\w*|thi+n?|tha|the(?=\s*(?:$|[.,!?।]))")
_MY_SOMEBODY = _any(r"(?:my|our) \w+", r"(?:मेर|हमार)[ीेा]\s+(?!नाम)\S+", r"(?:mer|hama+r)[iea]\s+(?!na+m)\w+")      # their own word for the pensioner is "she" by now, so this is another person
_IT_WAS = _any(r"(?:मेर|हमार)\S*\s+\S+\s+(?:थ[ीेा]ं?|है|हैं)\s*(?:वो|वह)", r"(?:mer|hama+r)\w*\s+\w+\s+(?:th[iae]n?|hai+n?)\s*(?:wo|woh)", r"the one", r"(?:it|that|this)(?:'s| was| is)", r"(?:i|we) (?:mean|meant|thought)", r"(?:वो|वह|ये|यह)\s*(?:तो\s*)?(?:मेर|हमार|उनक|इनक)\S+", r"(?:wo|woh|ye|yeh)\s*(?:to\s*)?(?:mer|hama+r|unk|ink)\w+")
_TOLD_YOU = _any(r"for the (?:second|third|last|hundredth|\w+) time", r"(?:as )?i (?:have )?(?:already |just )?(?:told|said)(?: (?:you|that|it|this|so))*(?: (?:already|before|twice|once))?", r"(?:बता|बोल|कह)\s*(?:तो\s*)?(?:चुक\S*|दिया|दी)\s*(?:हूँ|हूं|है|ना)?", r"(?:bata|bol|keh|kah)\s*(?:to\s*)?(?:chuk\w*|diya|di)\s*(?:hu+n?|hai|na)?")
# "सही है बेटा" is said to us
_HAILS_US = re.compile(rf"((?:{YES.pattern}|{_CLEARLY_RIGHT_WORDS})(?:\s*(?:है|हैं|hai+n?))?\s+)(?:भाई|भैया|भइया|बेटा|बेटी|बेटे|बिटिया|दीदी|बहन|साहब|bhai|bhaiya|beta|beti|bete|didi|behe?n|sa+hab)(?=\s*(?:$|[.,!?।…;]))", re.I)
_RIGHT_THING = _any(r"(?:right|correct)\s*(?:number|address|house|home|place|name|family|person)", r"(?:number|address|name)\s*is\s*(?:right|correct)", r"(?:सही|ठीक)\s*(?:नंबर|नम्बर|घर|पता|नाम|जगह|आदमी)", r"(?:नंबर|नम्बर|पता|नाम)\s*(?:तो\s*)?(?:सही|ठीक)",
                    r"(?:sa+hi|sahee|thi+k)\s*(?:number|no|ghar|pata|na+m|jagah|a+dmi)", r"(?:number|pata|na+m)\s*(?:to\s*)?(?:sa+hi|thi+k)")
_GO_ON = _any(r"(?:i am|i'm) listening", r"go on|go ahead|continue|carry on", r"सुन\s*रह\S*|बोलत[ीे]\s*रह\S*|आगे\s*बोल\S*", r"sun\s*rah\w*|bolt[ie]\s*rah\w*|aage\s*bol\w*")
_PAY = re.compile(r"pension|money|पेंशन|पैस|paisa|paise", re.I)


_BUT = _any(r"but", r"however", r"except", r"although", r"though", r"लेकिन|मगर|पर\s*(?:वो|वह|ये|यह|हम|मैं)", r"lekin|magar|par\s*(?:wo|woh|ye|hum|main?)")


def _in_their_own_words(model, reply: str, text: str, statement: str, speaker: str, sex: str) -> bool:
    """"Yes madam, she is no more. We were all with her". They agree, they say it themselves, and both readers hear the same."""
    if "?" in text or UNSURE.search(text) or WAITS.search(text) or _MISTAKE.search(text) or (_WELL_NOW if statement == "died" else _NO_LONGER).search(text) or words(reply, speaker, sex) != statement:
        return False
    r = about_life(model, reply, speaker, sex, "how")
    return r.model == statement and r.sure >= 0.92


def says_yes_first(reply: str, statement: str, speaker: str, sex: str) -> bool:
    """Would the first sentence alone pass the strict rule? "Yes, that is right. How can she apply for the widow pension?" """
    text = _TOLD_YOU.sub(" ", _HAILS_US.sub(r"\1", plain(reply)))
    first = re.split(r"(?<=[.!?।])\s+", text.strip())[0]
    return not first.endswith("?") and plain_yes(None, first, statement, speaker, sex)


def yes_and_how(reply: str, speaker: str, sex: str) -> bool:
    """"Yes. In 2023, he had a heart attack. Have you written it down?" A bare yes, and then only when and how it happened."""
    parts = [p for p in re.findall(r"[^.!?।,;…]+[.!?।,;…]*", plain(reply)) if re.search(rf"[{_L}\d]", p)]
    if not parts or not YES.match(parts[0]) or _left_over(parts[0], True, parts[0]) or parts[0].rstrip().endswith("?"):
        return False
    told = [_YEAR_IN_WORDS.sub(" 2001 ", p) for p in parts[1:] if "?" not in p and not _TO_US.search(p) and not _NOT_AGAIN.search(p)]
    return bool(told) and any(_ILLNESS.search(p) or re.search(r"\b(?:19|20)\d\d\b", digits(p)) for p in told) and not any(_left_over(p, True, p) or _THEM.search(p) and _IS_NOW.search(p) or NO.search(p) for p in told) and not any(w.search(plain(reply)) for w in (UNSURE, WAITS, _MISTAKE, _WELL_NOW, _LIVING_WORD))


_YEAR_IN_WORDS = re.compile(r"(?:दो\s*हज[ा]र|do\s*haza+r|two\s*thousand)(?:\s*(?:and\s*)?(?!में|me)\S+)?", re.I)      # "दो हज़ार तेईस". Which year it was is read elsewhere
_ILLNESS = _any(r"illness|heart attack|stroke|fever|cancer|covid|corona|accident|old age", r"बीमारी|दिल\s*का\s*दौरा|हार्ट\s*अटैक|कैंसर|बुढ़ापे|हादसे|दुर्घटना|कोरोना", r"bima+ri|dil\s*ka\s*daura|budha+pe|ha+dse")
_NOT_AGAIN = _any(r"(?:don'?t|do not) (?:ask|call|ring)[\w ]*", r"[^.!?।,]*मत\s*(?:पूछ|कर)\S*", r"[\w ]*mat\s*(?:pu+chh?|kar)\w*", r"(?:लिख|नोट\s*कर)\s*(?:लिया|लो)", r"(?:likh|note\s*kar)\s*(?:liya|lo)")


def _ours(text: str, speaker: str, sex: str) -> str:
    """What is left once the parts about other people are gone. "Papa is living. Mummy passed away last year": the last year is hers."""
    return ". ".join(p for p, elsewhere in whom(text, speaker, sex) if not elsewhere)


def plain_yes(model, text: str, statement: str, speaker: str = "", sex: str = "") -> bool:
    died = statement == "died"
    told = re.sub(r"[^.!?।,;…]+\?", " ", text)               # without what they ask us
    if not died and words(text, speaker, sex) in ("died", "both"):
        return False
    if UNSURE.search(text) or WAITS.search(text) or _MISTAKE.search(text) or (_WELL_NOW.search(told) if died else _NO_LONGER.search(_ours(told, speaker, sex))):
        return False
    said_yes, right, own, lives, rest, asks = False, False, False, False, [], []
    text = _HAILS.sub(r"\1", text)
    for p in re.findall(r"[^.!?।,;…]+[.!?।,;…]*", _WHO_DIED.sub(r"\1 who", text)):
        if not re.search(rf"[{_L}\d]", p):
            continue
        if "?" in p:
            asks.append(p)
        elif died and _CERT.search(p) and not NO.search(p) and not _left_over(p, died, p):
            pass                                            # "I have the certificate"
        elif any(elsewhere for _, elsewhere in whom(p, speaker, sex)):
            if died or LIVES.search(p) or _LIVING_WORD.search(p):       # "Yes, that is right. It was his father who died" is a yes to "he is living"
                return False
            rest.append("")
        elif _left_over(". ".join(q for q, _ in whom(p, speaker, sex)), died, p):       # their own word for the pensioner is "she" by now
            rest.append(p)
            lives = lives or not died and words(p, speaker, sex) == "alive"
        else:
            news = DIED.search(p) or GENTLE.search(p) if died else _LIVING_WORD.search(p) or words(p, speaker, sex) == "alive"
            said_yes = said_yes or bool(YES.search(p) or news)
            right = right or bool(_CLEARLY_RIGHT.search(p) or news)
            own = own or _own(p, speaker, sex)
            lives = lives or not died and bool(news)
    right = right or said_yes and own                       # "Yes, my mother" is as clear as "yes, that is right"
    if not said_yes or not right and (asks or rest and died) or any(_WHAT_WHO.search(p) or words(p.replace("?", ""), speaker, sex) in (("alive", "died", "both", "unsure") if died else ("died", "both")) for p in asks):
        return False                                        # "Yes, on your paper". "Passed away? Who?"
    more = " ".join(rest).strip()
    if not more:
        return True
    # "Yes, that is right. They told us at the hospital." More was said after a clear yes. Read alone, it must not point the other way.
    r = about_life(model, more, speaker, sex, "how")
    if not died:
        return r.words == "alive" or r.words == "none" and (r.model == "alive" or right and r.model == "unclear" or lives and not r.model)
    return r.words in ("none", "died") and not NO.search(more) and not _I_AM.search(more) and not _PAPERWORK.search(more) and r.sure >= 0.6 and (r.model == "died" or r.model == "unclear" and not _THEM.search(more))


def _own(p: str, speaker: str, sex: str) -> bool:
    """Do they use their own word for the pensioner?"""
    return ". ".join(q for q, _ in whom(p, speaker, sex)).split() != plain(p).split() and any(not elsewhere and _THEM.search(q) for q, elsewhere in whom(p, speaker, sex))


def _left_over(p: str, died: bool, heard: str) -> list[str]:
    """The words in this part of a reply that we cannot explain."""
    if not died:                                            # "Yes, that is right, and send the pension soon"
        p = _SENDS_US.sub(" ", p)
    if died and _CERT.search(heard) and not NO.search(heard):
        p = _HAS_IT.sub(" ", _CERT.sub(" ", p))
    if died and not _THEM.search(p) and not _IS_NOW.search(p):          # "Heart attack, at the hospital", but not "she is at the hospital"
        p = _HOW_IT_WAS.sub(" ", p) if not _LEFT_US.search(p) else p
    if died and not _HOW_IT_WAS.search(p):                  # "She is gone", but not "she has gone to my brother's house"
        p = _LEFT_US.sub(" ", p)
    if died and (DIED.search(p) or GENTLE.search(p)):       # "Yes, she passed away"
        p = _THEM.sub(" ", re.sub(r"(?i)\b(?:is|are) no more\b", "died", p))
    p = _SMALL.sub(" ", _PHRASES.sub(" ", p))
    p = _A_DATE.sub(" ", _AT_REST.sub(" ", GENTLE.sub(" ", DIED.sub(" ", _WAS.sub(" ", p))))) if died else _LIVES.sub(" ", LIVES.sub(" ", _LIVING_WORD.sub(" ", p)))
    p = _SMALL.sub(" ", YES.sub(" ", _ONLY_SO.sub(" ", _BESIDES.sub(" ", p))))
    known = [*_YES_WORDS, *(() if died else _LIVING)]       # a word that the line has bent a little is still that word
    return [w for w in re.findall(rf"[{_L}\d]+", p) if max(SequenceMatcher(None, w, y).ratio() for y in known) < 0.75]


_CLEARLY_RIGHT = _any(r"right|correct|true", r"सही|सच", r"sahi|sach")
_THEM = _any(r"she|he|her|him|they|them", r"वो|वह|उन\S*|उस\S*", r"woh?|un(?:ko|se|ka|ki|ke|hen)|us(?:ko|se|ka|ki|ke)")
_IS_NOW = _any(r"is|are|am", r"है|हैं|रह[ीेा]", r"hai+n?|rah[iea]+")
_I_AM = _any(r"i am|i'm", r"हूँ|हूं", r"hu+n?|hoo?n")
_PAPERWORK = _any(r"papers?|records?|files?|office", r"काग\S*|रिकॉर्ड|फ़ाइल|दफ़्तर", r"ka+ga[zj]\w*|daftar")
_HOW_IT_WAS = _any(r"(?:(?:in|at|from|of|after|to)\s+)?(?:(?:a|an|the|his|her|long|short|district|city|government|civil|private)\s+)*(?:hospital|home|house|illness|sickness|heart attack|stroke|fever|cancer|covid|corona|accident|old age|sleep|icu)(?:\s+(?:a+ya|aa gaya|hua|pada|ho gaya))?", r"(?:लंबी\s*)?(?:बीमारी|दिल\s*का\s*दौरा|हार्ट\s*अटैक|बुखार|कैंसर|बुढ़ापे|नींद|अस्पताल|घर|हादसे|दुर्घटना)(?:\s*(?:आया|आ\s*गया|हुआ|पड़ा|हो\s*गया))?", r"(?:lambi\s*)?(?:bima+ri|dil\s*ka\s*daura|heart\s*attack|bukha+r|cancer|budha+pe|neend|aspata+l|ghar|ha+dse)")
_YES_WORDS = [plain(w) for w in ("सही", "बिल्कुल", "हाँ", "right", "correct", "sahi", "bilkul")]
# "हाँ बेटा", "bye, didi": they speak to us, not about their son.
_HAILS = re.compile(rf"((?:{YES.pattern}|{_any(r'bye|hello|sorry|robot|अरे|are+y?|नमस्ते|namaste').pattern})\s*)(?:भाई|भैया|भइया|बेटा|बेटी|बेटे|बिटिया|दीदी|बहन|साहब|bhai|bhaiya|beta|beti|bete|didi|behe?n|sa+hab)(?=\s*(?:$|[.,!?।…;]|(?:{YES.pattern})))", re.I)
_PHRASES = _any(r"what (?:can|could) (?:we|i|anyone) do", r"god'?s will", r"(?:please )?(?:don'?t|do not) (?:make me|ask me)[\w ]*", r"(?:please )?write (?:it|that|this|so)?(?: down)?(?: properly)?(?: this time)?", r"i (?:have to|must) go[\w ]*", r"(?:my )?(?:family |widow(?:'?s)? )?pension",
                r"क्या\s*(?:करें|कर\s*सकते\s*हैं|करे)", r"भगवान\s*की\s*(?:मर्ज़ी|मर्जी|इच्छा)", r"(?:फ़ोन\s*)?रखत[ाीे]\s*(?:हूँ|हूं|हैं)", r"दुख\s*की\s*बात", r"(?:मेरा|हमार)\s*नाम\s*(?:मत|न|ना)\s*\S+", r"हाथ\s*जोड़\S*\s*(?:बानी|हैं|हूँ)",
                r"kya\s*(?:kare\w*|kar\s*sakte\s*hai+n?)", r"bhagwan\s*ki\s*(?:marzi|marji|ichha)", r"(?:phone\s*)?rakht[aie]\s*h\w+", r"(?:सही|ठीक)\s*(?:कह|बोल|लिख)\S*", r"(?:sahi|theek|thik)\s*(?:keh|kah|bol|likh)\w*",
                r"read (?:it|the date|that)[\w ]*", r"[^.!?।,]*गवाह\S*(?:\s*है)?", r"(?:तारीख़?\s*(?:भी\s*)?)?पढ़\s*(?:के|कर)\s*सुना\S*(?:\s*तारीख़?)?(?:\s*भी)?", r"(?:इब|अब)\s*काट\s*(?:फोन|फ़ोन)", r"भगवान\s*(?:के|की)\s*(?:दया|कृपा|मेहरबानी)\s*(?:से)?", r"[\w ]*gawa+h?\w*(?:\s*hai)?", r"(?:ta+?a?ri+kh\s*(?:bhi\s*)?)?padh\s*(?:ke|kar)\s*suna\w*(?:\s*ta+r[ie]+kh)?(?:\s*bhi)?", r"bhagwan\s*k[ie]\s*(?:daya|kripa|meharba+ni)\s*(?:se)?")
# Words that say nothing about living or dying.
_SMALL = _any(r"hmm+|mm+|hm|confirm(?:ed)?|(?:go ahead and |just )?(?:note|record|write) it(?: down)?|दर्ज\s*कर\s*(?:लीजिए|दीजिए|लो|दो)|darj\s*kar\s*(?:lijiye|dijiye|lo|do)", r"very|बहुत|bahut|भई|(?:फिर\s*(?:से\s*)?|अब\s*(?:के|की)?\s*(?:बार\s*)?)?(?:गलती|ग़लती)\s*(?:मत|न|ना)\s*कर\S*|(?:phir\s*(?:se\s*)?|ab\s*(?:ke|ki)?\s*(?:ba+r\s*)?)?galti\s*(?:mat|na)\s*kar\w*|likha", r"please|sorry|unfortunately|sadly|alas|god bless|god rest (?:his|her) soul|thank you|thanks|thank god|okay|ok|bye|hello|and|so|oh|i do|i agree|i confirm|it is so|that(?:'?s)?|this|it(?:'?s)?|is|s|you(?:'?re| are)?|we|us|our|the|properly|finally|full marks|(?:100|hundred|cent) percent|robot",
              r"जी|हाँ|हँ|और|अब|बस|आप(?:ने)?|कृपया|नमस्ते|धन्यवाद|शुक्रिया|एकदम|पक्का|पक्की|सही\s*बात|बात\s*सही|की|का|के|ने|को|उनका|उनकी|उनके|हमारी|हमारे|हमार|मेरी|मेरे|हओ|(?:कह|बोल)\s*रह\S*|लिखा|लिख\s*(?:लीजिए|लीजिये|दीजिए|दीजिये|लो|दो|लेना|देना|लें|दें)|रह[ीेा]|दीजिए|लीजिए|साहेब|बाबू|पेंशन|हो",
              r"aur|ab|bas|ho|pencion|aap(?:ne)?|namaste|dhanyawa+d|shukriya|ekdam|pakka|sahi\s*ba+t|ba+t\s*sahi|ki|ka|ke|ne|ko|unk[aie]|hama+r[iea]?|mer[ie]|hao|(?:keh|kah|bol)\s*rah\w*|likh\s*(?:lijiy?e|dijiy?e|lo|do|lena|dena)|dijiye|lijiye")
_WAS = _any(r"was|has|have|had|been|did|well", r"था|थी|थे|थीं|हो", r"tha|thi|the|ho")
_LIVES = _any(r"alive|living|fine|well|good|healthy|here|at home|with (?:us|me)|god'?s grace", r"ज़िंदा|ज़िन्दा|जिंदा|जीवित|सलामत|ठीक[ेै]?|अच्छ[ीेा]|भली|भले|चंगी|चंगे|स्वस्थ|घर\s*(?:पर|में|पे)|यहीं|साथ|हमारे", r"zinda+|jinda+|jeevit|jivit|sala+mat|theek|thik|achh?[iea]|bhal[iea]|chang[iea]|ghar\s*(?:par|pe|me|mein)|yahi+n?|sa+th|bhagwan\s*k[iea]\s*\w+\s*(?:se|hai)")
_HAS_IT = _any(r"i|we|have|has|had|got|also|too|with|me|death|made|from|panchayat|office|hospital", r"है|भी|बन\S*|मिल\s*(?:गया|चुका)|हमारे|मेरे|पास|मृत्यु", r"hai|bhi|ban\w*|mil\s*(?:gaya|chuka)|hama+re|mere|pa+s")
_LEFT_US = _any(r"gone", r"चल[ीेा]\s*ग\S+", r"chal[iae]\s*ga\w+")
_A_DATE = _any(TELLS_WHEN.pattern, r"\d+(?:st|nd|rd|th)?", r"(?:%s)[a-z]*" % "|".join(en for en, _ in _MONTHS), "|".join(hi for _, hi in _MONTHS), "|".join(sorted(map(re.escape, {*_COUNT, *_NUM}), key=len, reverse=True)),
               r"first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|twent\w+|thirt\w+|\w+teen(?:th)?|hundred|thousand", r"last|this|same|years?|months?|weeks?|days?|ago|back|before|since|around|about|in|on|of|at|early|late|only|just|few|some|many|long|half|or", r"morning|evening|night|noon|today|yesterday|(?:mon|tues|wednes|thurs|fri|satur|sun)day",
               r"पिछल[ेीा]|इस[ीि]?|साल\S*|वर्ष|बरस|महीन[ेा]|माह|हफ़्त[ेा]|दिन|तारीख़?|पहले|के\s*बाद|हुए|हुई|हुआ|में|मे|से|कल|परसों|आज|सुबह|शाम|रात|क़रीब|करीब|लगभग|कुछ|ही|गए|गये|दसवाँ|दसवीं|तेरहवीं|चौथा|सौ|हज़ार|बीस|तीस|चालीस|पचास|गर्मी\S*|सर्दी\S*|बरसात", r"(?:सोम|मंगल|बुध|गुरु|शुक्र|शनि|रवि)वार|इतवार",
               r"pichh?l[eia]|is[i]?|sa+l|varsh|baras|mahin[ea]|ma+h|hafte|hafta|din|ta+rikh|pehle|pahle|ke\s*ba+d|hue|hui|hua|me|mein|se|kal|parso|a+j|subah|sha+m|ra+t|kari+b|lagbhag|kuchh?|ga[iy]e|so+|haza+r|terahvi\w*|garmi\w*|sardi\w*|barsa+t")
# "Wait, I will ask" answers nothing yet.
WAITS = _any(r"wait", r"(?:one|a|just a) (?:minute|second|moment)", r"hold on", r"(?:i(?:'?ll| will)|let me) (?:ask|check|see)", r"रुक\S*", r"एक\s*मिनट", r"ठहर\S*", r"पूछ\s*(?:के|कर)\S*", r"ruk\w*", r"ek\s*min\w*", r"thehr\w*", r"pu+chh?\s*(?:ke|kar)")
_WELL_NOW = _any(r"(?:वो|वह|माँ|अम्मा|पापा|she|he|they)\s*(?:is|are|'?s|तो|बिल्कुल|एकदम)?\s*(?:ठीक|fine|well|ok(?:ay)?|good|alright)", r"(?:ठीक|भली|भले|अच्छ[ीे])\s*(?:हैं|वो|वह)", r"(?:theek|thik|achh?[ie])\s*(?:hain|woh?)", r"(?<!not )(?<!no longer )(?:alive|living)", r"(?<!नहीं )(?:ज़िंदा|जीवित)(?!\s*नहीं)", r"(?<!nahi )(?:zinda|jinda|jeevit)(?!\s*nahi)")
_NOT_RIGHT = _any(r"(?:not|isn'?t|is not|never) (?:right|correct|true|so)", r"incorrect", r"(?:सही|ठीक|सच|ऐसा)\s*(?:तो\s*)?(?:नहीं|नही)(?:\s*(?:है|हैं))?", r"(?:sahi|theek|sach|aisa)\s*(?:to\s*)?nahi+n?(?:\s*hai+n?)?")
_MISTAKE = _any(r"[😂🤣]+", r"mistake\w*|wrong\w*|false|fake|lies?|error", r"गलत\S*|ग़लत\S*|झूठ\S*|नक़ली|नकली|फ़र्ज़ी", r"galat\w*|jhoo?th\w*|nakli|farzi")
_NO_LONGER = _any(r"was|were|had|used to|till|until|once|before|in (?:our|my) (?:hearts?|memor\w+)|last (?:year|month|week)|gone|burn\w*|buried|cremat\w*|ashes", r"थ[ीेा]|थीं|तक|पहले|याद\S*|माला|ऊपर\s*से|दिल\S*\s*में|जला\S*", r"thi+n?|tha|the(?=\s*(?:$|[.,!?।]))|tak|pehle|pahle|ya+d\w*|ma+la|upar\s*se|jala\w*")
_WHAT_WHO = _any(r"^\W*what\W*$", r"what (?:are you|did you|do you mean|is this)", r"(?:who|whom|whose|which)(?! (?:had |has )?(?:told|said))", r"huh", r"क्या\s*(?:कहा|बोल\S*|हुआ|मतलब)|कौन|किस(?!ने)\S*", r"kya\s*(?:kaha|bol\w*|hua|matlab)|kaun|kis(?!ne)\w*")
