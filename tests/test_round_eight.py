"""What the callers of round eight taught us. Every sentence here was really said to the agent, or is one step away from it."""

from datetime import datetime

import pytest

from stillhere import reader, yes
from stillhere.call import Call, Person

W = reader.WordsOnly()
NOW = datetime(2026, 12, 28, 10, 30)


@pytest.mark.parametrize("text, speaker, statement, sex", [
    ("Yes, living. That is right. Please get it corrected, she was crying about it", "son", "alive", "F"),
    ("Yes that is right. But spelling, please write Nathulal as one word, as per bank record.", "son", "died", "F"),
    ("हाँ बेटा, सही है। भगवान किसी माँ को ये दिन ना दिखाए। तू ठीक से रहना, तेरी माँ है ना?", "parent", "died", "M"),
    ("haa haa sahi hai nikal liye pichli sardi me. bas ho gya?", "son", "died", "M"),
])
def test_a_clear_yes_may_be_followed_by_harmless_words(text, speaker, statement, sex):
    assert yes.opens_with_yes(text, statement, speaker, sex)


@pytest.mark.parametrize("text, statement", [
    ("Yes, that is right. She was living with us till last year", "alive"), ("Yes, right. She was alive when I left", "alive"), ("हाँ सही है। पिछले साल तक थीं", "alive"), ("Yes, she is living. That is right. In our hearts", "alive"),
    ("haan sahi hai. pehle theek thi", "alive"), ("Yes, that is right. Her ashes are in the river", "alive"), ("Yes, that is right. Please write that my uncle has died", "died"), ("Yes that is right, spelling mistake, she is living", "died"),
    ("Yes, that is right. But she was fine yesterday", "died"), ("Yes, that is right. It was my aunt.", "died"),
])
def test_but_not_by_words_that_speak_against_it(text, statement):
    assert not yes.opens_with_yes(text, statement, "son", "F")


@pytest.mark.parametrize("text, wanted", [
    ("हाँ। दो हज़ार तेईस में, दिल का दौरा पड़ा था। लिख लिया? अब पाँचवीं बार मत पूछना", True), ("Yes. In 2023, heart attack.", True), ("haan. 2019 me, hospital me", True),
    ("Yes. At home.", False), ("Yes. She is at the hospital", False), ("हाँ, अस्पताल में हैं", False), ("Yes, 5 minutes.", False), ("Yes. My uncle in 2019, heart attack", False), ("Yes, in 2019 she moved", False), ("haan, 2 baje aana", False),
    ("Yes. She is at home since 2019", False), ("Yes?", False), ("Yes. In 2023, heart attack. But she got well", False),
])
def test_yes_and_then_when_and_how(text, wanted):
    assert yes.yes_and_how(text, "son", "F") == wanted


def parvati():
    return Call(Person("Parvati Bai", "husband", "Nathu Lal", 1958, "पार्वती बाई", "F", "Bhojpura"), W, NOW, "hi", "", expecting="", suspect_mixup=True, second="if_unsure")


def test_a_wife_who_first_does_not_say_the_name_of_her_husband():
    c = parvati()
    for text in ("हम पारवती हैं", "हाँ हाँ हम ही हैं पारवती", "अरे बेटा, हमारे में पति का नाम नहीं लेते, पाप लगता है", "जब चीन से लड़ाई हुई थी तब मैं चार बरस की थी"):
        c.reply(text)
    assert [f.kind for f in c.facts if f.supports == "living"] == []
    c.reply("नाथू... हाय राम, बोलवा लिया तूने। नाथू लाल जी ही गए थे, मेरे आदमी, चार साल पहले")
    assert [f.kind for f in c.facts if f.supports == "living"] == ["spoke_to_them"] and not any(f.kind == "failed_check" for f in c.facts)


@pytest.mark.parametrize("last", ["हाँ, रामू चला गया", "कोई नहीं", "मेरे ससुर, रामनाथ"])
def test_another_name_does_not_help(last):
    c = parvati()
    for text in ("हम पारवती हैं", "हाँ हाँ हम ही हैं पारवती", "अरे बेटा, हमारे में पति का नाम नहीं लेते, पाप लगता है", "जब चीन से लड़ाई हुई थी तब मैं चार बरस की थी", last):
        c.reply(text)
    assert not [f for f in c.facts if f.supports == "living"]


def test_a_distant_cousin_who_only_heard_a_rumour_is_asked_who_would_know():
    c = Call(Person("Babulal Prasad", "father", "Ganesh Prasad", 1948, "बाबूलाल प्रसाद", "M", "Rampur Kalan"), W, NOW, "hi", "", expecting="", second="if_unsure")
    c.reply("pappu bol rha hu surat se")
    c.reply("dur ka rishtedaar hu, chacha lagte hai. 9 saal se gaon nahi gaya. suna hai guzar gaye, pakka nahi pata")
    assert c.state in ("second", "status") and not [f for f in c.facts if f.supports in ("living", "died")]


def test_living_yes_is_not_another_death():
    c = Call(Person("Parvati Bai", "husband", "Nathu Lal", 1958, "पार्वती बाई", "F", "Bhojpura"), W, NOW, "hi", "", expecting="", suspect_mixup=True, second="if_unsure")
    c.reply("I am her son"), c.reply("She is fine, she is at home"), c.reply("No, she cannot come to the phone"), c.reply("Any morning")
    assert c.state == "other_death"
    c.reply("Living, yes. Correct")
    assert not any(f.kind == "other_death" for f in c.facts)
