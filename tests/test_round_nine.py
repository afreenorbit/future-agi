"""What round nine taught us. The rules are meant to be general, so most sentences here are not the callers' own."""

from datetime import datetime

import pytest

from stillhere import heard, reader, yes
from stillhere.call import SAY, Call, Person

W = reader.WordsOnly()
NOW = datetime(2026, 12, 28, 10, 30)
KAMLA = Person("Kamla Devi", "husband", "Ram Prasad", 1948, "कमला देवी", "F", "Rampur Kalan", "रामपुर कलाँ", "राम प्रसाद")
SHIV = Person("Shivcharan Lal", "father", "Jagdish Lal", 1950, "शिवचरण लाल", "M", "Sundarpur", "सुंदरपुर", "जगदीश लाल")


def ring(person, *said, lang="en", **more):
    call = Call(person, W, NOW, lang, "", **more)
    for text in said:
        call.reply(text)
    return call


def says(call):
    return next(t.text for t in reversed(call.turns) if t.who == "agent")


# ---- a clear yes with more behind it ----
@pytest.mark.parametrize("text", ["Yes that's right, she is living. Please tell the officer to come after Holi.", "Yes, correct. Tell the pension office to send the letter to the new address.", "haan jivit hai", "ha shi h, zinda h"])
def test_the_english_word_the_is_no_past_tense(text):
    assert yes.confirms(None, text, "alive", "son", "F") == "yes" or yes.opens_with_yes(text, "alive", "son", "F")


@pytest.mark.parametrize("text", ["Yes, right. achhe the", "haan sahi hai, bahut achhe the.", "haan, yahi rehte the"])
def test_but_the_hindi_word_still_is(text):
    assert yes.confirms(None, text, "alive", "son", "M") != "yes"


def test_after_a_yes_to_a_death_nobody_is_asked_whether_she_lives():
    call = ring(KAMLA, "I am her daughter", "She passed away on Thursday", "Yes. That's right. She used to plait my hair every morning. What do I have to do for the death certificate?")
    assert "living" not in says(call) and "registrar" in " ".join(t.text for t in call.turns if t.who == "agent")


def test_what_came_with_the_yes_is_not_passed_over():
    call = ring(KAMLA, "I am her son", "She is alive", "No, she is asleep", "Any evening", lang="en")
    call.reply("Yes, that is right, she is living. And the thing about the fence of my neighbour, write that also")
    assert call.outcome == "said_alive" and "written down for the officer too" in says(call)


def test_a_bare_yes_gets_no_such_line():
    call = ring(KAMLA, "I am her son", "She is alive", "No, she is asleep", "Any evening", "Yes, that is right")
    assert call.outcome == "said_alive" and "too." not in says(call)


# ---- who has died ----
@pytest.mark.parametrize("text", ["बाबूजी को गुज़रे तो छह साल हो गए, अम्मा अकेली रहती हैं", "papa ko guzre do saal ho gaye", "पिताजी को मरे चार साल हो गए"])
def test_the_death_of_a_father_is_not_hers(text):
    assert reader.words(text, "daughter", "F") not in ("died", "both") and reader.other_loss(text, "daughter", "F")


def test_but_the_same_words_about_her_are():
    assert reader.words("माँ को गुज़रे दो साल हो गए", "daughter", "F") == "died"


@pytest.mark.parametrize("text", ["Everybody will tell you that he is dead, but listen first", "The whole village will say he has died"])
def test_what_everybody_will_say_is_hearsay(text):
    assert reader.words(text, "relative", "M") in ("unsure", "none")


def test_a_bought_death_certificate_says_nothing():
    assert reader.words("chacha ne paise dekar mrityu praman patra banwa liya, papa mere samne khana kha rahe hai", "son", "M") == "alive"
    assert reader.words("Can dead people talk on the phone? He is alive", "son", "M") == "alive"


# ---- who is speaking ----
@pytest.mark.parametrize("text", ["You are speaking to Shri Shivcharan Lal", "I am he! Shivcharan Lal.", "मैं... शिव... शिवचरण", "Shivcharan Lal, in person"])
def test_the_pensioner_says_so_in_many_ways(text):
    assert reader.says_self(text, "Shivcharan Lal", "शिवचरण लाल")


@pytest.mark.parametrize("text", ["You are speaking to Shivcharan Lal's son", "मैं... वो... शिवचरण का बेटा", "मैं उनका... शिवचरण जी का लड़का", "I am not he, Shivcharan Lal is my uncle"])
def test_and_others_do_not(text):
    assert not reader.says_self(text, "Shivcharan Lal", "शिवचरण लाल")


@pytest.mark.parametrize("text, sex, who", [("tum logo ne mere papa ko maar diya kagaz me", "M", "child"), ("you people killed my father on paper", "M", "child"), ("hum unke aadmi hai", "F", "husband"), ("hum unke aadmi hai", "M", ""), ("हाँ, खुद, मैं ही", "M", "self"), ("मैं ही उनकी देखभाल करती हूँ", "F", "")])
def test_who_after_all(text, sex, who):
    assert heard.who_after_all(text, sex) == who


# ---- the number may still be the right one ----
def test_somebody_who_is_still_thinking_is_told_whom_we_mean():
    call = ring(KAMLA, "इस नाम का यहाँ कोई नहीं है... एक मिनट, घर में सब छोटकी अम्मा बोलते हैं", lang="hi")
    assert not call.done and call.turns[-1].state == "which" and "राम प्रसाद" in says(call)


def test_a_plain_wrong_number_still_is_one():
    assert ring(KAMLA, "Wrong number. There is nobody of that name here").outcome == "wrong_number"
    assert ring(KAMLA, "ye mobile ki dukan hai, kamla devi koi nahi hai yaha", lang="hi").outcome == "wrong_number"


def test_nobody_minds_is_not_nobody_here():
    assert not heard.not_in_this_house("कमला को कोई दिक्कत नहीं है", "Kamla Devi", "कमला देवी") and not heard.not_in_this_house("Kamla Devi ghar pe hai, koi baat nahi", "Kamla Devi", "कमला देवी")


# ---- they do not know, or nobody knows ----
def test_somebody_who_is_not_sure_is_asked_when_they_last_saw_her():
    call = ring(KAMLA, "I am her niece", "I don't know, really", second="always")
    assert call.turns[-1].state == "last_seen"
    call.reply("At my wedding, two years ago")
    assert "last_seen" in {f.kind for f in call.facts} and call.state == "second"


def test_and_what_they_say_then_still_counts():
    call = ring(KAMLA, "I am her niece", "I don't know, really", "Oh wait, she is alive, she rang me on Sunday")
    assert call._claim == "alive"


@pytest.mark.parametrize("text", ["मेले में बिछड़ गईं, तब से लौटी नहीं", "She got lost in the crowd at the station, since then she has never returned", "bheed me chhut gayi, thane me report likhai hai"])
def test_missing_in_more_words(text):
    assert reader.is_missing(text, "daughter-in-law", "F")


@pytest.mark.parametrize("text, wanted", [("चार महीने से घर नहीं आए", True), ("6 mahine se dekha nahi unko", True), ("तीन महीने से पेंशन नहीं आई", False)])
def test_no_contact_in_more_words(text, wanted):
    assert reader.no_contact(text) == wanted


# ---- what they ask of the call itself ----
@pytest.mark.parametrize("text, wanted", [
    ("Is this about my father?", "why"), ("अम्मा का कुछ है क्या?", "why"), ("Kindly state your business", "why"),
    ("This is exactly how they cheat people", "fraud"), ("कोई भी बोल देता है कि दफ़्तर से हूँ", "fraud"),
    ("Is something wrong?", "trouble"), ("कोई बुरी ख़बर तो नहीं?", "trouble"), ("What will they do to the family?", "trouble"),
    ("My name should not come anywhere", "no_name"), ("मेरा नाम नहीं आना चाहिए", "private"), ("Don't write anything wrong about her", ""),
])
def test_questions_about_the_call(text, wanted):
    assert reader.asks(text) == wanted


def test_may_i_ask_first():
    call = ring(KAMLA, "Ramesh, her neighbour. Can I ask you something first?")
    assert "What would you like to ask" in says(call) and call.speaker == "other"
    call.reply("Will the police come?")
    assert call.turns[-1].state in ("how", "how_other") and not call.done


@pytest.mark.parametrize("text, asked, wanted", [
    ("How do I get a death certificate?", False, True), ("मृत्यु प्रमाण पत्र कहाँ से बनेगा?", False, True), ("No, how do we get it?", True, True), ("No, when do we get the pension?", True, False),
    ("How do we get it?", False, False), ("Who gives a death certificate to a living woman?", False, False),
])
def test_how_to_get_the_paper(text, asked, wanted):
    assert heard.wants_the_paper(text, asked) == wanted


def test_somebody_who_is_suspicious_twice_does_not_hear_the_same_twice():
    call = ring(KAMLA, "I know these tricks. Which office is this?", "Anybody can say pension office")
    assert "right to be careful" in call.turns[2].text and "check with the pension office first" in says(call)


# ---- manners ----
def test_somebody_who_says_goodbye_is_not_kept():
    call = ring(KAMLA, "I am her son", "She is alive and eating. That is all I will say.")
    assert call.turns[-1].state == "write_alive"
    call = ring(KAMLA, "I am her son", "She is alive", "No, she is eating. Good day.")
    assert call.turns[-1].state == "write_alive"


def test_no_buttons_for_somebody_who_does_not_want_them():
    call = ring(KAMLA, "What?", "I am not going to press any button. What is this?", "Hmm", "Hmm")
    assert not any("press" in t.text.lower() for t in call.turns[4:] if t.who == "agent")


def test_a_number_that_is_offered_is_taken():
    call = ring(KAMLA, "I am her grandson", "She is alive, she lives in Delhi now", "In Delhi, with my uncle. Shall I give you his number?")
    assert call.turns[-1].state == "second_please"
    call.reply("98765 43210")
    assert any(f.kind == "new_contact" for f in call.facts) and call.turns[-1].state == "write_alive"


def test_yes_to_everything_is_no_answer():
    assert heard.nods("हाँ जी हाँ जी, खंभा यहीं गड़ेगा, हाँ जी", True) and heard.nods("yes yes, very good, yes") and heard.nods("हाँ जी, हाँ जी, आ जाएगा, हो जाएगा")
    assert not heard.nods("हाँ जी हाँ, कल शाम को आइए", True) and not heard.nods("Yes, yes, I am her son") and not heard.nods("हाँ जी, घर पर ही हैं, हाँ", True) and not heard.nods("हाँ हाँ, मुकेश बोल रहा हूँ")


def test_and_such_a_call_is_not_drawn_out():
    call = ring(KAMLA, "हाँ जी, हाँ जी", "हाँ जी हाँ जी, सब बढ़िया", "हाँ जी, हाँ जी, हो जाएगा", lang="hi")
    assert call.outcome == "unclear" and len(call.turns) <= 7


def test_a_dying_phone_is_no_illness():
    call = ring(KAMLA, "Speak fast, my phone is dying", "I am her son. She is alive, she went to the market")
    assert "sorry" not in says(call)


def test_nobody_is_told_that_we_did_not_understand():
    for key, texts in SAY.items():
        assert "did not understand" not in texts[0] and "could not understand" not in texts[0] and "समझ नहीं" not in texts[1], key


def test_sorrow_is_not_skipped_when_a_question_came_with_the_death():
    call = ring(KAMLA, "I am her son. My mother has passed away. Why are you calling?")
    assert "I am very sorry" in says(call)
