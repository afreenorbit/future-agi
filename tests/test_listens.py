"""The agent must not ask what the family has just told it."""

import pytest

from helpers import finish, kinds
from stillhere import reader
from stillhere.call import Person
from test_hard_replies import ring

OUT = ["She is fine, she has gone to the field", "she is no more living here, she moved to my brother", "She lives with my brother in Delhi now", "वो तो ठीक हैं, खेत पर गई हैं", "अम्मा ठीक हैं, भैया के यहाँ रहती हैं",
       "theek hai, khet me gayi hai", "maa thik hain, bade bhai ke paas rehti hain", "She's fine, she is sleeping", "She is not at home right now but she's fine", "ghar par nahi hai, bahar gayi hai", "She stays at my sister's place"]
HERE = ["She is fine, sitting here with me", "She lives with us", "She is at home", "Yes she is alive", "वो यहीं बैठी हैं", "ठीक हैं, मेरे पास रहती हैं", "mere saath rehti hain, theek hain", "ठीक हैं, खाना खा रही हैं"]


@pytest.mark.parametrize("reply", OUT)
def test_out(reply):
    assert reader.is_out(reply)


@pytest.mark.parametrize("reply", HERE)
def test_here(reply):
    assert not reader.is_out(reply)


@pytest.mark.parametrize("reply", ["yes she is fine, come on monday morning", "You can come any day", "कल सुबह आ जाइए", "kal subah aa jaiye", "Please send your officer tomorrow", "शाम को आ जाना घर"])
def test_a_day_for_the_officer(reply):
    assert reader.names_a_day(reply)


@pytest.mark.parametrize("reply", ["Yes, one minute", "She will come in the evening", "शाम को आएँगी", "She can come tomorrow", "हाँ, बुलाती हूँ", "come again?"])
def test_no_day_for_the_officer(reply):
    assert not reader.names_a_day(reply)


@pytest.mark.parametrize("reply", OUT)
def test_we_do_not_ask_for_her_when_she_is_out(model, reply):
    """"She has gone to the field." "Can she come to the phone now?" It must ask where and when instead."""
    call = ring(model, "I am her son", reply)
    if call.state == "sure_alive":                          # with the word list alone it may first ask outright
        call.reply("Yes")
    assert call.state == "visit" and any(w in call.turns[-1].text for w in ("Where and when", "कहाँ और कब"))
    call.reply("Come on Monday morning")
    if call.state == "status":                              # "she is no more living here": with the model on it asks once more, in plain words
        call.reply("She is living")
    assert "said_alive" in kinds(finish(call)) and any("Monday" in f.text for f in call.facts if f.kind == "visit_time")


def test_a_day_for_a_visit_is_not_her_at_the_phone(model):
    call = ring(model, "I am her son", "She is fine", "yes she is fine, come on monday morning")
    assert call.state != "self_sure" and any("monday" in f.text for f in call.facts if f.kind == "visit_time")
    assert "said_alive" in kinds(finish(call)) and not any(t.state == "visit" for t in call.turns)


def test_she_still_comes_to_the_phone(model):
    assert ring(model, "I am her son", "She is fine", "Yes, one minute").state == "self_sure"


@pytest.mark.parametrize("reply", ["She lives in our hearts", "She stays in our memories", "She lives with God now", "He lives on in his songs", "She has moved on", "She moved to a better place", "She has shifted to heaven"])
def test_living_in_our_hearts_is_no_sign_of_life(reply):
    assert reader.words(reply, "son", "F") != "alive"


# ---- is this really the pensioner? ----
@pytest.mark.parametrize("reply, name", [("Bhola Ram", "Bhola Ram"), ("Bhola", "Bhola Ram"), ("mere pita ka naam Bhola tha", "Bhola Ram"), ("My father's name is Bhola", "Bhola Ram"), ("late Shri Ram Prasad", "Ram Prasad"), ("राम प्रसाद। तीन महीने से पैसा नहीं आया", "Ram Prasad"),
                                         ("Unka naam? Arre Ram Prasad hi to hai", "Ram Prasad"), ("हमारे बाबूजी का नाम मोहन था", "Mohan Das"), ("Bhola. Bahut purani baat hai beta", "Bhola Ram")])
def test_the_name_is_given(reply, name):
    assert reader.gives_name(reply, name)[0]


@pytest.mark.parametrize("reply", ["arre nahi nahi, main Nathu nahi hu! main padosi Raju hu, bola to", "maine bola na, wo ghar pe nahi hai", "मैंने बोला ना, वो सो रहे हैं", "mein bola", "Shyam Lal"])
def test_i_told_you_is_not_bhola(reply):
    """"bola" is "told". It sounds like Bhola, and once it was enough to write down that we had spoken to the pensioner."""
    assert not reader.gives_name(reply, "Bhola Ram")[0]


@pytest.mark.parametrize("first", ["phone pe? wo sunte kam hai ji. aap aa ke dekh lo", "Yes"])
@pytest.mark.parametrize("second", ["arre nahi nahi, main Nathu nahi hu! main padosi Raju hu, bola to", "मैं नाथू नहीं हूँ, मैं पड़ोसी हूँ", "I am not Nathu, I am the neighbour. I told you", "Bhola Ram. But I am his neighbour"])
def test_a_neighbour_is_not_written_down_as_the_pensioner(model, first, second):
    nathu = Person("Nathu Ram", "father", "Bhola Ram", 1944, "नाथू राम", "M", "Dhanwar", "धनवार", "भोला राम")
    call = ring(model, "main to padosi hu ji, Raju", "chacha theek hai ji", first, person=nathu)
    if call.state == "self_sure":
        call.reply("Yes")
    if call.state == "self_check":
        call.reply(second)
        assert call.state == "visit" and call.speaker == "other"
    finish(call)
    assert "spoke_to_them" not in kinds(call)
