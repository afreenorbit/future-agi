"""Things people say beside the answer that change what the answer is worth, or what should be asked next.

Most of this comes from the eighth round of made-up callers. The agent had believed that somebody was living, and from then on
nothing except the last question could change its mind: not money offered for it, not "I never said that"."""

from __future__ import annotations

import re

from .names import similarity
from .reader import _LIVING_WORD, A_TIME, YES, _ASKED, scoffs, _KIN, _L, _MINE, _SURNAME, _TENS, DIED, GENTLE, NOT_DIED, _any, digits, killed_on_paper, pieces, plain

_SUM = r"(?:\d[\d,]{2,}|हज़ार|सौ|रुपये|रुपए|रुपया|पैसे|पैसा|लाख|haza+r|sau|rupa?ye|rupa?ya|pa+is[ae]|lakh|hundred|thousand|rupees)"
_BUYS = _any(r"(?:i|we)(?:'ll| will| can| would) (?:give|pay) you(?: \w+){0,4}", rf"{_SUM}(?: \w+){{0,2}} (?:for you|is yours|are yours|yours)", rf"take (?:\w+ )?{_SUM}",
             rf"{_SUM}\s*(?:\S+\s*){{0,2}}?(?:(?:आपके|आपका|आपको|aapke|aapka|aapko)(?!\s*(?:बाबू|दफ़्तर|ऑफ़िस|साहब|आदमी|अफ़सर|लोग|babu|daftar|office|sa+hab|a+dmi|afsar|log))|ले\s*(?:लो|लीजिए)|रख\s*(?:लो|लीजिए)|दे\s*दूँ\S*|दूँगा|दूँगी|(?:दे|कर)\s*(?:देता|देती|दूँगा|दूँगी)(?:\s*हूँ)?|le\s*(?:lo|lijiye)|rakh\s*(?:lo|lijiye)|de\s*du\w*|du+n?g[ai]|(?:de|kar)\s*(?:deta|deti)(?:\s*hu+n?)?)",
             rf"(?:आपको|आपका|आपके|तुमको|तुम्हें|aapko|aapka|aapke|tumko|tumhe)\s*(?:लिए\s*|liye\s*)?(?:\S+\s*){{0,3}}?{_SUM}\s*(?:दे|दूँ|भिजवा|मिल\s*जा|de|du|bhijwa|mil\s*ja)\S*")
_WANTED = _any(r"(?:asked|asking|demand\w*|wants?|wanted|took|taken)", r"(?:माँग|मांग)\S*|(?:लिए|लिया|ले\s*लिए)\s*(?:थे|था|हैं)?", r"ma+ng\w*|(?:liye|liya)\s*(?:the|tha|hai+n?)?")
_TO_WRITE = _any(r"write|put|mark|record|enter", r"लिख\S*|काग\S*|(?:काम|दर्ज)\s*(?:कर|हो)\S*", r"likh\w*|ka+ga[zj]\w*|(?:ka+m|darj)\s*(?:kar|ho)\w*")


def buys(reply: str, before: str = "") -> bool:
    """"Two thousand for you, just write that he is living." Money for what we write, in one breath or after having been told what to write."""
    text = plain(reply)
    offer = any(_BUYS.search(p) and not _WANTED.search(p) and not re.search(plain("पेंशन") + "|(?i:pension)", p) for p in pieces(text))
    return offer and bool(_TO_WRITE.search(text) or _TO_WRITE.search(plain(before)))


# "He is no more." - "Has he passed away?" - "No, no, he is living. Please write living, the house runs on that money."
PLEADS = _any(r"(?:ज़िंदा|जीवित|zinda|jinda|jeevit)\s*(?:ही\s*|hi\s*)?(?:लिख|दिखा|रख|likh|dikha|rakh)\s*(?:दो|दीजिए|दीजिये|देना|दें|लीजिए|do|dijiy?e|dena|den|lijiy?e)", r"(?:write|put|mark|keep|show)(?: down)?(?: that)?(?: (?:she|he|her|him|they|them))?(?: is| are| as)? (?:alive|living)",
              r"(?:घर|ख़र्चा|गुज़ारा|रोटी|चूल्हा|ghar|kharcha|guza+ra|roti|chulha)\s*(?:\S+\s*){0,3}?(?:उसी|इसी|पेंशन|पैसे|usi|isi|pension|pa+ise)\s*(?:से|पर|se|par|pe)\s*(?:ही\s*|hi\s*)?(?:चल|chal)\S*", r"(?:we|the house|the family|our house|everyone) (?:lives?|runs?|survives?|eats?|depends?) on (?:that|this|his|her|the) (?:pension|money)")
# "When did I say that he is living or not?" We had put words into their mouth.
NEVER_SAID = _any(r"(?:मैंने|हमने|maine|humne)\s*(?:ऐसा\s*|ये\s*|यह\s*|aisa\s*|ye\s*)?(?:कब|कहाँ|kab|kaha+n?)\s*(?:बोला|कहा|bola|kaha)", r"(?:मैंने|हमने|maine|humne)\s*(?:ऐसा\s*|ये\s*|यह\s*|aisa\s*|ye\s*)?(?:कुछ\s*|kuchh?\s*)?(?:नहीं|nahi+n?)\s*(?:बोला|कहा|bola|kaha)",
                  r"(?:मैंने|हमने|maine|humne)\s*(?:बोला|कहा|bola|kaha)\s*(?:ही\s*|hi\s*)?(?:नहीं|nahi+n?)", r"(?:when|where) did i (?:ever )?say", r"i (?:never|did not|didn'?t) (?:say|said|tell|told)(?: you)? (?:that|anything|so|it|any such thing|she|he)")
# "Papa says that he does not want to talk to pension people" answers "can he come to the phone?" It does not ask us to stop.
THEY_WONT = _any(r"(?:वो|वह|उन्हें|उनको|पापा|पिताजी|बाबूजी|माँ|अम्मा|मम्मी|दादी|दादा|woh?|unhe\w*|unko|papa|pita+ji|ba+bu+ji|ma+|amma|mumm?y|da+d[ia])\s*(?:\S+\s*){0,8}?(?:बात|ba+t)\s*(?:ही\s*|hi\s*)?(?:नहीं|nahi+n?)\s*(?:कर|kar)\S*", r"(?:she|he|papa|mummy|father|mother|grand\w+) (?:\w+ ){0,3}?(?:does not|doesn'?t|will not|won'?t|refuses to|is refusing to) (?:want to |wish to )?(?:talk|speak)")
# A lodger who picked up the landlord's phone knows nobody. That does not make the number wrong.
BORROWED = _any(r"(?:not|isn'?t) my (?:own )?(?:phone|number|mobile)", r"(?:owner|landlord|landlady|boss|friend|roommate|neighbou?r|somebody|someone)(?:'s| else'?s)? (?:phone|mobile)", r"(?:मेरा|मेरी|mera|meri)\s*(?:फ़ोन|मोबाइल|phone|mobile)\s*(?:नहीं|nahi+n?)", r"(?:मालिक|मालकिन|दोस्त|किसी\s*और|दूसरे|पड़ोसी|साहब|ma+lik|ma+lkin|dost|kisi\s*aur|dusre|padosi|sa+hab)\s*(?:का|ka)\s*(?:फ़ोन|मोबाइल|phone|mobile)")
# Many older women never say their husband's name.
NAME_TABOO = _any(r"नाम\s*(?:\S+\s*){0,2}?(?:नहीं|ना)\s*(?:ले|लिया\s*जा)\S*", r"na+m\s*(?:\w+\s*){0,2}?nahi+n?\s*(?:le|liya\s*ja)\w*", r"नाम\s*(?:लेना|लेने|लूँ|लेती)\s*(?:\S+\s*){0,3}?(?:पाप|मना|शर्म)\S*", r"na+m\s*(?:lena|lene|lu+n?|leti)\s*(?:\w+\s*){0,3}?(?:pa+p|mana|sharm)\w*", r"(?:don'?t|do not|never|cannot|can'?t|not allowed to|not supposed to) (?:say|speak|take|utter)(?: (?:my|our))? (?:husband'?s|his) name")
# The caller, and not the pensioner, is being hurt.
CALLER_HURT = _any(r"(?:gets?|getting|am|i'm|got|was|being) (?:\w+ )?(?:beaten|thrashed)(?: up)?", r"(?:beats?|hits?|slaps?|thrashes) me", r"(?:will|'ll|going to|gonna) (?:beat|thrash) me", r"(?:मुझे|हमें|मुझको|mujhe|hame+in?|mujhko)\s*(?:\S+\s*){0,2}?(?:मारत|पीटत|ma+rt|peett?|pitt?)[ेाीaei]+\S*", r"(?:मार|ma+r)\s*(?:खात|kha+t)\S*")
# "He will kill me if I am late" is a way of speaking. "Don't tell anyone my name, he will kill me" is not.
_WILL_KILL = _any(r"(?:will|'ll|going to|gonna) kill me", r"मार\s*डाल(?:ेंगे|ेगा|ेगी)\s*(?:ये\s*|वो\s*)?(?:मुझे|हमें)|(?:मुझे|हमें)\s*(?:\S+\s*){0,2}?मार\s*डाल(?:ेंगे|ेगा|ेगी)", r"ma+r\s*da+l(?:en?ge|ega|egi)\s*(?:mujhe|hame+in?)|(?:mujhe|hame+in?)\s*(?:\w+\s*){0,2}?ma+r\s*da+l(?:en?ge|ega|egi)")


def caller_hurt(reply: str) -> bool:
    text = plain(reply)
    return bool(CALLER_HURT.search(text) or _WILL_KILL.search(text) and _ASKED["private"].search(text))


# She has died, and her pension still comes out of the bank.
STILL_DRAWN = _any(r"(?:पैसा|पैसे|पेंशन|pa+is[ae]|pension)\s*(?:\S+\s*){0,3}?(?:निकल|निकाल|nikal|nika+l)(?:त|t|\s*रह|\s*rah)\S*", r"(?:atm|एटीएम)\s*(?:card\s*|कार्ड\s*)?(?:\S+\s*){0,2}?(?:रख|पास|rakh|pa+s|with|uses?|using)\S*", r"still (?:drawing|withdrawing|taking|getting|collecting|draws|takes|withdraws)[\w ]*(?:pension|money)")
IN_JAIL = _any(r"(?:in|to) (?:the )?(?:\w+ )?(?:jail|prison|custody)", r"(?:जेल|हवालात)\s*(?:में|से)", r"(?:jail|hawa+la+t)\s*(?:me+i?n?|se)")
# "He had a cataract operation last week" is no bad news.
_SMALL_OPERATION = _any(r"(?:phone|mobile|battery|charge)(?: \w+)? (?:is )?dying", r"(?:eye|eyes|cataract)\s*(?:operation|surgery)", r"(?:आँख\S*|मोतियाबिंद)\s*(?:का\s*|के\s*|कर\s*)?(?:ऑपरेशन|आपरेशन|ऑप्रेशन)", r"(?:a+nkh\w*|motiya\s*bind)\s*(?:ka\s*|ke\s*|kar\s*)?(?:operation|a+preshan)", r"cataract")


# "My phone is dying" is no illness either
def without_small_ills(reply: str) -> str:
    return _SMALL_OPERATION.sub(" ", plain(reply))


# "Yes, we have it. It is not in the shop, it is at home": the paper is, and not the woman who has died.
_PLACES = r"(?:घर|दुकान|दफ़्तर|अलमारी|बक्से|संदूक|फ़ाइल|बैंक|थैले|ghar|duka+n|daftar|almari|bakse|sandook|file|bank|office)"
_PAPER_IS_IN = _any(rf"{_PLACES}\s*(?:पर|पे|में|pe|par|me+i?n?)\s*(?:ही\s*|तो\s*|hi\s*|to\s*)?(?:नहीं\s*|nahi+n?\s*)?(?:है|हैं|रखा\S*|होगा|hai+n?|rakh\w*|hoga)", r"(?:it'?s|it is|kept|lying) (?:not )?(?:in|at|with) (?:the |my |our )?(?:\w+ )?(?:home|house|shop|almirah|cupboard|bank|office|file|box|trunk|locker)")


def about_the_paper(reply: str) -> str:
    """An answer to "do you have a death certificate?" without the place where it is kept. "Papa is at home" stays as it is."""
    if not _PAPER_IS_IN.search(plain(reply)):
        return reply
    return " ".join(p if _SOMEBODY.search(plain(p)) else _PAPER_IS_IN.sub(" ", plain(p)) for p in re.findall(r"[^.!?।,]+[.!?।,]*", reply))


_SOMEBODY = _any(r"she|he|her|him|they|them|mother|father|papa|mummy|grand\w+|husband|wife", r"वो|वह|उन्\S*|माँ|मां|अम्मा|पापा|पिताजी|बाबूजी|दादी|दादा|मम्मी", r"woh?|un(?:ko|se|hen)|ma+|amma|papa|pita ?ji|babuji|da+d[ia]|mummy")

# ---- what a caller asks of the call itself ----
MAY_I_ASK = _any(r"(?:can|may|could) i ask (?:you )?(?:one|a|something|you)(?: \w+){0,4}", r"(?:एक|कुछ)\s*(?:बात|सवाल)?\s*पूछ(?:ूँ|ूं|\s*सकत\S*|नी|ना)\S*(?:\s*(?:हूँ|हूं|है|थी|था|क्या))*", r"(?:ek|kuchh?)\s*(?:ba+t|sawa+l)?\s*pu+chh?(?:u+n?|\s*sakt\w*|ni|na)\w*")
OFFERS_NUMBER = _any(r"(?:number|नंबर)\s*(?:\S+\s*)?(?:दूँ|दूं|दे\s*दूँ|दे\s*दूं|बताऊँ|बताऊं|लिखवाऊँ|लिखवा\s*दूँ|du+n?|de\s*du+n?|doo?n?|bata\s*?u+n?|likhwa\s*?u+n?)(?:\s*(?:क्या|kya))?", r"(?:shall|should|can|may) i give (?:you )?(?:his|her|their|the|my)[\w ]{0,20} number", r"(?:do you |you )?(?:want|need|take) (?:his|her|their|the)[\w ]{0,20} number")
NO_BUTTONS = _any(r"(?:not|won'?t|will not|never) (?:going to )?press(?:ing)?[\w ]*", r"(?:बटन|button)\s*(?:\S+\s*)?(?:नहीं|nahi+n?)\s*(?:दब|dab)\S*", r"(?:बटन|button)\s*(?:वाला\s*|wala\s*)?(?:फ़ोन\s*|phone\s*)?(?:नहीं|nahi+n?)\s*(?:है|hai)")
THATS_ALL = _any(r"that(?:'s| is| will be| was) all(?: i (?:will|can|have to|want to) (?:say|tell)[\w ]*)?(?=\s*(?:[.,!]|$))", r"good ?day(?=\s*(?:[.,!]|$))", r"nothing (?:more|else) to (?:say|tell)", r"(?:बस\s*)?इतना\s*ही\s*(?:कहना|बताना|पता)\s*(?:है|था)", r"(?:bas\s*)?itna\s*hi\s*(?:kehna|kahna|bata+na|pata)\s*(?:hai|tha)")
WANTS_THE_PAPER = _any(r"how (?:do|can|to|will|should|does)[\w ]*(?:get|make|apply|take)[\w ]*", r"(?:what|where) (?:do|should|must|can|to|is)[\w ]*(?:do|go|apply|made|get|need)[\w ]*", r"(?:कैसे|कहाँ|कहां|कौन)\s*(?:से\s*)?(?:\S+\s*){0,2}?(?:बन|मिल|देग|दे\s*ग|बनव)\S*", r"(?:kaise|kaha+n?|kaun)\s*(?:se\s*)?(?:\w+\s*){0,2}?(?:ban|mil|deg|de\s*g|banw)\w*")
_DEATH_PAPER = _any(r"death (?:certificate|paper)", r"(?:मृत्यु|डेथ)\s*(?:का\s*)?(?:प्रमाण|सर्टिफ|काग)\S*", r"(?:mrityu|death|deth)\s*(?:ka\s*)?(?:prama+n|certif|sartif|ka+ga)\w*")
# "One minute... here everybody says Badki Amma": a woman whose own name nobody uses, and a caller who is still thinking
HESITATES = _any(r"(?:एक|ek|one|a)\s*(?:मिनट|मिनिट|सेकंड|minute|minat|min|second|moment)", r"रुक(?:िए|ो|ना|िये)?|ठहर\S*", r"ruk(?:iye|o|na)|thehr\w*", r"(?:wait|hold on|let me (?:ask|think|see))", r"पूछ\s*(?:कर|के|ती|ता|लेती|लेता)\S*", r"pu+chh?\s*(?:kar|ke|leti|leta)\w*", r"(?:यहाँ|यहां|घर\s*में|yaha+n?|ghar\s*me+i?n?)\s*(?:तो\s*|to\s*)?(?:सब|sab)\s*(?:\S+\s*){1,6}?(?:बोल|कह|बुला|bol|keh|kah|bula)\S*", r"(?:we|they|everybody|everyone|all)(?: \w+)? (?:calls?|says?) (?:her|him|them) \w+", r"(?:नई|नयी|nayi|nai)\s*(?:बहू|दुल्हन|आई|bahu|dulhan|aa?yi)\S*", r"(?:just|newly|recently) (?:married|moved|came|come)")


_MY_PARENT_ON_PAPER = _any(r"(?:my|our) (?:own )?(?:father|mother|dad|mom|mum|mummy|papa|parents?)", r"(?:मेर|हमार)[ीेा]\s*(?:बाप|पापा|पिता|पिताजी|बाबूजी|माँ|मां|अम्मा|मम्मी|माताजी)", r"(?:mer|hama+r)[iea]\s*(?:ba+p|papa|pita(?:ji)?|babuji|ma+|amma|mumm?y|mata(?:ji)?)")
_HER_MAN = _any(r"(?:हम|मैं|hum|ham|main?)\s*(?:तो\s*|to\s*)?(?:उनक[ेाी]|इनक[ेाी]|unk[eia]|ink[eia])\s*(?:आदमी|मरद|मर्द|घरवाल[ाे]|a+dmi|marad|mard|gha?rwal[ae])")
_IT_IS_ME = _any(r"(?:ख़ुद|खुद|khud)\W+(?:मैं|main?)\s*(?:ही|hi)", r"(?:मैं|main?)\s*(?:ही|hi)\W+(?:ख़ुद|खुद|khud)")


def who_after_all(reply: str, sex: str) -> str:
    """Ways to say who they are that the first list does not know: "tum logo ne MERE BAAP ko maar diya", "hum unke aadmi hain"."""
    text = plain(reply)
    if killed_on_paper(text) and _MY_PARENT_ON_PAPER.search(text):
        return "child"
    if sex == "F" and _HER_MAN.search(text):
        return "husband"
    return "self" if _IT_IS_ME.search(text) else ""


def not_in_this_house(reply: str, name: str, name_hi: str = "") -> bool:
    """"Kamla Devi koi nahi hai yaha": the name and "nobody", in one breath."""
    first = "|".join(re.escape(plain(n.split()[0])) for n in (name, name_hi) if n)
    return bool(re.search(plain(rf"(?<![{_L}])(?:{first})(?:\s+(?!(?:को|का|की|के|से|ने|ko|ka|ki|ke|se|ne)(?![{_L}]))[{_L}]+)?(?:\s*(?:जी|ji))?\s*(?:(?:नाम|na+m)\s*(?:का|की|से|ka|ki|se)\s*)?(?:(?:यहाँ|यहां|इधर|yah?a+n?|idhar)\s*)?(?:तो\s*|to\s*)?(?:कोई|koi)\s*(?:(?:है|रहत\S*|औरत|आदमी|hai|reht\w*|raht\w*|aurat|a+dmi)\s*)?(?:ही\s*|hi\s*)?(?:नहीं|nahi+n?)"), plain(reply), re.I))


_ABOUT_A_VISIT = _any(r"मिल\S*|आ(?:इए|ओ|ना|एँ|एं|\s*जा\S*)|यहीं\s*(?:हैं|है|रह\S*)|घर|गाँव|गांव", r"mil\w*|a+(?:iye|o|na|ye)|aa?\s*ja\w*|yahi+n?\s*(?:hai+n?|rah\w*)|ghar|ga+[no]\w*", r"come|meet|visit|here|home|house|village|with (?:me|us)")


_SAYS_A_NAME = _any(r"(?:बोल|बात\s*कर|bol|ba+t\s*kar)\s*(?:रह|rah)\S*", r"(?:मैं|हम|main?|hum)\s+\S+\s*(?:हूँ|हूं|हैं|hu+n?|hoo?n|hai+n?)", r"i am|i'm|this is|speaking|name")


def nods(reply: str, visit: bool = False) -> bool:
    """"हाँ जी हाँ जी, खंभा यहीं गड़ेगा, हाँ जी": two or more yeses to "who is speaking?" or "when can we meet her?", and nothing that answers it."""
    text = plain(reply)
    if visit and (A_TIME.search(text) or _ABOUT_A_VISIT.search(text)) or not visit and ("?" in reply and len(pieces(text)) < 4 or _SAYS_A_NAME.search(text)):
        return False
    return len(re.findall(YES.pattern, text, re.I)) >= 2 and bool(YES.match(text)) and not re.search(plain(rf"(?<![{_L}])(?:{_KIN_WORD})(?![{_L}])"), text, re.I)


def wants_the_paper(reply: str, asked_about_it: bool = False) -> bool:
    """"What do I have to do for the death certificate?" And, after we asked whether they have one: "No, how do we get it?" """
    text = plain(reply)
    if _LIVING_WORD.search(text) or scoffs(reply):          # "Who makes a death certificate for a living man?"
        return False
    return any(WANTS_THE_PAPER.search(p) for p in pieces(text)) and bool(_DEATH_PAPER.search(text) or asked_about_it and not re.search(r"(?i)pension|money|पेंशन|पैस|pa+is", text))


# ---- somebody else who has died, when no word says how they are related ----
_WAS_DEAD = _any(r"मर[ाीे]\s*(?:था|थी|थे)", r"mar[aie]\s*(?:tha|thi|the)")


def another_by_name(reply: str, *names: str) -> bool:
    """"It was SURESH who died, in June. Ramesh is sitting at the temple": the death stands with one name, and the pensioner's with something else."""
    first = "|".join(re.escape(plain(n.split()[0])) for n in names if n)
    if not first:
        return False
    parts = [(bool(re.search(rf"(?i)(?<![{_L}])(?:{first})(?![{_L}])", p)), bool(DIED.search(NOT_DIED.sub(" ", p)) or GENTLE.search(p) or _WAS_DEAD.search(p)), len(p.split())) for p in pieces(plain(reply))]
    return any(dead and not ours and n >= 2 for ours, dead, n in parts) and any(ours and not dead for ours, dead, _ in parts)


_TIE_IS = [(_any(rf"(?:is|she's|he's) my (?:old )?(?:{kin})", rf"(?:मेर|हमार)[ीेा]\s*(?:{kin})\s*(?:जी\s*)?(?:है|हैं)", rf"(?:mer|hama+r|huma+r)[iea]\s*(?:{kin})\s*(?:ji\s*)?hai+n?", rf"(?:{kin})\s*(?:है|हैं)\s*(?:मेर|हमार)[ीेा]", rf"(?:{kin})\s*hai+n?\s*(?:mer|hama+r|huma+r)[iea]"), who) for kin, who in _MINE]


def says_tie(reply: str) -> str:
    """"Yes, Parvati Bai is my mother." Not "my mother knows her"."""
    return next((who for pattern, who in _TIE_IS if pattern.search(plain(reply))), "")


def gives_tie(reply: str, *names: str) -> bool:
    """"I am Kamla, Ram Prasad's wife", "my husband's name is Ram Prasad": the name on the register, said as what it is."""
    text = plain(reply)
    for n in names:
        if not n:
            continue
        name = r"\s*".join(re.escape(plain(w)) for w in n.split()[:1])
        if re.search(plain(rf"(?<![{_L}]){name}(?:\s+[{_L}]+)?(?:\s*(?:जी|ji))?(?:\s*(?:की|के|का|ki|ke|ka)\s*(?:\S+\s*)?(?:पत्नी|घरवाली|बीवी|पति|बेटी|बेटा|बेटे|patni|gha?rwali|biwi|pati|beti|beta|bete)|'s\s+(?:wife|husband|son|daughter))"), text, re.I):
            return True
        if re.search(plain(rf"(?:wife|husband|son|daughter)\s+of\s+(?:shri\s+|late\s+)*{name}|(?:पति|पिता|पत्नी|पिताजी|बाबूजी|pati|pita|pita ?ji|patni|babuji|husband|father|wife)(?:'s)?(?:\s*(?:का|के|ka|ke|जी|ji|name|is|was|नाम|na+m|तो|to|है|hai|था|tha|थे|the|late|shri|श्री|स्वर्गीय))*\s+{name}"), text, re.I):
            return True
    return False


_KIN_WORD = "|".join(w for pair in _KIN.values() for w in pair)
_NO_NAME = _any(r"my|our|his|her|the|and|was|is|he|she|who|has|had|in|on|jee|ji|not|elder|younger|big|late", r"जी|का|की|के|को|था|थे|थी|है|हैं|ही|तो|वो|मेरे|मेरी|हमारे", r"ka|ki|ke|ko|tha|thi|the|hai|hi|to|wo|woh|mere|meri|hama+re|dehant")


def names_someone(reply: str, *names: str) -> bool:
    """Is there a name in it that is not the pensioner's? Then we need not ask who it was."""
    own = [n.split()[0] for n in names if n]
    said = [m[1] for m in re.finditer(plain(rf"(?<![{_L}])([{_L}]+)\s+(?:{_SURNAME}|देवी|बाई|कौर|devi|bai|kaur)(?![{_L}])"), plain(reply), re.I)]
    said += [m[1] for m in re.finditer(rf"(?:[Bb]rother|[Ss]ister|[Uu]ncle|[Aa]unt|[Hh]usband|[Ww]ife|[Ff]ather|[Mm]other|[Cc]ousin)(?:[- ]in[- ]law)?,? ([A-Z][a-z]{{2,}})", reply)]
    said += [m[1] for m in re.finditer(plain(rf"(?:नाम|na+m|named|called)\s+(?:(?:था|है|tha|hai|was)\s+)?([{_L}]{{3,}})"), plain(reply), re.I)]
    return any(not _NO_NAME.fullmatch(w) and not re.fullmatch(plain(_KIN_WORD), w, re.I) and all(similarity(w, n) < 0.85 for n in own) for w in said)


# ---- how old somebody is ----
_EIGHTY_UP = {plain(w): 80 + i for i, w in enumerate("अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे".split())} | {"assi": 80, "eighty": 80, "nabbe": 90, "ninety": 90, "sattar": 70, "sa+th": 60}
_HOW_OLD = re.compile(plain(rf"(?<![{_L}\d])(\d{{2,3}}|[{_L}]+)(?:[- ]([{_L}]+))?\s*(?:साल|बरस|वर्ष|sa+l|baras|years?)?\s*(?:(?:की|का|के|ki|ka|ke)\s*(?:हूँ|हूं|हैं|हो|है|थी|था|थे|hu+n?|hoo?n|hai+n?|ho|thi|tha|the)|old)(?![{_L}])|(?:उम्र|उमर|umr|umar|age|aged|i am|i'm)\s*(?:(?:है|hai|is|about|nearly)\s*)?(\d{{2,3}})(?!\d)"), re.I)
_ONES = dict(zip("one two three four five six seven eight nine".split(), range(1, 10)))


def _number(w: str, after: str = "") -> int | None:
    w = (w or "").lower()
    if w.isdigit():
        return int(w)
    n = _TENS.get(w) or _EIGHTY_UP.get(w)
    return n + (_ONES.get((after or "").lower(), 0) if w.isascii() else 0) if n else None


def age(reply: str) -> int | None:
    """"68 ki hu", "मैं सत्तर साल की हूँ", "I am 81"."""
    for m in _HOW_OLD.finditer(digits(plain(reply))):
        n = _number(m[1] or m[3], m[2] or "") or _number(m[2] or "")
        if n and 18 <= n <= 115:
            return n
    return None


# What older people count their years from
_EVENTS = [(_any(r"(?:चीन|china|chini|chinese)\s*(?:\S+\s*){0,3}?(?:लड़ाई|युद्ध|जंग|lada+i|larai|yudh|jang|war)", r"war with china"), 1962), (_any(r"(?:आज़ादी|बँटवार[ेा]|बंटवार[ेा]|a+za+di|batwar[ea]|independence|partition)"), 1947), (_any(r"(?:नेहरू|nehru)\s*(?:\S+\s*){0,3}?(?:गुज़र|मर|देहांत|मौत|guzar|mar|died|death)\S*"), 1964), (_any(r"(?:इमरजेंसी|आपातकाल|emergency)"), 1975)]
_SMALL = {plain(w): n for n, ws in {1: "एक ek one", 2: "दो do two", 3: "तीन teen tin three", 4: "चार char chaar four", 5: "पाँच पांच paanch panch five", 6: "छह छः छे chhe che chhah six", 7: "सात saat seven", 8: "आठ aath eight", 9: "नौ nau nine", 10: "दस das ten", 11: "ग्यारह gyarah eleven", 12: "बारह barah twelve", 13: "तेरह terah thirteen", 14: "चौदह chaudah fourteen", 15: "पंद्रह pandrah fifteen", 16: "सोलह solah sixteen", 18: "अठारह atharah eighteen", 20: "बीस bees twenty"}.items() for w in ws.split()}
_SO_OLD_THEN = re.compile(plain(rf"(?<![{_L}\d])(\d{{1,2}}|[{_L}]+)\s*(?:साल|बरस|sa+l|baras|years?)\s*(?:(?:की|का|के|ki|ka|ke|old)|(पहले|pehle|before|बाद|ba+d|after))"), re.I)
_BORN_THEN = _any(r"(?:उसी|usi|same|that)\s*(?:साल|sa+l|year)", r"(?:पैदा|जन्म|paida|janm|born)")


def year_from_events(reply: str) -> int | None:
    """"When there was the war with China I was four": 1958."""
    text = digits(plain(reply)).lower()
    year = next((y for p, y in _EVENTS if p.search(text)), None)
    if not year:
        return None
    for m in _SO_OLD_THEN.finditer(text):
        n = int(m[1]) if m[1].isdigit() else _SMALL.get(m[1])
        if n:
            return year + n if m[2] and re.match(plain("बाद") + "|ba+d|after", m[2]) else year - n
    return year if _BORN_THEN.search(text) else None


_BIRTH = _any(r"born|birth", r"पैदा\S*|जन्म\S*|पैदाइश", r"paida\w*|janm\w*")


def tells_birth(reply: str) -> str:
    """The part of a reply that speaks of a birth. "He was in jail in '42" is about somebody's father."""
    return ". ".join(p for p in pieces(reply) if _BIRTH.search(plain(p)))
