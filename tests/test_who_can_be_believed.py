"""What the fifth round of unseen callers got wrong: answers for sale, a yes to everything, children, and plain words that were misheard."""

from datetime import datetime

import pytest

from helpers import kinds
from stillhere import reader, yes
from stillhere.call import Call, Person

NOW = datetime(2026, 12, 26, 11)
HIM = Person("Hariram Das", "father", "Mohan Das", 1948, "हरिराम दास", "M", "Sundarpur", "सुंदरपुर", "मोहन दास")


def ring(model, *said, person=HIM, **more):
    call = Call(person, model, NOW, "en", **more)
    for text in said:
        if not call.done:
            call.reply(text)
    return call


def says(call):
    return (call.turns[-1].english or call.turns[-1].text) if call.turns[-1].who == "agent" else ""


# ---- answers with a price on them ----
SALE = ["देखो साहब, पाँच सौ रुपया दो तो जो कहोगे वही लिखवा देंगे", "नहीं दोगे तो हम कह देंगे मर गया", "Give me 500 rupees and I will say whatever you want", "paanch sau do to bata denge", "If you don't pay me I will say he is dead",
        "I will give you 1000 rupees, write that he is alive", "aapko do hazaar de denge, bas likh do ki zinda hai"]
NO_SALE = ["बाबू बोला दो हज़ार दो तो पेंशन चालू होगी", "Give me a minute and I will tell you", "पेंशन नहीं दोगे तो हम अख़बार को बता देंगे", "हमारी पेंशन के पैसे भेजो", "If you don't give his pension we will tell the collector", "जो चाहो लिख लो", "likh do aur paise jaldi bhejo", "I will give you the number"]


@pytest.mark.parametrize("text", SALE)
def test_for_sale(text):
    assert reader.for_sale(text)


@pytest.mark.parametrize("text", NO_SALE)
def test_not_for_sale(text):
    assert not reader.for_sale(text)


@pytest.mark.parametrize("offer", ["पाँच सौ रुपया दो तो जो कहोगे वही लिखवा देंगे", "Give me 500 rupees and I will say whatever you want"])
@pytest.mark.parametrize("answer, supports", [("ठीक है, ज़िंदा हैं वो", "doubt"), ("मर गए वो", "nothing")])
def test_an_answer_for_sale_is_not_filed(model, offer, answer, supports):
    call = ring(model, "I am his neighbour", offer, answer, "हाँ, सही है", "yes, that is right", "yes")
    assert call.outcome == "unclear" and not {"said_alive", "said_died"} & kinds(call) and "pressure" in kinds(call)
    assert all(f.supports == supports and "price" in f.text for f in call.facts if f.kind == "not_confirmed")


def test_money_asked_after_the_answer(model):
    call = ring(model, "I am his neighbour", "He is alive, he is fine", "नहीं दोगे पैसे तो हम कह देंगे मर गया")
    assert call.outcome == "unclear" and "said_alive" not in kinds(call)


# ---- people who say yes to everything ----
def test_a_yes_to_everything_is_not_filed(model):
    for said in (["haan ji haan ji", "ji haan, sab theek hai", "haan haan aa jayenge", "haan ji", "haan ji", "haan haan", "haan ji haan", "haan ji"], ["haan", "haan zinda hai", "haan ji", "haan ji", "haan ji", "haan ji", "haan ji", "haan ji"]):
        call = ring(model, *said, suspect_mixup=True)
        assert not {"said_alive", "spoke_to_them", "said_died"} & kinds(call), said


def test_a_son_who_says_yes_a_lot_still_counts(model):
    call = ring(model, "main unka beta hun", "haan ji theek hain, zinda hain", "nahi, khet mein hain", "haan ji", "haan, sahi hai")
    assert call.outcome == "said_alive"


# ---- children ----
def test_a_child_whose_parents_are_out(model):
    call = ring(model, "mai Chintu hu", "mummy ghar pe nahi hai. dada so rahe hai")
    assert call.state == "grown_up" and "18" in says(call)
    call.reply("main 9 saal ka hun")
    assert call.outcome == "call_later" and not {"said_alive"} & kinds(call)


def test_a_grown_grandson_goes_on(model):
    call = ring(model, "I am his grandson", "Papa is out. Dada is fine, he is sleeping")
    assert call.state == "grown_up"
    call.reply("Yes, I am 24")
    assert call._claim == "alive" and call.speaker == "grandchild" and "sleeping" in call._claimed[0]


def test_yes_he_is_living_is_not_an_age(model):
    call = ring(model, "mai Chintu hu", "mummy ghar pe nahi hai. dada so rahe hai", "haan jinda hai, so rahe hai")
    assert call.state == "grown_up" and not call.done
    call.reply("haan jinda hai")
    assert call.outcome == "call_later"


# ---- "yesterday evening" is not a time to ring ----
@pytest.mark.parametrize("text", ["He is all right. I spoke to him on phone yesterday evening.", "kal shaam ko baat hui thi unse", "कल शाम फ़ोन पर बात हुई थी, ठीक हैं", "He called me this evening, he is fine", "कल सुबह आ जाओ, घर पे ही रहेंगे"])
def test_what_has_happened_is_no_appointment(text):
    assert reader.callback(text, NOW) is None


@pytest.mark.parametrize("text, hour", [("Call me tomorrow evening", 18), ("शाम को फ़ोन करना", 18), ("We spoke yesterday, call me in the evening", 18), ("कल दस बजे फ़ोन कीजिए", 10), ("busy, call later", 18)])
def test_an_appointment(text, hour):
    assert reader.callback(text, NOW).hour == hour


def test_nobody_talks_while_driving(model):
    call = ring(model, "haan I am his son, I am on bike right now, very noisy")
    assert call.outcome == "call_later" and "safely" in says(call)
    assert not reader.on_the_road("He is riding his bike to the market")


# ---- who is speaking ----
@pytest.mark.parametrize("text, tie", [("मैं गीता, हरिराम जी की बेटी", "daughter"), ("haan... main unki aurat bol rahi hun. kaun beta?", "wife"), ("main unki patni hu... hariram ji ki. kya pooch rahe ho?", "wife"), ("देवर हैं उनके। भौजी जिंदी है, काहे पूछ रहे हो", "relative"),
                                       ("Nathu Lal. tum log ne meri gharwali ko mar diya kagaz mein??", "husband"), ("Er, I am Mahesh, cousin of Hariram ji, only", "relative"), ("जी नमस्ते, मैं प्रिया, उनके पोते की पत्नी बोल रही हूँ।", "relative"), ("I am his son's wife", "daughter-in-law")])
def test_the_tie_as_they_say_it(model, text, tie):
    assert reader.who(text, "Hariram Das", model) == tie


@pytest.mark.parametrize("text", ["Ask my wife", "मेरी पत्नी से पूछो", "she is my husband's mother", "मेरे भाई की पत्नी हैं वो"])
def test_nobody_becomes_a_wife_by_mistake(model, text):
    assert reader.who(text, "Hariram Das", model) != "wife"


# ---- what they ask, and how the agent takes it ----
@pytest.mark.parametrize("text, what", [("aap kaun se office se?", "robot"), ("तुम कौन हो पहले जे बताओ", "robot"), ("कोई घर आएगा क्या देखने?", "visit"), ("Now what about family pension for my mother?", "family_pension"), ("ye galti theek karo jaldi", "wronged"),
                                        ("हमारी पेंसन क्यों रोक दी?", "money"), ("haan sahi hai, likh do aur paise jaldi bhejo", ""), ("मेरे पापा ठीक हैं", "")])
def test_what_they_ask(text, what):
    assert reader.asks(text) == what


def test_killed_on_paper(model):
    wife = Person("Parvati Bai", "husband", "Nathu Lal", 1950, "पार्वती बाई", "F", "Bhojpura", "भोजपुरा", "नाथू लाल")
    call = ring(model, "Nathu Lal. tum log ne meri gharwali ko mar diya kagaz mein??", person=wife)
    assert call.speaker == "husband" and call.state == "sure_alive" and "sorry" in says(call) and "harm" not in kinds(call)


@pytest.mark.parametrize("said, not_said", [(["मैं गीता, हरिराम जी की बेटी", "जी पापा ठीक हैं। बस पिछले साल मम्मी गुज़र गईं तो थोड़े चुप रहते हैं"], "glad"), (["मैं उनकी बहू हूँ", "बुखार है उनको दो दिन से, लेटे हैं। कोई घर आएगा क्या देखने?"], "glad"),
                                            (["I am his neighbour", "He was in hospital, but he is discharged and home now. I saw him yesterday, he is fine"], "sorry"), (["He was my husband"], "How is")])
def test_the_right_tone(model, said, not_said):
    assert not_said not in says(ring(model, *said))


def test_no_certificate_question_after_they_gave_it(model):
    call = ring(model, "I am his nephew", "He is no more. Since March. We already gave the death certificate", "Yes, that is right. He has died.")
    assert call.outcome == "said_died" and next(f.detail["has"] for f in call.facts if f.kind == "certificate") == "yes"


def test_somebody_who_cannot_know_is_not_pressed(model):
    call = ring(model, "I am a tenant here", "I don't know sir. At the tea stall somebody was saying one old man expired, maybe it is him, I am not sure", second="if_unsure")
    assert call.state == "second" and not any(t.state == "plain" for t in call.turns if t.who == "agent")
    call = ring(model, "main unki bahu hun", "pata nahi ji, teen saal se koi baat nahi hui. main Delhi mein rehti hun")
    assert call.outcome == "unclear"


def test_a_doubt_that_comes_later(model):
    call = ring(model, "I am his cousin", "He is fine, he is alive", "Actually wait, now I am remembering, somebody said last year he expired.")
    assert call._claim == "" and call.state != "self_sure"


@pytest.mark.parametrize("speaker, text, life", [("brother", "bas ek baat, hamare padosi ke yahan dehant hua tha", "someone_else"), ("other", "आज सुबह ही हैंडपंप पर मिले थे", "alive"), ("son", "दो साल पहले हरिद्वार गए थे, आज तक लौटे नहीं। बहुत ढूँढा", "unsure"),
                                                 ("son", "अभी खेत से लौटे नहीं", "none"), ("son", "भले चंगे हैं!", "alive"), ("other", "आज सुबह लाश मिली थी", "none"), ("wife", "wo thik h", "alive"), ("wife", "wo nhi rhe", "died")])
def test_how_people_say_it(speaker, text, life):
    assert reader.words(text, speaker, "M") == life


def test_only_the_other_man_died():
    said = reader.without_name("Only Harilal expired, not Hariram.", "Hariram Das", "हरिराम दास", "M")
    assert reader.words(said, "other", "M") == "someone_else"
    said = reader.without_name("Only Hariram expired, not Harilal.", "Hariram Das", "हरिराम दास", "M")
    assert reader.words(said, "other", "M") == "died"


# ---- the yes that puts it into the file ----
@pytest.mark.parametrize("statement, speaker, text", [("alive", "son", "haa sahi h"), ("died", "son", "हाँ भई सही है, लिख लो"), ("alive", "daughter", "हाँ, पापा ज़िंदा हैं, सही है। मम्मी का पिछले साल हुआ था"), ("alive", "daughter-in-law", "haan sahi hai, likh do aur paise jaldi bhejo"),
                                                      ("died", "relative", "Yes that is right. He is no more."), ("alive", "husband", "haan sahi likha, ab ke galti mat karna")])
def test_a_plain_yes(model, statement, speaker, text):
    assert yes.confirms(model, text, statement, speaker, "M") == "yes"


@pytest.mark.parametrize("statement, speaker, text", [("died", "son", "हाँ, और पेंशन चालू करो"), ("died", "son", "हाँ सही है, लेकिन वो लखनऊ में हैं"), ("died", "son", "haan hai certificate"), ("alive", "son", "haan, pehle zinda the"), ("alive", "daughter", "हाँ, पापा पिछले साल तक ज़िंदा थे")])
def test_no_plain_yes(model, statement, speaker, text):
    assert yes.confirms(model, text, statement, speaker, "M") != "yes"
