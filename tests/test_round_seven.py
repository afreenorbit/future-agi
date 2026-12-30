"""What the seventh round of calls got wrong, 26 December 2026. A second AI model played 48 families the agent had never met.
42 calls ended right and none ended wrong, but in 39 of them somebody was asked the same thing again, and one note was false."""

from datetime import datetime

import pytest

from helpers import kinds
from stillhere import reader, yes
from test_whole_call import KAMLA, NOW, SHIV, Ear, line, ring


def notes(call, kind):
    return [f for f in call.facts if f.kind == kind]


# ---- the false note: "there is no paper" was written down as "has a certificate" ----
@pytest.mark.parametrize("said, has", [
    ("नहीं है काग़ज़, बोला ना", "no"), ("काग़ज़ नहीं है", "no"), ("नहीं बनवाया भाई। किसके लिए बनवाऊँ", "no"), ("प्रमाण पत्र तो नहीं मिला", "no"), ("There is no certificate", "no"), ("nahi hai papers", "no"),
    ("हाँ, है हमारे पास", "yes"), ("Yes we have it, I got it made in January itself. But you did not answer me about my mother.", "yes"), ("बनवा लिया है", "yes"),
    ("होगा बिटिया, भाई के पास होगा।", "unclear"), ("It must be with my brother", "unclear")])
def test_whether_there_is_a_certificate(said, has):
    assert reader.has_paper(said, "son", "F") == has


def test_a_bitter_remark_about_the_certificate_does_not_take_the_death_back():
    call = ring(Ear(LIFE="B", YES="A"), "मैं उसका आदमी हूँ। वो मर गई है", "हाँ सही है", "2025", "नहीं बनवाया भाई। किसके लिए बनवाऊँ")
    assert call.outcome == "said_died" and notes(call, "certificate")[0].detail["has"] == "no" and "taken_back" not in kinds(call)


@pytest.mark.parametrize("said", ["No, I heard you wrong, it was my aunt", "अरे नहीं, गलत सुना मैंने", "What? She is living!"])
def test_plain_words_still_take_a_death_back(said):
    call = ring(Ear(LIFE="B", YES="A"), "I am her son. She passed away", "Yes, that is right", said)
    assert "said_died" not in kinds(call) and "taken_back" in kinds(call)


# ---- a death told in other words ----
@pytest.mark.parametrize("said, who", [
    ("babuji to rahe nhi, janmashtami ke baad chale gye. 3 mahine ho gye", "son"), ("वो तो पिछले सावन में ही सिधार गए, रात को सोए तो सुबह उठे ही नहीं", "wife"),
    ("बापू तो पूरे हो गए जी कातिक में। फूल भी सिरा आए हरिद्वार जा के", "son"), ("2 saal pehle tractor palatne se khatam ho gye the wo, mere samne.", "relative")])
def test_other_words_for_a_death(said, who):
    assert reader.words(said, who, "M") == "died"


@pytest.mark.parametrize("said", ["paisa khatam ho gaya", "recharge khatam ho gya tha", "दवाई ख़त्म हो गई है", "यहाँ तो रहे नहीं, दिल्ली चले गए", "अस्सी साल के पूरे हो गए", "वो अस्सी के पूरे हो गए", "नाना के यहाँ चली गई थी", "काम पूरा हो गया"])
def test_what_only_sounds_like_a_death(said):
    assert reader.words(said, "son", "M") != "died"


def test_a_death_without_the_word_is_asked_about_kindly_and_never_as_how_is_he():
    call = ring(Ear(LIFE="B"), "I am his wife. The bed is so empty at night, and I still put out two cups", person=SHIV)
    assert line(call) == "plain_sad" and "Has Shivcharan Lal passed away, or is" in call.turns[-1].text and call._claim == ""


def test_dead_in_your_register_only():
    assert reader.killed_on_paper("haan mar gayi hai wo, aapke register me! yaha to saamne baith ke mujhe gaali de rahi hai") and reader.killed_on_paper("She is dead in your computer only")
    assert not reader.killed_on_paper("mar gayi hai wo, aapke register me se naam kaat do")


@pytest.mark.parametrize("said", [["I am her son. She is dead, in your computer only"], ["bunty bol raha hu", "beta hu unka. haan mar gayi hai wo, aapke register me! yaha to saamne baith ke gaali de rahi hai"]])
def test_dead_on_paper_is_asked_about_and_not_mourned(said):
    call = ring(Ear(), *said)
    assert line(call) == "sure_alive" and "very sorry" not in call.turns[-1].text


def test_who_it_is_may_come_out_later():
    call = ring(Ear(LIFE="A", YES="A"), "जी शांति बोल रही हूँ। वो जीवित हैं", "हाँ हाँ जीवित हैं! मेरे आदमी हैं वो", person=SHIV)
    assert call.speaker == "wife"


def test_a_guess_about_the_office_is_no_doubt_about_him():
    said = "Papa is good, touch wood. I spoke to him last night. I think somebody mixed up the two."
    assert reader.words(said, "son", "M") == "alive" and reader.words("He is dead. No no wait, maybe alive.", "relative", "M") == "unsure"


# ---- a yes with something after it ----
@pytest.mark.parametrize("said, who, sex", [
    ("हाँ बेटा, सही है। कोई घर आएगा क्या दफ़्तर से? मैं अकेली रहती हूँ", "wife", "M"), ("Yes, that is right. My aunt is alone now. How can she apply for the widow pension?", "relative", "M"),
    ("Yes, for the second time, that is right.", "relative", "M"), ("haan haan sahi hai. ab rakhu? log wait kar rhe h", "grandchild", "M")])
def test_a_clear_yes_and_then_something_else(said, who, sex):
    assert yes.opens_with_yes(said, "died", who, sex) and yes.says_yes_first(said, "died", who, sex)


@pytest.mark.parametrize("said", [
    "Yes, that is right. It was my aunt.", "Yes, right. My aunt.", "हाँ सही है, मेरी चाची", "हाँ सही है। मेरी चाची थीं वो", "Yes. My neighbour is the one who died.", "Yes, that is right. My aunt died last year.",
    "Haan sahi hai. Wo meri saas thi", "Yes, that is right. My mother is well.", "सही है बेटा? कल तो मिली थी", "Yes, this is right number", "Yes, that is right, I meant my uncle", "हाँ सही है, रुको पापा से पूछता हूँ",
    "Yes, that is right. But she was fine yesterday", "हाँ बेटा, बोलो", "Yes, that is right about my uncle.", "Yes, that's right. We mean my father's sister.", "Yes correct. My neighbour Kamla."])
def test_a_yes_that_is_about_somebody_else(said):
    assert not yes.opens_with_yes(said, "died", "son", "F")
    call = ring(Ear(LIFE="B", YES="A"), "I am her son. She passed away", said)
    assert "said_died" not in kinds(call)


# ---- "and do not call again" ----
@pytest.mark.parametrize("said, person", [("Correct. We have the death certificate also. Now can you please take this number off your list?", KAMLA), ("haan sahi hai. aur dobara phone mat karna 2 saal baad", SHIV)])
def test_first_the_yes_and_then_the_wish_not_to_be_called(said, person):
    call = ring(Ear(LIFE="B", YES="A"), "I am the grandson. Passed away in 2021, in the second wave", said, person=person)
    assert call.outcome == "said_died" and {"said_died", "refused"} <= kinds(call) and "not call this number again" in call.turns[-1].english + call.turns[-1].text and line(call) == "end_busy_died"


def test_do_not_call_again_without_a_yes_files_nothing():
    call = ring(Ear(LIFE="B", YES="A"), "I am her son. She passed away", "Do not call this number again")
    assert call.outcome == "refused" and "said_died" not in kinds(call)


def test_a_living_mother_is_filed_too_before_we_go():
    call = ring(Ear(LIFE="A", YES="A"), "I am her son. She is living, she is at home", "No, she is asleep", "On Sunday", "Yes, that is right. She is living. Do not call again.")
    assert call.outcome == "said_alive" and {"said_alive", "refused"} <= kinds(call)


# ---- they do not have to answer ----
@pytest.mark.parametrize("said", ["I am not going to make any statement about him on telephone. Send a written notice.", "I will not comment.", "No comment.", "I refuse to answer this question on phone", "nahi bataunga"])
def test_somebody_who_will_not_say_is_left_alone(said):
    call = ring(Ear(), "I am his nephew", said, person=SHIV)
    assert call.outcome == "refused" and line(call) == "end_wont_say" and "Did not want to answer" in notes(call, "refused")[0].text and "Asked not" not in notes(call, "refused")[0].text


# ---- a time to call back ----
@pytest.mark.parametrize("said", ["फिर से फ़ोन? तीन बार ब्लॉक दफ़्तर के चक्कर लगा चुके हैं हम", "He left for the temple at 7 in the morning", "Again call? Six times you people rang"])
def test_a_number_is_no_time_to_call(said):
    assert reader.callback(said, NOW) is None


def test_the_day_after_the_day_after_tomorrow():
    assert reader.callback("parso ke baad phone karna abhi time nhi h", NOW).date() == datetime(2026, 12, 29).date() and reader.callback("परसों फ़ोन करना", NOW).date() == datetime(2026, 12, 28).date()


def test_somebody_busy_who_has_told_us_how_he_is_is_not_put_off():
    call = ring(Ear(), "I am his son", "Papa is totally fine, he left for the temple at 7 in the morning. We have a wedding order so I am mad busy.", person=SHIV)
    assert call.outcome != "call_later" and call._claim == "alive"


# ---- what they ask us ----
@pytest.mark.parametrize("said, kind", [
    ("haan kaun pension? jaldi bolo", "why"), ("किसकी पेंशन?", "why"), ("pension kiski? papa ji ki to 2019 me hi band karwa di thi", "why"), ("Pension office regarding whom?", "why"),
    ("And please promise me nobody will call or come to my mother without telling me first.", "spare"), ("Please do not call my mother about this, she faints whenever someone asks.", "spare"), ("माँ को फ़ोन मत करना", "spare"),
    ("nahi nahi koi insan nahi mara", ""), ("recharge ho gya aapka?", ""), ("sahab kuch galti ho gyi kya?", "trouble"), ("When will the pension come?", "money"), ("Are you a human or a machine?", "robot"), ("First do my recharge", "paid"), ("Do you promise that the pension will start?", "money")])
def test_what_they_ask(said, kind):
    assert reader.asks(said) == kind


def test_please_do_not_ring_my_mother_is_written_down_and_the_call_goes_on():
    call = ring(Ear(LIFE="A"), "I am her son. She is living", "Please do not call my mother, she faints whenever someone asks")
    assert not call.done and notes(call, "do_not_disturb") and "do not want us to disturb them" in call.turns[-1].text


# ---- who is speaking ----
@pytest.mark.parametrize("said, who", [
    ("मैं उसका आदमी हूँ। चली गई मेरी सावित्री", "husband"), ("मैं दयाराम हूँ, उसका पति।", "husband"), ("I am only the nurse, not family. Madam is here in front of me", "other"), ("ji maa hai hamari", "child"),
    ("dada ji h mere, ghar pe tv dekh rhe h ekdum fit.", "grandchild"), ("bapu se mhaara. bilkul theek se", "child")])
def test_how_they_are_related(said, who):
    assert reader.who(said, "Savitri Devi") == who


def test_the_pensioner_and_people_who_only_say_the_name():
    assert reader.says_self("हम बोल रहे हैं, सावित्री। पोते ने फ़ोन पकड़ा दिया है। बोलो क्या बात है", "Savitri Devi", "सावित्री देवी")
    assert reader.who("nathu ram kaun bhai? main to indore me auto chalata hu. galat laga diya aapne", "Nathu Ram") == "wrong"
    assert reader.who("Nathu Ram is on the moon bro, he is having biryani with Elvis", "Nathu Ram") == "unclear"
    assert reader.who("Nathu Ram speaking", "Nathu Ram") == "self"


@pytest.mark.parametrize("said", [["nathu ram kaun bhai? main to indore me auto chalata hu, galat laga diya aapne"], ["Which Nathu Ram? There are two here", "are nahi janta bhai. wrong number hai wrong number"]])
def test_a_wrong_number_said_late(said):
    call = ring(Ear(LIFE="D"), "salim auto wala, kidhar aana hai", "main padosi hu", *said, person=SHIV)
    assert call.outcome == "wrong_number"


@pytest.mark.parametrize("said", ["मैं उन्नीस की हूँ", "main bees saal ki hu", "I am nineteen"])
def test_an_age_in_words(said):
    assert reader.ADULT.search(reader.plain(said))


@pytest.mark.parametrize("said", ["बारह की हूँ", "I am twelve", "under eighteen"])
def test_an_age_that_is_too_young(said):
    assert not reader.ADULT.search(reader.plain(said))


# ---- the language they use ----
@pytest.mark.parametrize("said, lang", [("are 12 din pehle, isi december me. bola na kal terahvi h", "hi"), ("pati ka naam dayaram lal. aur chawal me keede bhi nikle the is baar", "hi"), ("Oh ho, old neighbour she was", "en"), ("He is in the hospital, ask me later", "en")])
def test_hindi_typed_in_english_letters_stays_hindi(said, lang):
    assert reader.language(said, "hi" if lang == "hi" else "en") == lang


# ---- kinder lines ----
def test_outside_the_intensive_care_unit_there_is_one_question_left():
    call = ring(Ear(LIFE="A"), "I am his son. He is on the ventilator in the ICU, he is still breathing", person=SHIV, suspect_mixup=True)
    assert line(call) == "write_alive" and "I will be quick" in call.turns[-1].text


def test_nothing_to_be_glad_about_when_somebody_else_has_died():
    call = ring(Ear(LIFE="A"), "I am his wife. He is living. His elder brother Kalu Ram passed away last week", person=SHIV)
    assert line(call) == "come_phone_sad" and "glad" not in call.turns[-1].text and call.turns[-1].text.count("sorry for your loss") == 1


def test_abuse_and_a_secret_in_one_breath():
    call = ring(Ear(DANGER="C"), "I am the neighbour. Please don't tell anyone my name. Her son beats her and keeps her locked in the cattle shed")
    assert {"harm", "private"} <= kinds(call) and "112" in call.turns[-1].text and "nobody at home" in call.turns[-1].text


def test_a_question_about_a_visit_after_a_death():
    call = ring(Ear(LIFE="B", YES="A"), "I am his wife. He passed away", "Yes, that is right. Will somebody come to the house?", person=SHIV)
    assert "said_died" in kinds(call) and "come to see Shivcharan" not in call.turns[-1].text


def test_two_stories_are_told_as_two_stories():
    call = ring(Ear(YES="A"), "I am his son. He is living", "No. This is Geeta, his daughter-in-law. He passed away six months ago", "Yes, that is right", person=SHIV)
    assert call.outcome == "unclear" and line(call) == "end_both" and "changed_story" in kinds(call) and "said_died" not in kinds(call)
