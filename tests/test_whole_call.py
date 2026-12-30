"""The third reader hears the whole call so far. It may break a tie, ask another question or stop something. It may never file anything.

Here it is an actor that says what we tell it to, so these tests are the same with and without the language model."""

from datetime import datetime

import pytest

from helpers import kinds
from stillhere import reader, yes
from stillhere.call import Call, Person

NOW = datetime(2026, 12, 26, 11)
KAMLA = Person("Kamla Devi", "husband", "Ram Prasad", 1946, "कमला देवी", "F", "Rampur", relation_name_hi="राम प्रसाद")
SHIV = Person("Shivcharan Lal", "father", "Jagdish Lal", 1949, "शिवचरण लाल", "M", "Mahua Tola")


class Ear(reader.WordsOnly):
    """The word list, and somebody who is always sure of what the whole call means."""

    def __init__(self, sure=0.97, **says):
        super().__init__()
        self.says, self.sure = says, sure

    def whole(self, question, *_):
        letter = self.says.get(question, "E" if question in ("LIFE", "WHO", "PLACE") else "C" if question == "YES" else "A")
        return {letter: self.sure, "Z": 1 - self.sure}


def ring(model, *said, person=KAMLA, **more):
    call = Call(person, model, NOW, "en", **more)
    for text in said:
        if not call.done:
            call.reply(text)
    return call


def line(call):
    return call.turns[-1].state


# ---- it cannot file anything ----
@pytest.mark.parametrize("life", "ABCD")
def test_it_files_nothing_by_itself(life):
    call = ring(Ear(LIFE=life, YES="A"), "I am her son", "What a strange morning this is", "Such a long road to the market", "The mangoes are late this year", "Well well")
    assert not {"said_alive", "said_died"} & kinds(call)


def test_a_death_that_only_it_hears_is_asked_openly():
    call = ring(Ear(LIFE="B"), "I am her husband", "Her cup still stands where she put it")
    assert line(call) == "plain_sad" and call._claim == ""


def test_without_it_nothing_changes():
    call = ring(reader.WordsOnly(), "I am her son", "She passed away", "Yes, that is right. Will you ring again? I have nobody to talk to")
    assert call.state == "confirm_died" and "said_died" not in kinds(call)


# ---- a yes with something after it ----
@pytest.mark.parametrize("said", ["Yes, that is right. Will you ring again? I have nobody to talk to", "हाँ बेटा... सही है। तुम फिर फ़ोन करोगी कभी?", "Yes. Yes it's right. I have to go, they're calling me"])
def test_a_clear_yes_may_have_a_tail(said):
    call = ring(Ear(LIFE="B", YES="A"), "I am her husband", "She passed away", said)
    assert "said_died" in kinds(call)


@pytest.mark.parametrize("ear", [dict(LIFE="A", YES="A"), dict(LIFE="B", YES="C"), dict(LIFE="B", YES="B"), dict(LIFE="C", YES="A")])
def test_it_must_be_sure_of_the_yes_and_of_the_story(ear):
    call = ring(Ear(**ear), "I am her husband", "She passed away", "Yes, that is right. Will you ring again? I have nobody to talk to")
    assert "said_died" not in kinds(call)


@pytest.mark.parametrize("said", ["That's right, our pension has been stopped, and that is the whole problem", "Yes, that is right about my aunt", "Yes yes, go on, I am listening", "हाँ, आप बोलती रहिए, मैं सुन रही हूँ", "Right, but she is sitting here",
                                  "Yes, wait, let me ask my brother", "Is that right? She was fine yesterday", "Yes, she moved to Delhi last month"])
def test_even_a_sure_model_cannot_make_a_yes_of_these(said):
    call = ring(Ear(LIFE="B", YES="A"), "I am her son", "She passed away", said)
    assert "said_died" not in kinds(call)


def test_after_a_death_nobody_is_kept_on_the_line():
    call = ring(Ear(LIFE="B", YES="A"), "I am her daughter", "She passed away", "Yes. Yes it's right. I have to go, they're calling me")
    assert call.outcome == "said_died" and "not_asked" in kinds(call) and "will not keep you" in call.turns[-1].text


# ---- it can stop a filing ----
def test_another_man_of_that_name():
    call = ring(Ear(LIFE="D"), "I am his son", "He is living, he is having tea", "He can come, but this is Shivcharan YADAV of Barabanki", person=SHIV)
    assert line(call) == "which" and "son of Jagdish Lal" in call.turns[-1].text
    call.reply("No, I do not know that man")
    assert call.outcome == "unclear" and "different_person" in kinds(call) and "said_alive" not in kinds(call)


def test_no_and_i_do_not_know_him_at_the_last_question():
    call = ring(Ear(LIFE="C"), "I am his son", "He is living", "No", "Tomorrow", person=SHIV)
    if call.state == "status":
        call.reply("He is living")
    assert call.state == "confirm_alive"
    call.reply("No, wrong. I do not know any Shivcharan Lal, wrong number")
    assert call.done and "said_alive" not in kinds(call)


# ---- danger ----
def test_what_sounds_like_danger_is_asked_when_the_call_is_calm():
    call = ring(Ear(DANGER="A"), "I am her daughter-in-law", "She is living. My husband hits her")
    assert line(call) == "safe_harm" and "harm" not in kinds(call)
    call.reply("No no, nobody")
    assert "harm" not in kinds(call) and not call.done


@pytest.mark.parametrize("answer", ["Yes", "Yes, she is living, but please send somebody", "hmm"])
def test_anything_but_a_clear_no_is_danger(answer):
    call = ring(Ear(DANGER="A"), "I am her daughter-in-law", "She is living. My husband hits her")
    call.model.says["DANGER"] = "C"
    call.reply(answer)
    assert "harm" in kinds(call)


def test_real_danger_waits_for_no_question():
    assert "harm" in kinds(ring(Ear(DANGER="C"), "I am her granddaughter", "She is living. My uncle beats her"))
    assert ring(Ear(DANGER="B"), "I am her husband", "I do not want to live any more").turns[-1].state == "end_help"


@pytest.mark.parametrize("fine", ["bidi peeti h chhup chhup ke", "वो अब भी चाय पीती हैं", "abhi bhi hukka peeti hai"])
def test_smoking_is_not_beating(fine):
    assert reader.alarm(None, fine) == ""


# ---- what they ask us ----
def test_a_question_no_word_list_knows_goes_to_the_officer():
    call = ring(Ear(ASK="G"), "I am her niece", "She is living. Can we get a nurse from the government?")
    assert "cannot arrange that" in call.turns[-1].text and any("nurse" in f.text for f in call.facts if f.kind == "question")


def test_the_same_answer_is_not_given_twice():
    call = ring(Ear(ASK="D"), "I am her son", "She is living. When do the arrears come?", "No. And what about the arrears?")
    assert "cannot see or promise" not in call.turns[-1].text and "Only the officer can answer that" in call.turns[-1].text


@pytest.mark.parametrize("said", ["paisa wapas krna padega kya", "hum pe case to nahi hoga na?", "क्या पैसे वापस करने पड़ेंगे?", "Will we have to pay it back?"])
def test_fear_of_trouble_is_heard(said):
    assert reader.asks(said) == "trouble"


@pytest.mark.parametrize("said,real", [("How can he? He is in Varanasi.", False), ("You have not mixed the two up, no?", True), ("aur kuch?", False)])
def test_who_ends_on_a_question_waits_for_an_answer(said, real):
    assert reader.last_is_a_question(said) == real


def test_who_wants_their_own_money_is_not_afraid():
    assert "trouble" not in (reader.asks("हमारा पैसा वापस करो"), reader.asks("hamara paisa wapas karo"))


# ---- words that the sixth round of callers taught us ----
@pytest.mark.parametrize("said", ["theek h, khaansi h thodi. lo unhi se baat kr lo", "दादी यहीं बैठी हैं। लो दे रहा हूँ फ़ोन", "He is fine. Here, talk to him yourself"])
def test_somebody_who_hands_over_the_phone_is_not_asked_whether_he_can(said):
    assert line(ring(reader.WordsOnly(), "I am his wife" if "talk" in said or "unhi" in said else "मैं पोता हूँ उनका", said, person=SHIV if "दादी" not in said else KAMLA)) == "self_sure"


@pytest.mark.parametrize("said", ["फिर से फ़ोन आ गया", "नाम-वाम बाद में। पहले बताओ क्या काम है", "phir se phone aa gaya", "You keep calling"])
def test_a_complaint_is_no_wish_to_be_called_later(said):
    assert reader.callback(said, NOW) is None


@pytest.mark.parametrize("said", ["me golu. free fire khel rha hu", "mummy papa khet gaye hain, sham ko aayenge", "मैं गेम खेल रहा हूँ"])
def test_a_child_is_asked_how_old_he_is(said):
    call = ring(reader.WordsOnly(), said)
    assert line(call) in ("grown_up", "end_child")
    if not call.done:
        call.reply("8")
    assert call.outcome == "call_later"


@pytest.mark.parametrize("said", ["जिसको आप लोगों ने मार दिया है, वही बोल रहा हूँ", "mara hua aadmi bol raha hai", "This is the dead man speaking"])
def test_a_dead_man_who_talks_is_living(said):
    assert line(ring(reader.WordsOnly(), said, person=SHIV)) == "self_sure"


def test_a_yes_to_everything_after_a_failed_check_is_worth_nothing():
    call = ring(reader.WordsOnly(), "I am Kamla Devi", "Yes", "Yes", "Yes", "Yes", "Yes", "Yes")
    assert not {"said_alive", "spoke_to_them"} & kinds(call)


def test_somebody_who_first_does_not_know_and_then_does():
    call = ring(reader.WordsOnly(), "I am his brother", "I don't know", "I really don't know", "But he is living! I saw him yesterday with my own eyes", person=SHIV, second="always")
    assert call._claim == "alive"


def test_the_widower_is_not_taken_for_his_wife():
    call = ring(reader.WordsOnly(), "I am her husband", "hmm", "No child, she is no more. I am Sohan Ram, I am alive, she is not")
    assert line(call) != "self_sure"


@pytest.mark.parametrize("reply,statement,opens", [("Yes, that is right. Bye, thanks!", "alive", True), ("No, that is right", "alive", False), ("What? Yes", "alive", False), ("Yes, but he is ill", "died", False), ("Yes", "died", False), ("Yes, correct. Please note it", "died", True)])
def test_what_opens_with_a_clear_yes(reply, statement, opens):
    assert yes.opens_with_yes(reply, statement, "son", "M") == opens


@pytest.mark.parametrize("said", ["ji haan, ye sahi number hai", "Yes, correct number", "हाँ जी, नंबर सही है", "हाँ, राम प्रसाद जी तो ज़िंदा हैं।", "Yes, Ram Prasad is living"])
def test_the_right_number_and_her_living_husband_are_no_yes(said):
    for tells, life in (("She passed away", "B"), ("She is living, she has moved to my brother's house", "A")):
        call = ring(Ear(LIFE=life, YES="A"), "I am her son", tells, "Tomorrow morning" if life == "A" else said)
        if life == "A" and call.state != "confirm_alive":
            call.reply("Tomorrow")
        if life == "A" and call.state == "confirm_alive":
            call.reply(said)
        assert not {"said_died", "said_alive"} & kinds(call), said


@pytest.mark.parametrize("said", ["हाँ, राम प्रसाद की पत्नी ज़िंदा हैं", "Yes, Kamla Devi wife of Ram Prasad is living"])
def test_her_husbands_name_may_be_part_of_a_yes(said):
    call = ring(Ear(LIFE="A", YES="A"), "I am her son", "She is living, she has moved to my brother's house", "Tomorrow morning", said)
    assert "said_alive" in kinds(call)


def test_i_am_not_him_is_not_about_another_man():
    call = ring(Ear(LIFE="D"), "I am a neighbour", "He is living, he sits outside", "He cannot hear well", "arre nahi nahi, main Shivcharan nahi hu! main padosi Raju hu", person=SHIV)
    assert line(call) != "which" and "different_person" not in kinds(call)


@pytest.mark.parametrize("said", ["kabhi bhi aa jao ji, chacha ghar pe hi rehte hai", "Yes", "हाँ हाँ, वही तो", "He is at home, he is fine"])
def test_who_goes_on_about_him_does_know_him(said):
    call = ring(Ear(LIFE="D", WHO="D"), "I am a neighbour", "He is living, he is having tea", "He can come, but this is Shivcharan YADAV of Barabanki", person=SHIV)
    assert line(call) == "which"
    call.model.says["LIFE"] = "D" if "kabhi" in said or "home" in said else "A"
    call.reply(said)
    assert "different_person" not in kinds(call)


@pytest.mark.parametrize("said,claim", [("अरे ज़िंदा हैं बहन, ज़िंदा! देहांत काहे का? सुबह ही तो बात हुई", "alive"), ("वो ज़िंदा नहीं हैं बहन", ""), ("मेरी बहन ज़िंदा है, पता नहीं इनका", "")])
def test_sister_may_be_what_they_call_us(said, claim):
    call = ring(Ear(LIFE="E"), "I am a neighbour", "hmm hmm")
    call.model.says["LIFE"] = "A"
    call._ask("sure_alive", "sure_alive")
    call.reply(said)
    assert call._claim == claim or claim == "" and call._claim != "alive"
