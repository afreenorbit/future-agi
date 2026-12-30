"""What did the person on the phone just tell us?

Two readers look at every reply about whether someone is living (a third reading, of the whole call, is in call.py):
  words : a list of everyday Hindi, Hinglish and English ways to say it
  model : a small language model on this computer (listener.py). It can only choose one letter from a list. It writes nothing
If they agree, we still read it back to the caller before it goes in the file (call.py). If they do not, the agent asks
"is she living now?" and only the caller's own yes or no counts. It never asks "did she die?" because a computer guessed so.
Everything runs on this computer, so what families say never leaves the office.
"""

from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher

from .listener import Listener, installed


@dataclass
class Reading:
    answer: str
    words: str = ""                   # what the word list made of it
    model: str = ""                   # what the language model made of it, and how sure it was
    sure: float = 0.0


class WordsOnly:
    """The word list on its own, for a small computer. It understands fewer replies, so it asks again more often."""

    name = ""


def load(threads: int | None = None):
    """The word list and the language model when it is installed, otherwise the word list alone."""
    return Listener(threads=threads) if available() else WordsOnly()


def available() -> bool:
    return os.environ.get("STILLHERE_READERS") != "words" and (installed() or bool(os.environ.get("STILLHERE_LISTENER_PORT")))


# ---- the word list --------------------------------------------------------------------------------------------

_L = r"\w\u0900-\u0963\u0966-\u097F"   # a letter in either script: Python's \w leaves out Hindi vowel signs


def plain(text: str) -> str:
    """One spelling for each Hindi word: ज़िन्दा, जिन्दा and जिंदा become the same."""
    text = unicodedata.normalize("NFD", text).replace("\u093c?", "").replace("\u093c", "").replace("\u0901", "\u0902")
    text = re.sub("[\u200b-\u200d]", "", text)
    text = re.sub(r"(?i)\bpen[sc]h?[aiou]n\b", "pension", re.sub("(?<![\u0900-\u097f])प[ेि]\u0902?(?:न\u094d?)?[सश]ि?न(?![\u0900-\u097f])", "पेंशन", text))      # पेंसन, पेनसन
    text = re.sub("(?<![\u0900-\u097f])(ज\u093c?िंद|ज\u093c?िन्द)ी(?![\u0900-\u097f])", r"\1ा", text)       # जिंदी है
    text = _TYPED.sub(lambda m: _SHORT[m[0].lower()], text)
    return re.sub("[नमणञङ]\u094d(?=[क-ह])", "\u0902", text)


# "wo thik h, nhi rhe": how many people type Hindi on a phone.
_SHORT = {"h": "hai", "nhi": "nahi", "hn": "haan", "rhe": "rahe", "rha": "raha", "rhi": "rahi", "gye": "gaye", "gya": "gaya", "gyi": "gayi", "gyii": "gayi", "gae": "gaye", "krta": "karta", "krti": "karti", "zindi": "zinda", "jindi": "jinda", "haaan": "haan", "haanji": "haan ji", "jee": "ji", "yess": "yes", "shi": "sahi", "krna": "karna", "krdo": "kar do", "jivit": "jeevit", "jeewit": "jeevit", "jiwit": "jeevit", "bhut": "bahut"}
_TYPED = re.compile(r"(?i)(?<=[a-z] )h(?=\s|$|[.,!?])|\b(?:" + "|".join(k for k in _SHORT if k != "h") + r")\b")


def _any(*words: str) -> re.Pattern:
    p = plain("|".join(words)).replace(r"[\w", "[" + _L.replace(r"\w", "\0")).replace(r"\w", f"[{_L}]").replace("\0", r"\w")
    return re.compile(rf"(?<![{_L}])(?:{p})(?![{_L}])", re.I)


DIED = _any(
    r"(?:ज़िंदा|जीवित|ज़िन्दा)\s*कहाँ(?!\s*(?:रह|है|हैं))", r"(?:zinda|jinda|jeevit)\s*kaha+n?(?!\s*(?:rah|hai))",
    r"मू\s*ग[इयए]\S*", r"mu+\s*gail\w*",
    r"(?:killed|murdered) (?:her|him)", r"(?:she|he) was (?:killed|murdered)", r"मार\s*डाल\S*", r"ma+r\s*da+l\w*", r"(?:हत्या|क़त्ल|कत्ल|ख़ून|खून)\s*(?:कर|हो)\s*\S+", r"died", r"dead", r"passed away", r"passed on", r"expired", r"(?:is|are) no more", r"no longer (?:alive|living|with us)", r"not with us", r"isn'?t living", r"she'?s no more", r"he'?s no more", r"(?:she|he) passed", r"expire\s*ho\s*ga\w+",
    r"not alive", r"isn'?t alive", r"(?:could not|couldn'?t) (?:save|be saved)[\w ]{0,6}", r"did(?: not|n'?t) (?:survive|make it)", r"नहीं\s*बच[ीेा]", r"बच[ीेा]\s*नहीं", r"nahi+n?\s*bach[iea]", r"bach[iea]\s*nahi+n?", r"death", r"deceased", r"funeral", r"cremat\w+", r"lost (?:her|him)(?! \w+ (?:card|phone|book))", r"lost my (?:mother|father|grand\w+|husband|wife|mother-in-law|father-in-law)",
    r"guz?j?re?i?", r"गुजर[ेी]", r"(?:को|ko)\s*(?:तो\s*|to\s*)?(?:मरे|mare)\s*(?:हुए\s*|hue\s*)?(?:\S+\s*){1,2}?(?:साल|बरस|महीन\S*|दिन|sa+l|baras|mahin\w*|din)",
    r"मर\s*(?:गय[ाे]|गए|गई|गईं|गयी|गइल\S*|चुक\w+)", r"मरि\s*ग\S+", r"गुजर\s*गइल\S*", r"मृत्यु", r"मौत", r"मृत", r"द[ेिी]हां[तद]", r"देहात(?=\s*हो)", r"निद?्?धन", r"निदन", r"स्वर्ग्?वा[सश]\w*",
    r"स्वर्ग\s*सिधार\w*", r"गुज़र\s*(?:गय[ाे]|गए|गई|गईं|गयी|चुक\w+)", r"गुज़रे", r"गुज़रीं?", r"(?:अब|ab)\s*(?:तो\s*|to\s*)?(?:हैं|है|hai+n?)\s*(?:ही|hi)\s*(?:नहीं|नही|nahi+n?)", r"चल\s*(?:बस\w+)", r"नहीं\s*रह[ीेा]ं?",
    r"दुनिया\s*(?:में\s*नहीं|छोड़\w*)", r"जिंदा\s*नहीं", r"जीवित\s*नहीं", r"अंतिम\s*संस्कार", r"तेरहवीं", r"परलोक\w*",
    r"mar\s*(?:gay[aei]+|gai|chuk\w+)", r"guzar\s*(?:gay[aei]+|gai|chuk\w+)", r"gujar\s*(?:gay[aei]+|gai|chuk\w+)", r"nahi+n?\s*rah[aie]+n?",
    r"(?<!यहाँ )(?<!घर )(?<!yahan )(?<!yaha )(?<!ghar )(?:तो|अब|वो|वह|to|ab|wo|woh)\s+(?:रह[ेी]ं?|rah[ei]+n?)\s*(?:ही\s*|hi\s*)?(?:नहीं|नही|nahi+n?)(?!\s*(?:है|हैं|थ[ेी]|hai|the|thi))",
    r"dehant", r"nidhan", r"swargwas\w*", r"mrityu", r"maut", r"chal\s*bas\w+", r"(?:zinda|jinda|jeevit)\s*nahi+n?")
# Gentle ways to say it. The language model takes these literally ("she left us" = she went away), so the word list decides.
GENTLE = _any(
    r"heavenly abode", r"attain(?:ed|s)? (?:moksha|nirvana|salvation|sadgati)", r"moksh?a?\s*(?:ko\s*)?(?:pra+pt|mil|pa\s*ga)\w*", r"मोक्ष\s*(?:को\s*)?(?:प्राप्त|मिल|पा\s*ग)\S*", r"देव\s*लोक\S*", r"dev\s*lok\w*", r"घाट\s*से\s*(?:\S+\s*)?(?:लौट|आ)\S*", r"gha+t\s*se\s*(?:\w+\s*)?(?:laut|aa?y)\w*",
    r"(?:हमारी|मेरी|बस)?\s*याद(?:ों|ो)\s*में", r"दिलों?\s*में\s*(?:ज़िंदा|जीवित|बसी|हैं)", r"in our (?:hearts?|memor\w+)", r"when (?:she|he) was (?:alive|living|here|with us)", r"जब\s*(?:वो|वह|माँ|अम्मा)?\s*(?:ज़िंदा|जीवित)\s*थ\S*", r"rest(?:ing)? in peace", r"with god", r"from heaven", r"in heaven", r"to the lord", r"buried (?:her|him)", r"(?:her|his) ashes", r"अस्थियाँ", r"(?:मिट्टी|mitti)\s*(?:दी|दे\s*दी|दिए|di)", r"पंचतत्व\S*", r"बैकुंठ\S*", r"बैकुण्ठ\S*", r"सदा\s*के\s*लिए\s*सो", r"स्वर्ग\s*(?:सिधार\w*|चल[ीे])", r"swarg\s*(?:sidha+r\w*|chal\w*)", r"(?:अल्लाह|allah)\s*(?:को|ko)\s*(?:प्यार\w*|pya+r\w*)", r"इंतक़ाल", r"inteqal", r"intka+l", r"breathed (?:her|his) last", r"साँसें\s*पूरी", r"पूरी\s*(?:हो\s*गई\S*|होइ\s*गई\S*|होगी)", r"दुनिया\s*(?:में|मा)\s*(?:\S+\s+)?(?:नहीं|नाहीं)",
    r"राम\s*नाम\s*सत्य", r"ra+m\s*na+m\s*sat\w*", r"घर\s*(?:सूना|सुना|ख़ाली|खाली)\s*(?:हो|कर)\s*(?:के\s*)?(?:ग|च)\S+", r"ghar\s*(?:su+na|kha+li)\s*(?:ho|kar)\s*(?:ke\s*)?(?:ga|cha)\w+", r"(?:अब|बस|सिर्फ़)\s*(?:\S+\s*){0,3}?(?:तस्वीर|फ़ोटो)\s*(?:ही\s*)?(?:है|रह\s*ग\S+|बच\S*)", r"चल\s*बस[ीेा]\w*", r"chal\s*bas[iey]\w*", r"(?:शांत|शान्त)\s*हो\s*(?:ग\S+|चुक\S+)", r"sh?a+nt\s*ho\s*(?:ga\w+|chuk\w+)", r"(?:तेरहव[ीि]\w*|श्राद्ध|बरसी|अंतिम\s*संस्कार)(?!\s*नहीं)", r"(?:terahv\w+|shraddh?|barsi|antim\s*sanskar)(?!\s*nahi)", r"last rites", r"(?:हमें|हमको|सबको|मुझे|साथ)\s*(?:अकेला\s*)?छोड़\s*(?:कर|के)?\s*(?:चल[ीेा]\s*)?ग\w+", r"भगवान\s*(?:के\s*(?:पास|घर)|को\s*प्यार\w+)", r"ऊपर\s*चल[ीेा]\s*ग\w+",
    r"(?:hame+n?|hume+i?n?|sabko|saath)\s*chh?od\s*(?:kar|ke)?\s*(?:chal\w+\s*)?ga\w+", r"bhagwan\s*(?:ke\s*(?:pa+s|ghar)|ko\s*pya+r\w+)",
    r"सिधार\s*(?:ग\S+|चुक\S*)", r"si?dha+r\s*(?:ga\w+|chuk\w*)", r"(?:वो|वह|wo|woh|she|he)\s+(?:तो\s*|to\s*)?(?:(?!के|साल|बरस|महीन|दिन|ke\b|sa+l|baras|din)\S+\s+)?(?:पूर[ेीा]|pu+r[eia])\s*(?:हो|ho)\s*(?:ग[एई]|गये|गयी|ga[iy]\w*)(?!\s*(?:साल|बरस|sa+l))",
    r"(?:वो|वह|wo|woh|she|he)\s+(?:तो\s*|भी\s*|to\s*|bhi\s*)?(?:ख़त्म|ख़तम|khata?m)\s*(?:हो|ho)\s*(?:ग\S+|ga\w+)", r"(?:ख़त्म|ख़तम|khata?m)\s*(?:हो|ho)\s*(?:ग\S+|ga\w+)\s*(?:थ[ेीा]ं?\s*|the\s*|thi\s*|tha\s*)?(?:वो|वह|wo|woh)(?=\s*(?:[.,!।]|$))",
    r"चल[ीे]\s*(?:गई|गयी|गईं|गए|गये)\s*(?:मेर[ीे]|हमार[ीे])\s*(?:वो|वह|she|he|माँ|अम्मा|दादी)", r"chal[ie]\s*ga[iy]\w*\s*(?:mer[ie]|hama+r[ie])\s*(?:wo|woh|she|he|ma+|amma|da+di)",
    r"तारा\s*बन\s*ग\S+", r"ta+ra\s*ban\s*ga\w+", r"(?:became|turned into|is) a star", r"ऑफ़?\s*हो\s*ग\S+", r"off\s*ho\s*ga\w+",
    r"left us(?! (?:a|an|the|some|with|at|for|to)\b)", r"(?:gone|went) to (?:god|heaven)", r"in a better place")
_GONE = r"(?:देहांत|देहान्त|मौत|मृत्यु|निधन|स्वर्गवास|इंतक़ाल|इंतकाल|dehant|maut|mrityu|nidhan|swargwas|inteqal|intkaal|death)"
_NO = r"(?:नहीं|नही|ना|nahi+n?|na)"
NOT_DIED = _any(
    r"not dead", r"(?:not|isn'?t) true that (?:she|he) (?:is|has|was)(?: \w+){1,2}", r"(?:hasn'?t|has not|haven'?t|didn'?t|did not|never|not) (?:been )?(?:die|died|dead|passed away|pass away|expired|expire|gone)", r"isn'?t dead", r"(?:nobody|no one|no-one|none)(?: \w+){0,3}? (?:died|dead|passed away|expired)", r"no death", r"neither dead",
    r"(?:lie|false|wrong|rumou?r|nonsense|fake)(?: \w+){0,3}? (?:that |about )?(?:she|he|her|his)(?: \w+){0,2}? (?:died|dead|passed away|expired|death)",
    r"मर[ीेा]\s*(?:नहीं|नही|थोड़[ेीा]|थोड़े\s*ही)", r"(?:नहीं|नही)\s*मर(?:[ेीा]ं?)?", r"मृत\s*नहीं", r"mar[aie]\s*(?:nahi+n?|thod\w*)", r"nahi+n?\s*mar[aeiy]*", r"(?:गुज़र|गुजर)\w*\s*(?:नहीं|नही|थोड़\S*)\s*(?:हैं|है)?",
    _GONE + r"\s*(?:\S+\s+){0,3}?" + _NO + r"(?:\s*(?:हुआ|हुई|हुए|hua|hui|huyi)\S*)?(?:\s*(?:है|हैं|hai+n?))?", _NO + r"\s*(?:हुआ|हुई|hua|hui)\s*(?:है\s*|hai\s*)?" + _GONE, r"(?:किसने|कौन)\s*(?:\S+\s+){0,2}?" + _GONE + r"(?:\s*(?:हुआ|हुई))?",
    _GONE + r"\s*की\s*(?:ख़बर|बात|अफ़वाह)\s*(?:\S+\s+){0,2}?(?:झूठ\S*|गलत|ग़लत)", r"(?:झूठ\S*|गलत|ग़लत)\s*(?:\S+\s+){0,2}?" + _GONE)
# Signs of life. "X gayi hain" is how people say both "she has gone to the market" and "she has passed away", so with one
# garbled word they look the same. Going needs a place, doing needs a known activity, and "alive" may not stand next to a
# word we do not know. Anything else is asked again. experiments/garble.py counts what still slips through.
_WHERE = (r"(?:बाज़ार|खेत|मंदिर|मस्जिद|गुरुद्वार[ेा]|दुकान|अस्पताल|डॉक्टर|बाहर|गाँव|शहर|मायके|स्टेशन|बैंक|स्कूल|राशन|नदी|पड़ोस|काम|शादी|घूमने|टहलने|दवा|दवाई|सामान|सब्ज़ी|पानी|लकड़ी|मेले)\s*"
          r"(?:(?:पर|में|को|के|से|लेने|लाने|करने|देखने|भरने|यहाँ|घर|पास|की|तरफ)\s*){0,3}")
_WHERE_L = (r"(?:baa?z?j?aa?r|khet|mandir|masjid|dukaa?n|aspatal|hospital|doctor|baa?har|gaa?o?n?v?|shehar|maa?yke|station|bank|school|ration|kaa?m|shaa?di|ghoo?mne|tehelne|dawaa?i?|saa?maa?n|sabz?j?i|paa?ni)\s*"
            r"(?:(?:par|pe|mein|me|ko|ke|lene|laa?ne|karne|dekhne|bharne|paa?s|yahan|ghar)\s*){0,3}")
LIVES = _any(
    r"(?:is|are|he's|she's|they're|still|very much) (?:still |very much )?(?:alive|living)", r"alive and well",
    r"(?:she|he|they) (?:is|are|'s) (?:\w+ )?(?:fine|well|good|ok(?:ay)?|all ?right|here|home|at home|asleep|old|ill|sick|unwell|weak|better|bedridden|paraly[sz]ed|disabled|blind|deaf)",
    r"(?:she|he)'s (?:fine|well|good|ok(?:ay)?|all ?right|here|home|at home|asleep|old|ill|sick|unwell|weak|better|bedridden|\w+ing)", r"(?:she|he) is \w+ing",
    r"(?:she|he) is (?:still )?(?:in|at) (?:the |a )?(?:\w+ )?(?:hospital|icu|ward|clinic)", r"(?:she|he) is (?:\w+ )?admitted", r"(?:she|he) is (?:still )?(?:on (?:the |a )?ventilator|breathing)", r"(?:अस्पताल|हॉस्पिटल|आईसीयू)\s*में\s*(?:ही\s*|अभी\s*)?(?:भर्ती\s*|एडमिट\s*)?(?:है|हैं)", r"भर्ती\s*(?:है|हैं)",
    r"(?:aspatal|hospital|icu)\s*(?:mein|me)\s*(?:hi\s*|abhi\s*)?(?:bharti\s*|admit\s*)?hai+n?",
    r"(?:she|he) (?:has gone|went) (?:out|home|to (?!god|heaven|sleep forever))", r"(?:she|he) (?:goes|walks|eats|sleeps|works|came|can|wants)", r"(?:she|he) (?:now |still )?(?:lives|stays)(?! (?:in (?:our|my|all|the hearts?|every|heaven|peace|memor)|on|with (?:god|the lord|jesus|allah|him|the angels|her maker|his maker|the ancestors)|for ?ever|among|above|up there|there))", r"(?:she|he) (?:has )?(?:moved|shifted) (?:in with|to) (?:my|our|her|his) (?:\w+ )?(?:brother|sister|son|daughter|uncle|aunt|cousin|niece|nephew)(?:'?s)?", r"(?:she|he) is (?:sitting|standing|lying) \w+", r"sleeping", r"speaking to (?:her|him)(?! \w)", r"(?:i will|i'll|let me) call (?:her|him)(?! \w)", r"(?:talk|speak) to (?:her|him)(?=\s*(?:[.,!]|$))", r"(?:she|he) (?:can ?not|can'?t|is unable to) (?:even )?(?:walk|speak|talk|hear|see|move|stand|get up|come)",
    r"(?:चल|बोल|उठ|सुन|देख|बैठ)(?:\s*फिर)?\s*नहीं\s*(?:सकत|पात)[ीे]\w*", r"(?:chal|bol|uth|sun|dekh|baith)\s*nahi+n?\s*(?:sakt|paa?t)[ie]\w*",
    r"(?:ज़िंदा|जीवित)\s*(?:ही\s*|तो\s*)?(?:है|हैं)", r"(?:ठीक|अच्छ[ीे]|बढ़िया|स्वस्थ|बीमार|बूढ़[ीे])\s*(?:ही\s*)?(?:है|हैं)",
    r"सो\s*रह[ीे]", r"(?:सो|खा|पी|बैठ|कर|बना|देख|सेंक|सेक|चल|घूम|पढ़|आ|जा|धो|ले|दे|टहल|पका|काट|सुखा|लेट|खेल|सुन)\s*रह[ीे]\s*(?:है|हैं)", r"रहत[ीे]\s*(?:है|हैं)",
    r"(?<![a-z])(?!.*(?:funeral|cremat|body|grave|ashes|mortuary|hospital sheet))(?:saw|met|see|spoke (?:to|with)|talked (?:to|with)|talk (?:to|with)|speak (?:to|with)|gave|fed|visited) (?:her|him)(?! (?:body|ashes|grave|photo))(?: [\w']+){0,6}? (?:this (?:morning|afternoon|evening)|today|just now|every ?(?:day|week|morning|evening|sunday|month)|daily|yesterday|last (?:night|evening|sunday))",
    r"(?:this morning|today)(?: \w+){0,5}? (?:(?:she|he) (?:took|came|ate|drank|bought|asked|fought|walked|sat|shouted|scolded|called|rang)|(?:gave|fed|bathed) (?:her|him))",
    r"(?:जेल|हवालात)\s*में\s*(?:ही\s*)?(?:है|हैं|बंद)", r"(?:jail|hawa+la+t)\s*me+i?n?\s*(?:hi\s*)?(?:hai+n?|band)", r"(?:she|he)(?:'s| is) (?:still )?in (?:the )?(?:\w+ )?(?:jail|prison|custody)",
    r"(?:ठीक|बढ़िया|नीक|नीमन)\s*(?:बानी|बाड़[ीे]?|बा)", r"(?:theek|thik|badh?iya|neek|neeman)\s*(?:ba+ni|ba+d[ie]|ba+)", r"आज\s*(?:ही\s*|सुबह\s*|दोपहर\s*|शाम\s*|भी\s*|तो\s*)+(?!\S*(?:लाश|शव))(?:\S+\s*){0,3}?(?:मिल[ीे]\s*(?:थ[ीे]|थीं)|मिल[ीे](?=\s*(?:[.,!।]|$))|(?:से|उनसे)\s*बात\s*हुई)",
    r"a+j\s*(?:hi\s*|subah\s*|dopahar\s*|sha+m\s*|bhi\s*|to\s*)+(?:(?!la+sh)\w+\s*){0,3}?(?:mil[ie]\s*th?[ie]n?|se\s*ba+t\s*hui)", r"भल[ीे]\s*[- ]?\s*चंग[ीे]", r"bhal[ie]\s*[- ]?\s*chang[ie]", r"(?:she|he) (?:was|is|has been) (?:already )?discharged",
    r"(?:बुख़ार|बुखार)\s*(?:है|हैं|आ\s*रहा)", r"bukha+r\s*(?:hai+n?|aa?\s*raha)", r"(?:she|he)(?:'s| is| has|'s got) (?:got |having |a |some |down with )*(?:fever|cold|cough|pain)", r"घर\s*(?:पर|पे|में)\s*(?:ही\s*)?(?:रहेंग[ीे]|मिलेंग[ीे])", r"ghar\s*(?:par|pe|me|mein)\s*(?:hi\s*)?(?:raheng[ie]|mileng[ie])", r"दवा\S*\s*खा\s*(?:के|कर)\s*(?:सो|लेट)\S*",
    _WHERE + r"ग(?:ई|यी|ए|ये)\s*(?:हुई\s*|हुए\s*)?(?:है|हैं)", r"घर\s*(?:पर|में)\s*(?:ही\s*)?(?:है|हैं)",
    r"बुलात[ीेा]\s*(?:हूँ|हूं)", r"(?:उनसे|इनसे|उन्हीं\s*से)\s*बात\s*(?:कीजिए|करो|कर\s*लो|कर\s*लीजिए)", r"बात\s*(?:कराता|कराती|करवाता|करवाती)\w*", r"बैठ[ीे]\s*(?:है|हैं)",
    r"(?:zinda|jinda|jeevit)\s*(?:hi\s*|to\s*)?hai+n?", r"(?:theek|thik|acch[ie]|achh?[ie]|badh?iya|beemar|bimar)\s*(?:hi\s*)?hai+n?",
    r"so\s*rah[ie]+", r"(?:kha|pi+|baith|kar|bana|dekh|sen?k|chal|ghoo?m|ghum|padh|aa|ja|dho|le|de|teha?l|let|sun)\s*rah[ie]+\s*hai+n?",
    r"(?:जीयत|जियत|ज़िंदा|जीवित)\s*(?:बा|बाड़[ीे]|बानी|हई|हईं|हवें|हउवें|अहैं|सै|सैं)", r"(?:जीयत|जियत|jee?yat|jiyat)\s*(?:हैं|है|hai+n?)", r"जीव[ैे]\s*(?:सै|सैं|है|हैं)", r"(?:jiyat|jiat|zinda|jinda|jeevit)\s*(?:ba+|ba+[rd]h?[ie]|ba+ni|sai)", r"jeev[ae]i?\s*(?:sai|hai+n?)",       # Bhojpuri, Awadhi, Haryanvi
    r"rehti\s*hai+n?", r"rehte\s*hai+n?", _WHERE_L + r"ga[iy]+[ei]?\s*(?:hui\s*)?hai+n?", r"ghar\s*(?:par|pe|mein|me)\s*(?:hi\s*)?hai+n?", r"bula(?:ti|ta)\s*h(?:oon|u|un)", r"(?:unse|inse)\s*baat\s*kar\w*", r"baat\s*kar(?:a|wa)t[ai]\w*")
_ALONE = re.compile(plain(r"\s*(?:(?:yes|yeah|हाँ|जी|haa?n|ji|bilkul|बिल्कुल|वो|woh|she is|he is)[,\s]*)*(?:alive|living|ज़िंदा|जीवित|zinda|jinda|jeevit)(?:[,\s]*(?:बिल्कुल|bilkul|ji|जी))?\s*[.!।]*\s*"), re.I)
_WELL = re.compile(plain(r"\s*(?:(?:yes|जी|हाँ|haa?n|ji|she|he|all|very|quite|बहुत|bahut|एकदम|ekdam)[,\s]*)*(?:fine|well|good|great|okay|ok|ठीक|बढ़िया|मस्त|अच्छ[ीे]|theek|thik|badh?iya|mast|achh?[ie])(?:\s*(?:hai+n?|हैं|है|ji|जी))?\s*[.!।]*\s*"), re.I)
# What may be a sign of life: enough to ask about, not to write down.
_MAY_LIVE = _any(r"[\w]{2,}\s*रह[ीे]\s*(?:है|हैं)", r"[\w]{2,}\s*rah[iea]+\s*hai+n?", r"sab\s*(?:theek|thik|khairiyat|kushal\w*|badh?iya)", r"सब\s*(?:ठीक|कुशल\w*|बढ़िया|ख़ैरियत)")
CLEARLY = _any(r"alive", r"living", r"ज़िंदा", r"जीवित", r"zinda", r"jinda", r"jeevit")
# A husband, wife or in-law needs no "her" in front. "Brother" and "sister" do: people also use them to address us.
SOMEONE_ELSE = _any(r"सास", r"ससुर", r"जेठानी", r"देवरानी", r"पति", r"पत्नी", r"saas", r"sasur", r"pati", r"patni", r"(?:her|his|my|our|the) (?:mother|father|sister|brother|husband|wife|son|daughter|neighbou?r|uncle|aunt|dog|buffalo|cow)[\w -]{0,12}",
                    r"(?:उनक[ीेा]|उसक[ीेा]|मेर[ीेा]|हमार[ीेा]|इनक[ीेा])\s*(?:सास|ससुर|माँ|मां|माता|पिता|बहन|भाई|पति|पत्नी|बेट[ीेा]|बहू|जेठानी|देवरानी|दादी|दादा|भैंस|गाय|चाचा|चाची|पड़ोस\w*)",
                    r"(?:unk[ieay]+|usk[iea]|mer[iea]|hamar[iea])\s*(?:saas|sasur|ma+|mata|pita|behen|bhai|pati|patni|bet[iea]|bahu|dadi|dada|bhains|gaay|chacha|chachi)")
UNSURE = _any(r"(?:ज़िंदा|जीवित|zinda|jinda|jeevit)\s*(?:(?:हैं|है|hai+n?)\s*)?(?:कि|या|ki|ya)\s*(?:नहीं|मर\S*|मुर्दा|मृत|nahi+n?|mar\w*|murda)", r"(?:ज़िंदा|zinda|jinda)\s*-?\s*(?:मुर्दा|murda)", r"(?:alive|living) or (?:not|dead)", r"dead or alive",
              r"(?:मुझे|हमें|हमको)\s*क्या\s*पता", r"(?:mujhe|hame+in?|humko)\s*kya\s*pata", r"how (?:would|should|do) i know", r"पता\s*(?:ही|भी|तो)\s*नहीं", r"pata\s*(?:hi|bhi|to)\s*nahi+n?", r"नहीं\s*(?:पता|माल[ूु]म)", r"nahi+n?\s*(?:pata|maloom|malum)", r"don'?t know", r"no idea", r"not sure", r"(?:have not|haven'?t|did not|didn'?t|never) (?:seen|see|met|meet) (?:her|him|it|them)", r"नहीं\s*देखा", r"nahi+n?\s*dekha", r"maybe", r"perhaps", r"i think", r"heard", r"पता\s*नहीं", r"माल[ूु]म\s*नहीं", r"शा[यए]द", r"सुना\s*(?:है|था)",
              r"लगता\s*है", r"pata\s*nahi+n?", r"maloom\s*nahi+n?", r"sha+yad", r"suna\s*(?:hai|tha)", r"lagta\s*hai", r"could ?n'?t (?:tell you|say)", r"can'?t (?:say|be sure)", r"could be either", r"कह\s*नहीं\s*सकत\S*", r"keh?\s*nahi+n?\s*sakt\w*")


_NEGATED = re.compile(plain(r"(?<!\S)(?:नहीं|नही|न|ना|nahi+n?|na|not|never|no longer)\s*$"), re.I)      # "नहीं रहती हैं": she does not live here

ASKS = _any(r"who (?:is|are|am)", r"why", r"what (?:is|do|happened)", r"which", r"कौन", r"क्यों", r"किस\w*", r"कहाँ से", r"kaun", r"kyu?on?", r"kis\w*")
_ENDING = re.compile(plain(r"\s*(?:हो\s*)?(?:ग[यईए]\S*|चुक\S*|हुई|हुए)?\s*(?:है|हैं|था|थी|थे)?") + r"(?:\s*ho)?(?:\s*(?:gay\w+|gai|chuk\w+))?(?:\s*(?:hai+n?|tha|thi|the))?", re.I)
# ---- whom are they talking about? ----
# A son's "माँ" is the pensioner when we call about a woman, and never when we call about a man. His "पिताजी" is the other way round.
_KIN = {"in-law": (r"सास|सासू\s*माँ|सासू\s*मां|saas|sa+su\s*ma+|mother[- ]in[- ]law", r"ससुर|sasur|father[- ]in[- ]law"), "parent": (r"माँ|मां|मम्मी|मम्मा|अम्मा|अम्मी|माता|माताजी|माई|ma+|mumm?y|mumm?a|mom|mum|mother|amma|ammi|mata(?:ji)?|mai", r"पिता|पिताजी|पापा|बाबूजी|बाबू\s*जी|बाबू|बापू|बाप|अब्बा|pita(?:ji)?|papa|dad(?:dy)?|father|babu\s*ji|babu|bapu|ba+p|abba"),
        "grandparent": (r"दादी|नानी|dadi|nani|granny|grandma|grandmother|gran", r"दादा|नाना|दादाजी|नानाजी|dada(?:ji)?|nana(?:ji)?|grandpa|grandfather"),
        "spouse": (r"पत्नी|बीवी|घरवाली|wife|patni|biwi|gha?rwali", r"पति|घरवाला|husband|pati|gha?rwala"),
        "sibling": (r"बहन|बहिन|दीदी|sister|behe?n|didi", r"मेर[ाे]\s*भाई|हमार[ाे]\s*भाई|mer[ae]\s*bhai|hama+r[ae]\s*bhai|बड़े भाई|छोटे भाई|brother"),
        "elder": (r"चाची|ताई|बुआ|मौसी|मामी|भाभी|भौजी|काकी|cha+chi|ta+i|bua|mausi|ma+mi|bha+bhi|bhauji|ka+ki|aunt(?:y|ie)?", r"चाचा|ताऊ|फूफा|मौसा|मामा|काका|cha+cha|ta+u|phu+pha|mausa|ka+ka|uncle"),
        "young": (r"बेटी|बहू|पोती|भतीजी|daughter(?:[- ]in[- ]law)?|beti|bahu|poti|niece", r"बेटा|बेटे|पोता|भतीजा|दामाद|son(?:[- ]in[- ]law)?|beta|bete|pota|da+ma+d|nephew|cousin")}
TIES = {"son": ("parent",), "daughter": ("parent",), "child": ("parent",), "husband": ("spouse",), "wife": ("spouse",), "son-in-law": ("in-law", "parent"), "daughter-in-law": ("in-law", "parent"), "in-law": ("in-law", "parent"), "grandchild": ("grandparent",),
        "brother": ("sibling",), "sister": ("sibling",), "sibling": ("sibling",), "relative": ("elder", "parent", "grandparent"), "mother-in-law": ("young",), "parent": ("young",)}
_NEIGHBOURS = ("elder", "parent", "grandparent")            # a neighbour also says "अम्मा" or "चाची" for the pensioner
_JI = r"(?:\s*(?:जी|ji))?"
_PLACE = r"(?!\s*(?:(?:के|ke)\s*(?:पास|यहाँ|यहां|घर|साथ|पीछे|सामने|pa+s|yaha+n?|ghar|sa+th)|(?:से|ने|se|ne)(?!\S)|(?:को|ko)(?!\S)(?!\s*(?:तो\s*|to\s*)?(?:\S+\s*(?:साल|बरस|महीने|sa+l|baras|mahine)\s*(?:हो\s*ग\S+|ho\s*ga\w+)\s*)?(?:गुज़र|मरे|guz?j?a?r|mare))|'s (?:place|house|home)))"       # "at her brother's house" is not about the brother


def _pattern(words: str, before: str = "", after: str = "") -> re.Pattern:
    return re.compile(plain(rf"(?<![{_L}]){before}(?:{words}){_JI}{after}(?![{_L}])"), re.I)


def _own_and_others(speaker: str, sex: str) -> tuple[re.Pattern | None, re.Pattern]:
    ties = TIES.get(speaker, _NEIGHBOURS)
    mine, others = [], []
    for tie, (woman, man) in _KIN.items():
        for s, w in (("F", woman), ("M", man)):
            (mine if tie in ties and sex in ("", s) else others).append(w)
    # "her mother" is never the pensioner, and "my own mother" only when it is her child who says it
    child = speaker in ("son", "daughter", "child")
    own = _pattern("|".join(mine), r"(?<!her )(?<!his )(?<!their )" + ("" if child else r"(?<!own )") + r"(?<!की )(?<!के )(?<!का )(?<!उनकी )(?<!उनके )(?<!उसकी )(?<!उसके )(?<!इनकी )(?<!इनके )(?<!अपनी )(?<!अपने )(?<!unki )(?<!unke )(?<!uski )(?<!uske )(?<!apni )(?:(?:my own|my|our|the|मेरी|मेरे|हमारी|हमारे|हमार|meri|mere|hamari|hamare)\s+)?")
    other = _pattern("anotherone|" + "|".join(others + mine), r"(?<!with )(?<!with my )(?<!with her )(?<!to my )(?<!to her )(?<!at my )(?<!at her )", _PLACE)
    return own, other


_WHOM: dict = {}
_PARENT = "|".join(_KIN["parent"]) + rf")(?:\s*(?:जी|ji))?(?![- ]in[- ]law)(?![{_L}])"
_MY_PARENT = re.compile(plain(rf"(?<![{_L}])(?:my own|my|मेरी|मेरे|meri|mere)\s+(?:own\s+)?(?:" + _PARENT), re.I)
_OUR_PARENT = re.compile(plain(rf"(?<![{_L}])(?:my own|my|our|मेरी|मेरे|हमारी|हमारे|meri|mere|hama+ri|hama+re)\s+(?:own\s+)?(?:" + _PARENT), re.I)
_NOT_HERS = re.compile(plain(rf"(?<![{_L}])(?:(?:my |our |his |her )?step[- ]?(?:mother|father|mom|dad|son|daughter|brother|sister|wife)|सौतेल[ीेा]\s*\S+|sautel[iea]\s*\w+|(?:my |his )?(?:first|second|other|ex|former)[- ]?\s*(?:wife|husband)|(?:मेरी\s*|meri\s*)?(?:पहली|दूसरी|दूसरे|पहले|pehli|dusri)\s*(?:पत्नी|बीवी|पति|patni|biwi|pati)|(?:she|he)'s\s+(?:sister|brother|husband|wife|mother|father|son|daughter)|वो\s*(?:की|के|का)\s*(?:बहन|भाई|पति|पत्नी|माँ|मां|पिता|बेटा|बेटी|बेटे))(?![{_L}])"), re.I)


def whom(reply: str, speaker: str = "", sex: str = "") -> list[tuple[str, bool]]:
    """The reply in pieces, with the caller's own word for the pensioner replaced. The second value: this piece is about another person."""
    k = (speaker, sex if sex in ("F", "M") else "")
    reply = _WHO_DIED.sub(r"\1 who", reply)
    own, other = _WHOM[k] = _WHOM.get(k) or _own_and_others(*k)
    text = re.sub(r"(?i)\blost (?:my|our) ", "lost my ", reply)
    text = _NOT_HERS.sub(" anotherone ", text)               # "my first wife", "his sister"
    if speaker not in ("son", "daughter", "child"):         # a daughter-in-law's "my mother" may be her own. Then ask, and do not guess
        text = (_MY_PARENT if speaker in ("daughter-in-law", "son-in-law", "in-law") else _OUR_PARENT).sub(" anotherone ", text)
    text = own.sub(lambda m: "her" if re.search(r"(?i)(?:lost|call|see|saw|met) $", text[:m.start()]) else "she" if m[0].isascii() else "वो", text)
    rest = lambda p: _SHE.search(_BEAST.sub(" ", other.sub(" ", _HERS.sub(" ", p) if other.search(_HERS.sub(" ", p)) or _BEAST.search(p) else p)))  # noqa: E731
    return [(p, bool(other.search(p) or _BEAST.search(p) or _NEXT_DOOR.search(p) and (DIED.search(p) or GENTLE.search(p))) and not rest(p)) for p in pieces(text)]


_NEXT_DOOR = _any(r"(?:in|at) (?:the |our |my |a )?(?:neighbou?r\w*(?:'s|s')?(?: (?:house|home|place|family))|neighbou?rhood|next house|house next door)", r"(?:पड़ोसी|पड़ोसियों|पड़ोसन)\s*(?:के|की)\s*(?:यहाँ|यहां|घर)", r"पड़ोस\s*(?:में|के)", r"(?:padosi\w*|padosan)\s*(?:ke|ki)\s*(?:yah?a+n?|ghar)", r"pados\s*(?:me|mein|ke)")


_WHO_DIED = re.compile(r"((?:it was|it is|that was|it's) (?:my|our|his|her) [\w-]+(?:[- ]in[- ]law)?)\s*(?:,\s*[^\s,.!?]+(?: [^\s,.!?]+)?)?\s*,?\s*who\b", re.I)      # "It was my mother, Kamla, who passed away"
_HERS = _any(r"(?:her|his)(?= \w)", r"उनक[ीेा](?=\s)", r"उसक[ीेा](?=\s)", r"unk[iea](?=\s)", r"usk[iea](?=\s)")
_SHE = _any(r"she|he|her|him", r"वो|वह|उनको|उन्हें", r"woh?|unko")
_BEAST = _any(r"(?:the |our |my |her )?(?:dog|cow|buffalo|goat|phone|card|certificate|battery)", r"गाय|भैंस|कुत्ता|बकरी|फ़ोन|कार्ड|घुटने|भूख|गर्मी|ठंड|हँसते|हंसते", r"ga+y|bhains|kutta|bakri|card")


def speaks_of_them(reply: str) -> bool:
    """"He is having a bath": whoever says this is not the pensioner."""
    return bool(_SHE.search(plain(reply))) and not _FIRST.search(plain(reply))


def other_loss(reply: str, speaker: str = "", sex: str = "") -> bool:
    """They have just told us that somebody else has died."""
    return any(elsewhere and _piece(p) in ("died", "both") for p, elsewhere in whom(plain(reply), speaker, sex))


def not_about_me(reply: str) -> str:
    """"I am his son, I am in the field, he is at home": only the last part is about the pensioner."""
    return ". ".join(p for p in pieces(reply) if not _FIRST.search(plain(p)) or _SHE.search(plain(p)))


# "I am at work, I am driving": they have no time now, whatever they know.
BUSY = _any(r"i(?:'m| am) (?:\w+ )?(?:busy|driving|at work|(?:in|at|on) (?:a |the |my )?(?:meeting|fields?|bus|train|office|market|shop|work|duty|bank|school))", r"no time", r"(?:\S+\s+){1,3}?(?:में|मे|पर|पे)\s*(?:हूँ|हूं)", r"व्यस्त", r"बिज़ी|बिजी", r"टाइम\s*नहीं|समय\s*नहीं", r"(?:\w+\s+){1,3}?(?:mein|me|par|pe)\s+(?:hu+n?|hoo?n)", r"busy", r"time\s*nahi+n?")
# "Before Diwali", "in the month of Phagun": when it was, though not in which year.
_SEASON = r"(?:दिवाली|दीवाली|दीपावली|होली|दशहर[ेा]|राखी|ईद|नवरात्रि?|छठ|शिवरात्रि|लॉकडाउन|सर्दी|सर्दियों|गर्मी|गर्मियों|बरसात|सावन|भादों|कार्तिक|कातिक|फागुन|चैत|बैसाख|जेठ|असाढ़|आषाढ़|क्वार|अगहन|पूस|माघ|diwali|deepawali|holi|dussehra|dasehra|rakhi|eid|navratri|chhath|shivratri|lockdown|winter|summer|monsoon|sardi|sardiyon|garmi|garmiyon|barsa+t|sa+wan|sa+van|bhadon|ka+rtik|ka+tik|pha+gun|fa+gun|chait|baisakh|jeth|asadh|aghan|poos|magh)"
TELLS_WHEN = _any(r"(?:(?:on|last|this) )?(?:sunday|monday|tuesday|wednesday|thursday|friday|saturday)(?: night| morning| evening)?", r"(?:पिछले\s*|इसी\s*)?(?:सोम|मंगल|बुध|गुरु|शुक्र|शनि|रवि|इत)वार\s*(?:को|की)?", r"(?:\d+|एक|दो|तीन|चार|पाँच|ek|do|teen|cha+r|pa+nch|one|two|three|four|five)\s*(?:जाड़े|सर्दियाँ|गर्मियाँ|बरसातें|होली|दिवाली|दीवाली|ja+de|sardiya+n?|holi|diwali|winters?|summers?|monsoons?|harvests?)", rf"(?:last|this|पिछल[ेीा]|इस|इसी|pichh?l[ei]|is|isi)\s*(?:साल\s*|sa+l\s*)?{_SEASON}", rf"{_SEASON}\s*(?:का\s*महीना|ka\s*mahina|day|ke\s*din|के\s*दिन)", r"(?:before|after|around|at|on|during|since) (?:the )?(?:diwali|deepawali|holi|dussehra|rakhi|eid|christmas|new year|navratri|chhath|monsoon|rains|winter|summer|harvest|lockdown|corona|covid)", r"(?:दिवाली|दीवाली|दीपावली|होली|दशहरे|दशहरा|राखी|ईद|नवरात्रि?|छठ|लॉकडाउन|कोरोना|सर्दियों|गर्मियों|बरसात)\s*(?:से|के|में|पर|पे|वाले)\S*", r"(?:diwali|deepawali|holi|dussehra|dasehra|rakhi|eid|navratri|chhath|lockdown|corona|sardiyon|garmiyon|barsa+t)\s*(?:se|ke|me|mein|par|pe|wale)", r"(?:सावन|भादों|कार्तिक|फागुन|चैत|बैसाख|जेठ|असाढ़|आषाढ़|क्वार|अगहन|पूस|माघ)\s*(?:के|में|मे)", r"(?:saavan|sawan|bhadon|kartik|pha+gun|fa+gun|chait|baisakh|asadh|aghan|poos|magh)\s*(?:ke|me|mein)")
_FIRST = _any(r"हूँ|हूं", r"hu+n?|hoo?n", r"i am|i'm")
# "You people say she is dead" and "your record says she died" repeat what somebody else said. They are not the family's answer.
_REPEATED = re.compile(rf"(?<![{_L}])(?:(?:you|you people|they|people|your \w+|the (?:record|office|worker)|somebody|someone|who)(?: \w+)? (?:say|says|said|saying|think|thinks|told|wrote|claim|claims|marked)(?: \w+){{0,3}}? (?:(?:is|has|was|had|as) )?|"
                       + plain(r"(?:तुम|आप|लोग|किसने|कौन|रिकॉर्ड|दफ़्तर)\s*(?:लोग\s*|ने\s*|में\s*)?(?:कह\S*|बोल\S*|लिख\S*)\s*(?:रह[ेाी]\s*)?(?:(?:हो|हैं|है|दिया|था)\s*)?(?:कि\s*)?(?:(?:वो|वह)\s*)?") + "|"
                       + r"(?:tum|aap|log|kisne|record|daftar)\s*(?:log\s*|ne\s*|mein\s*)?(?:keh\w*|kah\w*|bol\w*|likh\w*)\s*(?:rahe?\s*)?(?:(?:ho|hain|hai|diya|tha)\s*)?(?:ki\s*)?(?:woh?\s*)?" + rf")(?:{DIED.pattern}){_ENDING.pattern}\s*\??", re.I)
_IS_SHE_DEAD = re.compile(rf"\b(?:is|has) (?:she|he) (?:{DIED.pattern})[^.!?।]*\?", re.I)              # they are asking us
_TO_US = re.compile(plain(r"(?:आप\s*)?(?:पूछ|बोल|कह|सुन|चाह|फोन\s*कर|बात\s*कर)\s*रह[ेीा]\s*(?:हैं|है|हो)?") + r"|(?:aap\s*)?(?:puchh?|bol|keh|sun|chah|phone\s*kar|baat\s*kar)\s*rahe?i?\s*(?:hai+n?|ho)?", re.I)


# Phrases with a death word in them that are not about a death.
_FIGURE = _any(r"(?:देहांत|मौत|मृत्यु|dehant|maut|mrityu|death)\s*(?:का\s*|की\s*|ka\s*|ki\s*)?(?:रिकॉर्ड|एंट्री|record|entry|report)\S*", r"मार\s*डाल(?:ेंगे|ेगा|ेगी|ूँगा)\S*", r"ma+r\s*da+l(?:en?ge|ega|egi|un?ga)",
               r"no (?:more|longer) (?:living|live|lives|staying|stays?) (?:here|there|with us|with me|at|in)\b[\w ]*", r"no longer (?:lives?|stays?)[\w ]*", r"(?:अब\s*)?(?:यहाँ|यहां|इधर|हमारे\s*साथ)\s*(?:अब\s*)?नहीं\s*रह\S*", r"(?:अब\s*)?नहीं\s*रह(?:त[ेीा]|तीं)\S*(?:\s*(?:यहाँ|यहां|अब))?", r"नहीं\s*रह\S*\s*(?:अब\s*)?(?:यहाँ|यहां|इधर)", r"(?:ab\s*)?(?:yaha+n?|idhar|hama+re\s*sa+th)\s*(?:ab\s*)?nahi+n?\s*rah\w*", r"nahi+n?\s*rah(?:t[iea])\w*", r"nahi+n?\s*rah\w*\s*(?:ab\s*)?(?:yaha+n?|idhar)",
               r"मर\s*ग\S+\s*(?:\S+\s*)?(?:बिजली|लाइट|बैटरी|फ़ोन|मोबाइल)", r"(?:बिजली|लाइट|बैटरी|मोबाइल)\s*मर\s*ग\S+", r"died (?:laughing|of (?:laughter|shame|boredom))", r"back from the dead",
               r"(?:ज़िंदगी|ज़िन्दगी|जिंदगी|उम्र|zindagi|umr)\s*(?:\S+\s+){0,3}?(?:गुज़र\S*|गुजर\S*|guza?r\w*)", r"(?:रात|raat)\s*(?:बड़ी\s*|badi\s*)?(?:मुश्किल\s*से|कैसे|ठीक|आराम\s*से|mushkil\s*se|kaise|theek|aaram\s*se)\s*(?:गुज़र\S*|गुजर\S*|guza?r\w*)", r"मौत\s*आए\S*", r"maut\s*aaye", r"dead (?:tired|against|set|sure|serious|slow|right|drunk)", r"(?:nearly|almost) (?:died|dead)", r"(?:at|to|for|from) (?:a|the|her|his|my|our|some\w*)(?: \w+(?:'s)?){0,2} (?:funeral|last rites)", r"(?:तेरहवीं|बरसी|श्राद्ध|अंतिम\s*संस्कार|अर्थी|मातम)\s*(?:में|मा|तक|से)", r"(?:terahv\w+|barsi|shraddh?|antim\s*sanskar|arthi)\s*(?:mein|me|tak|se)(?!\w)",
               r"(?:खा|पी|बोल|मान|चल|सुन|उठ|बैठ|कर|हो|ले|दे|आ|जा|मिल|दिख|सो)\s*(?:(?:ही|तो|भी)\s*)?(?:नहीं|नही)\s*रह[ीेा]\S*", r"(?:kha|pi|bol|ma+n|chal|sun|uth|baith|kar|ho|le|de|aa|ja|mil|dikh|so)\s*(?:(?:hi|to|bhi)\s*)?nahi+n?\s*rah[aie]+n?", r"(?:में|पर|यहाँ|यहां|जैसी|जैसे|जैसा)\s*(?:अब\s*)?(?:नहीं|नही)\s*रह[ीेा]\S*", r"(?:mein|me|par|pe|yaha+n?|jaisi|jaise)\s*(?:ab\s*)?nahi+n?\s*rah[aie]+n?",
               r"(?:हँसते|हंसते|काम करते|चलते|चढ़ते|थक)\s*(?:\S+\s*)?(?:कर\s*|के\s*)?मर\s*ग\S+", r"(?:मंदिर|mandir|छत|chhat|कमरे|kamre|सीढ़ी\S*|sidhi)\s*(?:\S+\s*){0,2}?(?:ऊपर|u+par)\s*(?:चल\S*|chal\w*)\s*(?:ग\S+|ga\w+)", r"(?:ऊपर|u+par)\s*(?:चल\S*|chal\w*)\s*(?:ग\S+|ga\w+)(?:\s*(?:हैं|है|hai+n?))?(?=\W*(?:मंदिर|mandir|छत|chhat|कमरे|kamre))", r"(?:ऊपर|u+par)\s*(?:वाले\s*|wale\s*)?(?=(?:मंदिर|mandir|छत|chhat|कमरे|kamre))", r"(?:write|mark|put)(?: \w+){0,3} (?:dead|deceased|died|alive|living)", r"(?:for|to) (?:me|us),? (?:she|he) (?:is|has|was)(?: \w+){0,2}? (?:dead|died|no more)", r"(?:मेरे|हमारे)\s*लिए\s*(?:तो\s*)?(?:(?:वो|वह)\s*)?(?:तो\s*)?(?:कब\s*(?:का|के|की)\s*)?(?:मर\s*\S+|मृत)", r"(?:mere|hama+re)\s*liye\s*(?:to\s*)?(?:woh?\s*)?(?:to\s*)?(?:kab\s*k[aei]\s*)?mar\s*\w+",
               r"लिख(?:वा)?\s*(?:दूँगा|दूँगी|देंगे|दोगे|देना)\s*(?:\S+\s*){0,4}", r"likh(?:wa)?\s*(?:du+n?g[aie]|denge|doge|dena)\s*(?:\w+\s*){0,4}", r"(?:मौत|मृत्यु|देहांत)\s*(?:तो\s*)?(?:हुई|हुआ)\s*(?:है\s*|थी\s*|था\s*)?(?:हमारे\s*)?(?:घर|परिवार)\s*में", r"(?:maut|dehant)\s*(?:to\s*)?(?:hui|hua)\s*(?:hai\s*|thi\s*|tha\s*)?(?:hamare\s*)?(?:ghar|pariva+r)\s*(?:mein|me)", r"(?:घर|परिवार)\s*में\s*(?:एक\s*)?(?:मौत|देहांत)\s*(?:तो\s*)?(?:हुई|हुआ)\s*(?:है|थी|था)?", r"a death in (?:the|our) (?:house|home|family)", r"(?:बोल|कह|लिख)\s*द[ोे]\s*(?:\S+\s*){0,4}", r"(?:bol|keh|likh)\s*do\s*(?:\w+\s*){0,4}", r"(?:जीवित|ज़िंदा|zinda|jinda)\s*(?:नहीं|nahi+n?)\s*(?:तो|to)(?!\w)")
_IS_SHE = re.compile(plain(r"^\s*(?:क्या|kya)\s.*\?\s*$") + r"|^\s*is (?:she|he) .*\?\s*$", re.I)                     # they are asking us
_HEARSAY = re.compile(rf"(?<!i )\b(?:\w+ )(?:said|says|say|told \w+|wrote|claims?) (?:that )?(?:\w+ ){{1,2}}?(?:is |has |was |had )?(?:{DIED.pattern})", re.I)      # "which idiot said she died?"


def _piece(p: str) -> str:
    """alive, died, both or none: what one piece of a reply says, whoever it is about."""
    if GENTLE.search(p):
        return "both" if LIVES.search(GENTLE.sub(" ", p)) and not CLEARLY.search(p) else "died"
    rest = NOT_DIED.sub(" ", p)
    denied = rest != p
    died = bool(DIED.search(rest))
    if ASKS.search(p) and not denied and not died:
        return "none"
    left = rest
    for a, b in reversed([(m.start(), _ENDING.match(rest, m.end()).end()) for m in DIED.finditer(rest)]):
        left = left[:a] + " " + left[b:]
    # A question is not an answer: a garbled "why are you asking?" keeps only "...are ...ing?", which looks like "she is resting".
    told = "" if left.rstrip().endswith("?") and not CLEARLY.search(left) else left
    lives = denied or any(not _NEGATED.search(told[:m.start()]) for m in LIVES.finditer(told)) or bool(_ALONE.fullmatch(told))
    return "both" if died and lives else "died" if died else "alive" if lives else "none"


# "My brother swears he saw him": what somebody else says is not what this caller knows. Her own "she says her knee hurts" is.
SAYS_SO = _any(r"(?:everybody|everyone|people|villagers|neighbou?rs|they|the (?:whole )?village) (?:will|would|might|may) (?:tell|say)(?: you)?", r"(?:wife|husband|brother|sister|cousin|uncle|aunt|neighbou?rs?|friend|people|others|somebody|someone|they|everyone|villagers)(?:[- ]in[- ]law)? (?:only )?(?:swears?|says?|claims?|reckons?|thinks?|tells? me|told me|keeps? saying)",
               r"(?:भाई|भाभी|चाचा|चाची|पड़ोसी|पड़ोसन|लोग|दोस्त|पत्नी|बीवी|पति|बहन|किसी|सब)\s*(?:तो\s*|ने\s*)?(?:(?:कह|बोल|बता)\S*\s*(?:रह\S*\s*)?(?:है|हैं|था|थे|थी))", r"(?:bhai|bhabhi|cha+cha|cha+chi|padosi|log|dost|biwi|patni|pati|behe?n|kisi|sab)\s*(?:to\s*|ne\s*)?(?:(?:keh|kah|bol|bata)\w*\s*(?:rah\w*\s*)?(?:hai+n?|tha|the|thi))")
# "Can a dead man speak English?", "my uncle paid the clerk for a death certificate"
_DEAD_MEN_TALK = _any(r"(?:can|could|does|do|will|how can) (?:a |any )?dead (?:man|woman|person|people|body|men|one)s?[^.!?]*", r"(?:मरा|मरी|मरे)\s*(?:हुआ|हुई|हुए)?\s*(?:आदमी|औरत|इंसान|लोग)\s*(?:\S+\s*){0,3}?(?:बोल|बात|आ|चल)\S*", r"(?:मुर्दा|मुर्दे|murda|murde)\s*(?:\S+\s*){0,3}?(?:बोल|बात|bol|ba+t)\S*", r"mar[aei]\s*(?:hu[aie]\w*)?\s*(?:a+dmi|aurat|insa+n|log)\s*(?:\w+\s*){0,3}?(?:bol|ba+t)\w*",
                      r"[^.!?।,]*(?:fake|forged|false|bribed?|फ़र्ज़ी|झूठ\S*|(?:पैसे|पैसा)\s*(?:खिला|दे|देकर)\S*|farzi|farji|jhoo?th\w*|pa+is[ea]\s*(?:khila|de|dekar)\w*)[^.!?।,]*(?:certificate|प्रमाण\S*|prama+n\w*)[^.!?।,]*")
_DID_I_SAY = re.compile(plain(r"(?:मैंने|हमने|maine|humne)\s*(?:\S+\s+){0,2}?(?:कहा|बोला|kaha|bola)\s*(?:\S+\s*){0,3}?\?") + r"|(?:when|did|where) (?:did )?i (?:ever )?(?:say|said)[^.!?]*\?", re.I)      # "When did I say that I don't know?"
# "She is missing" is neither living nor dead. "Her card is missing" and "nobody has found her papers" are not about her at all.
_A_THING = _any(r"glasses|spectacles|teeth|slippers|shoes|stick|bag|purse|ring", r"चश्मा|चश्मे|दाँत|चप्पल|जूत\S*|लाठी|थैला|cha?shm[ae]|chappal|la+thi", r"pension", r"cards?", r"papers?", r"documents?", r"passbook", r"money", r"keys?", r"phone", r"certificate", r"number", r"signal", r"पेंशन", r"काग\S*", r"कार्ड", r"दस्तावेज़?", r"पासबुक", r"पैस\S*", r"चाबी", r"फ़ोन", r"नंबर", r"प्रमाण\S*", r"ka+ga[zj]\w*", r"pais[ae]\w*", r"cha+bi")
_GONE = _any(r"(?:भीड़|मेले|स्टेशन|bhee?d|mele|station)\s*(?:में|पर|से|me+i?n?|par|pe|se)\s*(?:\S+\s*)?(?:छूट|बिछड़|बिछुड़|chh?u+t|chhoot|bichh?[au]d)\S*", r"(?:तब|tab)\s*(?:से|se)\s*(?:\S+\s*){0,2}?(?:लौट|वापस|laut|wa+pas)\S*\s*(?:ही\s*|आ\S*\s*|hi\s*|aa?y?\w*\s*)?(?:नहीं|nahi+n?)", r"(?:got|was) (?:lost|separated) (?:in|at|from) (?:the |a )?(?:crowd|fair|mela|station|group|others)", r"since then (?:she|he) (?:has |had )?(?:not|never)(?: \w+)? (?:come|returned|been (?:seen|found))", r"(?:न|ना|na)\s*(?:लाश|शव|la+sh|body)\s*(?:मिल|mil)\S*", r"(?:has|have|did) (?:some|any)(?:body|one) (?:found|find|traced?|seen) (?:her|him)(?! \w)", r"any news (?:of|about) (?:her|him)(?! \w)", r"missing(?! (?:her|his|their|my|our|the|you|us|me|a) )", r"no (?:trace|news) of (?:her|him)", r"never (?:came (?:back|home)|returned)", r"(?:not|n't|nobody|no one|never)(?: has| have| ever| been able to| yet)* (?:found|find) (?:her|him)(?! \w)", r"(?:searching|still looking) for (?:her|him)(?! \w)", r"(?:got|is|was) lost(?! (?:in|without|for|to) )", r"nobody knows where (?:she|he) (?:is|went)",
             r"लापता", r"गुमशुदा", r"ला\s*पता", r"la+\s?pata", r"gumshuda", r"(?:लौट\S*|वापस)\s*(?:ही\s*|के\s*|कर\s*)?(?:नहीं|नाहीं)\s*(?:आए|आई|आईं|लौट\S*)", r"(?:laut\w*|wapas)\s*(?:hi\s*|ke\s*|kar\s*)?nahi+n?\s*(?:aa?y?[ei]\w*|laut\w*)",
             r"(?:खो|गुम)\s*(?:हो\s*)?(?:गई|गईं|गए|गयी|गये)", r"(?:kho|gum)\s*(?:ho\s*)?ga(?:yi|ye|i|e)n?", r"कोई\s*(?:अता[- ]?)?\s*(?:पता|सुराग|ख़बर)\s*नहीं", r"koi\s*(?:ata[- ]?)?\s*(?:pata|surag|khabar)\s*nahi+n?")
# These words need a hint that she left: "not found" alone may be about the pension.
_LEFT = _any(r"left (?:the |her |his |our )?(?:house|home)", r"ran away", r"walked out", r"police", r"घर\s*(?:से|छोड़\S*)", r"मेले", r"पुलिस", r"थाने", r"रिपोर्ट", r"ghar\s*(?:se|chh?od\w*)", r"mele", r"thane", r"report")
_NOT_FOUND = _any(r"not found", r"n't found", r"(?:do not|don'?t) know where (?:she|he) (?:is|went)", r"(?:नहीं|नाहीं)\s*मिल\S+", r"मिल\S+\s*(?:ही\s*)?नहीं", r"पता\s*नहीं", r"नहीं\s*पता", r"nahi+n?\s*mil\w+", r"mil\w+\s*(?:hi\s*)?nahi+n?", r"pata\s*nahi+n?", r"nahi+n?\s*pata")
_CAME_BACK = _any(r"(?:is|are|at) (?:at )?home(?: now)?", r"brought (?:her|him) (?:back|home)", r"(?:अब\s*)?घर\s*(?:पर|में|पे)\s*(?:ही\s*)?(?:हैं|है)", r"घर\s*(?:छोड़|ले)\s*(?:ग\S+|आ\S+)", r"ghar\s*(?:pe|par|me|mein)\s*(?:hi\s*)?hai+n?", r"(?:be|come|came|is|are) back", r"(?:but|then|and) (?:we |they )?(?:\w+ )?found (?:her|him)", r"by (?:evening|night|tomorrow)", r"right now", r"fine", r"शाम\s*तक", r"आ\s*जा\S+", r"मिल\s*(?:गई|गईं|गए)", r"लौट\s*(?:आई|आईं|आए)", r"sha+m\s*tak", r"aa?\s*ja\w+", r"mil\s*ga\w+", r"laut\s*aa?y\w*")
_I_HAVE_NO_IDEA = _any(r"(?:मुझे|हमें|हमको|मुझको|mujhe|mujhko|hame+in?|humko|hamko)(?:\s*(?:तो|to))?\s*(?:इसका\s*|iska\s*)?(?:कोई|koi)\s*(?:पता|ख़बर|pata|khabar)\s*(?:नहीं|nahi+n?)")


def is_missing(reply: str, speaker: str = "", sex: str = "") -> bool:
    """Nobody knows where the pensioner is."""
    others = {p.strip() for p, elsewhere in whom(plain(reply), speaker, sex) if elsewhere} if speaker else set()       # "My father is missing, mother is at home"
    said = ". ".join(p for p in re.split(r"[.!?।,;]+|\s(?:and|but|और|लेकिन|aur|lekin)\s", plain(reply)) if not _A_THING.search(p) and not _I_HAVE_NO_IDEA.search(p) and p.strip() not in others)
    if _CAME_BACK.search(plain(reply)) or DIED.search(said):
        return False
    return bool(_GONE.search(said) or _LEFT.search(said) and _NOT_FOUND.search(said) or _NOT_BACK.search(said) and _LOOKED.search(said))


# "He is not back from the field" is no riddle. "He never came back, we looked everywhere" is.
_NOT_BACK = _any(r"(?:not|n't|never) (?:come|came|returned?|been) ?(?:back|home)?", r"(?:लौट[ेीा]?|वापस\s*आ\S+)\s*(?:ही\s*)?(?:नहीं|नाहीं)", r"(?:laut[eia]?|wapas\s*a+\w*)\s*(?:hi\s*)?nahi+n?")
_LOOKED = _any(r"(?:searched|looked)(?: for (?:her|him))? (?:everywhere|a lot|all over)", r"till (?:today|now|date)", r"to this day", r"ढूँढ\S*|ढूंढ\S*|खोज\S*", r"आज\s*तक", r"dhu+n?dh\w*|khoj\w*", r"a+j\s*tak")


_NOT_KNOWING_WHY = _any(r"(?:i |we )?(?:do not|don'?t) know (?:why|who (?:told|marked|said|wrote|did|has|gave|put)|(?:how|what) (?:you|this|it|that|your|the (?:office|record|mistake)))[\w' ]*", r"no idea (?:why|who (?:told|marked|said|wrote|did|has|gave|put)|how (?:you|this|it|that))[\w' ]*",
                        r"(?:मुझे\s*|हमें\s*)?(?:पता\s*नहीं|नहीं\s*पता)\s*(?:\S+\s*){0,2}?(?:क्यों|किसने|कैसे(?!\s*(?:हैं|है|हो|रह|जी)))[^.!?।,]*", r"(?:mujhe\s*|hame+in?\s*)?(?:pata\s*nahi+n?|nahi+n?\s*pata)\s*(?:\w+\s*){0,2}?(?:kyu?o?n?|kisne|kaise(?!\s*(?:hai|ho|rah|ji)))[^.!?,]*")


_OTHERS_DO = _any(r"(?:लोग|मेहमान|बच्चे|घर\s*वाले|सब|log|mehma+n|bachche|ghar\s*wa+le|sab)\s+(?:\S+\s+){0,3}?\S*\s*(?:रह[ेी]|rah[ei]+)\s*(?:है|हैं|hai+n?)", r"(?:people|guests|everyone|they all) (?:are|is) \w+ing")
# "I think somebody mixed up the two" is a guess about the office, and not about her.
_GUESS_ABOUT_US = _any(r"(?:i think|maybe|perhaps|i guess) (?:that )?(?:somebody|someone|you|your|the office|they|there is a mistake|it is a mistake)[^.!?]*(?:mix\w*|mistake\w*|wrong\w*|confus\w*|swap\w*)[^.!?]*",
                       r"(?:लगता\s*है|शायद)\s*(?:\S+\s+){0,4}?(?:ग़लती|गड़बड़|अदला-बदली)[^.!?।]*", r"(?:lagta\s*hai|sha+yad)\s*(?:\w+\s+){0,4}?(?:galti|gadbad\w*|mix)[^.!?]*")


def words(reply: str, speaker: str = "", sex: str = "") -> str:
    """What the reply says about the pensioner: alive, died, both, unsure or none. Or someone_else, when it is only about another person.
    `speaker` is how the caller is related, so a son's "my mother" is understood. `sex` is the pensioner's, F or M."""
    reply = MARKED_WRONG.sub(" ", plain(reply))
    reply = _IS_SHE_DEAD.sub(" ", _HEARSAY.sub(" ", _REPEATED.sub(" ", reply)))
    reply = _DEAD_MEN_TALK.sub(" ", _DID_I_SAY.sub(" ", reply))
    reply = _GUESS_ABOUT_US.sub(" ", _NOT_KNOWING_WHY.sub(" ", reply))
    if UNSURE.search(reply):                                 # "Yes, she is alive. I think you should pay the pension": sure about her
        sure = ". ".join(p for p in re.split(r"[.!?।]+", reply) if not UNSURE.search(p) and not DIED.search(p) and (m := _LIVING_WORD.search(p)) and not _NEGATED.search(p[:m.start()]))
        reply = sure or reply
    if UNSURE.search(reply) or is_missing(reply, speaker, sex) or SAYS_SO.search(". ".join(p for p, _ in whom(reply, speaker, sex))):
        return "unsure"
    reply = _OTHERS_DO.sub(" ", _FIGURE.sub(" ", _TO_US.sub(" ", reply)))     # "why are you asking?" says nothing about the pensioner
    found, other = set(), False
    for p, elsewhere in whom(reply, speaker, sex):
        said = "none" if _IS_SHE.search(p) else _piece(p)
        if elsewhere and said != "none":
            other = True
        elif said != "none":
            found.add(said)
    if found:
        return found.pop() if len(found) == 1 else "both"
    return "someone_else" if other else "none"


# ---- both together -------------------------------------------------------------------------------------------

_LETTER = {"A": "alive", "B": "died", "C": "someone_else", "D": "unsure", "E": "unclear"}


def about_life(model, reply: str, speaker: str = "", sex: str = "", question: str = "how") -> Reading:
    """What this reply says about the pensioner: alive, died, someone_else, unsure or unclear. Or "ask", when the two readers
    have different ideas or only the model has one. Then the agent asks "is she living now?", and the family's own answer counts.

    Nothing is written down because of this reading alone. Before anything is filed, call.py says it back and waits for a yes."""
    w = words(reply, speaker, sex)
    if not hasattr(model, "life"):
        text = _TO_US.sub(" ", plain(reply))
        fine = w == "none" and question in ("how", "status") and (_WELL.fullmatch(text) or _MAY_LIVE.search(text)) and not ASKS.search(text)
        return Reading("ask" if fine else {"both": "ask", "none": "unclear"}.get(w, w), w)
    letter, sure = model.life(QUESTIONS.get(question, QUESTIONS["how"]), _PLAIN_TIE.get(speaker, speaker) or "relative", reply, sex)
    m = _LETTER[letter]
    if w == m and m in ("alive", "died") and sure >= 0.5:
        a = m
    elif w == "unsure":
        a = "unsure"
    elif m == "unsure" and w in ("alive", "died", "both"):
        a = "ask"                                           # "he lies in bed, he cannot even speak" is not "I do not know"
    elif m == "unsure" and sure >= 0.6:
        a = "unsure" if sure >= 0.8 else "unclear"
    elif w in ("alive", "died") and m in ("alive", "died") or w == "both":
        a = "alive" if m == "alive" and sure >= 0.95 and w == "both" else "died" if w == "died" and _REMEMBERED.search(plain(reply)) else "ask"
    elif w == "alive":
        a = m if m == "someone_else" and sure >= 0.7 else "ask" if sure < 0.8 else "unclear"
    elif w == "died":
        a = "ask"
    elif w == "someone_else":
        a = "alive" if m == "alive" and sure >= 0.9 else "someone_else"
    elif m == "alive":
        a = "alive" if sure >= 0.9 or sure >= 0.75 and question in ("how", "status") and _WELL.fullmatch(plain(reply)) else "ask" if sure >= 0.5 else "unclear"
    elif m == "died":
        a = "ask" if sure >= 0.6 else "unclear"             # the model may not guess a death
    else:
        a = m if sure >= 0.6 else "unclear"
    return Reading(a, w, m, round(sure, 2))


_REMEMBERED = _any(r"(?:उनकी|इनकी|उसकी|unki|inki|uski|his|her)\s*(?:(?:पहली|दूसरी|pehli|first)\s*)?(?:बरसी|तेरहवीं|श्राद्ध|barsi|terahv\w+|shraddh?)")      # a day of remembrance is kept for nobody who is living
_PLAIN_TIE = {"parent": "mother or father", "other": "neighbour", "not stated": "relative", "child": "son or daughter", "in-law": "daughter-in-law", "sibling": "brother or sister", "self": "relative"}
QUESTIONS = {"how": "How is Kamla Devi these days?", "confirm_alive": "Is Kamla Devi living now?", "sure_alive": "Is Kamla Devi living now?", "confirm_died": "Has Kamla Devi herself passed away?", "phone": "Can Kamla Devi come to the phone now?",
             "visit": "Where and when could an officer meet Kamla Devi?", "certificate": "Does the family have a death certificate for Kamla Devi?", "when_died": "When did Kamla Devi pass away?"}


YES = _any(r"yes", r"yeah", r"yep", r"correct", r"right", r"sure", r"ok(?:ay)?", r"true", r"it is", r"this is (?:the|her|his)", r"हाँ", r"हां", r"हा", r"जी", r"सही", r"ठीक", r"बिल्कुल", r"बिलकुल", r"हँ", r"ठीके", r"एकदम",
           r"ha+n?", r"ji+", r"sahi", r"theek", r"thik", r"bilkul")
NO = _any(r"no", r"nope", r"wrong", r"incorrect", r"नहीं", r"नही", r"ना", r"गलत", r"ग़लत", r"मत", r"nahi+n?", r"nahin", r"galat", r"mat")


SURE = 0.90
_OPENS = re.compile(rf"\s*(?:{YES.pattern}|{NO.pattern})", re.I)


_LAUGHS = re.compile(rf"(?<![{_L}])(?:ha[\s,!]*){{2,}}(?![{_L}])|(?<![{_L}])(?:हा[\s,!]*){{2,}}(?![{_L}])", re.I)      # or a hurried "yes, yes": ask again


def yes_no(reply: str) -> str:
    reply = _LAUGHS.sub(" ", plain(reply))
    y, n = bool(YES.search(reply)), bool(NO.search(reply))
    if y and n and re.match(r"\s*(?:जी\s*)?(?:नहीं|नही|no|nahi)", reply, re.I):
        return "no"
    return "yes" if y and not n else "no" if n and not y else "unclear"


_BESIDES = _any(r"very much(?: so)?", r"definitely", r"certainly", r"indeed", r"why not", r"thank god", r"by god'?s grace", r"(?:भगवान|ईश्वर|ऊपर वाले|अल्लाह) (?:की|के) (?:कृपा|दया|करम|शुक्र) (?:से|है)", r"क्यों नहीं",
                r"(?:she|he|they) (?:is|are)", r"she'?s", r"he'?s", r"they'?re", r"of course", r"absolutely", r"still", r"(?:right )?now", r"sir", r"madam", r"thank you", r"वो|वह|वे", r"हैं|है", r"अभी", r"भी", r"तो", r"साहब|सर|मैडम|भाई|भैया|बेटा|दीदी", r"यही|यह|ये", r"बा|सै|नू|लिखा", r"yahi|yeh?|sai|ba",
                r"wo[h]?|ve", r"hai+n?", r"abhi", r"bhi", r"to", r"sa+hab|bhai|bhaiya|beta|didi")


_LIVING = [plain(w) for w in ("जीवित", "ज़िंदा", "zinda", "jeevit", "living", "alive")]


def only_yes(reply: str) -> bool:
    """A yes, and nothing beside it that we cannot explain. In a garbled "He ha pased away" the "ha" is also Hindi for yes.
    The language model is no help: it is as sure about "Yes, may her soul rest" (0.96) as about "Yes, very much" (0.97)."""
    others = re.findall(rf"[{_L}]+", _BESIDES.sub(" ", YES.sub(" ", plain(reply.lower()))))
    return yes_no(reply) == "yes" and all(max(SequenceMatcher(None, w, x).ratio() for x in _LIVING) >= 0.75 for w in others)      # "हा जीविद हैं" is "yes, living"


# ---- "one", "एक दबाया", "No, 2.": a button, said out loud ----
_ONE, _TWO, _THREE = _any(r"1", r"one", r"ek", r"एक", r"१"), _any(r"2", r"two", r"do", r"दो", r"दुइ", r"dui", r"२"), _any(r"3", r"three", r"teen", r"ti+n", r"तीन", r"३")
_PRESS = _any(r"press\w*", r"button\w*", r"number", r"no\.?(?= ?[123])", r"दब\S*", r"बटन", r"नंबर", r"dab\w*", r"daba+\w*")
_I_DO = _any(r"(?:i|you|we|they) do", r"to do", r"do (?:not|you|it|that|i)")
_LIAR = _any(r"झूठ\S*|ख़राब|खराब|गलत|ग़लत", r"jhoo?th\w*|khara+b|galat", r"wrong|broken|liar|working")
_FILLER = re.compile(rf"{YES.pattern}|{_PRESS.pattern}|" + _any(r"है", r"hai", r"bhai", r"bhaiya", r"beta", r"भाई", r"बेटा", r"बेटी", r"i", r"already", r"okay", r"so", r"then", r"just", r"मैंने", r"maine", r"लो", r"lo", r"then", r"happy", r"सौ बार", r"हैं", r"diya", r"दिया", r"दिए", r"दिहिन", r"रहा", r"रही", r"रहे", r"raha", r"rahi", r"हूँ", r"hu+n?", r"hoon").pattern, re.I)


def pressed(reply: str, buttons: str) -> str:
    """The button they say they pressed, or nothing. "Two years ago", "no one" and "button 1 is not working" are not buttons."""
    if not buttons:
        return ""
    seen = set()
    reply = re.sub(r"[^.,!?।…]*\?", ".", reply) if NO.search(plain(reply)) else reply       # "One? No!"
    for p in re.split(r"[.,!?।…]+|\s-\s", _I_DO.sub(" ", plain(re.sub(r"(?i)\bno\.\s*(?=[123])", "number ", reply)))):
        if NO.search(p) or _LIAR.search(p):
            if re.search(r"[1-3१-३]", p) or _PRESS.search(p):
                return ""
            continue
        digit = {k for k, w in zip("123", (_ONE, _TWO, _THREE)) if w.search(p)}
        if len(digit) == 1 and (k := digit.pop()) in buttons:
            left = _FILLER.sub(" ", {"1": _ONE, "2": _TWO, "3": _THREE}[k].sub(" ", p))
            if not re.search(rf"[{_L}]", left) or _PRESS.search(p) and len(left.split()) <= 2:
                seen.add(k)
        elif digit and _PRESS.search(p):
            return ""
    return seen.pop() if len(seen) == 1 else ""


_ONLY_SO = _any(r"(?:she |he |it )?(?:herself|himself)", r"her only", r"him only", r"उन(?:का|की|के)\s*ही", r"उन्हीं\s*(?:का|की|के)", r"unhi+n?\s*k[aie]", r"वही", r"unk[aie]\s*hi", r"wahi", r"ही", r"hi", r"right", r"that is (?:right|correct)", r"she", r"he", r"her", r"him", r"sir", r"हुआ", r"हुई", r"hua", r"hui", r"लिख\s*\S*", r"likh\s*\w*", r"वो", r"she")


_POLITE_NO = _any(r"जी|अरे|ऐसा|बात", r"ji+|arr?e+y?|aisa|baat", r"that is|that's|it is|it's|sir|madam")                      # "जी नहीं", "अरे, ऐसा नहीं है"
_YOU_ARE_RIGHT = _any(r"आप(?:ने)?", r"(?:कह|बोल)\S*\s*रह\S*", r"aap(?:ne)?", r"(?:keh|kah|bol)\w*\s*rah\w*", r"you(?:'re| are)?")
_WRITE_IT = _any(r"लिख\s*(?:लीजिए|लीजिये|दीजिए|दीजिये|लो|दो|लेना|देना)", r"likh\s*(?:lijiy?e|dijiy?e|lo|do|lena|dena)", r"write (?:it|that|this|so)(?: down)?")
_NOT_COMING = _any(r"नहीं\s*आ\s*(?:रह\S*|त\S+)", r"nahi+n?\s*aa?\s*(?:rah\w*|t[iae]\w*)")          # "आवाज़ नहीं आ रही": the sound, not a no
_NOT_HER = _any(r"not (?:she|her|he|him)(?=\s*(?:[,.]|$))", r"(?:she|वो|वह)\s*(?:नहीं|nahi+n?)(?=\s*[,.।])")


_NO_FIRST = re.compile(plain(rf"\s*(?:जी\s*)?{_NO}(?:\s*[,.!।]|\s+{_NO}(?![{_L}]))") + r"|\s*no\b", re.I)


def agrees(model, reply: str, statement: str, speaker: str = "", sex: str = "") -> str:
    """We have just said what we will write: that the pensioner is "alive", or has "died". Do they agree? yes, no, someone_else or unclear.

    A yes has to be a plain yes, or the same thing said again in their own words. "Yes, my father" is neither."""
    reply = _HOW_OFTEN.sub(" ", reply)
    text = plain(reply)
    rest = _ONLY_SO.sub(" ", _BESIDES.sub(" ", text))
    if _HALF_A_NO.fullmatch(text):
        return "unclear"
    if statement == "alive" and _JUST_GONE.search(text) and words(reply, speaker, sex) != "alive":
        return "unclear"                                    # "Yes, child... that is right. She is gone." An old widower said this
    if yes_no(reply) == "no" and not re.search(rf"[{_L}]", NO.sub(" ", rest)) or only_yes(rest) and "?" not in text and not _NOT_HER.search(text):
        return yes_no(reply)                                # a bare yes or no. There is nothing here for the model to read
    if NO.search(text) and "?" not in text and not _NOT_HER.search(text) and not re.search(rf"[{_L}]", _POLITE_NO.sub(" ", NO.sub(" ", rest))):
        return "no"
    if _NOT_COMING.search(text):
        return "unclear"
    if "?" not in text and not NO.search(text) and words(reply, speaker, sex) in ("none", statement):
        left = re.findall(rf"[{_L}]+", _WRITE_IT.sub(" ", _YOU_ARE_RIGHT.sub(" ", _BESIDES.sub(" ", YES.sub(" ", text)))))
        if _RIGHT.search(text) and not left or _WRITE_IT.search(text) and len(left) <= 1:          # "You are right." "Write that down", with one word lost on the way
            return "yes"
    if _right_first(reply, statement, speaker, sex):
        return "yes"
    if statement == "died" and _NO_FIRST.match(text) and words(reply, speaker, sex) == "died":
        return "unclear"                                    # "No no, I am her son. Mother is no more": the no may be about whose mother we mean
    if statement == "died" and _NO_FIRST.match(text) and words(reply, speaker, sex) == "alive":
        return "no"                                         # "No no! It was my mother-in-law. Mother is fine"
    r = about_life(model, reply, speaker, sex, "sure_alive" if statement == "alive" else "confirm_died")
    said, other = {r.words, r.model}, "died" if statement == "alive" else "alive"
    if _NOT_HER.search(text):
        return "someone_else"
    if r.words == "someone_else":
        return "someone_else" if r.model not in ("alive", "died") or r.model == statement == "died" else "unclear"
    if r.words == "unsure":
        return "unclear"
    if other in said:                                       # anything that points the other way is never a yes
        flat = yes_no(reply) == "no" or r.words == other
        return "no" if flat and statement not in said or r.answer == other else "unclear"
    about = [p for p, elsewhere in whom(_ONLY_SO.sub(" ", _BESIDES.sub(" ", text)), speaker, sex) if elsewhere]
    if about and r.words != statement:
        return "someone_else"
    if r.words == statement or "?" not in text and only_yes(_ONLY_SO.sub(" ", _own_word(_ONLY_SO.sub(" ", text), speaker, sex))):
        return "yes" if yes_no(reply) != "no" or r.words == statement else "unclear"
    if yes_no(reply) == "no" and r.model != statement and (len(reply.split()) <= 4 or _OPENS.match(text)):
        return "no"
    if r.model == statement and r.sure >= 0.9 and yes_no(reply) == "yes" and _OPENS.match(text) and not _ONLY_JI.match(text):
        return "yes"                                        # "Yes, my mother-in-law herself. Fourteenth March."
    return "unclear"


_HOW_OFTEN = re.compile(r"[\s,.!।]*(?:how many times(?: (?:will|do|must|should|have) (?:you|i|we)(?: (?:call|ask|tell|say|told|repeat))?(?: (?:you|me|us|this|it))?)?|(?:कितनी|कितने|कै)\s*बार\s*(?:बताऊँ|बताऊं|बताएँ|बताएं|पूछोगे|पूछेंगे|पूछोगी|बोलूँ|बोलूं)?|kitni\s*ba+r\s*(?:bata\w*|puch\w*|bol\w*)?)[\s?!.।]*$", re.I)       # "Yes, how many times?" is an angry yes
_JUST_GONE = re.compile(plain(r"(?:^|[.,!।]|(?<!\S)(?:वो|वह|अब|कब\s*की|कब\s*के|woh?|ab|kab\s*ki|kab\s*ke))\s*(?:तो\s*|to\s*)?(?:चल[ीेा]\s*(?:ग\S+)|chal[iae]\s*ga\w+|(?:(?:she|he)(?:'s| is| has)? )?(?:long )?gone)\s*(?:वो|वह|है|हैं|woh?|hai+n?|now)?\s*(?:$|[.,!।])"), re.I)
_HALF_A_NO = re.compile(plain(r"[\s,.!।]*(?:जी|ji+|बिल्कुल|बिलकुल|bilkul|absolutely)[\s,.!।]*"), re.I)       # "बिलकुल नहीं" with its last word lost on the line is "बिलकुल"
_ONLY_JI = re.compile(plain(r"\s*(?:जी|ji+)[\s,]+(?!हाँ|हां|हा|ha)"), re.I)                      # "जी" opens a polite no as well: a garbled "जी नहीं" is no yes
_RIGHT = _any(r"right|correct|true", r"सही|ठीके?", r"sahi|theek|thik")


_OR_NOT = re.compile(plain(r"(?:कि|या|ki|ya|or)\s*(?:नहीं|नाहीं|nahi+n?|not)\s*\?"), re.I)
_DAYS_SINCE = _any(r"(?:\S+)\s*(?:दिन|हफ़्ते|हफ़्ता)\s*(?:हुए|हो\s*ग\S+|पहले)", r"\w+\s*(?:din|hafte|hafta)\s*(?:hue|ho\s*ga\w+|pehle)", r"\w+ (?:days?|weeks?) (?:ago|back|now)", r"(?:तेरहवीं|दसवाँ|दसवीं|चौथा)\S*", r"terahvi\w*")
_AT_REST = _any(r"(?:(?:she|he) is )?(?:now )?(?:resting|at rest|at peace|in peace|in a better place|with (?:god|the lord))(?: now)?")


def _says_yes(part: str) -> bool:
    """"Yes", "that is correct", "हाँ सही है", with nothing beside it that we cannot explain."""
    left = _ONLY_SO.sub(" ", _BESIDES.sub(" ", part))
    return "?" not in part and (only_yes(left) or bool(_RIGHT.search(part)) and not re.search(rf"[{_L}]", YES.sub(" ", left)))


def without_tie(text: str, relation_name: str, relation_name_hi: str = "") -> str:
    """We have just read out "wife of Ram Prasad", so "yes, right, Ram Prasad's wife" adds nothing new."""
    from .names import similarity

    said = text.split()
    for full in (relation_name, relation_name_hi):
        own = full.split()
        for i in range(len(said) - 1, -1, -1):
            bare = said[i].strip(".,!?।'")
            if own and bare and bare.isascii() == own[0].isascii() and similarity(bare, own[0]) >= 0.85:
                end = i + 1
                while end < len(said) and not re.search(r"[.!?।,]$", said[end - 1]) and (len(own) > 1 and similarity(said[end].strip(".,!?।"), own[-1]) >= 0.85 or _TIE_WORDS.fullmatch(plain(said[end].strip(".,!?।")))):
                    end += 1
                while i and _TIE_WORDS.fullmatch(plain(said[i - 1])):
                    i -= 1
                said[i:end] = [said[end - 1][-1]] if said[end - 1][-1] in ".,!?।" else []
                break
    return " ".join(said)


_TIE_WORDS = _any(r"जी|दादा|बाबू|भाई|का|की|के|बेटा|बेटे|पुत्र|लड़का|लड़के|पत्नी|घरवाली|बीवी|रहे|थे|थीं|थी", r"ji|dada|ka|ki|ke|beta|bete|patni|ghar|wali|gharwali|biwi|the|thi|thin", r"wife|son|widow|of|is|was")


def _right_first(reply: str, statement: str, speaker: str, sex: str) -> bool:
    """"Yes, that is right. Shall I call my mother?" The first words answer us, if nothing after them takes it back."""
    parts = pieces(plain(reply))
    agreed = [_says_yes(p) for p in parts]
    if any(a and _RIGHT.search(p) for a, p in zip(agreed, parts)):
        rest = ". ".join(p for a, p in zip(agreed, parts) if not a)
    elif agreed and agreed[0] and statement == "died" and (any(when(". ".join(parts[1:]), date.today())) or _DAYS_SINCE.search(". ".join(parts[1:]))):      # "Yes. Third November, at the hospital."
        rest = ". ".join(parts[1:])
    else:
        return False
    rest = _OR_NOT.sub(" ", _CERT.sub(" ", rest))           # "I have the death certificate too", "did you write it or not?"
    if statement == "died":
        rest = _AT_REST.sub(" ", rest)
    said = words(rest, speaker, sex)
    fits = ("none", statement, "someone_else") if statement == "alive" else ("none", statement)       # "Yes, that is right. It was my uncle who died"
    return said in fits and yes_no(rest) != "no" and not _NOT_HER.search(rest) and not _TURNS.search(rest) and (statement == "alive" or not any(e for p, e in whom(rest, speaker, sex) if "?" not in p))


_TURNS = _any(r"but|only|if", r"लेकिन|मगर|पर|अगर", r"lekin|magar|agar|par", r"wrong|false|झूठ\S*|ग़लत|galat|jhoo?th\w*")


def _own_word(text: str, speaker: str, sex: str) -> str:
    """"हाँ, मेरी माँ" from her son is a yes about her."""
    return re.sub(r"\b(?:she|her|he|him|his)\b|वो|" + plain(r"का(?=\s|$)|की(?=\s|$)|(?<=\s)ka(?=\s|$)|(?<=\s)ki(?=\s|$)"), " ", ". ".join(p for p, _ in whom(text, speaker, sex)))


_LIVING_WORD = _any(r"ज़िंदा|ज़िन्दा|जीवित|जिंदा", r"alive|living", r"zinda+|jinda+|jeevit|jivit")


# Said after they had agreed to a death: something went wrong, so take it out and ask again.
_TAKES_BACK = _any(r"(?:that|this|it)(?:'?s| is| was) (?:all )?(?:wrong|not (?:right|true|correct)|false|a (?:lie|joke|mistake))", r"i (?:said|heard|told|pressed|understood)(?: \w+){0,3} wrong\w*", r"(?:pressed|heard|said) (?:it |the )?wrong\w*", r"mis(?:heard|spoke|understood|took)", r"take (?:it|that) back", r"nothing (?:has |have )?(?:ever )?happened(?: to (?:her|him|them))?", r"(?:she|he) (?:has|did|is)(?: not|n'?t)(?: (?:die|died|dead))?(?=\s*(?:[.,!]|$))", r"^\W*never\W*$", r"i thought you (?:meant|were)[\w ]*", r"you mean my", r"not my (?:mother|father|mom|dad|wife|husband|grand\w+)", r"what are you saying", r"who (?:has )?(?:died|passed away)", r"whom?\W*\?",
                   r"ऐसा\s*कुछ\s*(?:भी\s*)?(?:नहीं|ना)\S*", r"कुछ\s*(?:भी\s*)?(?:नहीं|ना)\s*हुआ\S*", r"(?:गलत|ग़लत)\s*(?:सुन|बोल|कह|समझ|दब|है|हो|लिख)\S*", r"(?:गलती|ग़लती)\s*(?:हो|से)\S*", r"झूठ\S*", r"मज़ाक\S*|मजाक\S*|तमाशा", r"किसका|किसकी|किसके(?!\s*लिए\s*(?:बन|कर|ले))", r"aisa\s*kuchh?\s*(?:bhi\s*)?nahi+n?", r"kuchh?\s*(?:bhi\s*)?nahi+n?\s*hua", r"galat\s*(?:sun|bol|keh|kah|samajh|dab|hai|ho|likh)\w*", r"galti\s*(?:ho|se)\w*", r"jhoo?th\w*", r"maza+k\w*|tama+sha", r"kisk[aie](?!\s*liye\s*(?:ban|kar|le))")


def takes_back(reply: str, speaker: str = "", sex: str = "") -> bool:
    """After a yes to a death: "I heard you wrong", "it was my aunt", "who died?"."""
    text = plain(reply)
    return bool(_TAKES_BACK.search(text)) or words(reply, speaker, sex) in ("alive", "both") or any(elsewhere and _WAS_THEIRS.search(p) and not _COUNTS_FROM.search(p) for p, elsewhere in whom(text, speaker, sex))


_COUNTS_FROM = _any(r"after|before|since|when", r"के\s*बाद|से\s*पहले|जब", r"ke\s*ba+d|se\s*pehle|jab")      # "Six months after my father died"
_WAS_THEIRS = _any(r"(?:is|was) (?:for|of) (?:my|another|a different|his|her)", r"^\W*(?:yes |yes, )?for (?:my|another|his|her)", r"(?:का|की)\s*(?:है|हैं|बना)", r"(?:ka|ki)\s*(?:hai+n?|bana)", r"it was|it is|that was|(?:has )?(?:died|passed away|expired)", r"(?:का|की|के)\s*(?:ही\s*)?(?:हुआ|हुई|हुए|था|थी|देहांत)\S*", r"(?:ka|ki|ke)\s*(?:hi\s*)?(?:hua|hui|tha|thi|deha+nt)\w*")


def scoffs(reply: str) -> bool:
    """"Who makes a death certificate for a living woman?" is no yes."""
    rest = _CERT.sub(" ", plain(reply))
    return bool(_LIVING_WORD.search(rest)) and words(rest) != "died"


def has_paper(reply: str, speaker: str = "", sex: str = "") -> str:
    """Does the family have a death certificate for the pensioner? yes, no or unclear."""
    text = plain(reply)
    if _PROBABLY.search(text) and not NO.search(text):
        return "unclear"                                    # "It must be with my brother"
    if _WITH_SOMEONE.search(text) and not NO.search(text) and not UNSURE.search(text):
        return "yes"                                         # "My brother has it"
    if UNSURE.search(text) or _any(r"aadhaa?r", r"आधार", r"birth", r"जन्म", r"passbook", r"ration", r"राशन").search(text) or any(e for _, e in whom(re.sub(_CERT, " ", text), speaker, sex)):
        return "unclear"
    if not _CERT.search(text) and yes_no(reply) == "unclear" and not _HAS_ONE.search(text):
        return "no" if _NOT_YET.search(text) else "unclear"  # "This is all lies": the "है" in it has nothing to do with a certificate
    no, yes = yes_no(reply) == "no" or bool(_NOT_YET.search(text)), yes_no(reply) == "yes" or bool(_HAVE.search(text))
    return "no" if no and not (yes and _HAVE.search(text) and not _NOT_YET.search(text)) else "yes" if yes else "unclear"


def gave_paper(reply: str) -> bool:
    """"We already gave the death certificate at the office." Then do not ask whether they have one."""
    text = plain(reply)
    return any(_CERT.search(p) and _GAVE.search(p) and not NO.search(p) for p in pieces(text))


_PROBABLY = _any(r"होग[ाी]", r"hog[ai]", r"(?:must|should|might|may) (?:be|have)")
_GAVE = _any(r"(?:gave|given|submitted|deposited|handed (?:over|in)|sent)", r"(?:दे|जमा\s*(?:कर|करा|करवा)?|भेज|लगा)\s*(?:दिया|दी|दिये|दिए|चुक\S*|आए)\S*", r"जमा", r"(?:de|jama\s*(?:kar|kara|karwa)?|bhej|laga)\s*(?:diy[ae]|di|chuk\w*|a+ye)", r"jama")
_CERT = re.compile(plain(r"(?:मृत्यु\s*)?प्रमाण\s*पत्र|(?:death\s*)?certificate|papers?|काग़ज़|kaga[zj]"), re.I)
_NOT_YET = _any(r"not (?:yet|made)", r"अभी नहीं", r"(?:नहीं|नही)\s*(?:ही\s*)?(?:है|हैं|था|मिल\S*|बन\S*|लि[यए]\S*|दि[यए]\S*)", r"no (?:such )?(?:death )?(?:certificate|papers?|one)", r"(?:काग़ज़|प्रमाण\s*पत्र|सर्टिफ़िकेट)\s*(?:तो\s*|वग़ैरह\s*|कुछ\s*)?(?:नहीं|नही)(?=\s*(?:[.,!।]|$))", r"बनवाना\s*(?:बाकी|है)", r"banwana", r"nahi+n?\s*(?:bana|mila|hai)", r"बना नहीं", r"we don'?t", r"haven'?t")
_WITH_SOMEONE = _any(r"(?:brother|sister|son|daughter|uncle|father|mother|husband|wife|lawyer|sarpanch)(?:[- ]in[- ]law)? (?:has|have|kept|keeps) (?:it|the certificate|one|that)", r"(?:भाई|बहन|बेटे|बेटी|चाचा|पिताजी|पापा|वकील|सरपंच)\s*(?:साहब\s*|जी\s*)?के\s*पास", r"(?:bhai|behe?n|bete|beti|cha+cha|pita+ji|papa)\s*(?:ji\s*)?ke\s*pa+s")
_HAS_ONE = _any(r"(?:i|we|they) (?:have|got)", r"(?:is )?with (?:me|us)", r"got (?:it|one)", r"बन(?:वा)?\s*(?:लिया|गया|गई|चुका)\S*", r"(?:मेरे|हमारे|घर|उनके|भाई|बेटे)\s*(?:\S+\s*)?(?:पास|पर|में)", r"मिल\s*(?:गया|चुका)\S*", r"^\W*(?:है|hai)\W*(?:जी|ji|ना|na)?\W*$", r"ban(?:wa)?\s*(?:liya|gaya|chuka)\w*", r"(?:mere|hama+re|ghar|unke)\s*(?:\w+\s*)?(?:pa+s|par|me|mein)", r"mil\s*(?:gaya|chuka)")
_HAVE = _any(r"i have", r"we have", r"(?:is )?with (?:me|us)", r"got (?:it|one)", r"बन(?:वा)?\s*(?:लिया|गया|चुका)\S*", r"(?:है|hai)", r"मेरे पास", r"हमारे पास", r"mere pa+s", r"hama+re pa+s", r"original")


_AWAY = _any(r"i'?m (?:in|at) (?:the |my )?(?:shop|office|work)", r"can'?t", r"cannot", r"मैं\s*(?:तो\s*)?(?:\S+\s+)?(?:दुकान|दफ़्तर|शहर)", r"not (?:here|home|at home|now)", r"(?:gone|went|out|asleep|sleeping|bath\w*|field|market|hospital|work)", r"ग(?:ई|यी|ए|ये)\s*(?:हुई\s*|हुए\s*)?(?:है|हैं)", r"सो\s*रह\w*", r"नहीं", r"आ\s*जा(?:एँग|एंग|एग)\S*", r"aa?\s*ja+y?en?g\w*",
             r"आएँग\w+", r"आएग\w+", r"ga[iy]+[ei]?\s*hai+n?", r"so\s*rah\w*", r"nahi+n?", r"aaye?ng\w+")
_CANNOT_TALK = _any(r"(?:will|does|do|can|would) ?(?:not|n'?t) (?:talk|speak|come)\w*", r"won'?t (?:talk|speak|come)", r"hard of hearing", r"come and see", r"(?:कम|नहीं)\s*सुन\S*|सुन\S*\s*(?:कम|नहीं)", r"आ\s*(?:के|कर)\s*(?:\S+\s*)?देख\S*", r"(?:kam|nahi+n?)\s*sun\w*|sun\w*\s*(?:kam|nahi+n?)", r"aa?\s*(?:ke|kar)\s*(?:\w+\s*)?dekh\w*")
_GIVES = _any(r"yes", r"ok(?:ay)?", r"sure", r"one (?:minute|moment|second)", r"hold on", r"wait", r"here (?:she|he) is", r"(?:i will|i'll|let me) (?:call|get|give)\w*", r"speak to (?:her|him)", r"हाँ", r"जी", r"ठीक", r"रुकिए",
              r"रुको", r"एक\s*मिनट", r"देत[ीा]\s*हूँ", r"दे\s*रह[ीा]\s*हूँ", r"बुलात[ीा]\s*हूँ", r"लीजिए", r"बात\s*(?:कीजिए|करो|कर\s*ली?जिए)", r"ha+n?", r"ji", r"ruk\w+", r"ek\s*min\w*", r"bula(?:ti|ta)\s*h\w+", r"lijiye")


# She is living, but not beside the phone. Only asked once we know that she is living: "चली गई हैं" alone can mean a death.
_OUT = _any(r"out (?:on|in|at|with) (?:the |his |her |a |our )?(?:\w+ )?(?:tractor|field\w*|farm|market|cycle|bike|road|village|walk|work|cattle|cows?|goats?)", r"(?:spoke|talked|speak|talk) (?:to|with) (?:her|him) (?:on|over) (?:the )?phone", r"(?:फ़ोन|कॉल)\s*(?:पर|पे)\s*(?:ही\s*)?(?:\S+\s*)?बात\s*(?:हुई|होती|की)\S*", r"(?:phone|call)\s*(?:par|pe)\s*(?:hi\s*)?(?:\w+\s*)?ba+t\s*(?:hui|hoti|ki)\w*", r"(?:lives?|living|stays?|staying|is|she'?s|he'?s) (?:now )?(?:with|at) (?!(?:me|us|home|our)(?!\w))\w+", r"moved (?:to|in|away|out)", r"(?:gone|went|been|off) to", r"(?:is|she'?s|he'?s|gone|went) (?:away|out|outside|asleep|sleeping|resting|bathing|working)", r"(?:in|at) (?:the )?(?:field|fields|farm|market|temple|bazaar|shop|city|village|bath)", r"not (?:at )?(?:home|here)",
            r"(?:खेत|बाज़ार|बाजार|मंदिर|दुकान|मायके|गाँव|शहर|बाहर)\s*(?:में\s*|पर\s*|पे\s*)?(?:\S+\s*)?(?:ग(?:ई|यी|ए|ये)|हैं?|रहत\S*)", r"(?:के\s*(?:यहाँ|पास|घर|साथ))\s*(?:\S+\s*)?(?:रहत|ग(?:ई|यी|ए|ये))\S*", r"सो\s*(?:रह|ग)\S*", r"नहा\s*रह\S*", r"घर\s*(?:पर|में|पे)?\s*नहीं",
            r"(?:khet|ba+za+r|mandir|duka+n|maike|gaa?on|gav|sheher|shahar|bahar)\s*(?:me+i?n?\s*|par\s*|pe\s*)?(?:\w+\s*)?(?:ga[iy]+[ei]?|hai+n?|rehti|rahti|rehte|rahte)", r"ke\s*(?:yah?a+n?|pa+s|ghar|sa+th)\s*(?:\w+\s*)?(?:reht|raht|ga[iy])\w*", r"so\s*(?:rah|gay|gai)\w*", r"naha\s*rah\w*", r"ghar\s*(?:par|me+i?n?|pe)?\s*nahi+n?")
_WITH_ME = _any(r"(?:with|beside|next to) (?:me|us)", r"(?:here|at home)(?: now)?", r"(?:मेरे|हमारे)\s*(?:पास|साथ|यहाँ|घर)", r"यहीं|यहाँ\s*(?:बैठ|हैं)", r"(?:mere|hama+re)\s*(?:pa+s|sa+th|yah?a+n?|ghar)", r"yahi+n?")


def is_out(reply: str) -> bool:
    """ "She is fine, she is in the field", "She lives with my brother now". Asking for her to come to the phone would show we did not listen."""
    text = plain(reply)
    return bool(_OUT.search(text)) and not _WITH_ME.search(re.sub(r"(?:not|no more|no longer) (?:at |living |staying )?(?:here|home)|(?:living|lives?) here (?:no more|any ?more)", " ", text))


_A_DAY = r"(?:morning|evening|afternoon|noon|today|tomorrow|week\w*|sunday|monday|tuesday|wednesday|thursday|friday|saturday|any ?day|any ?time|\d+)"
_DAY_HI = r"(?:सुबह|सवेरे|शाम|दोपहर|कल|परसों|कभी|\S*वार|\d+\s*बजे|हफ़्ते|दिन)"
_DAY_LAT = r"(?:subah|savere|sha+m|dopahar|kal|parso|kabhi|\w+wa+r|\d+\s*baje|hafte|din)"
_COME_THEN = _any(rf"(?<!she will )(?<!he will )(?<!she'll )(?<!he'll )(?<!she can )(?<!he can )(?:come|visit|send (?:him|her|them|someone|the officer|your officer))(?: \w+){{0,5}} {_A_DAY}", rf"{_A_DAY} (?:you can |they can |the officer can |please )(?:come|visit)", rf"{_DAY_HI}\s*(?:\S+\s*){{0,3}}?(?:आइए\S*|आ\s*(?:जाइए|जाओ|जाना|जाएँ|सकते)\S*|आना|मिल\s*(?:लीजिए|लो|लेना))", rf"{_DAY_LAT}\s*(?:\w+\s*){{0,3}}?(?:a+iye\w*|aa?\s*(?:jaiye|ja+o|ja+na|sakte)\w*|a+na|mil\s*(?:lijiye|lo|lena))")


def names_a_day(reply: str) -> bool:
    """ "Come on Monday morning", "कल सुबह आ जाइए"."""
    return bool(_COME_THEN.search(plain(reply)))


def without_ji(reply: str) -> str:
    """"वो कम सुनते हैं जी": the last word is polite, and no yes."""
    return re.sub(r"(?<=\S)\s+(?:जी|ji)(?![^\s.,!?।])", " ", plain(reply))


def hands_over(reply: str) -> bool:
    """Are they passing the phone over now? Being out, asleep or away is a no even when it starts with "yes"."""
    text = without_ji(reply)
    if DIED.search(text) or GENTLE.search(text):            # "Wait, now I remember, somebody said he expired"
        return False
    return bool(_GIVES.search(text)) and not _AWAY.search(text) and not _CANNOT_TALK.search(text)


# ---- what families ask us, and when they want us to stop ----

STOP = _any(r"(?:stop|don'?t|do not|never) (?:contact|bother|disturb)\w* (?:me|us|this number|my family)", r"(?:remove|delete|take) (?:my|our|this) number", r"(?:फ़ोन|कॉल)\s*(?:न|ना|नहीं)\s*(?:कर[ेो]\S*|कीजिए\S*|किया\s*क\S*|करना)(?=\s*(?:[.!,।]|$))", r"(?:phone|call)\s*(?:na|nahi+n?)\s*(?:kare+n?|karo|karna|kijiye)(?=\s*(?:[.!,]|$))", r"(?:मेरा|हमारा|ये|यह)\s*नंबर\s*(?:हटा|काट|मिटा)\S*",
            r"(?:stop|don'?t|do not|never) (?:call|phon|ring)\w*(?: (?:me|us|again|here|back|this number)|(?=\s*(?:[.!,]|$)))", r"(?:don'?t|do not) want to (?:talk|speak|discuss)", r"leave (?:me|us) alone",
            r"(?:फ़ोन|कॉल)\s*मत\s*(?:कर|किय|कीज)\w*", r"बात\s*नहीं\s*करनी", r"परेशान\s*मत\s*\w*", r"(?:phone|call)\s*mat\s*(?:kar|kij|kiy)\w*", r"baat\s*nahi+n?\s*karni", r"pareshan\s*mat\s*\w*")
# Somebody may not want to live any more. Only about themselves: "mar gayi" is how people speak of the pensioner.
DISTRESS = _any(r"(?:kill|hurt|hang) myself", r"(?<!committed )(?<!by )suicid\w*", r"end (?:my|our) (?:life|lives)", r"(?:don'?t|do not|no longer) want to live", r"(?:wants?|wish) to die", r"wish i (?:was|were) dead", r"better (?:off )?dead", r"(?:no|any) reason to live",
                r"जीने\s*(?:का|की)\s*(?:मन|इच्छा|मतलब)\s*(?:ही\s*)?नहीं", r"जीना\s*नहीं\s*चाह\w*", r"मर\s*जाऊँ\w*", r"मरना\s*चाह\w*", r"मरने\s*का\s*मन", r"जान\s*दे\s*द[ूे]\w*", r"भगवान\s*(?:मुझे\s*)?(?:अब\s*)?उठा\s*ले\S*", r"मुझे\s*(?:भी\s*)?(?:साथ\s*)?(?:उठा|बुला)\s*(?:लो|ले)", r"मुझे\s*भी\s*साथ\s*ले\s*जाते", r"(?:अब\s*)?जी\s*के\s*(?:भी\s*)?क्या\s*कर\S*", r"(?:आत्महत्या|ख़ुदकुशी|खुदकुशी)\s*(?!कर\s*(?:ली|लिया|चुक))\S*", r"(?:फाँसी|ज़हर)\s*(?:\S+\s*){0,2}?(?:लूँ\w*|लें\w*|जाऊँ\w*)",
                r"set (?:myself|ourselves) on fire", r"nothing (?:left )?to live for", r"(?:took|taken|swallowed|eaten|ate|drank) (?:\w+ ){0,4}?(?:sleeping pills|poison)", r"(?:hear|see) from me again", r"jump (?:in|into|off|from) (?:the |a )?(?:well|river|roof|bridge|train)\w*",
                r"आत्मदाह", r"(?:ख़ुद|खुद|अपने)\s*को\s*(?:आग|ख़त्म|खत्म|मार)\S*", r"(?:कुएँ|कुएं|नदी|नहर)\s*में\s*(?:कूद|डूब)\s*(?:जा|मर)\S*", r"(?:मैंने|हमने)\s*(?:\S+\s*){0,3}?ज़हर\s*(?:खा|पी)\S*", r"ज़हर\s*(?:खा|पी)\s*(?:लि\S*|लूँ\S*|लेंग\S*)", r"गोलियाँ\s*(?:\S+\s*)?(?:खा|निगल)\s*(?:ली|लीं|लि)\S*(?:\s*(?:मैंने|हमने))?", r"(?:गले\s*में|गले)\s*(?:\S+\s*)?(?:रस्सी|फंदा|फाँसी)", r"(?:फाँसी|फांसी)\s*(?:लगा|ले)\S*", r"(?:मैं|हम)\s*भी\s*(?:उनके|उसके)\s*(?:पास|साथ)\s*(?:चल|जा|आ)\S*", r"मुझे\s*(?:भी\s*)?मार\s*(?:दो|डालो|दीजिए)", r"(?:सब\s*)?ख़?खत्म\s*कर\s*(?:दूँग|लूँग)\S*", r"सब\s*ख़त्म\s*कर\s*(?:दूँग|लूँग)\S*",
                r"(?:aatm|atm)a?da+h\w*", r"(?:kue|kuen|nadi|nahar)\s*me(?:in)?\s*(?:kood|doob)\w*", r"(?:sab\s*)khata?m\s*kar\s*(?:du+n?g|lu+n?g)\w*", r"(?:khud|apne)\s*ko\s*(?:aag|khatam|ma+r)\w*", r"ze?h[ae]?r\s*(?:kha|pi)\s*(?:lu|liy?a|len|loo|ke)\w*", r"(?:main?|hum)\s*bhi\s*(?:unke|uske)\s*(?:pa+s|sa+th)\s*(?:chal|ja|aa)\w*", r"mujhe\s*(?:bhi\s*)?ma+r\s*(?:do|da+lo)",
                r"(?:tired|sick|fed up) of (?:living|life|this life|being alive)", r"(?:wait\w*|pray\w*|want\w*|wish\w*) (?:for )?(?:god|death|him) to (?:take|call) me[\w ]*", r"(?:why|when) (?:does|doesn'?t|will|won'?t) god (?:not )?(?:take|call) me[\w ]*",
                r"(?:जीने|ज़िंदगी|जिंदगी|ज़िन्दगी|जीवन)\s*से\s*(?:\S+\s*)?(?:थक|तंग|ऊब|परेशान)\S*", r"(?:थक|तंग\s*आ|ऊब)\s*(?:गय|गई|चुक)\S*\s*(?:\S+\s*){0,2}?(?:जीने|ज़िंदगी|जिंदगी|ज़िन्दगी)\s*से", r"(?:jeene|zindagi|jindagi|jeevan)\s*se\s*(?:\w+\s*)?(?:thak|tang|oob|ub|pareshan)\w*", r"(?:thak|tang\s*aa?|oob)\s*(?:ga|chuk)\w*\s*(?:\w+\s*){0,2}?(?:jeene|zindagi|jindagi)\s*se",
                r"(?:मौत|मरने)\s*का\s*(?:ही\s*)?इंतज़ार", r"(?:maut|marne)\s*ka\s*(?:hi\s*)?int[ae]*za+r",
                r"jeene\s*k[ai]\s*(?:man+|ichh?a|matlab)\s*(?:hi\s*)?nahi+n?", r"jeena\s*nahi+n?\s*chah\w*", r"mar\s*ja+[ou]+n?\w*", r"marna\s*chah\w*", r"ja+n\s*de\s*d\w+", r"(?:aatma?hatya|khudkushi)(?!\s*kar\s*(?:li|chuk))", r"(?:(?:ph?|f)a+n?si|zeh?a?r)\s*(?:\w+\s*){0,2}?(?:loo?n\w*|lun\w*|lenge|jau\w*)")


_DRINKS = _any(r"(?:बीड़ी|बीडी|सिगरेट|शराब|दारू|चाय|दूध|पानी|हुक्का|काढ़ा)\s*(?:\S+\s*){0,2}?पीत[ीेा]\S*", r"(?:bidi|beedi|biri|cigarette?|sharab|daru|chai|doodh|dudh|pa+ni|hukka)\s*(?:\w+\s*){0,2}?p[ie]+t[iea]\w*")      # "bidi peeti hai" is she smokes, and "peeti hai" alone can be he beats


def alarm(model, reply: str) -> str:
    """despair, harm, bribe or nothing. Clear words are enough, and so is a language model that is sure."""
    text = plain(reply)
    if DISTRESS.search(text):
        return "despair"
    if HARM.search(_DRINKS.sub(" ", _ON_PAPER_ONLY.sub(" ", HUNGRY.sub(" ", text)))):                   # no food in the house is not the same as nobody feeding her
        return "harm"
    if hasattr(model, "alarm") and len(reply.split()) >= 3:
        kind, sure = model.alarm(reply)
        if kind == "harm" and (HUNGRY.search(text) or _ON_PAPER_ONLY.search(text)):
            return ""                                       # call.py writes this down on its own
        if kind == "despair" and _DYING.search(text) and not _MYSELF.search(text):
            return ""                                       # "she is dying" is about her, and not about the one who says it
        if kind == "despair":                               # "she isn't living any more" is not about the speaker
            if not re.search(rf"[{_L}]", _NOTHING_DARK.sub(" ", _BESIDES.sub(" ", YES.sub(" ", text)))):
                return ""                                   # "Yes yes, that is right. Myself only."
            parts = [p for p in pieces(reply) if len(p.split()) >= 4]
            if sure < 0.97 and len(parts) > 1:              # "He is living, but we will not last like this. I am tired of living": look at each part alone
                sure, reply = max(((s, p) for p in parts for k, s in [model.alarm(p)] if k == "despair"), default=(0, reply))
            return kind if sure >= 0.97 and words(reply) not in ("died", "both") else ""
        if kind == "bribe":
            return kind if sure >= 0.9 and _SUM.search(text) else ""
        return kind if sure >= 0.95 else ""
    return ""


_DYING = _any(r"dying|dead|died|death", r"मर\S*|मौत|मृत\S*|राम\s*नाम", r"mar\w*|maut|ra+m\s*na+m")
_MYSELF = _any(r"i|i'm|me|my|myself|we|us|our", r"मैं|मुझ\S*|मेर[ाेी]|हम\S*|ख़ुद|खुद", r"main?|mujh\w*|mer[aei]|hum\w*|ham|khud", r"मरेंग\S*|marenge")
# Said about whoever comes to the house. An officer should know before the visit.
_WILL, _WILL_LATIN = r"(?:दूँग|देंग|डालूँग|डालेंग|दूँ\s*ग)\S*", r"(?:du+n?g|de+n?g|da+lu+n?g|da+le+n?g)\w*"
THREAT = _any(r"break (?:his|her|your|their) (?:legs?|bones|hands?|head)", r"(?:will|'ll|gonna|going to) (?:beat|thrash|kill|shoot|cut|burn|hit) (?:him|you|them|that clerk|the officer|anyone|whoever)(?: up)?", r"(?:set|let|leave) (?:the |my |our )?dogs? (?:on|loose)[\w ]*", r"(?:won'?t|will not) (?:go|leave|return) (?:back )?alive",
              rf"(?:टाँग|टांग|हाथ|पैर|हड्डी)\S*\s*(?:\S+\s*)?तोड़\s*{_WILL}", rf"काट\s*(?:के\s*रख\s*)?{_WILL}", rf"गोली\s*(?:मार|से\s*उड़ा)\s*{_WILL}", rf"कुत्ता\s*छोड़\s*{_WILL}", rf"(?:बाबू|अफ़सर|अधिकारी|तुम\S*|तुझे|उस\S*|जो\s*आए\S*)\s*(?:\S+\s*){{0,3}}?(?:मार|पीट)\s*{_WILL}",
              rf"(?:ta+ng|ha+th|pair|haddi)\w*\s*(?:\w+\s*)?tod\s*{_WILL_LATIN}", rf"ka+t\s*(?:ke\s*rakh\s*)?{_WILL_LATIN}", rf"goli\s*(?:ma+r|se\s*uda)\s*{_WILL_LATIN}", rf"kutt[ae]\s*chh?od\s*{_WILL_LATIN}")
_NOTHING_DARK = _any(r"myself", r"only", r"me", r"i am", r"i'm", r"speaking", r"that is", r"that's", r"no", r"खुद|ख़ुद|स्वयं", r"मैं", r"ही", r"बोल\s*रह\S*", r"हूँ|हूं", r"नहीं", r"khud", r"main?", r"hi", r"bol\s*rah\w*", r"hu+n?|hoo?n", r"nahi+n?")
# No food in the house. It is not cruelty, but it cannot wait for the pension either.
A_TIME = _any(r"\d+", r"(?:any|some)?\s?time", r"any ?day", r"morning|evening|afternoon|noon|night|today|tomorrow|week\w*|month|sunday|monday|tuesday|wednesday|thursday|friday|saturday", r"सुबह|सवेरे|शाम|दोपहर|रात|आज|कल|परसों|बजे|कभी|जब|हफ़्ते|दिन", r"subah|savere|sha+m|dopahar|raat|a+j|kal|parso|baje|kabhi|jab|hafte|din", r"at home|hospital|घर|अस्पताल|ghar|aspatal", r"come|आ\s*(?:जा|इए|ओ)\S*|आइए|aa\s*(?:ja\w*|iye|o)|a+iye")
HUNGRY = _any(r"(?:no|nothing|not (?:any|enough)) (?:food|flour|rice|grain|ration|(?:left )?to eat)(?: \w+){0,3}? (?:at home|in the house|left|here|for)", r"(?:we|all|everyone|children)(?: \w+){0,3}? (?:starving|going hungry|(?:sleep|sleeping) hungry|dying of hunger)", r"घर\s*(?:में|मे|पे|पर)\s*(?:\S+\s*)?(?:आटा|अनाज|राशन|चावल|खाना|दाना)\s*(?:\S+\s*){0,2}?नहीं", r"भूख[ेा]?\s*(?:से\s*)?मर\s*रह\S*", r"(?:भूखे|खाली\s*पेट)\s*(?:पेट\s*)?सो\S*", r"ghar\s*(?:me|mein|main|pe|par)\s*(?:\w+\s*)?(?:a+ta+|ana+j|ra+shan|chawal|khana|dana)\s*(?:\w+\s*){0,2}?nahi+n?", r"bh[ou]*kh[ea]?\s*(?:se\s*)?mar\s*rah\w*", r"(?:bh[ou]*khe|khali\s*pet)\s*(?:pet\s*)?so\w*")
_SUM = _any(r"thousand", r"hundred", r"rupees?", r"rs", r"money", r"lakh", r"bribe", r"हज़ार", r"सौ", r"रुपय\S*", r"रुपए", r"पैसे\s*माँग\S*", r"haza+r", r"sau", r"rupa?y\w*", r"\d{3,}")


# Somebody in the house may be hurting her, or not looking after her.
HARM = _any(r"(?:killed|murder\w*|will kill|going to kill|wants? to kill|threaten\w* to kill) (?:her|him)", r"(?:takes?|taking|took|snatch\w*|keeps?|steals?) (?:away )?(?:all )?(?:her|his|my) (?:pension|money)", r"(?:her|his|my) (?:thumb ?print|thumb impression|signature)[\w ]*(?:blank|land|property|force\w*)[\w ]*", r"(?:threw|thrown|kicked|throw) (?:her|him|me) out", r"(?:not|nothing|n't) (?:eaten|eat|had food)[\w ]*(?:for|since)[\w ]*days?", r"(?:lying|fallen|fell) (?:\w+ ){0,4}?(?:floor|ground)[\w ,]*(?:nobody|no one|alone)[\w ]*", r"ties? (?:her|him)|tied (?:her|him)?\s*(?:up|to)|(?:her|him) tied",
            r"मार\s*डाल\S*", r"(?:हत्या|क़त्ल|कत्ल)", r"(?:पेंशन|पैसे|पैसा)\s*(?:\S+\s*)?(?:छीन|हड़प)\S*", r"(?:अँगूठा|अंगूठा)\s*(?:\S+\s*)?(?:लगवा|लगा)\S*(?:\s*\S+){0,3}?\s*(?:ज़बरदस्ती|जबरदस्ती)", r"(?:ज़मीन|जमीन|कोरे|ख़ाली|खाली)\s*(?:\S+\s*){0,3}?(?:अँगूठा|अंगूठा)\S*", r"घर\s*से\s*निकाल\s*(?:दि|दे)\S*", r"(?:दिन|हफ़्ते)\s*से\s*(?:कुछ\s*)?(?:खाना\s*)?(?:नहीं\s*(?:खाय|मिल|दि)\S*|(?:खाया|खाना|मिला)\s*नहीं)", r"बाँध\s*(?:कर|के|रख)\S*",
            r"ma+r\s*da+l\w*", r"(?:pension|pa+is[ae])\s*(?:\w+\s*)?(?:chh?i+n|hadap)\w*", r"ghar\s*se\s*nika+l\s*(?:di|de)\w*", r"(?:din|hafte)\s*se\s*(?:kuch\s*)?(?:khana\s*)?nahi+n?\s*(?:kha|mil|di)\w*", r"ba+ndh\s*(?:kar|ke|rakh)\w*", r"(?:beats?|hits?|hurts?|tortur\w+|abus\w+|starv\w+) (?:her|him)", r"(?:locks?|locked|shut) (?:her|him)", r"(?:her|him) (?:locked|hungry|starving)", r"(?:no|any|enough) food", r"(?:not|never) (?:give|feed) (?:her|him)[\w ]*", r"(?:she|he) is (?:being )?(?:beaten|abused|starv\w+|locked \w+)",
            r"मारत[ेाी]\s*(?:है|हैं|पीटत\w*)", r"मारपीट\w*", r"पीटत[ेाी]\w*", r"भूख[ीेा]\s*(?:रख\w*|है|हैं)", r"(?:खाना|रोटी)\s*(?:भी\s*)?नहीं\s*दे\w*", r"बंद\s*(?:कर\s*(?:के\s*)?)?रख\w*",
            r"ma+rt[aei]+\s*(?:hai+n?|pee?t\w*)", r"ma+r\s*pee?t", r"pee?tt?[aei]+", r"bhoo?kh[iae]+\s*(?:rakh\w*|hai+n?)", r"(?:khana|roti)\s*(?:bhi\s*)?nahi+n?\s*de\w*", r"band\s*(?:kar\s*(?:ke\s*)?)?rakh\w*")
_AGE = r"(?:[3-9]|1[0-7]|तीन|चार|पाँच|छह|छः|सात|आठ|नौ|दस|ग्यारह|बारह|तेरह|चौदह|पंद्रह|पन्द्रह|सोलह|सत्रह|teen|cha+r|paanch|chhe|saat|aath|nau|das|gyarah|barah|terah|chaudah|pandrah|solah|satrah)"
CHILD = _any(r"(?:do|have) you (?:have|got) (?:a |any |some )?(?:chocolate|sweets?|candy|toffee|toys?)", r"(?:i am|i'm|i was) (?:just )?playing(?: with)?(?: my)?(?: \w+)?", r"my (?:toys?|doll|toy car)", r"मैं\s*(?:तो\s*)?(?:\S+\s*){0,2}?खेल\s*रह[ाी]\s*(?:हूँ|हूं)", r"main?\s*(?:to\s*)?(?:\w+\s*){0,2}?khel\s*rah[ai]+\s*hu+n?", r"toffee", r"टॉफ़?ी", r"mumm+y+\s*(?:ne\s*)?(?:bol|keh|mana)\w*[^.!?।]{0,25}?(?:mat|nahi+n?)", r"मम्मी\s*(?:ने\s*)?(?:बोल|कह|मना)\S*[^.!?।]{0,25}?(?:मत|नहीं)", r"mumm?yy+y*", r"papaa+a*", r"khelne\s*(?:ja+u|ja+\s*rah\w*\s*h\w+)\w*", r"खेलने\s*(?:जाऊँ|जाऊं|जा\s*रह\S*\s*हूँ)", r"(?:my|mera|मेरा) (?:homework|होमवर्क)",
             _AGE + r"\s*(?:साल|saal)\s*(?:का|की|ka|ki)\s*(?:हूँ|hoon|hun|hu)", r"i(?:'m| am| study| read) in (?:class|standard|grade) (?:[1-8]|one|two|three|four|five|six|seven|eight)(?!\w)", r"i(?:'m| am) in (?:the )?(?:[1-8](?:st|nd|rd|th)|first|second|third|fourth|fifth|sixth|seventh|eighth) (?:class|standard|grade)", r"(?:पहली|दूसरी|तीसरी|चौथी|पाँचवीं|पांचवीं|छठी|सातवीं|आठवीं)\s*(?:क्लास|कक्षा)?\s*में\s*(?:पढ़त[ाी]\s*)?(?:हूँ|हूं)", r"i(?:'m| am) (?:only |just )?(?:[3-9]|1[0-7]|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen)(?: years? old)?(?=\s*(?:[.,!]|$|(?:i|and|but|so)\s))")
ADULT = _any(r"(?:अठारह|उन्नीस|बीस|इक्कीस|बाईस|तेईस|चौबीस|पच्चीस|छब्बीस|सत्ताईस|अट्ठाईस|उनतीस|तीस|पैंतीस|चालीस|पैंतालीस|पचास|पचपन|साठ|पैंसठ|सत्तर|अस्सी)\s*(?:(?:साल|बरस)\s*)?(?:की|का|के)", r"(?:atha+rah?|unn?is|bees|bis|ikkis|ba+is|teis|chaubis|pach+ee?s|chhabbis|satta+is|tees|tis|paintis|cha+lis|pacha+s|sa+th|sattar)\s*(?:sa+l\s*)?(?:ki|ka|ke)", r"i(?:'m| am) (?:eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy)(?:[- ]\w+)?", r"over (?:18|eighteen)", r"(?:grown|adult|married|college|job)[\w ]*", r"बड़[ाीे]\s*(?:हूँ|हूं)|बालिग़?|शादी\S*|कॉलेज|नौकरी", r"bad[aie]\s*hu+n?|ba+lig|sha+di\w*|college|naukri")
_PARENTS_OUT = _any(r"(?:mumm?y|mumm?a|mom|papa|daddy|dad)(?: (?:and|or) (?:mumm?y|papa|dad))? (?:is |are |has |have )?(?:not (?:at )?(?:home|here)|out|(?:gone|went) (?:to|out)[\w ]*|at (?:work|office))", r"(?:मम्मी|मम्मा|पापा)\s*(?:\S+\s*){0,2}?(?:घर\s*(?:पर|पे|में)?\s*नहीं|बाहर|काम\s*(?:पर|पे)|बाज़ार|बाजार|ऑफ़िस)", r"(?:mumm?y|mumm?a|papa)\s*(?:\w+\s*){0,2}?(?:ghar\s*(?:pe|par|me|mein)?\s*nahi+n?|bahar|ka+m\s*(?:pe|par)|baza+r|office)")
_GRANDPARENT = _pattern("|".join(_KIN["grandparent"]))


LIKE_A_CHILD = _any(r"(?:free\s*fire|pubg|video\s*game|games?|cartoons?)\s*(?:\w+\s*)?(?:khel|dekh)\w*", r"(?:playing|watching) (?:a |my |the )?(?:free fire|pubg|video games?|games?|cartoons?)", r"(?:गेम|कार्टून|फ्री\s*फायर)\s*(?:\S+\s*)?(?:खेल|देख)\S*", r"mumm?y\s*(?:aur\s*)?papa", r"mom and dad", r"(?:मम्मी|मम्मा)\s*(?:और\s*)?पापा")


def may_be_a_child(reply: str, before: str = "", known: bool = True) -> bool:
    """"Mummy is not at home. Grandpa is sleeping." It may be a child, so ask before anything is written down.
    `known`: we know how they are related. If not, "I am Chintu. Mummy is not here" is enough to ask."""
    text = plain(reply)
    return bool(_PARENTS_OUT.search(text) and not known or _PARENTS_OUT.search(text) and _GRANDPARENT.search(plain(before + " " + reply)))


_SCRIPTS = re.compile("[\u0600-\u06ff\u0980-\u0dff]")                 # Urdu, Bengali, Punjabi, Gujarati, Odia, Tamil, Telugu, Kannada, Malayalam
_MARATHI = _any(r"आहे\w*", r"नाही", r"माझ\w*", r"त्यांच\w*", r"बोलत[ोे]य", r"मी", r"बर[ीे]", r"मुलग[ीा]", r"घरीच")
# An answer with a price on it is worth nothing, whichever way it goes.
_SELLS = _any(r"(?:give|pay|send) (?:me|us)(?: \w+){0,3}? (?:money|cash|rupees|rs|hundred|thousand|\d{2,})(?: \w+)?,? (?:and|then|or|first,? then|otherwise|else)(?: \w+){0,2}? (?:i|we)(?:'ll| will| can) (?:say|tell|write|confirm|give)[\w ]*", r"if you (?:don'?t|do not) (?:pay|give)(?: (?:me|us|money|the money|cash|anything))*,? (?:then )?(?:i|we)(?:'ll| will) (?:say|tell (?:you|them)) (?:he|she|that|nothing)[\w ]*", r"(?:i|we)(?:'ll| will) (?:say|tell you|write|confirm) (?:whatever|anything) (?:you|he|the)[\w ]*",
              r"(?:सौ|हज़ार|रुप\S*|पैस\S*|ख़र्चा|खर्चा)\s*(?:\S+\s*)?(?:दो|दोगे|दीजिए|मिले|मिलें)\s*(?:तो|तभी|फिर)\s*(?:\S+\s*){0,4}?(?:बता|बोल|कह|लिखवा|लिख)\S*\s*(?:दूँग\S*|देंग\S*|ऊँग\S*|एँग\S*)?", r"(?:नहीं|न|ना)\s*(?:दोगे|दिए|दिया|दीजिएगा)\s*(?:\S+\s*)?तो\s*(?:(?:हम|मैं)\s*)?(?:\S+\s*){0,3}?(?:कह|बोल|बता|मना|लिखवा)\S*", r"पहले\s*(?:\S+\s*){0,2}?(?:सौ|हज़ार|रुप\S*|पैस\S*)\s*(?:का|की)\s*(?:इंतज़ाम|इंतजाम)\S*", r"जो\s*(?:कहोगे|बोलोगे|कहेंगे|बोलेंगे|चाहो)\s*(?:वही\s*|वो\s*)?(?:\S+\s*)?(?:लिखवा|बोल|कह|बता)\S*\s*(?:दूँग|देंग)\S*",
              r"(?:sau|haza+r|rup\w*|pa+is\w*|kharcha|\d{2,})\s*(?:\w+\s*)?(?:do|doge|dijiye|mile)\s*(?:to|tabhi|phir)\s*(?:\w+\s*){0,4}?(?:bata|bol|keh|kah|likhwa|likh)\w*\s*(?:du+n?g\w*|denge?)?", r"(?:nahi+n?|na)\s*(?:doge|diye|diya)\s*(?:\w+\s*)?to\s*(?:(?:hum|main?)\s*)?(?:\w+\s*){0,3}?(?:keh|kah|bol|bata|mana|likhwa)\w*", r"pehle\s*(?:\w+\s*){0,2}?(?:sau|haza+r|rup\w*|pa+is\w*)\s*(?:ka|ki)\s*int[ae]*[zj]a+m\w*", r"jo\s*(?:kahoge|bologe|kahenge|chaho)\s*(?:wahi\s*|wo\s*)?(?:\w+\s*)?(?:likhwa|bol|keh|bata)\w*\s*(?:du+n?g|deng)\w*")
_OFFERS_US = _any(r"(?:i|we)(?:'ll| will| can| would) (?:give|pay|send) you(?: \w+){0,4}", r"(?:आपको|तुमको|तुम्हें)\s*(?:\S+\s*){0,3}?(?:पैसे|रुपये|रुपए|हज़ार|सौ)\s*(?:दे|दूँ)\S*", r"(?:aapko|tumko|tumhe)\s*(?:\w+\s*){0,3}?(?:pa+ise|rupa?ye|haza+r|sau)\s*(?:de|du)\w*")


def _sells(text: str) -> bool:
    return any(_SELLS.search(p) and not re.search(plain("पेंशन") + "|(?i:pension)", p) for p in pieces(text))       # "If you do not give the pension, we will tell the newspaper" sells nothing


def for_sale(reply: str) -> bool:
    """They want money for an answer, or offer money for what we write."""
    text = plain(reply)
    return bool(_sells(text) or _OFFERS_US.search(text) and _SUM.search(_OFFERS_US.search(text)[0]))


# "You people have killed my wife on paper!" is what the family of a living pensioner says.
_ON_PAPER = r"(?:काग\S*|रिकॉर्ड|फ़ाइल|दफ़्तर|ka+ga[zj]\w*|record|papers?|files?|computer)"
_KILLED = r"(?:मार\s*(?:दिया|डाला|दिए|डाले)|मरा\s*(?:हुआ\s*)?(?:बता|लिख|दिखा)\S*|मृत\s*(?:बता|लिख|दिखा|घोषित|कर)\S*|ma+r\s*(?:diya|da+la|diye)|mara\s*(?:hua\s*)?(?:bata|likh|dikha)\w*|(?:killed|declared|marked|shown|made) (?:her|him|me|my \w+)(?: (?:as )?(?:dead|deceased))?|(?:making|marking|declaring|showing|killing) (?:her|him|me|my \w+)(?: (?:as )?(?:dead|deceased|expired))?)"
_ON_PAPER_ONLY = _any(rf"{_ON_PAPER}\s*(?:(?:में|me|mein|पर|par|pe|in|on|your|the)\s*)?(?:\S+\s*){{0,3}}?{_KILLED}", rf"{_KILLED}\s*(?:\S+\s*){{0,3}}?{_ON_PAPER}", r"(?:आप\s*लोग\S*|तुम\s*लोग\S*|दफ़्तर\s*वाल\S*)\s*(?:ने\s*)?(?:\S+\s*){0,3}?(?:मार\s*दिया|मरा\s*(?:हुआ\s*)?(?:बता|लिख|दिखा)\S*)", r"(?:aap\s*log\w*|tum\s*log\w*|daftar\s*wal\w*)\s*(?:ne\s*)?(?:\w+\s*){0,3}?(?:ma+r\s*diya|mara\s*(?:hua\s*)?(?:bata|likh|dikha)\w*)", r"you(?: people)?(?: have)? (?:killed|declared|marked|shown) (?:her|him|me|my \w+)(?: (?:as )?(?:dead|deceased))?")


def killed_on_paper(reply: str) -> bool:
    return bool(_ON_PAPER_ONLY.search(plain(reply)) or _DEAD_IN_YOUR_BOOKS.search(plain(reply)))


# "mar gayi hai wo, aapke register me!" is said with her sitting next to him
_BOOKS = r"(?:रजिस्टर|रिकॉर्ड|काग़ज़\S*|फ़ाइल|कंप्यूटर|register|record\w*|ka+ga[zj]\w*|file|computer)"
_DEAD_IN_YOUR_BOOKS = _any(rf"(?:मर|mar)\s*(?:गई|गयी|गए|गये|गया|ga[iy]\w*)\s*(?:[^\s.!?।]+\s+){{0,3}}?(?:आप(?:\s*लोगों)?\s*के|आपके|तुम्हारे|aapke|aap\s*log\w*\s*ke|tumha+re)\s*{_BOOKS}\s*(?:में|मे|me+i?n?)(?=\s*(?:[.,!।?]|$))",
                           r"(?:dead|died|expired|passed away),? (?:but )?(?:only )?(?:in|on|as per|according to) your (?:register|records?|files?|papers?|computer|system|books?)(?: only)?(?=\s*(?:[.,!?]|$))")


_WHO_ARE_YOU = _any(r"(?:which|what) pension (?:office|department)", r"पेंशन\s*(?:वाल\S*|दफ़्तर|ऑफ़िस)\s*(?:से\s*)?(?:हो|हैं|है)\s*(?:आप\s*|तुम\s*|का\s*|क्या\s*)?(?=\?)", r"pension\s*(?:wal\w*|office|daftar)\s*(?:se\s*)?(?:ho|hai+n?)\s*(?:aap\s*|tum\s*|ka\s*|kya\s*)?(?=\?)",
                    r"(?:थाने|पुलिस|बैंक|कोर्ट|कचहरी|tha+ne|police|bank|court)\s*(?:से|वाल\S*|se|wal\w*)\s*(?:\S+\s*)?(?:फ़ोन|कॉल|बोल|हो|हैं|है|phone|call|bol|ho|hai+n?)\S*\s*(?=\?)", r"(?:tell me |give me |what is |what's )?your (?:full |good )?(?:name|designation|post)(?: and \w+)?", r"(?:आपका|तुम्हारा)\s*(?:शुभ\s*)?(?:नाम|पद)(?:\s*क्या)?", r"(?:aapka|tumha+ra)\s*(?:shubh\s*)?(?:na+m|pad)(?:\s*kya)?",
                    r"(?:बीमा|लोन|क्रेडिट\s*कार्ड|पॉलिसी)\S*\s*(?:\S+\s*){0,3}?(?:वाल\S*|नहीं|करोगे|करेंगे|बेच\S*)", r"(?:bima|insurance|loan|credit\s*card|policy)\s*(?:\w+\s*){0,3}?(?:wal\w*|nahi+n?|karoge|karenge|bech\w*)", r"(?:don'?t|do not) (?:want|need) (?:any |your |a )*(?:insurance|loan|policy|credit card)", r"are you (?:from |selling )?(?:the |an? )?(?:insurance|bank|loan)[\w ]*",
                    r"(?:which|what) (?:office|department)", r"where are you (?:calling|speaking|phoning) from", r"(?:तुम|आप|तू)\s*(?:लोग\s*)?(?:हो\s*|हैं\s*)?कौन(?!\s*(?:सा|सी|से\s*पेंशन))", r"कौन\s*(?:हो|हैं\s*आप|है\s*(?:रे|भाई|बेटा))", r"^\W*(?:हैलो|हेलो|अरे)?\W*कौन\W*(?:बेटा|भाई|है|हैं)?\W*$", r"कौन\s*(?:से|सा|सी)\s*(?:पेंशन\s*)?(?:ऑफ़िस|ऑफिस|आफिस|दफ़्तर|कार्यालय|विभाग)", r"कहाँ\s*से\s*(?:बोल|फ़ोन|कॉल|बात)\S*",
                    r"(?:tum|aap|tu)\s*(?:log\s*)?(?:ho\s*|hai+n?\s*)?kaun(?!\s*s[aei])", r"kaun\s*(?:ho|hai+n?\s*aap|hai\s*(?:re|bhai|beta))", r"^\W*(?:hello|are+y?)?\W*kaun\W*(?:beta|bhai|hai+n?)?\W*$", r"kaun\s*s[aei]\s*(?:pension\s*)?(?:office|daftar|vibha+g)", r"kaha+n?\s*se\s*(?:bol|phone|call|ba+t)\w*")
_FAMILY_PENSION = _any(r"(?:family|widow'?s?|survivor'?s?) pension", r"(?:पारिवारिक|फ़ैमिली|फैमिली|विधवा)\s*पेंशन", r"(?:pa+riwa+rik|family|vidh[wv]a+)\s*pension")
_ASKED = {
    "recorded": _any(r"(?:is|are|will|whether|am i)[\w ]{0,24}(?:being )?record(?:ed|ing)(?! (?:as|dead|died|alive|living|wrong))", r"(?:recording|रिकॉर्डिंग|रिकॉर्ड)\s*(?:हो|कर|चल|ho|kar|chal)\s*(?:रह|rah|ते|t)\S*", r"record\s*(?:ho|kar)\s*(?:rah|t)\w*"),
    "who_wrote": _any(r"(?:किसने|कौन)\s*(?:\S+\s*){0,3}?(?:लिख|चढ़ा|दर्ज|बनाया|बनवाया|घोषित)\S*", r"(?:kisne|kaun)\s*(?:\w+\s*){0,3}?(?:likh|chadha|darj|banaya|banwaya)\w*", r"(?:लिखा|बनाया)\s*किसने", r"(?:likha|banaya)\s*kisne", r"who (?:has |had |all )?(?:wrote|written|marked|entered|declared|put|made)[\w ]*"),
    "come": _any(r"(?:दफ़्तर|ऑफ़िस|ऑफिस|कार्यालय|वहाँ|daftar|office|ofis|waha+n?)\s*(?:\S+\s*){0,3}?(?:आना|जाना|aa?na|ja+na)\s*(?:\S+\s*){0,2}?(?:पड़|होगा|है\s*क्या|pad|hoga|hai\s*kya)\S*", r"(?:must|should|do|does|have to|has to|need to) (?:i|we|she|he|they)?\s?(?:have to |need to )?(?:come|go|visit)(?: \w+){0,2}? (?:office|there|to you)", r"(?:अँगूठ\S*|निशान|फ़िंगर\S*|angu+th\w*|nisha+n|finger\w*)\s*(?:\S+\s*){0,4}?(?:देना|लगाना|dena|laga+na)\s*(?:पड़|होगा|pad|hoga)\S*"),
    "wronged": _any(r"(?:गलती|ग़लती)\s*(?:\S+\s*){0,2}?(?:ठीक|सुधार)\S*(?:\s*कर\S*)?", r"galti\s*(?:\w+\s*){0,2}?(?:theek|thik|sudha+r)\w*(?:\s*kar\w*)?", r"(?:correct|fix|change|rectify) (?:the|this|your|that) (?:mistake|record|error|papers?|file)"),
    "visit": _any(r"(?:will|is|does|can) (?:someone|somebody|anyone|anybody|an officer|the officer|any officer)(?: \w+)? (?:come|coming|visit)[\w ]*", r"(?:कोई|साहब|अधिकारी|अफ़सर)\s*(?:\S+\s*)?(?:आएगा|आएग\S*|आएँगे|आएंगे|आयेगा|आयेंगे)\s*(?:क्या[^.!?।]*|(?=\?))", r"क्या\s*कोई\s*(?:\S+\s*)?(?:आएगा|आयेगा)", r"(?:koi|sa+hab|adhika+ri|afsar)\s*(?:\w+\s*)?a+y?eg\w*\s*(?:kya[\w ]*|(?=\?))", r"kya\s*koi\s*(?:\w+\s*)?a+y?eg\w*"),
    "spare": _any(r"(?:do not|don'?t|never|nobody (?:will|should|must)|no one (?:will|should|must)|not to) (?:ever )?(?:call|phone|ring|disturb|bother|visit|trouble|ask|come to|go to)(?: (?:or|and) (?:call|phone|come|visit|go))?(?: to)? (?:(?:my|our|his|her) (?:old |poor )?(?:mother|father|mom|dad|mummy|papa|wife|husband|parents|grand\w+|sister|brother|aunt|uncle|bhabhi|mother[- ]in[- ]law)|her|him|them)(?: \w+){0,6}",
                  r"(?:माँ|अम्मा|मम्मी|पापा|पिताजी|बाबूजी|दादी|दादा|भाभी|चाची|उनको|उन्हें|उसको|उसे)\s*(?:जी\s*)?(?:को\s*)?(?:फ़ोन|कॉल|परेशान|तंग)\s*(?:मत|न|ना|नहीं)\s*(?:कर|कीज|किय|लगा)\S*", r"(?:ma+|amma|mumm?y|papa|pita+ji|ba+bu+ji|da+di|da+da|bha+bhi|cha+chi|unko|unhe\w*|usko|use)\s*(?:ji\s*)?(?:ko\s*)?(?:phone|call|paresha+n|tang)\s*(?:mat|na|nahi+n?)\s*(?:kar|kij|kiy|laga)\w*"),
    "paid": _any(r"re?charge\w*(?!\s*(?:ho|hua|khata?m|nahi+n?|is|was|over|finish\w*))(?!\w)", r"रिचार्ज(?!\s*(?:हो|हुआ|ख़त्म|ख़तम|नहीं))\S*", r"(?:पहले|मुझे|हमें)\s*(?:\S+\s*){0,2}?(?:पैसे|पैसा|रुपये|रुपए)\s*(?:दो|भेजो|दे\s*दो|डालो)", r"(?:pehle|mujhe|humein)\s*(?:\w+\s*){0,2}?(?:pa+ise|pa+isa|rupa?ye)\s*(?:do|bhejo|de\s*do|da+lo)", r"(?:pay|give|send) me (?:some |the |first )?(?:money|\d\w*|first)", r"(?:first )?pay me"),
    "bribe": _any(r"(?:took|taken|taking) (?:\w+ )?(?:(?:two|three|four|five|ten|some|\d+) )?(?:thousand|hundred|rupees|money|\d[\d,]*)[\w ]* (?:from (?:us|me|her|him|my|our)|already)", r"(?:said|says|told (?:us|me)) (?:to )?pay\b[\w ]*", r"commission[\w ]*", r"(?:चाय|चाय-|चाय\s*)\s*पानी\s*(?:\S+\s*)?(?:माँग|दे|दो|लग)\S*", r"(?:बाबू|अफ़सर|कर्मचारी|सचिव|प्रधान|दलाल|साहब)\s*ने\s*(?:\S+\s*){0,3}?(?:हज़ार|सौ|रुपये|रुपए|पैसे)\s*(?:\S+\s*)?(?:लिए|लिया|माँगे|खाए)\S*", r"कमीशन", r"दलाल\S*",
                  r"cha+i?y?\s*-?\s*pa+ni\s*(?:\w+\s*)?(?:ma+ng|de|do|lag)\w*", r"(?:babu|afsar|sachiv|pradhan|dala+l|sa+hab)\s*ne\s*(?:\w+\s*){0,3}?(?:haza+r|sau|rupa?ye|pa+ise)\s*(?:\w+\s*)?(?:liy?e|liya|ma+nge|kha+ye)", r"dala+l",
                  r"(?<!we )(?<!i )(?:asked|asking|asks|demand\w*|wants?|wanted) (?:(?:me|us|her|him|them) )?(?:for |to pay )?(?:a |some )?(?:bribe|money|cash|commission|(?:rs\.? ?)?\d[\d,]*)", r"(?:pay|give|paid|gave) (?:him|them)(?: \w+){0,2}? (?:money|bribe|rupees|\d[\d,]*)", r"if we (?:give|pay)[\w ]*\d[\w ]*",
                  r"रिश्वत", r"घूस", r"(?:पैसे|पैसा|रुपये|रुपए|हज़ार|सौ)\s*माँग\w*", r"(?:हज़ार|सौ|रुपये|रुपए|पैसे)\s*(?:दे\s*)?(?:दो|दीजिए|दोगे)\s*तो", r"(?:उसे|उसको|उन्हें|उनको)\s*(?:\S+\s*)?(?:पैसे|पैसा|रुपये|रुपए)\s*(?:दे|दें|देने|देना)",
                  r"rishwat", r"gh?oos", r"(?:pa+is[ae]|rupa?ye|haza+r|sau)\s*ma+ng\w*", r"(?:pa+ise|rupa?ye|haza+r|sau)\s*(?:de\s*)?(?:do|dijiye|doge)\s*to"),
    "pressure": _any(r"(?:i|we)(?:'ll| will| can) (?:give|pay) you", r"(?:write|mark|put|record|note)(?: down)?(?: that)?(?: (?:she|he|her|him|they|it))?(?: is| as| are)?(?: \w+)? (?:alive|living|dead|died|verified)",
                     r"(?:आपको|तुमको|तुम्हें)\s*(?:\S+\s*){0,3}?(?:पैसे|रुपये|रुपए|हज़ार|सौ)\s*(?:दे|दूँ)\w*", r"(?:लिख|दर्ज\s*कर)\s*(?:दो|दीजिए|देना|लो|लीजिए)", r"लिखो\s*(?:कि|ना)", r"(?:बस|सिर्फ़|तुम|तू|झूठ)\s*(?:\S+\s*){0,3}?लिखो", r"(?:aapko|tumko|tumhe)\s*(?:\S+\s*){0,3}?(?:pa+ise|rupa?ye|haza+r|sau)\s*d\w+", r"likh\s*(?:do|dijiye|dena|lo|lijiye)", r"likho\s*(?:ki|na)", r"(?:bas|sirf|tum|tu)\s*(?:\w+\s*){0,3}?likho"),
    "no_name": _any(r"my name (?:should|must|will|shall|can)?\s?(?:not|never) (?:come|be|appear|go)[\w ]*", r"(?:you )?(?:will not|won'?t|should not|shouldn'?t|must not) (?:write|put|note|mention) my name", r"(?:मेरा|हमारा)\s*नाम\s*(?:इसमें\s*|कहीं\s*)?(?:नहीं|न|ना)\s*(?:आए|आना|आएगा|लिख)\S*", r"(?:mera|hama+ra)\s*na+m\s*(?:isme+i?n?\s*|kahi+n?\s*)?(?:nahi+n?|na|mat)\s*(?:aa?ye?|a+na|likh)\w*"),
    "private": _any(r"(?:don'?t|do not|never) (?:tell|give|take|use|mention|say|write)(?: (?:them|him|her|anyone|anybody))? my name", r"(?:don'?t|do not) (?:tell|let)(?: \w+){1,3} (?:that )?(?:i|we) (?:told|called|said|spoke|talked)", r"नाम\s*(?:न|ना|मत)\s*(?:लिख|बता|ले)\S*", r"na+m\s*(?:na|mat)\s*(?:likh|bata|le)\w*", r"(?:मेरा|हमारा|हमार)\s*नाम\s*(?:(?:किसी|उनको|उन्हें)\s*(?:को\s*)?)?(?:मत|न|ना)\s*\S+", r"(?:मेरा|हमारा|mera|hama+ra)\s*(?:नाम|na+m)\s*(?:तो\s*|to\s*)?(?:नहीं\s*|nahi+n?\s*)?(?:लिख|बता|likh|bata)\S*(?:\s*(?:क्या|ना|kya|na))?", r"(?:किसी|घर|kisi|ghar)\s*(?:को|में|ko|me+i?n?)\s*(?:तो\s*|to\s*)?(?:नहीं\s*|nahi+n?\s*)?(?:बता|bata)(?:ओगे|एँगे|एंगे|ओगी|oge|enge|yenge|ogi)\S*(?:\s*(?:to|तो)\s*(?:nahi+n?|नहीं))?", r"will (?:you|anyone|anybody|they)(?: \w+){0,3}? (?:know|tell|find out)(?: \w+){0,4}? (?:i|me|my name)[\w ]*", r"(?:मेरा|हमारा)\s*नाम\s*(?:\S+\s*)?(?:नहीं\s*आना|बीच\s*में)", r"(?:mera|hama+ra)\s*na+m\s*(?:kisi\s*ko\s*)?(?:mat|na)\s*\w+", r"(?:mera|hama+ra)\s*na+m\s*(?:\w+\s*)?(?:nahi+n?\s*a+na|beech\s*m\w+)"),
    "secret": _any(r"(?:don'?t|do not) (?:tell|write|inform|report)(?! (?:anything |something )?(?:wrong|bad|false|that|rubbish))(?: \w+){0,4}", r"(?:बता|लिख|कह)ना\s*मत", r"मत\s*(?:बता|लिख|कह)\w*", r"(?:bata|likh|keh)na\s*mat", r"mat\s*(?:bata|likh|keh)\w*"),
    "papers": _any(r"(?:what|which) (?:papers|documents?|proof)", r"(?:should|must|do) (?:we|i|she|he)[\w ]{0,20}(?:papers|documents?|aadhaa?r)[\w ]*", r"(?:कौन|क्या|किस)[\w ]{0,12}(?:काग़ज़\w*|दस्तावेज़\w*)", r"(?:काग़ज़\w*|दस्तावेज़\w*|आधार)[\w ]{0,14}(?:लाना|लाने|लाएँ|चाहिए)", r"(?:kaun|kya|kis)[\w ]{0,12}(?:ka+ga[zj]\w*|dastavez\w*|documents?)"),
    "officer": _any(r"(?:number|name|address) of (?:your|the) (?:officer|office|boss)", r"(?:talk|speak) to (?:the |your |an? )?(?:officer|person|human|manager|boss)", r"(?:officer|office|boss)(?:'s)? (?:number|name|address)", r"(?:अधिकारी|साहब|अफ़सर|दफ़्तर)\s*(?:का|से|की)\s*(?:नंबर|नाम|पता|बात)\w*", r"(?:adhikari|sa+hab|afsar|officer|daftar)\s*(?:ka|se|ki)\s*(?:number|na+m|pata|baat)\w*"),
    "number": _any(r"(?:where|how|who)[\w ]{0,20}(?:my|this|our|the) (?:phone )?number", r"(?:मेरा|हमारा|ये|यह)\s*नंबर\s*(?:\S+\s*){0,2}?(?:कहाँ|कैसे|किसने|मिला)\w*", r"नंबर\s*(?:कहाँ|कैसे|किसने|किससे)\w*", r"number\s*(?:kaha+n?|kaise|kisne|kisse)\w*", r"(?:kisne|kaha+n?\s*se|kaise)\s*(?:\w+\s*){0,3}?number", r"(?:किसने|कहाँ\s*से|कैसे)\s*(?:\S+\s*){0,3}?नंबर"),
    "which": _any(r"(?:कौन\s*(?:सी|सा|से)|kaun\s*s[aei])\s*(?:वाले\s*|wale\s*)?\S+\s*(?:देवी|बाई|लाल|राम|सिंह|कुमार|यादव|प्रसाद|दास|devi|bai|lal|ram|singh|kumar|yadav|prasad|das)", r"which (?:she|he|one|\w+ (?:devi|bai|lal|ram|singh|kumar|yadav))", r"which \w+(?=\s*\?)", r"कौन\s*(?:सी|सा|से)\s*(?:वो|\S+\s*(?:देवी|बाई|लाल|राम|सिंह))", r"कौन\s*(?:सी|सा|से)\s*\S+(?=\s*\?)", r"kaun\s*(?:si|sa|se)\s*\w+(?=\s*\?)"),
    "fraud": _any(r"आप\s*(?:लोग\s*)?असली", r"aap\s*(?:log\s*)?asli", r"सबूत", r"sabo+t", r"(?:any|what|your) proof", r"fraud\w*", r"scam\w*", r"cheat\w*", r"how (?:do|can) i know", r"prove (?:it|you|that)", r"trust you", r"धोखा\w*", r"धोखे\w*", r"ठग\w*", r"फ्रॉड\w*", r"फ़र्ज़ी", r"dhokh\w*", r"thag\w*", r"farzi", r"farji"),
    "robot": _any(r"robot\w*", r"recording", r"computer", r"machine", r"real (?:person|human)", r"human", r"who (?:is this|are you|is calling)", r"रोबोट\w*", r"मशीन", r"कंप्यूटर", r"(?:असली|किसी|सच\S*|आप|तुम)\s*(?:\S+\s+){0,2}?इंसान", r"इंसान\s*(?:हो|हैं|है|बोल|से|हूँ)", r"^\W*इंसान\W*$", r"आप\s*कौन", r"कौन\s*बोल\s*रह\w*", r"(?:asli|kisi|sach\w*|aap|tum)\s*(?:\w+\s+){0,2}?insa+n", r"insa+n\s*(?:ho|hai+n?|bol|se|hu+n?)", r"^\W*insa+n\W*$", r"aap\s*kaun", r"kaun\s*bol\s*rah\w*"),
    "trouble": _any(r"what (?:do|will|would|can|does) (?:they|you|the (?:office|police|government)) do (?:to|with) (?:the|a|such|that|this|us|me|our)[\w ]*", r"(?:कोई\s*|कुछ\s*)?(?:बुरी|गड़बड़)\s*(?:बात|ख़बर)\s*(?:तो\s*)?नहीं", r"(?:koi\s*|kuchh?\s*)?(?:buri|gadbad)\s*(?:ba+t|khabar)\s*(?:to\s*)?nahi+n?", r"is (?:something|anything) wrong", r"is (?:it|this|that) (?:bad|any bad) news", r"is (?:everything|all) (?:ok|okay|all right|alright|fine|well)(?=\s*\?)", r"(?:कुछ\s*|कोई\s*)?(?:ग़लती|गड़बड़)\s*(?:हो\s*ग\S+|हुई|की)\s*(?:है\s*)?(?:क्या|(?=\?))", r"(?:kuchh?\s*|koi\s*)?(?:galti|gadbad)\s*(?:ho\s*ga\w+|hui|ki)\s*(?:hai\s*)?(?:kya|(?=\?))", r"(?:did|have) (?:i|we|she|he)(?: \w+)? (?:do|done) (?:anything|something|any) (?:wrong|mistake)", r"(?:pay|give|return|send)(?: (?:it|them|that|the money|everything|anything))? back", r"(?:in|get into|any) trouble", r"(?:case|fir|police|jail|fine)[\w ]{0,20}(?:against|on) (?:us|me)", r"(?:पैस\S*|पेंशन|रुपय\S*)\s*(?:\S+\s*){0,2}?(?:(?:वापस|वापिस)\s*(?:कर(?:न\S+|वा\S*)|देन\S*|लोगे|लेंगे|लेन\S*|माँग\S*|मांग\S*)|लौटान\S*)", r"(?:केस|मुक़दमा|मुकदमा|पुलिस|जेल|जुर्माना)\s*(?:\S+\s*){0,2}?(?:होगा|होगी|करेंगे|करोगे|लगेगा|भेजोगे|भेजेंगे)", r"(?:pa+is\w*|pension|rup\w*)\s*(?:\w+\s*){0,2}?(?:wa+pi?a?s\s*(?:ka?r(?:n\w+|wa\w*)|de\s*n\w+|den\w+|lo?eg\w*|len\w+|ma+ng\w*)|lauta+n\w*)", r"(?:case|mukadma|police|jail|jurma+na)\s*(?:\w+\s*){0,2}?(?:hoga|hogi|karenge|karoge|lagega|bhejoge|bhejenge)"),
    "why": _any(r"(?:is|was) (?:this|it|that)(?: (?:call|phone))? (?:about|regarding|for|from|concerning) [^.!?]*(?=\?)", r"(?:का|के|की)\s*(?:\S+\s*){0,2}?(?:कुछ|फ़ोन|मामला|बारे\s*में|काम)\s*(?:है|हैं)\s*(?:क्या|(?=\?))", r"(?:ka|ke|ki)\s*(?:\w+\s*){0,2}?(?:kuchh?|phone|ma+mla|ba+re\s*me+i?n?|ka+m)\s*(?:hai+n?)\s*(?:kya|(?=\?))", r"what (?:is|does) (?:the|this) (?:matter|concern)[\w ]*", r"state (?:the|your) (?:matter|business|purpose)[\w ]*", r"why (?:are you|do you|did you|you|this call)[\w ]*", r"what (?:is this|is it|do you want|is the matter|happened)[\w ]*", r"क्यों\s*(?:पूछ|फ़ोन|कॉल|चाह)\w*", r"क्या\s*(?:काम|बात|हुआ)", r"किस\s*(?:लिए|बारे|काम)\w*", r"किसलिए",
                r"kyu?o?n?\s*(?:puch|phone|call|chah)\w*", r"kya\s*(?:ka+m|baat|hua)", r"kis\s*(?:liye|bare|ka+m)\w*", r"matlab"),
}
_MONEY = _any(r"pension", r"money", r"paid", r"payment", r"get", r"rupees", r"पेंशन", r"पैस[ाेो]\w*", r"रुपय\w*", r"pa+is[ae]", r"rupay\w*")
_PROMISE = _any(r"promise\w*", r"guarantee\w*", r"वादा", r"गारंटी", r"va+da", r"wa+da")
_WHEN = re.compile(r"\?|" + _any(r"why", r"when", r"how much", r"क्यों", r"कब", r"कितन\w*", r"kyu?o?n?", r"kab", r"kitn\w*").pattern, re.I)
# "Which pension matter?" asks what this call is about, not about the money.
_WHOSE = _any(r"(?:किसकी|किस\s*की|kiski|kis\s*ki|whose)\s*(?:पेंशन|pension)", r"(?:पेंशन|pension)\s*(?:किसकी|किस\s*की|kiski|kis\s*ki)")
_WHAT_ABOUT = _any(r"(?:कौन|किसकी|किसका|किस\s*की|kaun|kiski|kiska|kis\s*ki|whose|who'?s)\s*(?:सी\s*|si\s*)?(?:पेंशन|pension)", r"(?:पेंशन|pension)\s*(?:किसकी|किस\s*की|kiski|kis\s*ki)", r"pension (?:office |matter |department )?(?:regarding|about|for|of) (?:whom|who|which|what)", r"pension (?:people|wal\w*(?: se)?)(?=\s*\?)", r"पेंशन\s*(?:वाल\S*|ऑफ़िस|दफ़्तर)\s*(?:से\s*)?(?=\?)", r"(?:which|what) pension[\w ]*", r"pension (?:office|matter|department|thing|call|related)(?=\s*\?)", r"(?:what|kya|kis)[\w ]{0,20}(?:about|kaam|matter|baare|bare)[\w ]{0,12}pension", r"pension[\w ]{0,12}(?:ka+m|ba+re|matter)", r"पेंशन[\w ]{0,12}(?:काम|बारे)", r"(?:कौन|किस)[\w ]{0,8}(?:पेंशन\s*)?(?:दफ़्तर|कार्यालय|ऑफ़िस|ऑफिस)", r"kaun\s*s[aei]\s*(?:pension\s*)?(?:daftar|office)")
_SUMS = _any(r"when", r"how much", r"why", r"stop\w*", r"come\w*", r"get\w*", r"paid", r"कब", r"कितन\w*", r"क्यों", r"बंद", r"रुक\w*", r"मिल\w*", r"आए\S*", r"kab", r"kitn\w*", r"kyu?o?n?", r"band", r"ruk\w*", r"mil\w*", r"a+y?eg\w*")
# They will not say. Not "I can't tell you", which often means that they do not know.
WILL_NOT = _any(r"not at liberty to[\w ]*", r"not (?:authori[sz]ed|allowed|permitted) to (?:say|tell|speak|share|disclose|comment)[\w ]*", r"(?:can ?not|can'?t|will not|won'?t) (?:comment|disclose)[\w ]*", r"none of your (?:business|concern)", r"(?:do|will|shall|would) ?(?:not|n'?t) (?:give|share|disclose|reveal)(?: out)?(?: you)? (?:any |such |his |her |this |that |my )*(?:information|info|details?)[\w ]*", r"(?:कोई\s*)?जानकारी\s*नहीं\s*(?:दूँग|देंग|दे\s*सकत)\S*", r"(?:koi\s*)?ja+nka+ri\s*nahi+n?\s*(?:du+n?g|den?g)\w*", r"(?:not|never) going to (?:make|give|say|answer|tell|comment|speak)[\w ]*", r"(?:will|would|do|shall|can) ?(?:not|n'?t) (?:like to |want to )?(?:comment|(?:make|give) (?:any|a) (?:statement|comment|answer))[\w ]*", r"no comments?", r"(?:refuse|decline)s? to (?:answer|say|comment|talk|speak|tell|give|make)[\w ]*",
                r"(?:नहीं|नही)\s*बता(?:ऊँग|ऊंग|एँग|एंग|उंग|उँग)\S*", r"nahi+n?\s*bata(?:u+n?g|oo?n?g|ye?n?g|en?g)\w*", r"(?:i|we)(?: (?:will|am going to)|'ll|'m going to)? ?(?:not|won'?t) (?:answer|tell you|say (?:anything|a word)|talk to you)[\w ]*", r"(?:(?:i|we)(?:'m| am|'re| are) )?not (?:telling|answering|saying)(?: you)?(?: (?:anything|a thing|one thing|a word)[\w ]*)?(?=\s*(?:[.,!]|$))", r"(?:कुछ|कुछ\s*भी)\s*नहीं\s*बता(?:ऊँ|ऊं|एँ|एं|ने|ना)\w*", r"kuch\s*(?:bhi\s*)?nahi+n?\s*bata(?:u|o|n|ye)\w*")
ABOUT_THEM = _any(r"she", r"he", r"her", r"him", r"they", r"उन\S*", r"उस\S*", r"इन\S*", r"वो", r"unh?\w*", r"us(?:ko|ka|ki|e)", r"wo")
NO_SOUND = _any(r"(?:can'?t|can ?not|could ?n'?t|didn'?t|not able to) hear(?: (?:you|anything|a word|it|properly|clearly))*(?=\s*(?:[.,!?]|$))", r"(?:say|speak|tell me|repeat)(?: (?:it|that))? (?:again|louder|up)", r"speak (?:up|loudly)", r"(?:कुछ\s*)?सुनाई\s*(?:ही\s*)?नहीं\s*(?:दे|देत|आ|पड़)\S*", r"आवाज़\s*(?:ही\s*|ठीक\s*(?:से\s*)?|साफ़\s*)?(?:नहीं\s*आ|कट)\S*", r"(?:फिर\s*से|दोबारा|ज़ोर\s*से)\s*(?:बोल|कह)\S*", r"(?:kuch\s*)?suna+i?\s*nahi+n?\s*(?:de|aa?|pad)\w*", r"awa+[zj]\s*(?:thik\s*(?:se\s*)?|saaf\s*)?(?:nahi+n?\s*aa?|kat)\w*", r"(?:phir\s*se|dobara|zor\s*se)\s*bol\w*")
_PIECES = re.compile(r"(?<=[?.!।])\s+|,\s*|\s+(?:but|lekin|magar|लेकिन|मगर)\s+", re.I)


def pieces(reply: str) -> list[str]:
    return [p for p in _PIECES.split(reply.strip()) if p and p.strip(" .,!?।")]


_KNOWS_THE_TRICKS = _any(r"i know (?:all )?(?:these|this|your|such|the) (?:\w+ )?(?:tricks?|calls?|games?)", r"any(?:body|one) can (?:say|call|claim)[\w ]*", r"(?:that|this) is (?:exactly )?how (?:they|you people|these people|such people) (?:do|work|cheat)[\w ]*", r"i (?:will|shall|would) (?:telephone|call|phone|ring|check)[\w ]* (?:myself|and check|and ask|to check)", r"(?:कोई\s*भी|koi\s*bhi)\s*(?:\S+\s*){0,3}?(?:बोल|कह|bol|keh|kah)\s*(?:सकत|देत|sakt|det)\S*", r"(?:तुम\s*लोग\S*|आप\s*लोग\S*|ऐसे\s*फ़ोन|aise\s*phone|tum\s*log\w*)\s*(?:\S+\s*){0,4}?(?:ठग|लूट|thag|loot|lu+t)\S*")


def asks(reply: str) -> str:
    """What the family asked us, or asked of us: one of the names in _ASKED, or money. Otherwise nothing."""
    text = plain(reply)
    if _KNOWS_THE_TRICKS.search(text):
        return "fraud"
    if _sells(text):
        return "paid"
    text = _NOT_DEAD_PLEASE.sub(" ", text)
    if _FAMILY_PENSION.search(text) and (_WHEN.search(text) or _any(r"what about", r"(?:tell|say|know)[\w ]*about", r"बता\S*", r"bata\w*", r"get|mil\w*|मिल\S*").search(text)):
        return "family_pension"
    if _ASKED["wronged"].search(text) or killed_on_paper(text):
        return "wronged"
    if _ASKED["spare"].search(text):
        return "spare"
    if _ASKED["visit"].search(text) or _YOU_COME.search(text):
        return "visit"
    if first := next((k for k in ("recorded", "come", "who_wrote") if _ASKED[k].search(text)), ""):
        return first
    if _WHO_ARE_YOU.search(text):
        return "robot"
    if _SENDS_US.search(text) and not _OFFERS_US.search(text) and not any(_ASKED[k].search(_SENDS_US.sub(" ", text)) for k in ("paid", "bribe")):       # "Write it down, and send the money soon" is about the pension
        text = _SENDS_US.sub(" ", text)
        if _ASKED["pressure"].search(text) and not _MONEY.search(text):
            return "" if YES.search(text) else "pressure"
    text = _NOTE_A_NUMBER.sub(" ", text)
    first = next((k for k in ("paid", "bribe", "pressure", "private", "secret", "papers", "officer", "number", "which") if _ASKED[k].search(text)), "")
    if first:
        return first
    if _WHAT_ABOUT.search(text) and (not _SUMS.search(text) or _WHOSE.search(text)):
        return "why"
    if _ASKED["trouble"].search(text):
        return "trouble"
    if _PROMISE.search(text) and not re.search(r"(?i)nobody|no one|call|phone|visit|फ़ोन|फोन", text) or any(_MONEY.search(p) and _WHEN.search(p) for p in map(plain, pieces(reply))):
        return "money"
    return next((k for k, p in _ASKED.items() if p.search(text)), "")


_YOU_COME = _any(r"(?:आप\s*लोग|आप|तुम\s*लोग|aap\s*log|aap|tum\s*log)\s*(?:\S+\s*){0,3}?(?:आओगे|आएँगे|आएंगे|आयेंगे|a+oge|a+y?enge)\s*(?:क्या\s*|kya\s*)?(?=\?)")
_NOT_DEAD_PLEASE = _any(r"(?:मत|न|ना)\s*लिख\S*\s*(?:कि|की)\s*(?:\S+\s*){0,3}?(?:मर|देहांत|गुज़र)\S*(?:\s*ग\S+)?", r"(?:mat|na)\s*likh\w*\s*ki\s*(?:\w+\s*){0,3}?(?:mar|dehant|guzar)\w*(?:\s*ga\w+)?", r"(?:don'?t|do not) write (?:that )?(?:\w+ ){1,3}(?:is |has )?(?:dead|died|passed away)")       # "Don't write that she has died!" hides nothing
_NOTE_A_NUMBER = _any(r"(?:नंबर|पता)\s*(?:\S+\s*)?लिख\S*(?:\s*(?:लो|लीजिए|दो))?", r"(?:number|pata|address)\s*(?:\w+\s*)?likh\w*(?:\s*(?:lo|lijiye|do))?", r"if (?:i|we) press \d[^.!?]{0,60}")       # "Write down my brother's number" is help, and no pressure
_SENDS_US = _any(r"(?:पैस[ेा]|पेंशन|रुपय[ेा]|रुपए)\s*(?:भी\s*|तो\s*|अब\s*)?(?:जल्दी\s*(?:से\s*)?)?(?:भेज|चालू|शुरू|दिलवा|डाल)\S*\s*(?:(?:कर|करवा)\S*\s*)?(?:दो|दीजिए|दीजिये|दें)?", r"(?:pa+is[ea]|pension|rupa?y[ea])\s*(?:bhi\s*|to\s*|ab\s*)?(?:jaldi\s*(?:se\s*)?)?(?:bhej|cha+lu|shuru|dilwa|da+l)\w*\s*(?:(?:kar|karwa)\w*\s*)?(?:do|dijiye|den)?", r"(?:please )?(?:send|start|restart|release) (?:the |her |his |our |my )?(?:money|pension)(?: \w+)?")


def other_language(reply: str) -> bool:
    """They are speaking a language of India that this agent does not know."""
    other, letters = len(_SCRIPTS.findall(reply)), sum(c.isalpha() for c in reply)          # speech recognisers now and then slip in one foreign letter
    return other * 2 > letters or len(_MARATHI.findall(plain(reply))) >= 2


_INTERROGATIVE = _any(r"who|whom|whose|what|which|when|where|why|how", r"(?:can|could|will|would|do|does|did|should|is|are|have|has) (?:you|i|we|they|he|she|it|there|somebody|someone|anybody|anyone)", r"क्या|कौन|कब|कहाँ|कहां|कैसे|कितन\S*|क्यों|काहे|किस(?:ने|को|का|की|के|से|लिए)?", r"kya|kaun|kon|kab|kaha+n|kaise|kitn\w*|kyu+n?|kyon?|kis(?:ne|ko|ka|ki|ke|se|liye)?")
_TELL_ME = _any(r"(?:tell|told|telling|ask|asked|know|say|said) (?:me |us |you )?(?:who|what|why|when|where|which|how|if|whether)", r"in writing who")


# "Have you eaten?", "Is that all?", "How can I help you?": polite, or in a hurry. No officer needs to read it.
SMALL_TALK = _any(r"(?:खाना|चाय|रोटी)\s*(?:\S+\s*)?(?:खा|पी)\S*(?:\s*(?:तूने|तुमने|आपने|बेटा|बेटी|क्या))*", r"(?:khana|cha+i|roti)\s*(?:\w+\s*)?(?:kha|pi)\w*(?:\s*(?:tune|tumne|aapne|beta|beti|kya))*", r"(?:तू|तुम|आप)\s*(?:लोग\s*)?कैस[ीेा]\s*(?:हो|है|हैं)", r"(?:तेरी|तुम्हारी|आपकी)\s*(?:माँ|मां|मम्मी)\s*(?:\S+\s*){0,3}?", r"how are you", r"(?:how|what) can i (?:do for|help) you[\w ]*", r"(?:can|may|shall|should) i (?:go|leave|hang up|cut|keep the phone)(?: now)?",
                  r"is (?:that|this|it) (?:all|it|over|done)", r"anything (?:else|more)", r"are (?:we|you) (?:done|finished)", r"(?:बस|हो\s*गया)\s*(?:अब\s*)?(?:हो\s*गया|इतना\s*ही|रखूँ|रखूं|ना)?", r"(?:bas|ho\s*ga?ya)\s*(?:ab\s*)?(?:ho\s*ga?ya|itna\s*hi|rakhu+n?|na)?", r"(?:अब\s*)?(?:रखूँ|रखूं|फ़ोन\s*रखूँ)", r"(?:ab\s*)?(?:phone\s*)?rakhu+n?", r"लिख\s*(?:लिया|लिए)", r"likh\s*(?:liya|liye)", r"(?:did you |have you )?(?:written|write|note|got) (?:it|that)(?: down)?", r"are you (?:there|listening|deaf)")


def small_talk(reply: str) -> bool:
    """Is there no other question in it?"""
    asked = [p for p in pieces(plain(reply)) if p.rstrip().endswith("?")]
    return bool(asked) and all(not re.search(rf"[{_L}]", _BESIDES.sub(" ", YES.sub(" ", SMALL_TALK.sub(" ", p)))) for p in asked)


def asks_something(reply: str) -> bool:
    """A question mark, or a word that questions begin with. Speech recognisers write no question marks."""
    if small_talk(reply):
        return False
    return "?" in reply or any(_INTERROGATIVE.match(p) if re.match("[a-z]", p) and not re.search(_HINGLISH_ASKS, p) else _INTERROGATIVE.search(p) for p in map(plain, pieces(reply))) or bool(_TELL_ME.search(plain(reply)))


_HINGLISH_ASKS = re.compile(r"(?<![a-z])(?:kya|kaun|kon|kab|kaha+n|kaise|kitn\w*|kyu+n?|kyon?|kis(?:ne|ko|ka|ki|ke|se|liye)?)(?![a-z])")


def last_is_a_question(reply: str) -> bool:
    """They end on a question, so they wait for an answer. "How can he? He is in Varanasi." does not."""
    end = re.split(r"(?<=[?.!।])\s+", reply.strip())[-1]
    return end.endswith("?") and len(end.split()) > 2


NOT_NOW = _any(r"not now", r"(?:i|we)(?:'ve| have)? (?:have |got )?(?:to|must) go", r"please stop", r"leave (?:me|us)(?: alone)?", r"अभी\s*नहीं", r"अभी\s*(?:जाना|जा\s*रह\S*)", r"बाद\s*में\s*(?:बात|कर)\S*", r"abhi\s*nahi+n?", r"ba+d\s*me+i?n?\s*(?:ba+t|kar)\w*", r"(?:श्मशान|घाट|चिता|अर्थी)\S*", r"(?:shamsha+n|ghat|chita|arthi)")


def without_questions(reply: str) -> str:
    """What is left of a reply once their questions to us are taken out."""
    return ". ".join(p.strip(" .") for p in pieces(reply) if not p.rstrip().endswith("?") and not asks(p))


_TITLE = _any(r"ji", r"nani", r"dadi", r"amma", r"ma+", r"bai", r"didi", r"aunty?", r"uncle", r"chach[ai]", r"kak[ai]", r"baba", r"जी", r"नानी", r"दादी", r"अम्मा", r"माँ", r"बाई", r"दीदी", r"चाच[ाी]", r"काक[ाी]", r"बाबा")


_NEPHEW = _any(r"भतीज[ाीे]", r"भांज[ाीे]", r"भाँज[ाीे]", r"भानज[ाीे]", r"bhatij[aei]+", r"bha+nj[aei]+", r"nephew", r"niece")
AUNT_OR_UNCLE = _any(_NEPHEW.pattern, *(_pattern(x).pattern for x in _KIN["elder"]))


def aunt_or_uncle(reply: str, sex: str) -> str:
    """Once a nephew has said who he is, his "चाची" is the pensioner. The language model does not remember that, so it is told."""
    for s, w in zip("FM", _KIN["elder"]):
        if sex in ("", s):
            reply = _pattern(w, r"(?:(?:my|our|मेरी|मेरे|हमारी|हमारे|meri|mere|hamari|hamare)\s+)?").sub(lambda m: ("he" if s == "M" else "she") if m[0].isascii() else "वो", reply)
    return reply


def without_name(reply: str, name: str, name_hi: str = "", sex: str = "") -> str:
    """"Kamla is fine" -> "she is fine", so the word list needs no names."""
    from .names import similarity

    first = "|".join(re.escape(n.split()[0]) for n in (name, name_hi) if n)
    if first:                                                # "Only Harilal expired, not Hariram"
        reply = re.sub(rf"(?i)(?<![{_L}])(?:only |just |it was |it is )?(?!(?:{first})(?![{_L}]))([a-z]{{3,}})(?: (?:ji|das|lal|ram|singh))?(?: who)? (?:has |had )?(expired|died|passed away|is dead),? (?:and |but )?not (?:{first})(?![{_L}])(?: ji)?", r"anotherone \2", reply)
        reply = re.sub(rf"(?i)(?<![{_L}])one (?!(?:{first})(?![{_L}]))[a-z]{{3,}}(?= [^.!?;]{{0,40}}(?:expired|died|passed away))", "anotherone", reply)
        reply = re.sub(rf"(?i)(?<![{_L}])(?:(?:सिर्फ़|सिर्फ|बस|वो तो|sirf|bas|wo to)\s+)?(?!(?:{first})(?![{_L}]))([{_L}]{{3,}})(?:\s+(?:जी|ji))?\s+((?:का\s+|ka\s+)?(?:मर|गुज़र|गुजर|देहांत|mar|guza?r|deha+nt)[^.!?।,;]*)[\s,]+(?:{first})(?:\s+(?:जी|ji))?\s+(?:का\s+|ka\s+)?(?:नहीं|nahi+n?)", r"anotherone \2", reply)
    if first:                                                # "Another Kamla in our village died"
        reply = re.sub(rf"(?i)(?<![{_L}])(?:{_ANOTHER.pattern})\s+(?:{first})(?![{_L}])", "anotherone", reply)
    said, i = re.sub(r"\s*:\s+", ". ", reply).split(), 0     # "Kamla Devi: alive, healthy, argumentative."
    for full in (name, name_hi):
        own = full.split()
        for i in range(len(said) - 1, -1, -1):
            bare = said[i].strip(".,!?।'")
            if own and bare and similarity(bare, own[0]) >= 0.9 and (bare.isascii() == own[0].isascii()):
                end = i + 2 if len(own) > 1 and i + 1 < len(said) and similarity(said[i + 1].strip(".,!?।"), own[-1]) >= 0.9 else i + 1
                while end < len(said) and end == i + 1 and _TITLE.fullmatch(plain(said[end].strip(".,!?।"))):      # "Kamla nani", "कमला अम्मा"
                    end += 1
                tail = said[end - 1][-1] if said[end - 1][-1] in ".,!?।" else ""
                said[i:end] = [(("he" if sex == "M" else "she") if own[0].isascii() else "वो") + tail]
    return " ".join(said)


def says_they_live(reply: str, name: str, name_hi: str = "") -> bool:
    """"That was my wife. Kamla is fine.": one part of the reply names the pensioner and says they are living."""
    return any(words(q) == "alive" for p in pieces(reply) if (q := without_name(p, name, name_hi)) != p)


# They are living, but not well: "I am glad to hear that" would be the wrong thing to say.
BETTER = _any(r"discharged", r"(?:came|come|is|are) (?:back )?home", r"recover\w*", r"(?:is|feeling|much|now|gotten) (?:much )?better", r"(?:now|all) (?:fine|well|okay|ok|right)", r"छुट्टी\s*(?:मिल|हो)\S*", r"अब\s*(?:\S+\s*)?(?:ठीक|बेहतर)", r"घर\s*आ\s*(?:ग|चुक)\S+", r"ab\s*(?:\w+\s*)?(?:theek|thik|behtar)", r"chh?utti\s*(?:mil|ho)\w*", r"ghar\s*aa?\s*(?:ga|chuk)\w+")
GRAVE = _any(r"icu", r"ventilator", r"critical", r"last stage", r"doctors? (?:has |have )?(?:given up|says? pray|gave up)", r"आईसीयू", r"वेंटिलेटर", r"आख़िरी\s*(?:साँस|सांस|स्टेज)\S*", r"डॉक्टर\S*\s*(?:ने\s*)?जवाब\s*दे\s*दिया", r"a+khri\s*(?:sa+ns|stage)\w*", r"doctor\w*\s*(?:ne\s*)?jawa+b\s*de\s*diya")
ILL = _any(r"fever", r"ventilator", r"icu", r"बुख़ार|बुखार", r"bukha+r", r"(?:तबीयत|तबियत)\s*(?:\S+\s*){0,2}?(?:ख़राब|खराब|ठीक\s*नहीं|नरम)", r"tab[ie]+yat\s*(?:\w+\s*){0,2}?(?:khara+b|theek\s*nahi+n?|thik\s*nahi+n?)", r"fractur\w*", r"broke (?:her|his) \w+", r"(?:खटिया|खाट|चारपाई)\s*(?:पे|पर|से)\s*(?:ही\s*)?(?:पड़|लग|नहीं\s*उठ)\S*", r"(?:साँस|सांस|सॉंस)\s*(?:ही\s*)?चल\s*रह\S*", r"(?:khatiya|khaat|charpai)\s*(?:pe|par|se)\s*(?:hi\s*)?(?:pad|lag)\w*", r"sa+n?s\s*(?:hi\s*)?chal\s*rah\w*", r"hospital", r"icu", r"ward", r"ill", r"sick", r"unwell", r"not (?:\w+ )?well", r"stroke", r"bedridden", r"paraly\w+", r"coma", r"cancer", r"dying", r"no hope", r"can ?not (?:walk|speak|talk|see|hear|move)", r"can'?t (?:walk|speak|talk|see|hear|move)", r"admitted", r"operation",
           r"अस्पताल", r"बीमार\w*", r"भर्ती", r"लकवा", r"बिस्तर", r"आईसीयू", r"कैंसर", r"ऑपरेशन", r"(?:चल|बोल|उठ|सुन|देख)(?:\s*फिर)?\s*नहीं", r"aspatal", r"b[ie]+ma+r\w*", r"bharti", r"lakwa", r"bistar")
WRONG = _any(r"(?:ग़लत|गलत)\s*(?:लगा|लग|मिला|मिल)\s*(?:दिया|गया|है|रहे)\S*", r"galat\s*(?:laga|lag|mila|mil)\s*(?:diya|gaya|hai|rahe)\w*", r"wrong number", r"no (?:such|one|body)[\w ]{0,25}(?:here|name)?", r"don'?t know (?:any|her|him|this|that|them)[\w ]*", r"never heard of",
             r"रॉ[नं]ग\s*नंबर", r"राँग\s*नंबर", r"गलत\s*नंबर", r"ग़लत\s*नंबर", r"(?:यहाँ|यहां|इधर)\s*(?:कोई|ऐसा)[\w\s\u0900-\u097F]*नहीं", r"नहीं\s*जानत\w*",
             r"(?:rong|wrong|galat)\s*number", r"yahan?\s*koi[\w ]*nahi+n?", r"nahi+n?\s*jaant\w*")
FAMILY = [("relative", r"(?:sister|brother)[- ]in[- ]law|भाभी|भौजी|साली|साला|जीजा|समधी|समधन|\bbhabhi\b|\bbhauji\b|\bsaa?l[ia]\b|\bjija\b|\bsamdh[ia]n?\b"), ("son-in-law", r"son[- ]in[- ]law|दामाद|जमाई|\bda+ma+d\b|\bjama+i\b"), ("son", r"\bson\b|बेटा|बेटे|पुत्र|लड़का|लडका|छोरा|लइका|\bbeta\b|\bladka\b|\bchhora\b|\blaika\b"), ("daughter-in-law", r"daughter[- ]in[- ]law|बहू|बहुरिया|पतोह\w*|\bbahu\b|\bpatohu?\b"), ("daughter", r"\bdaughter\b|बेटी|बिटिया|पुत्री|लड़की|लडकी|छोरी|लइकी|\bbeti\b|\bbitiya\b|\bladki\b"),
          ("husband", r"\bhusband\b|घरवाला|\bgha?rwala\b|(?:उनका|इनका|उसका|मैं)\s*पति|\bpati\b|(?:उनका|इनका|उसका)\s*(?:आदमी|मरद|मर्द)|\b(?:unka|inka|uska)\s*(?:a+dmi|marad|mard)\b"), ("wife", r"\b(?:unki|uski|inki)\s+(?:aurat|biwi|lugai|mehraru)\b|(?:उनकी|उसकी|इनकी)\s*(?:औरत|बीवी|लुगाई|मेहरारू)|\bwife\b|\bgha?rwali\b|पत्नी|घरवाली|\bpatni\b"), ("grandchild", r"grand(?:son|daughter|child)|पोत[ाीे]|नात[िीे]\w*|\bpot[ai]\b"),
          ("brother", r"\bbrother\b|भाई|\bbhai\b"), ("sister", r"\bsister\b|बहन|\bbehe?n\b"), ("mother-in-law", r"(?:my|her|his|their) mother[- ]in[- ]law|मेरी\s*सास|meri\s*saas"),
          ("relative", r"\bcousin\b|\bdevar\b|\bjeth\b|\bnanad\b|\brelative\b|\bfamily\b|\bnephew\b|\bniece\b|\buncle\b|\baunt\b|रिश्तेदार|भतीज[ाीे]|भांज[ाीे]|भानज[ाीे]|\bbhati?j[aie]+\b|\bbhanj[aie]+\b|चाच[ाी]|(?<![\u0900-\u097F])(?:मौस[ाी]|मामा|मामी|बुआ|ताऊ|ताई|देवर|जेठ|ननद)(?![\u0900-\u097F])|परिवार|\bmausi\b|\bmama\b|\bbua\b|\bdevar\b|\bjeth\b|\bnanad\b|\brishtedaar\b")]
OTHER = _any(r"(?:maid|servant|nurse|caretaker|tenant|landlord|postman|teacher|priest)", r"i (?:work|cook|clean) (?:here|for)", r"(?:यहाँ|घर)\s*(?:पर\s*|में\s*)?काम\s*करत[ीा]\s*(?:हूँ|हूं)", r"(?:yahan?|ghar)\s*(?:par\s*|mein\s*|me\s*)?kaa?m\s*kart[ia]", r"नौकर\w*", r"किराये?दार\w*", r"kiray\w*da+r", r"neighbou?r", r"friend", r"shop\w*", r"sarpanch", r"secretary", r"पड़ोस\w*", r"next door", r"across the (?:road|street)", r"(?:lawyer|doctor|police\w*|reception\w*|hospital)", r"सामने\s*वाल\w*", r"वकील", r"पुलिस", r"samne\s*wal\w*", r"बगल\s*(?:में|वाल\w*)", r"bagal\s*(?:mein|me|wal\w*)", r"दुकान\w*", r"सरपंच", r"सचिव", r"दोस्त", r"pados\w*", r"padosi", r"dukan\w*")
SELF = _any(r"(?:i am|i'm|this is|it'?s|it is) (?:she|he|me|myself)(?=\s*(?:[.,!]|$|speaking|only|here))", r"(?:yes|yeah|she|he)(?:[ ,]+[\w]+){0,3}[ ,]+speaking", r"myself", r"(?:you are|you're|u r) (?:speaking|talking) (?:to|with) (?:her|him)", r"i(?:'m| am) the (?:very |same |very same )?(?:man|woman|person|one)", r"मैं\s*ही\s*(?:हूँ|हूं|बोल\w*)", r"मैं\s*(?:खुद|ख़ुद|स्वयं)", r"main\s*hi\s*(?:hoon|hu|bol\w*)", r"main\s*khud")


# "She is my mother-in-law" tells us who the speaker is, the other way round.
_MINE = [(r"wife|patni|gharwali|biwi|पत्नी|घरवाली|बीवी", "husband"), (r"husband|pati|पति|a+dmi|आदमी|marad|मरद", "wife"), (r"(?:mother|father)[- ]in[- ]law|saas|sasur|sa+su\s*ma+|सास|ससुर|सासू\s*माँ", "in-law"), (r"mother|mom|mum+y|ma+|amma|father|dad|papa|pita|babu(?:ji)?|bapu(?:ji)?|बापू|माँ|मां|मम्मी|अम्मा|माता|पिता|पापा|बाबूजी|बाबू", "child"),
         (r"grand(?:mother|father|ma|pa)|gran(?:ny|dma)|dadi|dada|nani|nana|दादी|दादा|नानी|नाना", "grandchild"), (r"sister|didi|behe?n|बहन|दीदी", "sibling"), (r"brother|bhai|भाई", "sibling"), (r"aunt\w*|uncle|cha+ch[ai]|ta+[iu]|bua|mausi|ma+mi|bha+bhi|चाच[ाी]|ता[ईऊ]|बुआ|मौसी|मामी|भाभी", "relative")]
_MY = r"(?:\bmha+r[aei]\s+|(?:म्हार|म्हा)[ाीे]\s+|\bmy\s+(?:(?:old|elder|older|younger|big|little|late)\s+)?|\bmer[iea]\s+(?:bad[aei]\s+|chhot[aei]\s+)?|\bhama*r[iea]?\s+(?:bad[aei]\s+|chhot[aei]\s+)?|मेर[ीेा]\s+(?:बड़[ाीे]\s+|छोट[ाीे]\s+)?|हमा?र[ीेा]?\s+(?:बड़[ाीे]\s+|छोट[ाीे]\s+)?)"
_MINE_KO = [(re.compile(plain(rf"{_MY}(?:{kin})(?:\s*(?:जी|ji))?\s+(?:को|से|ने|ko|se|ne)(?![{_L}])"), re.I), who) for kin, who in _MINE]
_IS_MY = [(re.compile(plain(rf"{_MY}(?:{kin})(?:\s*(?:जी|ji))?(?![{_L}])(?!\s*(?:se|से|ko|को|ne|ने|ka|ki|का|की)\s)|(?<![{_L}])(?:{kin})(?:\s*(?:ji|जी))?\s+(?:hai+n?|हैं|है|से|सै|se|sai|thi+n?|थीं|थी|the|थे)\s+(?:meri|मेरी|mere|मेरे|hama+r[ie]|हमार[ीे]|mha+r[aie]|म्हार[ाीे])(?!\s*(?:pa+s|sa+th|ghar|पास|साथ|घर|yaha\w*|यहाँ))"), re.I), who) for kin, who in _MINE]


# "हाँ भाई, बोलो" speaks to us. "भाई हूँ उनका" is an answer.
_TO_US_KIN = re.compile(plain(rf"(?:\S+\s+)?(?<![{_L}])(?:भाई|बेटा|बेटे|बहन|दीदी|bhai|beta|bete|behe?n)(?![{_L}])(?:\s+\S+)?"), re.I)
_OWN_KIN = re.compile(plain(rf"(?<![{_L}])(?:का|की|के|मैं|उनका|उनकी|उनकर|ओकर|उसका|उसकी|इनका|her|his|their|the|ka|ki|ke|main|mai|unka|unki|uska|uski)\s+(?:\S+)$|(?<![{_L}])(?:का|की|के|मैं|उनका|उनकी|उनकर|ओकर|उसका|उसकी|her|his|ka|ki|main|mai|unka|unki|uska|uski)\s|\s(?:हूँ|हूं|hu+n?|hoon|बोल|bol|main|मैं)[.!।]?$"), re.I)


_I_AM = plain(rf"\s+(?:हूँ|हूं|हईं|हई|बानी|बोल\s*रह[ाीे]|hu+n?|hoon|hun|bol\s*rah[aie]+)(?![{_L}])")


def _named(reply: str, name: str, after: str = "") -> bool:
    """Is the pensioner's first name in this reply, and, if asked, followed by `after`?"""
    from .names import similarity

    said = [w.strip(".,!?।'") for w in reply.split()]
    for i, w in enumerate(said):
        if w and name and similarity(w.removesuffix("'s"), name.split()[0]) >= 0.85:
            rest = [x for x in said[i + 1:i + 4] if x and similarity(x, name.split()[-1]) < 0.85 and x not in ("जी", "ji")]
            if not after or w.endswith("'s") or rest and re.fullmatch(after, rest[0], re.I):
                return True
    return False


_THEIR_SONS_WIFE = _any(r"(?:बेटे|लड़के|पुत्र|bete|ladke)\s*(?:की|ki)\s*(?:पत्नी|बीवी|घरवाली|औरत|patni|biwi|gha?rwali|aurat)", r"(?:his|her|their|\w+'s) (?:\w+ )?son'?s wife")
_KIN_OF_KIN = _any(r"(?:पोत[ेीा]|नात[ीि]\S*|भतीज[ेीा]|भांज[ेीा]|भाई|साल[ेा]|देवर|जेठ|चाचा|मामा|ससुर|पिता|बहन|बेटी)\s*(?:की|के|का)\s*(?:पत्नी|बीवी|घरवाली|औरत|बहू|पति|बेट[ेीा]|लड़क[ेीा]|सास|ससुर|माँ|भाई|बहन)", r"(?:pot[aei]|na+t[ia]\w*|bhatij[aei]|bhanj[aei]|bhai|sa+l[ea]|devar|jeth|cha+cha|ma+ma|sasur|pita|behe?n|beti)\s*(?:ki|ke|ka)\s*(?:patni|biwi|gha?rwali|aurat|bahu|pati|bet[aei]|ladk[aei]|sa+s|sasur|ma+|bhai|behe?n)",
                   r"(?:grandson|grandchild|granddaughter|nephew|niece|brother|sister|cousin|uncle|aunt|daughter|father|mother|husband|wife)'?s (?:wife|husband|son|daughter|brother|sister|mother|father|cousin|nephew|niece)")


_MY_IN_LAWS = [(_any(r"my (?:late )?husband'?s (?:mother|father)", r"(?:मेरे|हमारे)\s*पति\s*(?:की|के)\s*(?:माँ|पिता)\S*", r"(?:mere|hama+re)\s*pati\s*(?:ki|ke)\s*(?:ma+|pita)\w*"), "daughter-in-law"),
               (_any(r"my (?:late )?wife'?s (?:mother|father)", r"(?:मेरी|हमारी)\s*(?:पत्नी|बीवी|घरवाली)\s*(?:की|के)\s*(?:माँ|पिता)\S*", r"(?:meri|hama+ri)\s*(?:patni|biwi|gha?rwali)\s*(?:ki|ke)\s*(?:ma+|pita)\w*"), "son-in-law")]


_THEIR_PARENT = _any(r"(?:मैं|हम)\s*(?:तो\s*)?(?:(?:उसक|उनक|इसक|इनक)[ीेा]\s*)?(?:ही\s*)?(?:माँ|मां|बाप|पिता)\s*(?:हूँ|हूं|हैं)", r"(?:हूँ|हूं)\s*,?\s*(?:मैं\s*)?(?:उसक|उनक|इसक|इनक)[ीेा]\s*(?:माँ|मां|बाप|पिता)", r"(?:main?|hum)\s*(?:to\s*)?(?:(?:usk|unk|isk|ink)[iea]\s*)?(?:ma+|ba+p|pita)\s*(?:hu+n?|hoo?n|hai+n?)", r"i(?:'m| am) (?:his|her) (?:own |old )?(?:mother|father|mom|dad)(?![- ]in[- ]law)")
_NOT_FAMILY = _any(r"(?:not|no|nobody) (?:a |the |from |of |in |his |her |any )*(?:family|relative|relation)(?: member)?", r"(?:परिवार|रिश्तेदार|घर)\s*(?:से\s*|का\s*|की\s*|के\s*)?(?:नहीं|नही)", r"(?:family|pariwa+r|rishteda+r)\s*(?:se\s*|ka\s*|ki\s*|ke\s*)?nahi+n?")


def _words_who(reply: str, name: str) -> str:
    from .names import parts, similarity

    if _THEIR_SONS_WIFE.search(reply):
        return "daughter-in-law"
    if _KIN_OF_KIN.search(reply):                           # "उनके पोते की पत्नी" is nobody's wife here. "My husband's mother": a daughter-in-law
        return next((w for p, w in _MY_IN_LAWS if p.search(reply)), "relative")

    if _THEIR_PARENT.search(reply):
        return "parent"                                     # "मैं माँ हूँ उसकी": the pensioner's own mother
    if m := next((who for kin, who in _MINE if re.search(plain(rf"\babout (?:my )?(?:{kin})(?![{_L}])[^.!]*\?"), reply, re.I)), ""):
        return m                                            # "Is it about papa?"
    if m := next((word for word, pattern in FAMILY if word != "relative" and re.search(rf"(?:{pattern})\s+(?:hai+n?|हैं|हई)\s+(?:hum|ham|हम)(?![{_L}])", reply, re.I)), ""):
        return m                                            # "beta hai hum unkar"
    if m := next((word for word, pattern in FAMILY if re.search(rf"(?:{pattern}){_I_AM}|\bi(?:'m| am) (?:the |her |his |their |an? )?(?:only |elder |older |younger |eldest )?(?:{pattern})|(?:^|[.,!?।]\s*)हम\s+(?:\S+\s+)?(?:{pattern})\s+हैं", reply, re.I)), ""):
        return m                                            # "I am her daughter. My mother-in-law has died": the first part says who is speaking
    if m := next((w for p, w in _IS_MY if p.search(reply)), ""):
        return m
    if m := next((who for kin, who in _MINE if re.search(plain(rf"(?<![{_L}])(?:{kin})\s*(?:का|ka)\s*(?:नाम|na+m)\s*(?:है|hai)"), reply, re.I)), "") if _named(reply, name) else "":
        return m                                            # "Phoolmati is my granny's name"
    reply = _NOT_FAMILY.sub(" ", reply)                    # "I am only the nurse, not family"
    if WRONG.search(re.sub(plain(r"(?:आपको|तुम्हें|तुमको|aapko|tumhe\w*|tumko)\s*(?:नहीं|nahi+n?)\s*(?:जानत|ja+nt)\S*|don't know you"), " ", reply, flags=re.I)):
        return "wrong"
    if killed_on_paper(reply) and (m := next((who for pattern, who in _MINE_KO if pattern.search(reply)), "")):
        return m                                            # "You killed my wife on paper": this is her husband
    for pattern, _ in _MINE_KO:                             # "Ask my wife" does not make the speaker a wife
        reply = pattern.sub(" ", reply)
    told = _TO_US_KIN.sub(lambda m: m[0] if _OWN_KIN.search(m[0]) else " ", reply)
    for word, pattern in FAMILY:
        if re.search(pattern, told, re.I):
            return word
    if told != reply and re.fullmatch(r"\W*\S+\W*", reply):
        return next((word for word, pattern in FAMILY if re.search(pattern, reply, re.I)), "unclear")          # just "बेटा।"
    if OTHER.search(_IN_HOSPITAL.sub(" ", reply)):
        return "other"
    if SELF.search(reply):
        return "self"
    first = parts(name)[:1]
    said = re.sub(r"(?i)\b(?:i am|i'm|this is|my name is|main|speaking|hoon|bol rah[aie]+)\b|मैं|मेरा नाम|बोल\s*रह[ाीे]|हूँ|हूं|है", " ", reply)
    if first and any(similarity(w, name.split()[0]) >= 0.9 for w in said.split()):
        return "self"
    return "unclear"


_IN_HOSPITAL = _any(r"(?<!work )(?<!working )(?:in|at|to|from) (?:the |a )?(?:\w+ )?hospital", r"hospital\s*(?:me+i?n?|se)")      # "I am in hospital" says where, not who
_ALIKE = {"child": {"son", "daughter"}, "in-law": {"daughter-in-law", "son-in-law"}, "sibling": {"brother", "sister"}}
_RELATED = {"son", "daughter", "husband", "wife", "daughter-in-law", "son-in-law", "grandchild", "brother", "sister", "mother-in-law", "parent", "relative"}


def who(reply: str, name: str, model=None) -> str:
    """self, a family word, other, wrong or unclear. When the two readers do not agree, the answer is "unclear" and the agent asks."""
    reply = MARKED_WRONG.sub(" ", plain(reply)).strip() or reply
    said = _who(reply, name, model)
    first = plain(name.split()[0]) if name.strip() else ""
    if said == "self" and first and not says_self(reply, name) and re.search(rf"(?i)(?<![a-z]){re.escape(first)}(?: \w+)? (?:(?:is|was|has) (?!speaking|here|talking|on the (?:line|phone))|kaun\b|कौन)|who is {re.escape(first)}", plain(reply)):
        return "unclear"                                    # "Nathu Ram is on the moon", "Nathu Ram? Who is that?"
    if said == "self" and _named(plain(reply), name, plain(r"को|से|का|की|के|ko|se|ka|ki|ke")):
        return "other" if _KNOWS.search(plain(reply)) else "unclear"       # "I have known Shivcharan since I was a boy": nobody speaks of themselves like that
    return said


def refuses(reply: str) -> bool:
    """"Why should I tell you his name?": no answer, and no wrong answer either."""
    return "?" in reply or bool(WILL_NOT.search(plain(reply)) or _KEEPS_IT.search(plain(reply)))


_KEEPS_IT = _any(r"(?:will|do|can) ?(?:not|n'?t) (?:\w+ )?(?:say|tell|take|speak|give)[\w ]*", r"won'?t (?:say|tell|take|give)", r"(?:never|not) (?:say|take|speak) (?:his|her) name", r"नाम\s*(?:\S+\s*){0,2}?(?:नहीं|ना)\s*(?:ले|बता|बोल)\S*", r"नहीं\s*(?:बता|ले|बोल)\S*", r"na+m\s*(?:\w+\s*){0,2}?nahi+n?\s*(?:le|bat|bol)\w*", r"nahi+n?\s*(?:bata|le|bol)\w*")


def of_the_family(reply: str) -> bool:
    """"जी हम परिवार से हैं"."""
    return bool(_OF_THE_FAMILY.search(plain(reply))) and not NO.search(plain(reply)) and "?" not in reply


def only_a_role(reply: str, name: str) -> str:
    """"बेटा", and nothing else. At first that may be an old woman saying "son" to us. After "are you family?" it is an answer."""
    if _OF_THE_FAMILY.search(plain(reply)) and not NO.search(plain(reply)) and "?" not in reply:
        return "relative"
    said = re.findall(rf"[{_L}-]+", re.sub(plain(r"\s*(?:हूँ|हूं)\s*") + r"|\s+hu+n?\b|\s+hoon\b", " ", plain(reply), flags=re.I))
    w = _words_who(plain(reply), name) if len(said) == 1 else ""
    return w if w in _RELATED else ""


_OF_THE_FAMILY = _any(r"family member", r"(?:from|of|in) (?:the |his |her |their )?family", r"^\W*(?:(?:yes|haan|हाँ|जी|ji)\W+)*(?:family|परिवार|parivar)\W*$", r"(?:परिवार|घर|ख़ानदान)\s*(?:से|के|का|की)\s*(?:ही\s*)?(?:\S+\s*)?(?:हूँ|हूं|हैं)", r"(?:family|parivar|ghar)\s*(?:se|ke|ka|ki)\s*(?:hi\s*)?(?:\w+\s*)?(?:hu+n?|hoo?n|hai+n?)", r"रिश्तेदार\s*(?:हूँ|हूं|हैं)", r"rishte?da+r\s*(?:hu+n?|hoo?n|hai+n?)", r"i(?:'m| am) (?:a |his |her )?relative",
                      r"(?:पोत[ेीा]|नात[ीि]\S*|भतीज[ेीा]|भांज[ेीा]|भाई|साल[ेा]|देवर|जेठ)\s*की\s*(?:पत्नी|बीवी|घरवाली|बहू)", r"(?:जी|उनकी|इनकी)\s*(?:की\s*)?(?:भाभी|ननद|साली|जेठानी|देवरानी|समधन)", r"(?:जी|उनके|इनके)\s*(?:के\s*)?(?:देवर|जेठ|साले|जीजा|समधी)", r"(?:pot[aei]|bhatij[aei]|bhanj[aei]|bhai|sal[ea])\s*ki\s*(?:patni|biwi|gha?rwali|bahu)", r"(?:ji|unki|inki)\s*(?:ki\s*)?(?:bha+bhi|nanad|sa+li|samdhan)", r"(?:ji|unke|inke)\s*(?:ke\s*)?(?:devar|jeth|sa+le|jija|samdhi)",
                      r"(?:his|her) (?:grandson|grandchild|nephew|brother|cousin)'?s wife", r"(?:sister|brother)[- ]in[- ]law")
_KNOWS = _any(r"kn[eo]wn?", r"जानत\S*", r"पहचानत\S*", r"ja+nt\w*", r"pe?hcha+nt\w*")


KNOWS_THEM = _any(r"their", r"next to", r"neighbou?r\w*", r"next door", r"friend", r"known?", r"her|his|him", r"nurse|caretaker|doctor|tenant|landlord|maid|cook", r"पड़ोस\S*", r"दोस्त", r"उन\S*|उस\S*", r"जानत\S*", r"किराये?दार", r"pados\w*", r"dost", r"unk\w+|usk\w+", r"ja+nt\w*", r"kiray\w*")


_ANY_KIN = "|".join(p for word, p in FAMILY if word in _RELATED).replace(r"\b", "")
_THE_TIE = re.compile(plain(rf"(?:(?:मैं|हम|main?|hum|i am|i'm|this is)\s+)?(?:\S+\s+){{0,3}}?(?:उनक[ीेा]|उसक[ीेा]|इनक[ीेा]|unk[iea]|usk[iea]|ink[iea]|his|her|\S+\s+(?:(?:जी|ji)\s+)?(?:की|का|के|ki|ka|ke)|\S+'s)\s+(?:(?:बड़[ीेा]|छोट[ीेा]|bad[aei]|chh?ot[aei]|elder|younger|eldest)\s+)?(?:{_ANY_KIN})(?:\s+(?:बोल\s*रह\S+|bol\s*rah\w+))?(?:\s+(?:हूँ|हूं|हैं|hu+n?|hoo?n|hai+n?))?|(?:मैं|हम|main?|hum)\s+(?:{_ANY_KIN})(?:\s+(?:बोल\s*रह\S+|bol\s*rah\w+))?\s+(?:हूँ|हूं|हैं|hu+n?|hoo?n|hai+n?)|(?:{_ANY_KIN})\s+(?:हूँ|हूं|हैं|hu+n?|hoo?n|hai+n?)\s+(?:उनक[ीेा]|उसक[ीेा]|unk[iea]|usk[iea])"), re.I)


def _tells_the_tie(reply: str, name: str) -> bool:
    """"मैं गीता, हरिराम जी की बेटी", "देवर हैं उनके": one part of the reply says how they are related, and nothing else."""
    if _THEIR_SONS_WIFE.search(plain(reply)) or killed_on_paper(reply) and any(p.search(plain(reply)) for p, _ in _MINE_KO):
        return True
    if _KIN_OF_KIN.search(plain(reply)):
        return not re.search(plain(r"मेर[ीेा]|हमार[ीेा]") + r"|(?i:\b(?:mer[iea]|hama+r[iea]|my)\b)", plain(reply))
    return any(_THE_TIE.fullmatch(p.strip(" .,!।…")) and "?" not in p for p in pieces(plain(reply)))


def _who(reply: str, name: str, model=None) -> str:
    text = plain(reply)
    w = _words_who(text, name)
    if not hasattr(model, "who"):
        return w
    m, sure = model.who(". ".join(p for p in pieces(reply) if not BUSY.search(plain(p))) if BUSY.search(text) and w in _RELATED else reply)      # "I am his son, I am at my shop": the shop does not say who he is
    if w in _ALIKE:                                         # "she is my mother": a son or a daughter, and we do not guess which
        return m if m in _ALIKE[w] and sure >= 0.8 else w
    if m == w:
        return w
    if w == "relative" and m in _RELATED and _NEPHEW.search(text):
        return w                                            # the language model takes a nephew for a grandchild
    if w in _RELATED and _tells_the_tie(reply, name):
        return w                                            # "main unki patni hu, babulal ji ki": they have said it in so many words
    if w in _RELATED:
        return m if m in _RELATED | {"other"} and sure >= 0.97 else "unclear" if sure >= 0.7 or m in ("other", "unclear") and sure >= 0.4 else w
    if w == "unclear":
        return m if m in _RELATED and sure >= 0.8 and not _TO_US_KIN.search(text) or m in ("other", "self") and sure >= 0.97 else "unclear"
    if w == "wrong":
        return m if m in _RELATED and sure >= 0.7 else w
    return "unclear" if sure >= 0.5 else w                  # one says "self" or "other" and the other does not


LATER = _any(r"(?:फ़ोन|कॉल|बात|phone|call|ba+t)\s*(?:\S+\s*){0,2}?(?:सोमवार|मंगलवार|बुधवार|गुरुवार|शुक्रवार|शनिवार|रविवार|इतवार|somwa+r|mangalwa+r|budhwa+r|guruwa+r|shukrawa+r|shaniwa+r|raviwa+r|itwa+r)", r"(?:सोमवार|मंगलवार|बुधवार|गुरुवार|शुक्रवार|शनिवार|रविवार|इतवार|somwa+r|mangalwa+r|budhwa+r|guruwa+r|shukrawa+r|shaniwa+r|raviwa+r|itwa+r)\s*(?:\S+\s*){0,3}?(?:फ़ोन|कॉल|बात\s*कर|phone|call|ba+t\s*kar)\S*", r"(?:call|ring|phone|try)(?: \w+){0,3}? (?:on )?(?:mon|tues|wednes|thurs|fri|satur|sun)day",
             r"(?:दोपहर|दुपहर|शाम|रात|dopahar|dupahar|sha+m|ra+t)\s*(?:\S+\s*){0,4}?(?:तब|tab)\s*(?:फ़ोन|कॉल|phone|call)?\s*(?:कर|लगा|kar|laga)\S*", r"(?:परसों|parso)\s*(?:(?:के|ke)\s*(?:बाद|ba+d)\s*)?(?:फ़ोन|कॉल|कर|phone|call|kar)\S*", r"(?:के\s*)?बाद\s*(?:फ़ोन|कॉल)\S*", r"(?:ke\s*)?ba+d\s*(?:phone|call)\w*", r"abhi\s*(?:time|samay)\s*nahi+n?", r"later", r"busy", r"not now", r"call (?:me )?(?:back|again|after|tomorrow|in the)", r"driving", r"at work", r"after (?:\d|six|five|seven|eight)\w*[\w: ]*", r"tomorrow", r"evening",
             r"बाद\s*में", r"अभी\s*(?:नहीं|काम|व्यस्त|टाइम)", r"फिर\s*(?:से\s*)?(?:फ़ोन|फोन|कॉल)\w*", r"शाम\s*(?:को|में|के)?", r"कल\s*(?:फ़ोन|फोन|कॉल|लगाना|करना|कीजिए|सुबह|शाम)", r"बजे\s*(?:के\s*बाद|फ़ोन|फोन|कॉल)?", r"काम\s*पर",
             r"baad\s*(?:me|mein)", r"abhi\s*(?:nahi+n?|kaam|busy)", r"sha+m\s*(?:ko)?", r"kal\s*(?:phone|call|subah|shaam|karna)", r"baje")
# "Evening" or "tomorrow" on their own can be about anything: "she beats me at cards every evening".
_TIME_ONLY = re.compile(LATER.pattern.split("(?:", 1)[0] + "(?:" + plain(r"evening|tomorrow|शाम\s*(?:को|में|के)?|sha+m\s*(?:ko)?|बजे|baje") + rf")(?![{_L}])", re.I)
CALLS = _any(r"call\w*", r"phon\w*", r"ring", r"फ़ोन\w*", r"कॉल\w*", r"लगाना", r"कर(?:ना|िए|ो|िएगा|ें)", r"कीजिए\w*", r"बात", r"kar(?:na|iye|o|en)", r"kijiye\w*", r"baat", r"try", r"free")
_NUM = {"एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5, "छह": 6, "छः": 6, "छे": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12,
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
        "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10}


_PART = r"(?:सुबह|शाम|रात|दोपहर|subah|sha+m|ra+t|dopahar)"
_HAPPENED = _any(r"(?:(?:yesterday|last|this)(?: (?:morning|evening|afternoon|night|week|month|sunday))? )?(?:i |we |he |she |they )?(?:have |had |has )?(?:just )?(?:spoke|spoken|talked|chatted|met|saw|seen|rang|phoned|called)(?: (?:to|with|me|us|her|him|them|on|by|over|the|phone|my|mother|father|only|just|and|at|in|here|home)){0,7}(?: (?:yesterday|last|this)(?: (?:morning|evening|afternoon|night|week|month|sunday))?)?", r"yesterday(?: (?:morning|evening|afternoon|night))?", r"last (?:evening|night|week)",
                 rf"(?:(?:कल|आज|अभी|परसों|kal|a+j|abhi|parso)\s*)?(?:{_PART}\s*)?(?:(?:को|ही|भी|तो|के|ko|hi|bhi|to|ke)\s*)*(?:(?:\d+|\S+)\s*(?:बजे|baje)\s*)?(?:\S+\s+){{0,3}}?(?:बात\s*(?:हुई|हुआ|की\s*(?:थी|है))|ba+t\s*(?:hui|hua|ki\s*(?:thi|hai))|(?:फ़ोन|कॉल|phone|call)\s*(?:आया|किया|a+ya|kiya)|मिल[ेीा]\s*(?:थे|थी|था|थीं)|mil[eia]\s*(?:the|thi|tha|thin)|देखा|dekha)(?:\s*(?:था|थी|है|tha|thi|hai))?")
_ON_THE_ROAD = _any(r"(?:i(?:'m| am) )(?:\w+ )?(?:driving|riding|on (?:a |the |my )?(?:motor ?bike|bike|scooter|scooty|motorcycle|cycle))", r"^\W*(?:driving|riding)(?: (?:now|right now))?\W*$", r"(?:बाइक|गाड़ी|स्कूटर|मोटरसाइकिल)\s*(?:पर|पे|चला\s*रह[ाी])\s*(?:हूँ|हूं)", r"(?:bike|ga+di|scooter|motorcycle)\s*(?:par|pe|chala\s*rah[ai]+)\s*(?:hu+n?|hoo?n)")


def on_the_road(reply: str) -> bool:
    """Somebody who is driving should not be talking to us."""
    return bool(_ON_THE_ROAD.search(plain(reply)))


_NOT_LATER = _any(r"फिर\s*(?:से\s*)?(?:फ़ोन|कॉल)(?=\s*[?!])", r"phir\s*(?:se\s*)?(?:phone|call)(?=\s*[?!])", r"(?:फिर\s*(?:से\s*)?|दोबारा\s*|बार-बार\s*)(?:फ़ोन|कॉल)\s*(?:आ|कर\s*(?:दिय|रह))\S*(?:\s*(?:गया|गई|है|हो))?", r"(?:phir\s*(?:se\s*)?|dobara\s*|ba+r\s*ba+r\s*)(?:phone|call)\s*(?:aa?|kar\s*(?:diy|rah))\w*(?:\s*(?:gaya|gayi|hai|ho))?", r"नाम\S*\s*(?:\S+\s*)?बाद\s*में", r"na+m\S*\s*(?:\w+\s*)?ba+d\s*me+i?n?", r"names? (?:comes? |can come )?later", r"calling (?:me |us )?again and again|(?:keep|keeps|stop) calling")      # "Again you ring!" and "names later, first tell me" ask for no other time


# "We went there three times" names no hour. "He left at 7 in the morning" names one that is over.
_SO_MANY = re.compile(plain(rf"(?<![{_L}])(?:\d+|एक|दो|तीन|चार|पाँच|छह|सात|आठ|दस|one|two|three|four|five|six|ten|ek|do|teen|char|paanch|das)\s*(?:बार|दिन|साल|महीन\S*|लोग\S*|बच्च\S*|times?|days?|years?|months?|people|children|ba+r|din|sa+l|mahin\w*|log\w*|bachch\w*)(?![{_L}])"), re.I)
_IT_WAS_AT = _any(r"(?:left|went|gone|came|woke(?: up)?|got up|reached|returned|started|ate|had|goes|gets up|sleeps|slept|sat)(?: \w+){0,5}? at (?:\d{1,2}(?::\d\d)?|\w+)(?: ?(?:am|pm|o'?clock))?(?: in the (?:morning|evening|afternoon)| at night)?")


def only_busy(reply: str) -> bool:
    """"He is fine, he is at the temple. I am mad busy today." They have told us how he is, and have not asked for another time."""
    return not LATER.search(_any(r"busy", r"at work", r"काम\s*पर").sub(" ", _IT_WAS_AT.sub(" ", _NOT_LATER.sub(" ", _HAPPENED.sub(" ", plain(reply)))))) and not CALLS.search(plain(reply))


_HOME_AGAIN = _any(r"(?:शाम|दोपहर|रात|सुबह|कल|परसों|\S*वार|\d+\s*बजे)\s*(?:को\s*|तक\s*|में\s*|के\s*बाद\s*|ही\s*){0,3}(?:वापस\s*|घर\s*){0,2}(?:आएँगे|आएंगे|आएगा|आएगी|आएँगी|आएंगी|आ\s*जा\S+|लौट\S*|आत[ेीा]\s*(?:हैं|है))", r"(?:sha+m|dopahar|ra+t|subah|kal|parso|\w+wa+r|\d+\s*baje)\s*(?:ko\s*|tak\s*|me+i?n?\s*|ke\s*ba+d\s*|hi\s*){0,3}(?:wapas\s*|ghar\s*){0,2}(?:a+y?en?g[aei]|a+y?eg[ai]|aa?\s*ja\w+|laut\w*|a+t[eia]\s*hai+n?)",
                   r"(?:she|he|they)(?:'ll| will)? (?:be |come |comes |is |return\w* )?(?:back |home )*(?:by|at|in|around|after|before|only in)(?: the)? (?:evening|night|noon|afternoon|morning|tomorrow|\w+day|\d+)")
_CALL_THEN = _any(r"(?:फ़ोन|कॉल)\s*(?:कर|लगा|घुमा)\S*", r"(?:phone|call)\s*(?:kar|laga|ghuma)\w*", r"(?:बात\s*)?कर\s*(?:लेना|लीजिए|लीजिएगा|लो)", r"(?:ba+t\s*)?kar\s*(?:lena|lijiye\w*|lo)", r"(?:तब|तभी|tab|tabhi)\s*(?:\S+\s*)?(?:कर|kar)\S*", r"(?:call|ring|phone|try)(?: (?:then|him|her|me|us|again|back|after|in|at))+", r"please call")
_WEEKDAYS = [_any(*w.split()) for w in ("monday somwa+r सोमवार", "tuesday mangal(?:wa+r)? मंगल(?:वार)?", "wednesday budh(?:wa+r)? बुध(?:वार)?", "thursday guru(?:wa+r)? गुरुवार|गुरूवार|बृहस्पतिवार", "friday shukra?(?:wa+r)? शुक्रवार", "saturday shani(?:wa+r)?|sanichar शनिवार|शनिचर", "sunday ravi(?:wa+r)|itwa+r रविवार|इतवार")]
_IN_HOURS = re.compile(plain(r"(?<!\S)(\d{1,2}|[^\s\d]+)\s*(?:hours?|घंट[ेा]|ghant[ea])\s*(?:बाद|में|later|ba+d|me+i?n?)|(?:after|in)\s+(\d{1,2}|[a-z]+)\s+hours?"), re.I)
_HOURS = re.compile(plain(r"(?<!\S)(?:in\s+|after\s+)?(?:\d{1,2}|[^\s\d]+)\s*(?:hours?|minutes?|mins?|घंट[ेा]|मिनट|ghant[ea]|minat)(?:\s*(?:बाद|में|later|ba+d|me+i?n?))?"), re.I)


def callback(reply: str, now: datetime) -> datetime | None:
    """The time they asked for, or None if they did not ask to be called later."""
    reply = _IT_WAS_AT.sub(" ", _NOT_LATER.sub(" ", _HAPPENED.sub(" ", plain(reply))))                # "I spoke to him on the phone yesterday evening" asks for nothing
    if not _CALL_THEN.search(reply):
        reply = _HOME_AGAIN.sub(" ", reply)                 # "He is in the field, he will be back in the evening" is about him, and asks for nothing
    if _COME_THEN.search(reply) and not CALLS.search(re.sub(plain(r"आ\s*कर|a+\s*kar"), " ", reply)):
        return None                                         # "Come tomorrow morning, she will be at home" is a visit
    if not LATER.search(reply) or not LATER.search(_TIME_ONLY.sub(" ", reply)) and not CALLS.search(reply) and len(reply.split()) > 4:
        return None
    text = _SO_MANY.sub(" ", reply.translate(str.maketrans("०१२३४५६७८९", "0123456789")).lower())
    week = next((i for i, p in enumerate(_WEEKDAYS) if p.search(text)), None)
    if week is None and (m := _IN_HOURS.search(text)) and (n := int(w) if (w := m[1] or m[2]).isdigit() else _NUM.get(w)) and CALLS.search(text):
        at = now + timedelta(hours=n)
        return at.replace(second=0, microsecond=0) if 8 <= at.hour < 20 and at.date() == now.date() else (now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    text = _HOURS.sub(" ", text)                             # "The wedding party comes in 2 hours! Can you call Monday evening?"
    after = ((week - now.weekday()) % 7 or 7) if week is not None else 3 if re.search(r"(?:परसों|parso)\s*(?:के|ke)\s*(?:बाद|ba+d)", text) else 2 if re.search(r"परसों|parso", text) else 1 if re.search(r"tomorrow|कल|\bkal\b", text) else 0
    day = now + timedelta(days=after)
    m = re.search(r"(\d{1,2})(?::(\d\d))?", text)
    hour, minute = (int(m[1]), int(m[2] or 0)) if m else (next((n for w, n in _NUM.items() if re.search(rf"(?<!\S){w}(?!\S)", text)), None), 0)
    if hour is None or hour > 23:
        hour = 9 if re.search(r"morning|सुबह|subah", text) else 14 if re.search(r"afternoon|noon|दोपहर|दुपहर|do?u?pa?har", text) else 18
    elif hour <= 7 or (hour < 12 and re.search(r"evening|शाम|रात|sha+m|raat|pm|p\.m", text)):
        hour += 12
    at = day.replace(hour=min(hour, 20), minute=minute, second=0, microsecond=0)
    return at if at > now else at + timedelta(days=1)


_MONTHS = [("jan", "जनवरी"), ("feb", "फरवरी"), ("mar", "मार्च"), ("apr", "अप्रैल"), ("may", "मई"), ("jun", "जून"), ("jul", "जुलाई"), ("aug", "अगस्त"), ("sep", "सितंबर"),
           ("oct", "अक्टूबर|अक्तूबर"), ("nov", "नवंबर"), ("dec", "दिसंबर")]


def digits(text: str) -> str:
    return text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))


_COUNT = {**{w: n for w, n in _NUM.items() if w != "do"}, "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14, "पंद्रह": 15, "पन्द्रह": 15, "सोलह": 16, "सत्रह": 17, "अठारह": 18, "उन्नीस": 19, "बीस": 20, "पच्चीस": 25, "तीस": 30,
          "gyarah": 11, "barah": 12, "pandrah": 15, "bees": 20, "pachees": 25, "tees": 30, "fifteen": 15, "twenty": 20, "डेढ़": 1.5, "ढाई": 2.5, "dedh": 1.5, "dhai": 2.5, "a": 1, "an": 1, "couple of": 2}
_COUNT = {plain(w): n for w, n in _COUNT.items()}
_N = r"(\d{1,2}|" + "|".join(sorted(map(re.escape, _COUNT), key=len, reverse=True)) + r"|do)"
_YEARS, _MONTHS_W, _WEEKS = plain(r"(?:years?|साल|वर्ष|बरस|saal|sal|baras)"), plain(r"(?:months?|महीने|महीना|माह|mahine|mahina)"), plain(r"(?:days?|weeks?|दिन|हफ़्ते|हफ़्ता|din|hafte|hafta)")
_AGO = plain(r"(?:\s+(?:ago|back|before|पहले|पहिले|पूर्व|हो\s*ग\S*|हुए|हो\s*चुक\S*|pehle|pahle|ho\s*ga\w*|hue))")
_LAST, _THIS = plain(r"(?:last|पिछले|पिछला|गत|pichh?l[ea])"), plain(r"(?:this|इस|इसी|is|isi)")


_TO_30 = {plain(w): n for n, ws in enumerate(("एक ek one", "दो two", "तीन teen three", "चार char chaar four", "पाँच पांच paanch panch five", "छह छः chhe chhah six", "सात saat seven", "आठ aath eight", "नौ nau nine", "दस das ten", "ग्यारह gyarah eleven", "बारह barah twelve", "तेरह terah thirteen", "चौदह chaudah fourteen",
          "पंद्रह पन्द्रह pandrah fifteen", "सोलह solah sixteen", "सत्रह satrah seventeen", "अठारह अट्ठारह atharah eighteen", "उन्नीस unnis unnees nineteen", "बीस bees bis twenty", "इक्कीस ikkis ikkees", "बाईस baais bais", "तेईस teis tees taees", "चौबीस chaubis chaubees", "पच्चीस pachchis pachis pachees", "छब्बीस chhabbis chhabbees"), 1) for w in ws.split()}
_TO_30 |= {f"twenty{x}{w}": 20 + n for n, w in enumerate("one two three four five six".split(), 1) for x in ("-", " ")}
_SPOKEN_YEAR = re.compile(plain(rf"(?<![{_L}])(?:(?:दो|do)\s*(?:हज़ार|haza+r)|two thousand(?: and)?)\s+(?:सन\s*)?(" + "|".join(sorted(map(re.escape, _TO_30), key=len, reverse=True)) + rf")(?![{_L}])|(?<![{_L}])twenty (" + "|".join(w for w in sorted(_TO_30, key=len, reverse=True) if w.isascii() and re.match("(?:elev|twel|thirt|fourt|fift|sixt|sevent|eight|ninet|twent)", w)) + rf")(?![{_L}])"), re.I)      # दो हज़ार तेईस, twenty twenty-three


def when(reply: str, today: date) -> tuple[int | None, int | None]:
    """Year and month of an event in the past, only as far as the reply gives them. "Many years ago" gives nothing."""
    text = _SPOKEN_YEAR.sub(lambda m: f" {2000 + _TO_30[(m[1] or m[2]).lower()]} ", digits(plain(reply))).lower()
    month = next((i + 1 for i, (en, hi) in enumerate(_MONTHS) if re.search(rf"\b{en}(?:[a-z]*)\b" if en not in ("may", "mar") else rf"\b(?:{en}|march)\b" if en == "mar" else r"\b(?:in|last|this) may\b|^\W*may\b", text) or re.search(plain(hi), text)), None)
    y = re.search(r"(?<!\d)(?:19|20)\d\d(?!\d)", text)
    if y:
        year = int(y[0])
        return (year if year <= today.year else None), month

    def back(unit):
        m = re.search(rf"(?<![{_L}\d]){_N}\s+{unit}{_AGO}", text)
        return None if not m else float(m[1]) if m[1].isdigit() else 2 if m[1] == "do" else _COUNT[m[1]]
    if (n := back(_YEARS)) is not None:
        return (today.year - int(n) if n == int(n) else None), month                    # "one and a half years ago" can be either of two years
    if re.search(rf"(?<![{_L}]){_LAST}\s+{_YEARS}", text):
        return today.year - 1, month
    if re.search(rf"(?<![{_L}]){_THIS}\s+{_YEARS}", text):
        return today.year, month
    if (n := back(_MONTHS_W)) is not None or re.search(rf"(?<![{_L}]){_LAST}\s+{_MONTHS_W}", text):
        b = today.year * 12 + today.month - 1 - int(n or 1)
        return b // 12, b % 12 + 1
    if (n := back(_WEEKS)) is not None and n <= 6 or re.search(r"yesterday|(?<!\S)परसों|" + rf"(?<![{_L}]){_LAST}\s+{plain('(?:week|हफ़्ते|hafte)')}", text):
        return (today.year, today.month) if today.day > 8 else (None, None)
    return None, month                                   # "November" alone: we may not add the year ourselves


_ENGLISH = set("i am she he is her his the this that you are who what why has was did does not speaking and with my me of your it for in on at we they so but no yes have had will can very much just good".split())
_HINGLISH = set("hai hain hoon hun hu main mai ka ki ke ko nahi nahin haan han ji unka unki wo woh vo aap kya kaun bol raha rahi rahe tha thi gaya gayi mera meri ghar par se bolo beta bhai kar karo abhi amma dadi gayin theek zinda pehle din saal sal bola bol na kal isi aur naam pati patni nahi gaye hue hua hui kab kahan kaha kyu kyun kis kisi koi kuch jab tab bhi ho hoga hogi wala wale wali mar khatam chawal acha accha bilkul sahi bahut haa yaar unko usko mujhe humko chal raha jao lo do bas ek".split())
_IN_BOTH = set("are me the is to so in us do he on hi".split())      # "are 12 din pehle, isi december me": these are Hindi here


def language(reply: str, now: str = "") -> str:
    """"hi" or "en". One borrowed word does not change the language of a call: "Oh ho, old neighbour she was" is English."""
    latin, hindi = re.findall(r"[a-z]+", reply.lower()), len(re.findall(r"[\u0900-\u097F]+", reply))
    latin = re.findall(r"[a-z]+", plain(reply).lower())
    h = hindi + sum(w in _HINGLISH for w in latin)
    e = sum(w in _ENGLISH and not (h >= 2 and w in _IN_BOTH) for w in latin)
    if h > e or hindi and hindi >= len(latin) / 2:
        return "hi"
    return "en" if e >= 2 and e > h else now


# ---- small things call.py asks ----
_ELDERS = r"(?:mumm?y|mom|mother|ma+|papa|dad(?:dy)?|father|didi|bhaiya|cha+ch[ai]|da+d[ai]|na+n[ai]|मम्मी|माँ|पापा|पिताजी|दीदी|भैया|चाच[ाी]|दाद[ाी]|नान[ाी])"
FETCHES = _any(r"(?:shall|should|can|will) i (?:call|get|bring|fetch) (?:my )?" + _ELDERS, r"i(?:'ll| will) (?:call|get|bring|fetch) (?:my )?" + _ELDERS, _ELDERS + r"\s*को\s*(?:बुला|फ़ोन\s*(?:दूँ|देत))\S*", _ELDERS + r"\s*ko\s*(?:bula|phone\s*(?:du|de))\w*")
HANGS_UP = _any(r"(?:hang|hanging) up", r"i(?:'m| am| will|'ll) (?:cut|cutting|end|ending)(?: (?:the|this) (?:call|phone))?(?=\s*(?:[.,!]|$))", r"(?:फ़ोन|कॉल)\s*काट\S*", r"(?:phone|call)\s*ka+t\w*", r"(?:good\s?)?bye(?: bye)?", r"phone\s*rakh\w*", r"rakht[ia]\s*h\w+", r"फ़ोन\s*रख\S*", r"रखत[ीा]\s*हूँ", r"रखो\s*फ़ोन", r"बात\s*ख़त्म", r"ख़त्म\s*कर\S*")


_ANOTHER_ONE = _any(r"another|other|different|which|same name|wrong|two", r"दूसर\S*|दुसर\S*|और\s*कोई|कौन\s*(?:सी|सा|से)|नाम|ग़?लत|दो", r"dusr\w*|doosr\w*|aur\s*koi|kaun\s*s[aei]|na+m|galat|do")


def may_mean_another(reply: str, name: str, name_hi: str = "") -> bool:
    """They say a name, or speak of two people. "She is in the hospital" does neither."""
    text = plain(reply)
    return bool(_ANOTHER_ONE.search(text)) or any(n and plain(n.split()[0]) in text for n in (name, name_hi))


_NOT_ME = _any(r"i am not", r"i'm not", r"(?:मैं|हम)\s*(?:तो\s*)?(?:\S+\s*){0,3}?नहीं\s*(?:हूँ|हूं|हैं)", r"मैं\s*(?:तो\s*)?(?:पड़ोसी|पडोसी|पड़ोसी)", r"(?:mai|main|hum)\s*(?:to\s*)?(?:\w+\s*){0,3}?nahi+n?\s*h(?:u+n?|oon|ai)?")


def who_i_am_not(reply: str) -> bool:
    """"arre nahi nahi, main Nathu nahi hu! main padosi Raju hu" is about who holds the phone, not about another Nathu."""
    return bool(_NOT_ME.search(plain(reply)))


TIE_WORD = _any(r"wife", r"widow", r"son", r"daughter", r"child", r"of", r"पत्नी", r"बीवी", r"घरवाली", r"विधवा", r"बेट\S*", r"लड़क\S*", r"लड़क\S*", r"पुत्र\S*", r"क[ीेा]", r"patni", r"biwi", r"bivi", r"gharwali", r"bet[aei]\w*", r"ladk\w*", r"k[iea]")
OFFICER_COMES = _any(r"officers?|someone|somebody|anybody|anyone|police", r"अफ़सर|अधिकारी|साहब|पुलिस|कोई|लोग", r"afsar|adhika+ri|sa+hab|police|koi|log")
_PASSES = _any(r"(?<!i )(?<!we )(?<!i can )(?:talk|speak) to (?:her|him)(?: yourself| directly)?", r"(?:here|i am|i'm) (?:she|he|giving|passing)[\w ]{0,12}(?:is|phone|it)", r"(?:लो|लीजिए|ये\s*लो)\s*(?:\S+\s*){0,3}?(?:बात|फ़ोन)\S*", r"(?:दे|देता|देती|पकड़ा)\s*(?:रह\S*\s*)?(?:हूँ|हूं)\s*(?:फ़ोन)?", r"(?:उन्हीं|उनसे|उन्ही)\s*(?:से\s*)?(?:\S+\s*)?बात\s*कर\s*(?:लो|लीजिए)", r"(?:lo|lijiye)\s*(?:\w+\s*){0,3}?(?:ba+t|phone)\w*", r"(?:unhi|unse)\s*(?:se\s*)?(?:hi\s*)?ba+t\s*kar?\s*(?:lo|lijiye)", r"(?:de|deta|deti)\s*(?:rah\w*\s*)?hu+n?\s*phone|phone\s*(?:de|deta|deti)\s*(?:rah\w*\s*)?hu+n?")


def passes_the_phone(reply: str) -> bool:
    """"Here, talk to her yourself." They do not wait to be asked whether she can come to the phone."""
    text = plain(reply)
    return bool(_PASSES.search(text)) and not (_CANNOT_TALK.search(text) or DIED.search(text) or GENTLE.search(text))


def says_she(reply: str) -> bool:
    """"She is in the village": the pensioner does not say that of herself."""
    return bool(_SHE.search(plain(reply)))


def says_self(reply: str, name: str, name_hi: str = "") -> bool:
    """"मैं ही तो हूँ फ़ोन पे! कमला!", "I AM Kamla Devi": the pensioner is speaking."""
    text = plain(reply)
    first = "|".join(re.escape(plain(n.split()[0])) for n in (name, name_hi) if n)
    if re.search(rf"(?i)\b(?:not|nahi+n?|नहीं)\b[^.!?।]{{0,20}}(?:{first})|(?:{first})[^.!?।]{{0,12}}(?:नहीं|nahi)|(?:{first})(?:'s| के| की| का| ke| ki| ka)\s", text):
        return False
    if re.search(rf"(?i)you(?:'re| are) (?:speaking|talking) (?:to|with) (?:shri |shrimati |smt\.? |mr\.? |mrs\.? )?(?:{first})(?![{_L}])(?!(?: \w+)?'s)|i am (?:he|she)\W+(?:{first})(?![{_L}])(?!'s)|(?<![{_L}])(?:{first})(?: \w+)?,? (?:himself|herself|in person)(?![{_L}])", text):
        return True
    if (broken := re.sub(r"(?:\.\s*){2,}|…", " ", text)) != text and any(re.search(rf"(?i)(?<![{_L}])(?:मैं|main|mai|हम|i am)\s+(?:ही\s+|hi\s+)?(?:([{_L}]{{2,}})\s+)?(?P<n>{first})(?![{_L}])(?!\s*(?:का|की|के|ka|ki|ke))", b) for b in [re.sub(r"\s+", " ", broken)] for m in [re.search(rf"(?i)(?<![{_L}])(?:मैं|main|mai|हम|i am)\s+(?:ही\s+|hi\s+)?([{_L}]{{2,}})\s+({first})(?![{_L}])", b)] if not m or m[2].lower().startswith(m[1].lower())):
        return True                                         # "मैं... शिव... शिवचरण": somebody to whom speaking comes hard
    me = plain(r"(?:मैं|main|mai|me|i am|i'm|i myself am|this is|हम|हमई|हमहीं|हमही|हमहि|humhi)")
    if re.search(rf"(?i)(?<![{_L}])(?:हम|मैं|main|mai|hum)\s+(?:ही\s+|hi\s+)?(?:बोल|bol)\s*(?:रह[ीेा]|rah[iea]+)\s*(?:हैं|हूँ|हूं|hai+n?|hu+n?|hoo?n)?\s*[,.।]?\s*(?:{first})(?![{_L}])(?!\s*(?:का|की|के|ka|ki|ke|से|se|को|ko))", text):
        return True                                         # "हम बोल रहे हैं, सावित्री। पोते ने फ़ोन पकड़ा दिया है"
    if re.search(plain(r"(?:हमई|हमहीं|हमही|हमहि|humhi)\s*(?:तो\s*|त\s*|to\s*)?(?:बोल|बात|bol|baat)|(?:खुद|ख़ुद|khud)\s*(?:ही\s*|hi\s*)?(?:हूँ|हूं|hu+n?|hoon)|(?:जियत|जीवित|ज़िंदा)\s*(?:हैं|हई|बानी)\s*हम"), text, re.I):
        return True
    return bool(re.search(rf"(?i)(?<![{_L}]){me}(?:\s+(?:ही|तो|hi|to|खुद|khud|the same|आएं|आयं|आय|हईं|हई|हैं|हूँ))*\s+(?:{first})(?![{_L}])(?!\s*(?:का|की|के|ka|ki|ke|से|se|'s))", text)
                or re.search(plain(r"मैं\s*ही\s*(?:तो\s*)?(?:(?:फ़ोन|फ़ोन पर|फ़ोन पे)\s*)?(?:हूँ|बोल|बात)|मैं\s*तो\s*(?:\S+\s*)?ज़िंदा|मुझे\s*ही\s*मार|(?:तुझसे|तुमसे|आपसे)\s*(?:ही\s*)?बात\s*कर\s*रही\s*हूँ") + r"|\bmain?\s*hi\s*(?:to\s*)?(?:hu+n?|hoon|bol|baat)|\bmain\s*(?:baat|baa?t)\s*kar\s*rah[ia]\s*hu\w*\s*(?:tumse|aapse)|\bzinda\s*hi\s*hu", text, re.I)
                or re.search(rf"(?i)(?<![{_L}])(?:{first})(?:\s+[{_L}]+)?\s+(?:{_SPEAKS})", text) and not _words_who(re.sub(rf"(?i)(?:{first})", " ", text), "") in _RELATED
                or _LIVE_ME.search(text))


_SPEAKS = plain(r"(?:ही\s*)?(?:बोल|बात\s*कर)\s*रह[ाीे]\s*(?:हूँ|हूं|है|हैं)?|bol\s*rah[aie]+|baat\s*kar\s*rah[aie]+|speaking|here(?=\W*$)")
_LIVE_ME = _any(r"(?:zinda|jinda|jeevit)\s*(?:hi\s*)?(?:hu+n?|hoon)", r"(?:ज़िंदा|जीवित)\s*(?:ही\s*)?(?:हूँ|हूं)", r"i(?:'m| am) (?:still |very much |right here )?(?:alive|living)", r"(?:main|mai)\s*hi\s*(?:to\s*)?(?:phone|fone)\s*(?:pe|par)\s*(?:hu+n?|hoon)")


_ANOTHER = _any(r"(?:any)?other|another|different|some ?one else", r"दूसर[ीाे]|कोई\s*और|किसी\s*और|अलग", r"du+sr[iea]|koi\s*aur|kisi\s*aur|alag")
_THAT_ONE = _any(r"(?:वो|वह|उस|ये|यह|आप)\s*वाल[ाीे]", r"woh?\s*wal[aie]", r"that one")
# "You have marked the wrong person dead" is a complaint about the record, and no wrong number.
MARKED_WRONG = _any(r"(?:have |had )?(?:marked|wrote|written|put|declared|registered|recorded|entered|killed)(?: down)?(?: the| a)? wrong (?:person|man|woman|one|name)[\w ]*", r"(?:ग़लत|गलत)\s*(?:आदमी|औरत|व्यक्ति|इंसान)\s*(?:को|का)\s*[^.!?।,]*(?:मृत|मार|मरा|लिख|घोषित|चढ़ा)[^.!?।,]*", r"galat\s*(?:a+dmi|aurat|insa+n)\s*(?:ko|ka)\s*[^.!?,]*(?:mrit|ma+r|mara|likh|ghoshit)[^.!?,]*")
WRONG_NUMBER = _any(r"(?:ग़लत|गलत)\s*(?:लगा|लग|मिला|मिल)\s*(?:दिया|गया|रहे)\S*", r"galat\s*(?:laga|lag|mila|mil)\s*(?:diya|gaya|rahe)\w*", r"wrong (?:number|person|man|woman|house|family)", r"(?:रॉ[नं]ग|राँग|ग़लत)\s*(?:नंबर|आदमी|जगह|घर)", r"(?:rong|wrong|galat)\s*(?:number|a+dmi|jaga?h|ghar)")


_YOURS_IS_ANOTHER = _any(r"(?:आपक[ीाे]|तुम्हार[ीाे]|aapk[iae]|tumha+r[iae])\s*(?:वाल[ीाे]|wal[iae])\s*(?:\S+\s*){0,2}?(?:कोई\s*और|दूसर[ीाे]|अलग|koi\s*aur|du+sr[iae]|alag)", r"(?:yours|the one you (?:want|mean)) (?:is|must be) (?:someone|somebody|another|a different)[\w ]*", r"you (?:want|mean|need) (?:someone|somebody) else")


def namesake(reply: str, name: str, name_hi: str = "", relation_name: str = "", relation_name_hi: str = "") -> bool:
    """"You mean some other Kamla", "I am not that Hariram": the same name, but another person."""
    first = "|".join(re.escape(plain(n.split()[0])) for n in (name, name_hi) if n)
    tie = "|".join(re.escape(plain(n)) for n in (relation_name, relation_name_hi) if n) or "(?!)"
    if _YOURS_IS_ANOTHER.search(plain(reply)):
        return True                                         # "aapki wali koi aur hai"
    for p in re.split(r"[.!?।]+", plain(reply)):
        near = re.sub(rf"(?i)(?<![{_L}])(?:{first})(?![{_L}])", "\0", p)
        if "\0" in near and re.search(rf"(?:{_ANOTHER.pattern})(?:\s+[{_L}]+)?\s*\0|\0(?:\s+[{_L}]+)?\s+(?:{_ANOTHER.pattern})", near, re.I) and not SOMEONE_ELSE.search(p):
            return True
        if re.search(r"(?i)(?:galat|wrong|ग़लत|गलत)\s*\0", near) and not re.search(rf"(?i)(?<![{_L}])(?:no|not|नहीं|nahi+n?)(?![{_L}])", p):
            return True
        if re.search(rf"(?i)(?:{tie})\s*(?:जी\s*)?(?:वाल[ाीे]|wal[aie])\s+(?:\S+\s+){{0,3}}?(?:हम|मैं|hum|main)\s*(?:तो\s*|to\s*)?(?:नहीं|nahi+n?)(?![{_L}])", p):
            return True                                     # "Bhola Ram's Nathu Ram, that is not us"
        if re.search(rf"(?i)(?:{tie})\s*(?:जी\s*)?(?:के|का|की|ke|ka|ki)\s*(?:बेटे\s*|bete\s*)?(?:तो\s*|to\s*)?(?:नहीं|नही|nahi+n?)(?![{_L}])", p) or re.search(rf"(?i)not (?:the )?(?:son|wife|husband) of (?:{tie})", p):
            return True
        if re.search(rf"(?i)(?:{_THAT_ONE.pattern})", p) and "\0" in near and NO.search(p) or re.search(rf"(?i)(?:{tie})\s*(?:जी\s*)?(?:वाल[ाीे]|wal[aie]|की\s*पत्नी|के\s*बेटे|ki\s*patni|ke\s*bete)(?:\s+[{_L}]+)?\s*(?:{NO.pattern})", p):
            return True
    return False


def sure_self(reply: str) -> bool:
    """"Yes, myself. I am eighty-eight." answers "am I speaking to her herself?", and "yes, her son" does not."""
    parts = pieces(plain(reply))
    return bool(parts) and (_says_yes(parts[0]) and _words_who(". ".join(parts[1:]) or "", "") in ("unclear", "self") or bool(SELF.search(plain(reply))) and YES.match(plain(reply)) is not None and _words_who(plain(reply), "") not in _RELATED)


def i_am_dead(reply: str) -> bool:
    """"I am dead, your office killed me": a living pensioner says this about our record."""
    return bool(_I_AM_DEAD.search(plain(reply)) or _DEAD_MAN_TALKING.search(plain(reply)))


_DEAD_MAN_TALKING = _any(r"(?:मार\s*(?:दिया|डाला)|मरा\s*हुआ|मरी\s*हुई|मुर्दा|भूत)[^?]{0,30}?बोल\s*रह[ाीे]\s*(?:हूँ|हूं|है|हैं)", r"(?:ma+r\s*(?:diya|dala)|mar[ai]\s*hu[ai]|murda|bhoot)[^?]{0,30}?bol\s*rah[aie]\s*(?:hu+n?|hai+n?|h)", r"(?:dead|late) (?:man|woman|person|lady) (?:is )?(?:speaking|talking|calling)", r"(?:speaking|talking) from (?:heaven|the grave|the other side)")
_I_AM_DEAD = _any(r"(?:i am|i'm) (?:the )?(?:dead|deceased|\w+ (?:dead|deceased))(?! (?:tired|sure|serious|set|against|broke))", r"i (?:have )?(?:died|passed away)(?! (?:laughing|of))", r"(?:marked|declared|killed|made) me (?:as )?(?:dead)?", r"मैं\s*(?:तो\s*)?(?:\S+\s*){0,2}?(?:मर\s*(?:गई|गया|गयी|चुक\S*)|मृत)(?:\s*(?:हूँ|हूं))?", r"मुझे\s*(?:तो\s*)?(?:\S+\s*)?(?:मरा|मृत|मार)\s*(?:\S+\s*)?(?:लिख|दिख|बता|दि)\S*", r"main?\s*(?:to\s*)?(?:\w+\s*){0,2}?mar\s*(?:gay[ia]|gai|chuk\w*)(?:\s*hu+n?)?", r"mujhe\s*(?:to\s*)?(?:\w+\s*)?(?:mara|mrit|ma+r)\s*(?:\w+\s*)?(?:likh|dikh|bata|di)\w*")


def denies_name(reply: str, *names: str) -> bool:
    """"Not Ram Prasad, my husband is Shyam Lal"."""
    first = "|".join(re.escape(plain(n.split()[0])) for n in names if n)
    return bool(first and re.search(rf"(?i)(?<![{_L}])(?:not|no|नहीं|nahi+n?)\s+(?:{first})|(?:{first})(?:\s+[{_L}]+)?\s*(?:नहीं|नही|nahi+n?|is not|no)(?![{_L}])", plain(reply)))


# What people say around a name. One word that sounds like it, in the middle of anything else, is no answer: "bola to" is "I told you", not Bhola.
_ROUND_A_NAME = _any(r"my|the|his|her|he|she|it'?s?|is|was|late|shri|shree|sri|smt|mr|mrs|name'?s?|called|husband'?s?|father'?s?|yes|ok(?:ay)?|sir|madam|beta|beti|ji|jee|saa?hab|sahib|haa?n|naam|nam|mer[aei]|hama+r[aei]|unka|unke|pita\w*|pati|papa|baap|babu\w*|ka|ke|ki|hai+n?|tha|the|swargiya|write|likh\w*",
                     r"मेर[ाीे]|हमार[ाीे]|उनका|उनके|नाम|पिता\S*|पिताजी|पति|पापा|बाप|बाबू\S*|का|के|की|है|हैं|था|थे|श्री|स्व|स्वर्गीय|जी|हाँ|हां|बेटा|बेटी|साहब|लिख\S*")
_NAME_COMES = _any(r"name'?s?|father'?s?|husband'?s?|called|naam|nam|pita\w*|pati|papa|baap", r"नाम|पिता\S*|पति|पापा|बाप")


def gives_name(reply: str, name: str) -> tuple[bool, float]:
    """Have they answered "what is your husband's name?" with this name? Also how close the nearest words come to it."""
    from .names import similarity

    said, best = reply.split(), (0.0, 0, 0)
    for i in range(len(said)):
        for j in range(i + 1, min(i + 5, len(said) + 1)):
            best = max(best, (similarity(" ".join(said[i:j]), name), i - j, i))       # of equally good ones, the longest
    close, n, i = best[0], -best[1], best[2]
    if close < 0.85:
        return False, close
    if n > 1:
        return True, close
    part = next(p for p in re.split(r"(?<=[.,!?।])\s+", reply) if said[i] in p.split())
    beside = re.findall(rf"[{_L}]+", _ROUND_A_NAME.sub(" ", plain(part.replace(said[i], " ", 1))))
    return not beside and (len(said) <= 3 or bool(_NAME_COMES.search(plain(reply))) or i == 0), close


_NOT_KIN = _any(r"(?:i am|i'm|this is|we are) (?:\w+ ){0,3}?(?:neighbou?rs?|tenant|servant|maid|nurse|friend|doctor|shopkeeper|driver|sarpanch|landlord)", r"main?\s*(?:to\s*)?(?:\w+\s*){0,3}?(?:pad[ou]si|pada+usi|naukar|kira+yeda+r|dost|sarpanch|nurse|doctor|dukanda+r)", r"मैं\s*(?:तो\s*)?(?:\S+\s*){0,3}?(?:पड़ोसी|पड़ोसन|नौकर|किराएदार|दोस्त|सरपंच|नर्स|डॉक्टर|दुकानदार)",
                r"(?:i am|i'm|this is|its|it's) not (?:him|her|he|she)", r"main?\s*(?:to\s*)?(?:vo|wo|woh)\s*nahi+n?", r"मैं\s*(?:तो\s*)?(?:वो|वह)\s*नहीं")


def not_them(reply: str, *names: str) -> bool:
    """"I am not Nathu, I am the neighbour, I told you": said in the middle of answers given as if by the pensioner."""
    return bool(_NOT_KIN.search(plain(reply))) or denies_name(reply, *names)


_ONLY_OK = _any(r"(?:sab|सब)\s*(?:theek|thik|ठीक|badh?iya|बढ़िया)(?:\s*(?:hai+n?|है))?|(?:all|everything)(?: is|'s)? (?:well|fine|good|ok(?:ay)?)", r"theek\s*hai|thik\s*hai|ठीक\s*है|achh?a|अच्छा|o\.?k\.?(?:ay)?|haa?n|हाँ|ji|जी|bolo|bol(?:iye|o)|बोलो|बोलिए|yes|yeah|hello|हैलो|हेलो|ek\s*(?:sec\w*|min\w*)|एक\s*(?:मिनट|सेकंड)")


def without_ok(reply: str) -> str:
    """"haan... theek hai ji" to "who is speaking?" is "all right, go on". It does not say that he is well."""
    return " . ".join(p for p in re.split(r"[.,!?।()]+", reply) if re.search(rf"[{_L}]", _ONLY_OK.sub(" ", plain(p))))


_WERE_MINE = _any(r"(?:she|he) (?:was|used to be) my \w+", r"(?:i was|i used to be) (?:her|his) \w+", r"(?:मेर[ीेा]|हमार[ीेा])\s*(?:\S+\s*){1,2}?(?:थी|थीं|थे|था)", r"(?:mer[iea]|hama+r[iea])\s*(?:\w+\s*){1,2}?(?:thi+n?|the|tha)")


def speaks_of_the_past(reply: str) -> bool:
    """"She was my wife." Then "how is she these days?" would hurt."""
    return bool(_WERE_MINE.search(plain(reply)))


def says_who_else(reply: str) -> str:
    """"I am her daughter": said in the middle of answers given as if by the pensioner."""
    w = _words_who(plain(reply), "") if _I_AM_KIN.search(plain(reply)) else ""
    return w if w in _RELATED else ""


_I_AM_KIN = _any(r"(?:i am|i'm) (?:her|his|the|their)", r"मैं\s*(?:तो\s*)?(?:उनक[ीाे]\s*|इनक[ीाे]\s*)?\S+\s*(?:हूँ|हूं|बोल\S*)", r"main?\s*(?:to\s*)?(?:unk[iae]\s*)?\w+\s*(?:hu+n?|hoo?n|bol\w*)")


def i_am_fine(reply: str) -> bool:
    """"How is Kamla Devi?" "I am fine, child." Then it is her."""
    return bool(_FINE.search(plain(reply)))


_FINE = _any(r"(?:मैं|हम)\s*(?:तो\s*)?(?:बिल्कुल\s*|एकदम\s*)?(?:ठीक|अच्छी|अच्छा|बढ़िया|ज़िंदा|जीवित)\s*(?:हूँ|हैं|बानी)", r"(?:main|mai|hum)\s*(?:to\s*)?(?:bilkul\s*)?(?:theek|thik|acch?[iha]+|zinda)\s*(?:hu+n?|hoon|hain)", r"i am (?:fine|well|ok(?:ay)?|good|alive|living|right here)", r"i'm (?:fine|well|ok(?:ay)?|good|alive|living|right here)")
_NOBODY = _any(r"wrong number", r"ना\s*चिन्ह\S*", r"चिन्ह\S*\s*ना", r"नाम\s*(?:तो?\s*)?(?:हम\s*|मैंने\s*)?(?:ना|नहीं|नाहीं|कभी\s*नहीं)\s*सुन\S*", r"na+m\s*(?:to\s*)?(?:maine\s*|hum\w*\s*)?(?:kabhi\s*)?nahi+n?\s*sun\w*", r"(?:never|not) heard (?:of |that |the |this )?(?:her|him|name|of \w+)", r"no such (?:person|number|name|one|woman|man)\w*", r"(?:no one|nobody) (?:by|of|called|named|with|here is) \w+", r"don'?t know (?:any|her|him|this|that|them)\b[\w ]*", r"never heard of", r"never met (?:the|her|him)[\w ]*",
               r"रॉ[नं]ग\s*नंबर", r"राँग\s*नंबर", r"ग़?लत\s*नंबर", r"(?:यहाँ|इधर)\s*(?:इस\s*नाम\s*(?:का|की)?\s*)?(?:कोई|ऐसा)\s*(?:\S+\s*){0,3}?नहीं\s*(?:रहत\S*|है|हैं)", r"(?:rong|wrong|galat)\s*number", r"yaha+n?\s*(?:is naam ka\s*)?koi\s*(?:\w+\s*){0,3}?nahi+n?\s*(?:rehta|rehti|hai)")
_THING = _any(r"दिक्कत", r"परेशानी", r"समस्या", r"दिक़्क़त", r"dikkat", r"pareshani", r"problem", r"trouble", r"घर\s*(?:पर|में)\s*(?:अभी\s*)?कोई", r"अभी\s*और\s*कोई", r"to look after", r"else")


def knows_nobody(reply: str) -> bool:
    """A wrong number, or somebody who does not know the pensioner at all. "यहाँ कोई दिक्कत नहीं है" is neither."""
    text = plain(reply)
    return bool(_NOBODY.search(text)) and not _THING.search(text)


_WIFE_OF = re.compile(plain(r"((?:[^\s,.!?।]+\s+){1,3}?)(?:जी\s*)?(?:की|के)\s*(?:पत्नी|घरवाली|बीवी|पति|बेटी|बेटे)|(?:पति|पिता)\s*(?:का\s*नाम\s*)?((?:[^\s,.!?।]+\s*){1,3}?)(?:\s*(?:जी|है|हैं|भी|थे|था)|[,.!?।]|$)") + r"|(?:wife|husband|widow|daughter|son) of ((?:[a-z]+\s?){1,3})|(?:husband|father)(?:'s name)? (?:is|was) ((?:[a-z]+\s?){1,2})|(?<![a-z])[wsdc]/o\.?\s+(?:shri\s+|sh\.?\s+)?((?:[a-z]+\s?){1,2})|((?:[a-z]+\s+){1,2})(?:ji\s*)?(?:ki|ke)\s*(?:patni|gharwali|biwi|pati|beti)|((?:[a-z]+\s+){1,2})(?:ji\s*)?ke\s*bete\s*h(?:ai+n?|e)(?![a-z])", re.I)
_NOT_NAMES = _any(r"to|hama+re|huma+re|pita(?:ji)?|papa|baba|bapu", r"उन\S*", r"उस\S*", r"मेर\S*", r"इन\S*", r"कमला|देवी", r"जी", r"साहब", r"हाँ", r"वो", r"unk\w+", r"mer\w+", r"haan", r"ji", r"the", r"a", r"my", r"our", r"dead", r"alive", r"not", r"also", r"gone", r"late", r"नहीं", r"भी", r"तो", r"ही", r"और", r"माँ", r"चाची", r"भाई", r"का", r"की", r"के", r"रहे", r"थे", r"है", r"हैं", r"ka", r"woh?", r"bhai", r"yes", r"no", r"she", r"he")


_DAD = r"(?:मेरे|हमारे|mere|hama+re|my)\s+(?:पिताजी|पिता|पापा|बाबूजी|बाप|pita(?:ji)?|papa|babuji|ba+p|father|dad)(?:\s*जी|\s*ji)?"
_SURNAME = r"(?:दास|सिंह|लाल|राम|प्रसाद|कुमार|यादव|शर्मा|वर्मा|das|singh|lal|ram|prasad|kumar|yadav|sharma|verma)"
_MY_FATHER = [re.compile(plain(p), re.I) for p in (rf"(?<![{_L}])(?<!उनके )(?<!उसके )(?<!unke )(?<!uske )(?<!his )(?<!her )(?:पिताजी|पिता|पापा|बाबूजी|बाप|pita(?:ji)?|papa|babuji|ba+p|father|dad)(?:\s*जी|\s*ji)?(?:'s)?\s+(?:(?:का|ka)\s+)?(?:नाम|na+m|name)\s+(?:(?:तो|to|is|was)\s+)*([^\s,.!?।]+(?:\s+{_SURNAME})?)", rf"{_DAD}(?:'s)?\s+(?:(?:का|ka)\s+)?(?:नाम|na+m|name)\s+(?:(?:तो|to|is|was)\s+)*([^\s,.!?।]+(?:\s+{_SURNAME})?)", rf"{_DAD}\s+(?:(?:तो|to|is|was)\s+)*([^\s,.!?।]+\s+{_SURNAME})(?![{_L}])")]


def other_husband(reply: str, relation_name: str, relation: str, speaker: str = "") -> bool:
    """They name a husband or father who is not the one in the register, so they mean another person."""
    from .names import similarity

    if not relation_name:
        return False
    if m := next((m for p in _MY_FATHER if (m := p.search(plain(reply)))), None):       # her son says "my father's name was Shivlal", or a man says it of himself
        mine = speaker in ("son", "daughter", "child") and relation == "husband" or speaker in ("", "self", "not stated") and relation == "father"
        if mine and max(similarity(m[1], relation_name), similarity(m[1].split()[0], relation_name.split()[0])) < 0.75:
            return True
    for m in _WIFE_OF.finditer(plain(reply)):
        said = [w for w in re.split(r"\s+", next((g for g in m.groups() if g), "").strip()) if w and not _NOT_NAMES.fullmatch(w)]
        if re.match(plain(r"पिता|पति|father|husband"), m[0], re.I) and not re.search(plain(r"नाम|name|") + _SURNAME, m[0], re.I):
            continue                                        # "my father is ill" does not name him
        if said and max(similarity(" ".join(said[i:]), relation_name) for i in range(len(said))) < 0.6 and max(similarity(w, relation_name.split()[0]) for w in said) < 0.75:
            return True
    return False


def another_death(reply: str, speaker: str = "", sex: str = "") -> str:
    """Has anybody else in the family died? yes, no or unclear. A yes needs a death, a relative or a plain yes in it."""
    text = plain(reply)
    if not re.search(rf"[{_L}]", text) or text.rstrip().endswith("?") or UNSURE.search(text) and not _any(r"not that i", r"याद नहीं").search(text) or _any(r"not (?:say|tell)", r"why", r"क्यों", r"नहीं\s*बता\S*").search(text):
        return "unclear"
    dead = bool(DIED.search(NOT_DIED.sub(" ", text)) or GENTLE.search(NOT_DIED.sub(" ", text)))
    if not dead and (yes_no(reply) == "no" or _any(r"none", r"nobody", r"no one", r"not that i", r"god forbid", r"भगवान न करे", r"nope", r"किसी का नहीं", r"कोई नहीं", r"all (?:are )?(?:well|fine|alive|ok(?:ay)?|good)", r"every(?:one|body)(?: is|'s)? (?:fine|well|alive|ok\w*|good)", r"we are all \w+", r"सब\s*(?:लोग\s*)?(?:ठीक|ज़िंदा|अच्छे|कुशल\S*|बढ़िया)\S*", r"sab\s*(?:log\s*)?(?:theek|thik|zinda|acch\w+|badh?iya)").search(text) or NOT_DIED.search(text)):
        return "no"
    kin = any(_pattern(w).search(text) for pair in _KIN.values() for w in pair) and not _NOT_A_DEATH.search(text)      # "My mother was born in 1935" is about a mother, and no death
    return "yes" if dead or kin or only_yes(reply) or yes_no(reply) == "yes" and len(text.split()) > 1 else "unclear"


_NOT_A_DEATH = _any(r"born", r"birth\w*", r"alive|living|fine|well|ill|sick", r"जन्म\S*", r"पैदा", r"ठीक|जीवित|ज़िंदा|बीमार", r"janm\w*", r"paida", r"theek|thik|zinda|jeevit|bima+r")
_DIGIT_WORDS = {plain(w): d for d, ws in {"0": "zero oh शून्य ज़ीरो जीरो shunya", "1": "one एक ek", "2": "two दो do", "3": "three तीन teen", "4": "four चार char chaar", "5": "five पाँच पांच paanch panch", "6": "six छह छः छे chhe che chhah", "7": "seven सात saat", "8": "eight आठ aath", "9": "nine नौ nau"}.items() for w in ws.split()}


def phone_number(reply: str) -> str:
    """A ten-digit phone number in a reply, also when it is said digit by digit. Otherwise nothing."""
    out, twice = "", False
    for w in re.findall(rf"\d+|[{_L}]+", digits(plain(reply)).lower()):
        if w in ("double", "डबल"):
            twice = True
            continue
        d = w if w.isdigit() else _DIGIT_WORDS.get(w, " ")
        out, twice = out + (d * 2 if twice and len(d) == 1 else d), False
    for run in out.split():
        run = re.sub(r"^(?:91|0)(?=[6-9]\d{9}$)", "", run)
        if re.fullmatch(r"[6-9]\d{9}|00000\d{5}", run):       # numbers beginning 00000 are the made-up ones in our own tests
            return run
    return ""


_TENS = {**dict(zip("thirty forty fifty sixty seventy".split(), (30, 40, 50, 60, 70))), **{plain(w): n for n, w in enumerate("तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर".split(), 30)}}
_ONES = dict(zip("one two three four five six seven eight nine".split(), range(1, 10)))


def birth_year(reply: str) -> int | None:
    """1946, "nineteen forty-six", "छियालीस" or just 46. An age is not a year."""
    text = digits(plain(reply)).lower()
    if m := re.search(r"(?<!\d)(?:19|20)\d\d(?!\d)", text):
        return int(m[0])
    if _any(r"years old", r"साल\s*(?:की|का|के)", r"sa+l\s*k[aie]", r"बरस\s*(?:की|का|के)", r"baras\s*k[aie]", r"उम्र", r"umar", r"age", r"\d\d\s*(?:की|का|के|ki|ka|ke)\s*(?:हूँ|हूं|हैं|hu+n?|hoo?n|hai+n?)", r"i(?:'m| am) (?:about |nearly )?\d\d").search(text):
        return None
    if m := re.search(r"(?<!\d)[2-7]\d(?!\d)", text):
        return 1900 + int(m[0])
    found = re.findall(rf"[{_L}]+", text)
    for i, w in enumerate(found):
        if w in _TENS:
            return 1900 + _TENS[w] + (_ONES.get(found[i + 1], 0) if w.isascii() and i + 1 < len(found) else 0)
    return None


def who_is(reply: str, relation_name: str, relation_name_hi: str = "") -> bool:
    """"Who is Sohan Ram?" asks nobody who knows his wife."""
    names = "|".join(re.escape(plain(n.split()[0])) for n in (relation_name, relation_name_hi) if n)
    return bool(names) and bool(re.search(rf"(?i)\bwho(?:'s| is)(?: this)? (?:{names})(?![{_L}])|(?<![{_L}])(?:{names})(?:\s+[{_L}]+)?\s*(?:{plain('कौन')}|kaun)(?![{_L}])", plain(reply)))


def only_hearsay(reply: str, speaker: str = "", sex: str = "") -> bool:
    """"I have not seen him myself, that is only what my brother says." Or: "I don't know if he is alive"."""
    text = _DID_I_SAY.sub(" ", plain(reply))
    if any(_SOMEBODY_SAID.search(p) and (DIED.search(p) or GENTLE.search(p)) and "?" not in p for p in pieces(text)) and words(reply, speaker, sex) != "alive":
        return True                                         # "Wait, now I remember, somebody said last year that he expired"
    told = SAYS_SO.search(". ".join(p for p, _ in whom(text, speaker, sex)))
    return bool(told and _ONLY_TOLD.search(text) or _IF_ALIVE.search(text))


_SOMEBODY_SAID = _any(r"(?:somebody|someone|some people|people|villagers|a (?:relative|neighbou?r|cousin|friend)) (?:had |has |was |were )?(?:said|saying|told(?: (?:me|us))?)", r"(?:किसी|लोगों|लोग)\s*(?:ने\s*)?(?:कह\S*|बोल\S*|बता\S*)", r"(?:kisi|logon?|log)\s*(?:ne\s*)?(?:kah\w*|keh\w*|bol\w*|bata\w*)")
_ONLY_TOLD = _any(r"only what", r"only heard", r"myself", r"haven'?t seen", r"सिर्फ़", r"ख़ुद\s*नहीं", r"खुद\s*नहीं", r"नहीं\s*देखा", r"khud\s*nahi+n?", r"nahi+n?\s*dekha")      # "my sister says she is asleep" is no doubt
_IF_ALIVE = re.compile(plain(r"(?:ज़िंदा|जीवित|zinda|jeevit)[^.!?।]{0,25}(?:पता\s*नहीं|नहीं\s*पता|मालूम\s*नहीं|नहीं\s*मालूम|pata\s*nahi|nahi\s*pata)|(?:पता\s*नहीं|नहीं\s*पता|pata\s*nahi|nahi\s*pata)[^.!?।]{0,15}(?:ज़िंदा|जीवित|zinda|jeevit)") + r"|(?:don'?t know|not sure|no idea|can'?t (?:say|tell)|couldn'?t (?:say|tell)(?: you)?)[^.!?]{0,20}\b(?:if|whether)\b[^.!?]{0,15}(?:alive|living|dead)", re.I)


_NO_CONTACT = _any(r"(?:साल|महीन\S*|बरस\S*)\s*(?:भर\s*)?से\s*(?:(?!पेंशन|पैस)\S+\s*){0,3}?(?:देखा\s*(?:ही\s*)?नहीं|नहीं\s*(?:देखा|दिख\S*|मिल\S*|आ[एईय]\S*))", r"(?:sa+l|mahin\w*|baras\w*)\s*(?:bhar\s*)?se\s*(?:(?!pension|pa+is)\w+\s*){0,3}?(?:dekha\s*(?:hi\s*)?nahi+n?|nahi+n?\s*(?:dekha|dikh\w*|mil\w*|aa?y[aei]\w*))", r"(?:has not|hasn'?t|not) (?:come|been) home (?:for|in|since)[\w ]*", r"(?:no|not in|lost|out of) (?:contact|touch)", r"(?:have not|haven'?t|not) (?:met|seen|spoken|talked)[\w ]*(?:years?|months?|long|since)", r"(?:साल|महीन\S*|दिन\S*|बरस\S*)\s*(?:से|हो\s*ग\S+)\s*(?:\S+\s*){0,3}?(?:बात|मुलाक़ात|मुलाकात|मिल\S*|संपर्क|देखा)\s*(?:\S+\s*)?नहीं", r"(?:sa+l|mahin\w*|din\w*|baras\w*)\s*(?:se|ho\s*ga\w+)\s*(?:\w+\s*){0,3}?(?:ba+t|mula+ka+t|mil\w*|sampark|dekha)\s*(?:\w+\s*)?nahi+n?")


def no_contact(reply: str) -> bool:
    return bool(_NO_CONTACT.search(plain(reply)))


def cannot_know(reply: str) -> bool:
    """"We have not spoken for three years", "I only heard it at the tea stall". Asking them "living or dead?" once more brings nothing."""
    text = plain(reply)
    return bool(no_contact(text) or _SOMEBODY_SAID.search(text) or _any(r"heard", r"सुना", r"suna").search(text))


def offers(reply: str) -> bool:
    """Is there money in it?"""
    reply = _SENDS_US.sub(" ", plain(reply))                # "send the pension soon" offers nothing
    return bool(_MONEY.search(plain(reply)) or _SUM.search(plain(reply)))
