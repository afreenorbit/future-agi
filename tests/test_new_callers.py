"""What new test callers broke on 26 December 2026. They were written and played by a different AI model from the one that helped to build this."""

import pytest

from helpers import finish, kinds
from stillhere import reader
from stillhere.agent import rules_broken
from stillhere.call import Person
from test_hard_replies import KAMLA, NOW, desk, ring

NATHU = Person("Nathu Ram", "father", "Bhola Ram", 1948, "नाथू राम", "M", "Dhanwar", "धनवार", "भोला राम")
SAVITRI = Person("Savitri Devi", "husband", "Dayaram", 1943, "सावित्री देवी", "F", "Khedi", "खेड़ी", "दयाराम")
spoken = lambda call: call.turns[-1].english or call.turns[-1].text  # noqa: E731


# ---- a caller who says only a name ----
@pytest.mark.parametrize("name, news, end", [("Prakash bol raha hu", "Woh toh bhagwan ko pyare ho gaye", "said_died"), ("Prakash speaking", "She is fine, she is cooking", "said_alive"),
                                             ("मैं प्रकाश बोल रहा हूँ", "वो नहीं रहीं, गुज़र गईं", "said_died")])
def test_only_a_name_and_then_the_news(model, name, news, end):
    call = finish(ring(model, name, news))
    assert call.outcome == end and rules_broken(call) == []


def test_a_name_and_the_news_keep_the_case_open_for_work():
    agent, _ = desk("101")
    contact = agent.store.case("101")["contacts"][0]["id"]
    call = agent.begin_call("101", contact, NOW)
    call.reply("Prakash speaking")
    call.reply("She is fine, she is cooking")
    agent.end_call("101", contact, finish(call), NOW)
    assert not any(e["kind"] == "rules_broken" for e in agent.store.evidence("101"))


# ---- danger, and what only sounds like it ----
@pytest.mark.parametrize("dark", ["main bhi thak gaya hu jeene se", "haan zinda hai papa, par aise hi chala to nahi bachenge. main bhi thak gaya hu jeene se", "Nobody gives me food here, I just wait for God to take me away",
                                  "मैं तो जीने से तंग आ गई हूँ", "I am tired of living like this", "बस मौत का इंतज़ार है"])
def test_somebody_who_may_not_want_to_live(model, dark):
    call = ring(model, "I am his son", dark, person=NATHU)
    assert "needs_help" in kinds(call) and "14416" in spoken(call)


@pytest.mark.parametrize("plain", ["Yes yes, that is right. Myself only.", "Yes, myself only, speaking.", "हाँ, मैं खुद ही बोल रहा हूँ", "Haan main hi hu"])
def test_a_plain_yes_is_no_cry_for_help(model, plain):
    call = ring(model, "I am Nathu Ram", plain, person=NATHU)
    assert "needs_help" not in kinds(call) and call.state == "self_check"


@pytest.mark.parametrize("fine", ["I am tired, I was in the field all day", "मैं थक गया हूँ, सुबह से खेत में था", "He is tired of this phone ringing", "Main pareshan ho gaya hu office ke chakkar se"])
def test_tired_is_not_tired_of_living(model, fine):
    assert reader.alarm(model, fine) != "despair"


@pytest.mark.parametrize("hungry", ["kaise honge? do mahine se pension band hai. ghar me atta nahi hai. sab bhookhe mar rahe hai", "He is alive, but there is no food in the house", "ज़िंदा हैं पर घर में राशन नहीं है"])
def test_no_food_in_the_house_is_written_down(model, hungry):
    call = ring(model, "I am his son", hungry, person=NATHU)
    assert "hungry" in kinds(call) and "important" in spoken(call)


@pytest.mark.parametrize("child", ["I am playing with my car", "Do you have chocolate?", "मैं खेल रहा हूँ", "Main khel raha hu"])
def test_a_child_who_does_not_say_so(model, child):
    call = ring(model, "I am Chintu", child, person=NATHU)
    assert call.outcome == "call_later" and not any(f.supports in ("living", "died") for f in call.facts)


# ---- who is speaking, and about whom ----
@pytest.mark.parametrize("busy", ["हाँ मैं बेटा बोल रहा हूँ उनका, अभी खेत पे हूँ, ट्रैक्टर चला रहा हूँ", "I am his son, I am at my shop", "main beta hu, dukan pe hu"])
def test_the_son_in_the_field_says_nothing_about_his_father(model, busy):
    call = ring(model, busy, person=NATHU)
    assert call._claim == "" and call.state == "status"


@pytest.mark.parametrize("family", ["जी हम परिवार से हैं, नाथू राम जी हमारे दादा ससुर हैं।", "मैं परिवार से हूँ, उनकी भाभी लगती हूँ।", "Yes yes, family member. Yes.", "जी नमस्ते, मैं प्रिया, उनके पोते की पत्नी बोल रही हूँ।", "His nephew's wife"])
def test_family_in_other_words(model, family):
    call = ring(model, "Hello?", family, person=NATHU)
    assert call.state == "status" and call.speaker not in ("", "other", "not stated")


@pytest.mark.parametrize("other", ["hamare to Kishan Lal ke bete hai, Sultanpur ke", "aap galat Nathu Ram se baat kar rahe ho shayad", "Bhola Ram wale Nathu Ram to hum nahi hai", "mere papa Kishan Lal ke bete hai, Bhola Ram ke nahi"])
def test_the_same_name_with_another_father(model, other):
    call = ring(model, "I am his son", "He is fine", other, person=NATHU)
    assert "different_person" in kinds(call) and not any(f.supports in ("living", "died") for f in call.facts)


def test_which_nathu_ram(model):
    call = ring(model, "main beta hu", "aap kaun se Nathu Ram ko pooch rahe ho?", person=NATHU)
    assert "Nathu Ram of Dhanwar" in spoken(call) and "computer" not in spoken(call)


def test_the_house_of_dayaram_is_a_yes(model):
    call = ring(model, "main beta hu", "maa theek hai", "nahi", "kal subah", person=SAVITRI)
    call.reply("haan haan wahi, Dayaram ki ghar wali")
    assert call.outcome == "said_alive"


def test_prove_that_you_are_real(model):
    call = ring(model, "beti... matlab main unka beta hu, Mahesh. par pehle ye batao aap asli ho iska kya saboot?", person=SAVITRI)
    assert "careful" in spoken(call)


# ---- kinder, and shorter ----
def test_sorry_for_another_death_and_not_asked_twice(model):
    call = ring(model, "I am his daughter", "Papa is okay, but there was a death in our house. My mummy Kamla expired, two months back.", person=NATHU, suspect_mixup=True, names=("Kamla Devi",))
    assert "sorry for your loss" in spoken(call) and "glad" not in spoken(call)
    finish(call)
    assert call.outcome == "said_alive" and "other_death" in kinds(call) and not any(t.state in ("other_death", "other_name") for t in call.turns if t.who == "agent")


def test_only_the_name_is_asked_when_they_told_us_of_the_death(model):
    call = ring(model, "I am his daughter", "Papa is fine. My mummy expired two months back.", person=NATHU, suspect_mixup=True, names=("Kamla Devi",))
    while call.state != "other_death":
        call.reply("Yes" if call.state == "sure_alive" else "No" if call.state == "phone" else "Tomorrow morning")
    assert call.turns[-1].state == "other_name"
    call.reply("Kamla Devi")
    assert any("“Kamla Devi”" in f.text for f in call.facts if f.kind == "other_death") and call.state == "confirm_alive"


@pytest.mark.parametrize("gentle", ["कैसी होगी बेटा... वो तो चली गई। घर सूना हो गया।", "क्या बताऊँ... अब घर में उनकी तस्वीर ही है"])
def test_a_widower_is_not_asked_if_she_is_living_now(model, gentle):
    call = ring(model, "मैं उनका पति हूँ", gentle, person=SAVITRI)
    assert "Is Savitri Devi living now" not in spoken(call) and not any(f.supports in ("living", "died") for f in call.facts)


def test_an_old_widower(model):
    """With the older rules this one went on as if she were living."""
    call = ring(model, "मैं दयाराम, उनका पति", "कैसी होगी बेटा... वो तो चली गई।", "नहीं बेटा... जीवित कहाँ। चली गई वो।", person=SAVITRI)
    assert call.state == "confirm_died" and call._claim == "died"
    call.reply("हाँ बेटा... सही है। चली गई।")
    assert "said_died" in kinds(call)


@pytest.mark.parametrize("gone", ["हाँ बेटा... सही है। चली गई।", "Haan. Chali gayi woh.", "Yes. She is gone.", "जी हाँ, वो तो चली गईं"])
def test_yes_she_is_gone_is_not_yes_she_is_living(model, gone):
    assert reader.agrees(model, gone, "alive", "husband", "F") != "yes"


@pytest.mark.parametrize("out", ["हाँ, ज़िंदा हैं, बाज़ार चली गई हैं", "Yes, she is alive. She has gone to the market"])
def test_gone_to_the_market_is_living(model, out):
    assert reader.agrees(model, out, "alive", "son", "F") == "yes"


def test_he_is_in_the_bath_is_not_him(model):
    call = ring(model, "I am his daughter", "He is fine", "Yes, one minute", "He can't come, he is having a bath", person=NATHU)
    assert call.state == "visit"


def test_when_is_not_asked_after_before_diwali(model):
    call = ring(model, "मैं बेटी हूँ", "पिताजी शांत हो गए जी... दिवाली से पहले।", person=NATHU)
    while call.state != "certificate":
        assert call.state in ("status", "sure_alive", "confirm_died"), call.state
        call.reply({"status": "वो गुज़र गए", "sure_alive": "नहीं", "confirm_died": "हाँ, सही है"}[call.state])
    assert any("दिवाली से पहले" in f.text and f.kind == "died_when_unclear" for f in call.facts)


def test_just_write_that_he_is_alive_after_saying_so(model):
    call = ring(model, "I am his wife", "He is sitting right here, eating", "He is eating, I told you. Just write he is alive!", person=NATHU)
    assert "money" not in spoken(call) and "pressure" not in kinds(call)


def test_write_it_without_money_gets_no_talk_about_money(model):
    call = ring(model, "A neighbour", "Just write that he is dead", person=NATHU)
    assert "money" not in spoken(call) and "pressure" in kinds(call)


@pytest.mark.parametrize("no", ["phone pe? wo sunte kam hai ji. aap aa ke dekh lo", "He says he will not talk with his mouth full. Ok wait."])
def test_he_does_not_come_to_the_phone(model, no):
    assert ring(model, "I am his wife", "He is fine", no, person=NATHU).state == "visit"


@pytest.mark.parametrize("state, later", [("phone", "अरे अभी नहीं आ सकते, मैं खेत में हूँ। शाम को फ़ोन करना।"), ("other_death", "नहीं, किसी का नहीं। अच्छा रखता हूँ, शाम को फ़ोन करना।")])
def test_no_time_now(model, state, later):
    call = ring(model, "मैं बेटा हूँ", "वो ठीक हैं", person=NATHU, suspect_mixup=True, second="always")
    while call.state != state:
        call.reply("नहीं" if call.state == "phone" else "सुबह")
    call.reply(later)
    assert call.state == "confirm_alive" and any("06:00" in f.text or "6:00" in f.text for f in call.facts if f.kind == "visit_time")


# ---- small facts must be right too ----
@pytest.mark.parametrize("said, has", [("Certificate toh nahi hai abhi... haan sahi hai", "no"), ("haan shayad papa ke paas hoga, pata nahi pakka", "unclear"), ("हाँ, पंचायत से बनवा लिया था।", "yes")])
def test_does_the_family_have_a_certificate(said, has):
    assert reader.has_paper(said, "son", "M") == has


def test_a_mother_born_in_1935_has_not_died(model):
    assert reader.another_death("1935 mein meri maa paida hui thi", "self", "F") != "yes"


def test_a_refusal_is_not_a_wrong_answer(model):
    call = ring(model, "I am Savitri Devi", "Yes, myself", "Why should I tell you his name?", "1943", person=SAVITRI)
    text = next(f.text for f in call.facts if f.kind == "failed_check")
    assert "did not give" in text and "does not match" not in text and not any(f.supports == "living" for f in call.facts)


def test_of_course_she_is_alive_is_no_time_for_a_visit(model):
    call = ring(model, "I am her son", "She is alive", "No", "What nonsense, of course she is alive", person=SAVITRI)
    assert "visit_time" not in kinds(call) and "also_said" in kinds(call)
