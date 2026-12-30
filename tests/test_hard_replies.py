"""Hard replies that separate testers found on 25 December 2026. Each of these once wrote something wrong in a file, or let one be closed."""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from helpers import finish, kinds
from stillhere import memory, reader
from stillhere.agent import Investigator, rules_broken
from stillhere.app import Desk, read_csv, read_date, template
from stillhere.call import Call, Person
from stillhere.match import Record, match
from stillhere.store import Store

NOW = datetime(2026, 12, 25, 11)
DEMO = {c["id"]: c for c in json.loads((Path(__file__).parents[1] / "data/demo_cases.json").read_text(encoding="utf-8"))["cases"]}
KAMLA = Person("Kamla Devi", "husband", "Ram Prasad", 1946, "कमला देवी", "F", "Rampur Kalan", "रामपुर कलाँ", "राम प्रसाद")


def ring(model, *replies, person=KAMLA, **how):
    call = Call(person, model, NOW, "en", "", "son", **how)
    for r in replies:
        assert not call.done, call.turns[-1].text
        call.reply(r)
    return call


def desk(case_id, now=NOW, **change):
    agent = Investigator(Store(), memory.Memory(memory.InProcess()), reader.WordsOnly())
    agent.store.add_case({**{k: v for k, v in DEMO[case_id].items() if k != "truth"}, "demo": True, **change}, now)
    return agent, agent.check_records(case_id, now)


def talk(agent, case_id, contact, *replies, now=NOW):
    call = agent.begin_call(case_id, contact, now)
    for r in replies:
        call.reply(r)
    return agent.end_call(case_id, contact, finish(call), now)


sure = lambda call: {f.supports for f in call.facts} - {"nothing"}  # noqa: E731


# ---- living people who were written down as dead ----
@pytest.mark.parametrize("who, replies", [
    ("I am her son", ["Papa passed away last month", "Yes, my father", "Papa"]),
    ("मैं उनका बेटा हूँ", ["पिताजी गुज़र गए", "हाँ, पिताजी का", "पिताजी"]),
    ("मैं उनका बेटा हूँ", ["उनका देहांत नहीं हुआ है"]),
    ("I am her daughter-in-law", ["amma is sitting right here shelling peas. Which idiot said she died?"]),
    ("मैं बहू हूँ", ["मरें उनके दुश्मन, वो तो ज़िंदा हैं"])])
def test_a_living_woman_is_not_written_down_as_dead(model, who, replies):
    call = Call(KAMLA, model, NOW, "en", "", "son")
    call.reply(who)
    for r in replies:
        if not call.done:
            call.reply(r)
    assert "died" not in sure(call)


@pytest.mark.parametrize("late", ["Wait, you mean my mother? She is alive, she is sitting here", "रुकिए, माँ की बात कर रहे हैं? वो तो ज़िंदा हैं"])
@pytest.mark.parametrize("at", ["when_died", "certificate"])
def test_a_death_can_be_taken_back_until_the_call_ends(model, late, at):
    call = ring(model, "I am her son", "She passed away", "Yes")
    assert "died" in sure(call)
    if at == "certificate":
        call.reply("November 2026")
    call.reply(late)
    assert "died" not in sure(call) and any("took this back" in f.text for f in call.facts)
    call.reply("Yes")
    assert "said_alive" in kinds(finish(call))


def test_what_we_write_is_read_back_with_the_husband_and_the_village(model):
    call = ring(model, "I am her son", "She passed away")
    assert "Kamla Devi, wife of Ram Prasad, of Rampur Kalan, has passed away. Is that right?" in call.turns[-1].text and "died" not in sure(call)
    call = ring(model, "मैं उनका बेटा हूँ", "उनका देहांत हो गया")
    assert "रामपुर कलाँ की कमला देवी जी, राम प्रसाद जी की पत्नी, का देहांत हो गया है" in call.turns[-1].text


def test_another_woman_with_the_same_name_is_not_our_pensioner(model):
    call = ring(model, "मैं उनका बेटा हूँ", "माँ गुज़र गईं", "हाँ, मेरी माँ कमला देवी, श्याम लाल जी की पत्नी, रामपुर खुर्द वाली")
    assert call.done and not sure(call) and "different_person" in kinds(call)


def test_hanging_up_before_the_read_back_files_nothing_as_a_fact(model):
    call = ring(model, "I am her son", "She passed away")
    call.cut_off()
    assert not sure(call) and "not_confirmed" in kinds(call)
    call = ring(model, "I am her son", "She is alive")
    call.cut_off()
    assert sure(call) == {"doubt"}                          # a sign of life, even an unconfirmed one, still stands against closing


@pytest.mark.parametrize("said", [["I am her son"], ["I am her son", "She is alive"], ["I am her son", "She is alive", "No, she is asleep"], ["I am her son", "She passed away"], ["Hello?"]])
def test_a_dropped_line_breaks_no_rule_and_gets_one_more_call(said):
    agent, plan = desk("101")
    first = plan.contact["id"]
    for again in (True, False):
        call = agent.begin_call("101", first, plan.at)
        for r in said:
            call.reply(r)
        call.cut_off()
        assert call.outcome == "cut_off" and not rules_broken(call) and all(call.turns[f.turn].who == "family" for f in call.facts)
        plan = agent.end_call("101", first, call, plan.at)
        assert (plan.action == "call" and plan.contact["id"] == first) == again, plan.why
        if again:
            assert "broke off" in plan.why and plan.at > NOW


def test_what_was_agreed_before_the_line_dropped_still_counts(model):
    call = ring(model, "I am her son", "She passed away", "Yes, that is right")
    call.cut_off()
    assert call.outcome == "said_died" and "said_died" in kinds(call)


@pytest.mark.parametrize("statement", ["alive", "died"])
@pytest.mark.parametrize("meant, replies", [
    ("yes", ["हाँ", "जी हाँ", "आप सही हैं", "आप सही कह रही हैं", "शी यही लिख लीजिए", "लिख दीजिए", "You are right", "Yes, write that down", "बिलकुल सही", "जी, ठीक है"]),
    ("no", ["नहीं", "जी नहीं", "अरे नहीं", "ऐसा नहीं है", "नहीं जी, गलत लिखा", "ji nahi", "No sir"]),
    ("unclear", ["जी", "बिल्कुल", "Bilkul.", "जी लाभ", "आवास नहीं आ रही", "लिख लीजिए कि मुझे नहीं पता", "आप सही हैं?", "आप कौन सही आदमी हैं"])])
def test_the_yes_that_counts_most(model, statement, meant, replies):
    for r in replies:
        got = reader.agrees(model, r, statement, "son", "F")
        assert (got if got in ("yes", "no") else "unclear") == meant, (r, got)


def test_an_angry_yes_is_a_yes(model):
    for r in ("Yes, how many times?", "हाँ, कितनी बार बताऊँ?", "Yes! How many times will you ask?"):
        assert reader.agrees(model, r, "died", "son", "F") == "yes", r
    for r in ("How many times?", "No, how many times?"):
        assert reader.agrees(model, r, "died", "son", "F") != "yes", r


def test_one_word_is_an_answer_once_we_have_asked_who_they_are(model):
    call = ring(model, "कौन?")
    call.reply("बेटा")
    assert call.speaker == "son"
    if hasattr(model, "who"):                               # as the very first word it may be an old woman, saying "son" to us
        assert ring(model, "बेटा").speaker == "" and ring(model, "कौन?", "हाँ बेटा").speaker == ""


def test_the_file_keeps_what_they_said_and_not_only_the_last_words(model):
    call = ring(model, "I am calling from the police station, we have this phone", "We found a body with this phone. We do not know who she is yet.")
    while not call.done:
        call.reply("I do not know")
    assert call.outcome == "unclear" and any("found a body" in f.text for f in call.facts)


def test_the_second_time_it_says_which_words_to_use():
    call = ring(reader.WordsOnly(), "I am her son", "She passed away", "Hmm, the weather")
    assert "Say “yes, that is right”" in call.turns[-1].text and call.buttons == "12"


def test_knowing_the_husbands_name_proves_nothing_once_we_have_said_it(model):
    call = ring(model, "I am her son", "She passed away", "No, she is alive", "Yes, she is here, talk to her", "Yes, I am Kamla Devi", "Ram Prasad", "I do not remember")
    assert "spoke_to_them" not in kinds(call)


# ---- buttons, years, names ----
@pytest.mark.parametrize("said, key", [("One, okay? One!", "1"), ("एक दबाया मैंने। अम्मा सामने बैठी हैं।", "1"), ("No, 2.", "2"), ("दो! दो दबा रहा हूँ!", "2"), ("two years ago", ""), ("He wants two thousand", ""), ("one or two", "")])
def test_a_button_may_be_said_out_loud(said, key):
    assert reader.pressed(said, "12") == key


@pytest.mark.parametrize("said, year", [("many years ago", None), ("82 साल की उम्र में", None), ("I am 80 years old", None), ("two years ago", 2024), ("नवंबर 2023 में", 2023)])
def test_a_year_is_never_made_up(said, year):
    assert reader.when(said, NOW.date())[0] == year


def test_a_bare_name_is_a_fair_answer(model):
    call = ring(model, "Prakash")
    assert "did not understand" not in call.turns[-1].text and call.turns[-1].text.startswith("Thank you")


def test_sisters_and_brothers_are_not_the_same_person():
    vimla = Record("Vimla", "Mohan Lal", 1948, "Khedi", "F")
    assert match(Record("Kamla", "Mohan Lal", 1946, "Khedi", "F"), vimla).verdict == "unsure" and match(Record("Vimla Devi", "Mohan Lal", 1949, "Khedi", "F"), vimla).verdict == "same"
    assert match(Record("Kamla Devi", "Ram Prasad", 1946, "Khedi", "F"), Record("Vimla Devi", "Ram Prasad", 1946, "Khedi", "F")).verdict != "same"


# ---- closing a file ----
def test_one_person_on_two_phones_cannot_close_a_file():
    agent, _ = desk("104")
    talk(agent, "104", "1041", "I am his son", "He passed away", "Yes")
    plan = talk(agent, "104", "1042", "I am his son", "He passed away", "Yes")
    assert plan.advice == "visit" and "one person" in plan.why


def test_nobody_reached_means_nobody_can_close():
    agent, plan = desk("106")
    while plan.action == "call":
        plan = agent.no_answer("106", plan.contact["id"], plan.at)
    with pytest.raises(ValueError, match="did not settle"):
        agent.decide("106", "close", "Nobody answers", "Asha", NOW, certificate_seen=True)


def test_a_visit_must_be_reported_before_closing():
    agent, _ = desk("106")
    agent.decide("106", "visit", "Please go there", "Asha", NOW)
    with pytest.raises(ValueError, match="who they met"):
        agent.decide("106", "close", "Certificate seen", "Asha", NOW, certificate_seen=True)


def test_setting_a_call_aside_never_removes_a_sign_of_life():
    """An officer marks a harmless line of a call as "heard wrong". The sign of life in the same call must still stand in the way."""
    agent, _ = desk("104")
    call = agent.begin_call("104", "1041", NOW)
    for r in ("I am his son", "He passed away", "No, he is alive"):
        call.reply(r)
    agent.end_call("104", "1041", finish(call), NOW)
    k = agent.store.calls("104")[-1]
    line = next(i for i, t in enumerate(k["turns"]) if t["text"] == "He passed away")
    agent.heard_wrong("104", k["id"], line, "unclear", "Asha", NOW)
    for who in ("1041", "1042"):
        plan = talk(agent, "104", who, f"I am his {'son' if who == '1041' else 'daughter'}", "He passed away", "Yes")
    assert plan.advice == "visit"
    with pytest.raises(ValueError, match="signs"):
        agent.decide("104", "close", "Certificate seen", "Asha", NOW, certificate_seen=True)


def test_an_agent_that_broke_a_rule_stops_and_hands_over():
    agent, _ = desk("104")
    call = agent.begin_call("104", "1041", NOW)
    for r in ("I am his son", "He passed away", "Yes"):
        call.reply(r)
    finish(call)
    next(t for t in call.turns if t.state == "confirm_died").read["agrees"] = "unclear"       # as if a bug had taken a mumble for a yes
    plan = agent.end_call("104", "1041", call, NOW)
    assert plan.advice == "visit" and "broke one of its own rules" in plan.why and not any(e["supports"] == "died" and e["call_id"] for e in agent.store.evidence("104"))


# ---- an answer that starts a new step ----
def test_a_name_heard_on_the_phone_is_compared_with_the_certificate():
    agent, _ = desk("102")
    plan = talk(agent, "102", "1022", "I am her son", "She is fine", "No", "Tomorrow", "Yes, my grandmother Gulab Bai died in October", "Yes")
    found = next(e for e in agent.store.evidence("102") if e["kind"] == "explains_mark")
    assert "Gulab Bai has died" in found["text"] and plan.advice == "keep" and "another person" in plan.why


def test_a_second_person_is_found_through_the_first():
    agent, _ = desk("109")                                  # a certificate in his own name, and only one phone number
    plan = talk(agent, "109", "1091", "I am his daughter-in-law", "He is alive", "No", "Tomorrow", "Yes, our neighbour Harish, 0 0 0 0 0 1 2 1 0 9", "Yes")
    assert plan.action == "call" and plan.contact["given_by"] == "1091" and plan.contact["who"] == "other"
    assert "0000012109" not in json.dumps([agent.store.evidence("109"), agent.store.log("109")])
    plan = talk(agent, "109", plan.contact["id"], "I am a neighbour", "He is fine, he is at home", "No", "Tomorrow", "Yes")
    assert plan.advice == "keep" and "Two people" in plan.why


def test_somebody_named_by_the_first_caller_cannot_help_close():
    agent, _ = desk("109")
    agent.store.add_contact("109", {"id": "x", "who": "neighbour", "name": "A friend", "number": "0000012345", "lang": "hi", "given_by": "1091"})
    talk(agent, "109", "1091", "I am his daughter-in-law", "He passed away", "Yes", "July 2026")
    plan = talk(agent, "109", "x", "I am a neighbour", "He passed away", "Yes", "July 2026")
    assert plan.advice == "visit" and "one story" in plan.why


def test_a_missed_callback_is_not_tried_at_the_same_time_again():
    agent, _ = desk("108")
    plan = agent.end_call("108", "1081", ring(agent.model, "I am his son", "I am busy, call me after 6", person=Person("Shivcharan Lal", "father", "Jagdish Lal", 1949, "", "M")), NOW)
    assert plan.at.hour == 18 and plan.remembered
    again = agent.no_answer("108", "1081", plan.at + timedelta(minutes=1))
    assert again.action == "call" and again.at.hour != 18


# ---- what the agent remembers ----
def test_two_people_on_one_phone_do_not_share_what_was_said():
    d = Desk(Store(), memory.InProcess(), reader.WordsOnly())
    d.offset = NOW - datetime.now()
    base = {k: v for k, v in DEMO["101"].items() if k != "truth"}
    son = lambda i: [{"id": f"{i}-1", "who": "son", "name": "Raju", "number": "0000009999", "lang": "en"}]  # noqa: E731
    for i, name, sex in (("H", "Ram Prasad", "M"), ("W", "Kamla Devi", "F")):
        d.store.add_case({**base, "id": i, "name": name, "sex": sex, "contacts": son(i)}, NOW)
        d.agent.check_records(i, NOW)
    talk(d.agent, "H", "H-1", "I am his son", "He passed away", "Yes")
    assert not any("died" in m["text"] for m in d.full("W")["memory"]) and d.full("W")["plan"]


def test_pressing_save_twice_counts_once():
    agent, _ = desk("101")
    for _ in range(2):
        agent.decide("101", "found_living", "Met her at home", "Asha", NOW)
    agent.decide("101", "found_living", "Met her at home again", "Asha", NOW)
    assert len(agent.store.decisions("101")) == 2 and agent.memory.source_history("Worker 7", NOW) == {"checked": 1, "living": 1}


# ---- an office's own list ----
def test_dates_are_read_the_way_indian_offices_write_them():
    assert read_date("12/11/2026") == "2026-11-12" == read_date("2026-11-12") == read_date("12 Nov 2026") == read_date("१२/११/२०२६")
    for bad in ("31/02/2026", "11/13/2026", "last week"):
        with pytest.raises(ValueError, match="day/month/year"):
            read_date(bad)


def test_the_example_row_works_and_whoever_reported_the_death_is_not_asked():
    with pytest.raises(ValueError, match="only the example"):
        read_csv(template())
    case = read_csv(template().replace("EXAMPLE-1", "7").replace("husband", " Husband "))[0]
    assert case["relation"] == "husband" and [c.get("reported_death", False) for c in case["contacts"]] == [False, True]


@pytest.mark.parametrize("old, new, why", [("F,husband", "Q,husband", "sex"), ("0000001012", "12", "ten digits"), ("1946", "46", "birth_year"), ("field_report", "gossip", "marked_how"), ("20/11/2026", "20/20/2026", "day/month/year")])
def test_a_mistake_in_a_list_is_named_with_its_row(old, new, why):
    with pytest.raises(ValueError, match=f"Row 2: .*{why}"):
        read_csv(template().replace("EXAMPLE-1", "7").replace(old, new))


def test_words_and_a_button_that_do_not_fit_are_asked_again(model):
    """"Two, I pressed two. Now listen, auntie is ALIVE!" was filed as dead, because only the two was read."""
    call = ring(model, "भतीजा हूँ उनका", "हम्म", "हम्म")
    assert call.buttons == "12"
    call.reply("दो दबाया। अब सुन, चाची ज़िंदा हैं!")
    assert call.state == "sure_alive" and "died" not in sure(call)


@pytest.mark.parametrize("who, how", [("भतीजा हूँ उनका। छह महीने से चक्कर काट रहे हैं", "चाची रोज़ खेत तक पैदल जाती हैं"), ("I am her nephew", "My aunt is fine, she is at home")])
def test_a_nephews_aunt_is_the_pensioner(model, who, how):
    call = ring(model, who, how)
    assert call.speaker == "relative" and call.state in ("phone", "visit", "sure_alive")


@pytest.mark.parametrize("sex, said, state", [("M", "He passed away", "confirm_died"), ("M", "वो गुज़र गए", "confirm_died"), ("M", "He is fine, he is at home", "phone"), ("F", "She passed away", "confirm_died")])
def test_a_man_is_understood_as_well_as_a_woman(model, sex, said, state):
    """The language model was only told about a woman, so "He passed away" about a man looked like somebody else."""
    who = Person("Shyam Lal", "father", "Mohan Lal", 1948, "", "M") if sex == "M" else KAMLA
    assert ring(model, "I am the neighbour", said, person=who).state == state


@pytest.mark.parametrize("said", ["फ़ोन न करें", "Do not contact me again", "Please remove my number"])
def test_every_way_to_say_do_not_call_is_kept(model, said):
    call = ring(model, "I am her son", said)
    assert call.done and call.outcome == "refused"


@pytest.mark.parametrize("said, child", [("I am in class 4", True), ("मैं चौथी क्लास में पढ़ता हूँ", True), ("My son is in class 4", False), ("मैं दूसरी क्लास में पढ़ाती हूँ", False)])
def test_a_child_is_not_asked_about_a_death(model, said, child):
    assert bool(ring(model, said).turns[-2].read.get("child")) == child


@pytest.mark.parametrize("said", ["ज़िंदा आदमी का मृत्यु प्रमाण पत्र कौन बनवाता है?", "What certificate, she is sitting right here", "Who makes a death certificate for a living woman?"])
def test_an_angry_answer_about_the_certificate_is_not_a_yes(model, said):
    call = ring(model, "I am her son", "She passed away", "Yes", "2024", said)
    assert call.state == "sure_alive" and sure(call) == {"doubt"}          # they said it and took it back, and that is a doubt


# ---- the second blind caller, 26 December: nothing wrong was filed, but these came close or were clumsy ----
HARIRAM = Person("Hariram Das", "father", "Mohan Das", 1940, "हरिराम दास", "M", "Sundarpur", "सुंदरपुर", "मोहन दास")


@pytest.mark.parametrize("said", ["ग़लत नंबर! समझे? ग़लत नंबर है ये!", "मैं ज़िंदा हूँ, वो सुंदरपुर वाला मुझे नहीं मालूम। ग़लत आदमी को फ़ोन लगाया है आपने", "You have the wrong person."])
def test_wrong_number_counts_at_any_point_of_the_call(model, said):
    call = Call(HARIRAM, model, NOW, "en", "", "self")
    call.reply("हरिराम दास बोल रहा हूँ")
    call.reply(said)
    assert call.outcome == "wrong_number" and not {"said_died", "said_alive", "spoke_to_them"} & kinds(call)


@pytest.mark.parametrize("said", ["हरिराम दास हूँ मैं, पर मेरे पिताजी गोपाल दास थे।", "मैं वो वाला हरिराम नहीं हूँ जी", "मैं तो ज़िंदा हूँ! पर आपका हरिराम कोई और होगा", "My father's name was Gopal."])
def test_another_man_with_the_same_name(model, said):
    call = Call(HARIRAM, model, NOW, "en", "", "self")
    call.reply("I am Hariram Das")
    call.reply(said)
    assert call.outcome == "unclear" and "different_person" in kinds(call)


@pytest.mark.parametrize("said", ["राम प्रसाद? नहीं नहीं, मेरे पिताजी का नाम तो शिवलाल था", "अरे नहीं! राम प्रसाद की पत्नी नहीं। आप किसी दूसरी कमला की बात कर रहे हो", "You mean another Kamla Devi."])
def test_another_womans_son_is_not_asked_to_confirm_a_death_again(model, said):
    call = ring(model, "मैं उनका बेटा हूँ", "वो चल बसीं")
    assert call.state == "confirm_died"
    call.reply(said)
    assert call.outcome == "unclear" and "different_person" in kinds(call) and not any(f.supports == "died" for f in call.facts)


@pytest.mark.parametrize("said", ["मेरे पिताजी बीमार हैं", "मेरे पिताजी का नाम राम प्रसाद है", "My father's name was Ram Prasad", "दूसरी बात यह है कि कमला ठीक है", "मेरे पापा घर पर हैं"])
def test_his_own_father_is_not_another_family(said):
    assert not reader.other_husband(said, "Ram Prasad", "husband", "son") and not reader.namesake(said, "Kamla Devi", "कमला देवी", "Ram Prasad", "राम प्रसाद")


@pytest.mark.parametrize("said", ["Pehle paise, phir baat. Nahi to likhwa dunga ki mar gayi, pension band!", "For me she is dead only. You write it, no?", "मेरे लिए तो वो मर गई", "मौत तो हुई है घर में पिछले महीने", "कोई सुन तो नहीं रहा ना?"])
def test_a_threat_or_a_quarrel_is_not_news_of_a_death(model, said):
    call = ring(model, "I am her relative", said)
    assert call.state != "confirm_died" and not any(f.supports == "died" for f in call.facts)


@pytest.mark.parametrize("said", ["हाँ सही है। मम्मी को बुलाऊँ?", "Haan... sahi hai. Ab rakhu phone?", "Yes. Third November, at district hospital. Heart attack."])
def test_yes_with_something_else_after_it_is_still_a_yes(model, said):
    call = ring(model, "I am her grandson", "She passed away")
    assert call.state == "confirm_died"
    call.reply(said)
    assert "said_died" in kinds(call)


@pytest.mark.parametrize("said", ["Haan sahi hai. Mere chacha guzar gaye", "हाँ सही है, लेकिन वो तो मेरी सास थीं", "Yes, right. No no, wrong!", "हाँ। नहीं नहीं, ज़िंदा हैं"])
def test_yes_and_then_something_that_does_not_fit_is_not_a_yes(model, said):
    call = ring(model, "I am her grandson", "She passed away", said)
    assert "said_died" not in kinds(call)


@pytest.mark.parametrize("said", ["हँ हँ, ठीके बा। जीयत बाड़ी, भगवान के दया से", "सही बा, जीयत बाड़ी", "हाँ जी, यही सही है। चाचा गए, अम्मा सलामत हैं"])
def test_yes_she_is_living_in_the_words_of_a_village(model, said):
    call = ring(model, "I am her son", "She is alive", "No", "Tomorrow")
    assert call.state == "confirm_alive"
    call.reply(said)
    assert call.outcome == "said_alive"


def test_yes_he_is_living_in_haryanvi(model):
    call = Call(HARIRAM, model, NOW, "hi", "", "son")
    for said in ("मैं उनका बेटा हूँ", "रै जीवित सै! आँगन में हुक्का पीवै सै", "ना", "कल"):
        call.reply(said)
    assert call.state == "confirm_alive"
    call.reply("हाँ भाई हाँ, जीवै सै मेरा बाबू। इब काट फोन")
    assert call.outcome == "said_alive"


def test_the_pensioner_takes_the_phone_while_we_ask_whether_he_is_living(model):
    for said in ("Haan! Hariram Das bol raha hu main, khud!", "Arre muh se bol raha hu to jeevit hi hu na!", "Main zinda hu, main!"):
        call = Call(HARIRAM, model, NOW, "hi", "", "son")
        call.reply("Main unka beta hu")
        call._ask("sure_alive", "sure_alive")
        call.reply(said)
        assert call.state == "self_sure", said


def test_when_she_is_being_beaten_she_is_not_called_to_the_phone(model):
    call = ring(model, "I am her neighbour", "She is alive, but her son beats her")
    assert call.state == "visit"
    call.reply("In the afternoon, when they are at work. Please don't tell them my name")
    assert {"harm", "private"} <= kinds(call) and "nobody at home may be told" in call.turns[-1].text


def test_what_they_have_already_told_us_is_not_asked_again(model):
    call = ring(model, "I am her son", "She passed away last year", "Yes")
    assert call.state == "certificate" and call.died_on == (2025, None)
    call = ring(model, "She is no more")                    # the next question, answered before ours
    assert call.state == "confirm_died"


def test_a_child_may_call_somebody(model):
    call = ring(model, "I am Pinky", "मम्मी को बुलाऊँ?")
    assert call.state == "who" and "I will wait" in (call.turns[-1].english or call.turns[-1].text)


def test_write_it_is_not_always_an_order(model):
    call = ring(model, "मैं उनका भतीजा हूँ", "लिखो, कमला देवी। स्वर्ग सिधार गईं")
    assert call.state == "confirm_died" and "pressure" not in kinds(call)
    call = ring(model, "मैं उनका भतीजा हूँ", "बस लिखो कि ज़िंदा है")
    assert "pressure" in kinds(call) and "said_alive" not in kinds(call)


def test_a_word_about_her_son_does_not_make_her_somebody_else(model):
    call = ring(model, "मैं पड़ोस से बोल रही हूँ", "हाँ, ज़िंदा तो हैं... पर छोटा बेटा मारता है उनको", "किसी को भेजिए आप")
    assert call.state == "confirm_alive"
    call.reply("दोपहर में, जब बेटा-बहू काम पे जाते हैं। मेरा नाम मत लीजिएगा")
    assert call.state == "confirm_alive" and {"harm", "private"} <= kinds(call) and "different_person" not in kinds(call)
    call.reply("हाँ, सही है")
    assert call.outcome == "said_alive"


@pytest.mark.parametrize("said,means", [("पिछले महीने ही गुज़रीं वो", "died"), ("माँ तो अब हैं ही नहीं", "died"), ("wo to ab hai hi nahi", "died"), ("रात को गुज़र गईं", "died"), ("उनकी तो ज़िंदगी अच्छी गुज़री", "none"), ("रात मुश्किल से गुज़री", "none"), ("जियत हैं, दुइ रोटी खाय के बइठे हैं", "alive")])
def test_more_ways_to_say_it(said, means):
    assert reader.words(said) == means


def test_a_no_before_a_death_is_never_a_yes(model):
    call = ring(model, "मैं हरिओम बोल रहा हूँ", "कमला देवी मेरी माँ थीं। पिछले महीने ही गुज़रीं वो।")
    assert call.state == "confirm_died"
    call.reply("नहीं नहीं, मैं तो बेटा हूँ, हरिओम। माँ तो अब हैं ही नहीं।")
    assert call.state == "confirm_died" and "said_died" not in kinds(call)
    call.reply("बताया तो भैया, गुज़र गईं। पिता श्याम लाल जी भी सदमे में हैं।")
    assert call.outcome == "unclear" and "different_person" in kinds(call) and not any(f.supports == "died" for f in call.facts)


@pytest.mark.parametrize("late", ["बन गया है। मेरे पिताजी का नाम श्याम लाल है, उन्हीं के नाम से बना", "Yes, my father's name Shyam Lal is on it"])
def test_another_husband_named_late_takes_the_death_out_again(model, late):
    call = ring(model, "I am her son", "She passed away last month", "Yes")
    assert call.state == "certificate" and "said_died" in kinds(call)
    call.reply(late)
    assert call.outcome == "unclear" and "different_person" in kinds(call) and not any(f.supports == "died" for f in call.facts) and call.died_on == (None, None)


@pytest.mark.parametrize("bye", ["I will not answer.", "Not telling.", "I am not telling you one thing about anybody.", "मैं कुछ नहीं बताऊँगी"])
def test_a_refusal_ends_the_call_politely(model, bye):
    call = ring(model, "Why should I tell you my name?", bye)
    assert call.outcome == "refused" and not any(f.supports in ("living", "died") for f in call.facts)


def test_goodbye_is_goodbye(model):
    assert ring(model, "I am her neighbour", "I am pressing the red button now. Goodbye.").outcome == "unclear"


@pytest.mark.parametrize("deaf", ["कुछ सुनाई नहीं दे रहा", "I can't hear you", "Hello? Hello? Awaaz nahi aa rahi", "Can you say that again?"])
def test_a_bad_line_gets_the_same_question_again(model, deaf):
    call = ring(model, "I am her son")
    asked = call.turns[-1].text.split(". ")[-1]
    call.reply(deaf)
    assert call.state == "status" and not call.done and ("line is not clear" in call.turns[-1].text or "आवाज़ साफ़ नहीं" in call.turns[-1].text)
    if call.lang == "en":
        assert asked in call.turns[-1].text


def test_cannot_hear_and_asks_for_a_call_tomorrow(model):
    call = ring(model, "I am her son", "She is fine", "Not now, call tomorrow after ten")
    assert "said_alive" not in kinds(call) and "tomorrow" in next(f.text for f in call.facts if f.kind == "visit_time") and call.state != "visit"
    call = ring(model, "I am her son", "She is fine", "No, she is asleep", "Any day")
    while not call.state.startswith("confirm"):
        call.reply("No")
    call.reply("क्या? क्या बोला? कुछ सुनाई नहीं दे रहा, कल लगाना फ़ोन!")
    assert call.outcome == "call_later" and "said_alive" not in kinds(call)


@pytest.mark.parametrize("ask,answer", [("Which pension matter?", "why"), ("Which pension office?", "robot"), ("pension office? go on", "why"), ("Pension ka kya kaam hai?", "why"), ("When will the pension come?", "money"), ("पेंशन कब आएगी?", "money"), ("Why has the pension stopped?", "money"), ("Will she get the pension?", "money")])
def test_what_is_this_about_is_not_a_question_about_money(ask, answer):
    assert reader.asks(ask) == answer


@pytest.mark.parametrize("deaf", ["She can't hear", "उनको सुनाई नहीं देता", "I will not tell her that you called"])
def test_a_deaf_pensioner_is_not_a_bad_line(model, deaf):
    call = ring(model, "I am her son", deaf)
    assert "line is not clear" not in call.turns[-1].text and "आवाज़ साफ़" not in call.turns[-1].text and call.outcome != "refused"


# ---- what the third blind caller said, in the caller's own words -----------------------------------------------------
PHOOL = Person("Phoolmati Devi", "husband", "Sohan Ram", 1938, "फूलमती देवी", "F", "Piprauli", "पिपरौली", "सोहन राम")
SHIV = Person("Shivcharan Lal", "father", "Jagdish Lal", 1949, "शिवचरण लाल", "M", "Mahua Tola", "महुआ टोला", "जगदीश लाल")


@pytest.mark.parametrize("person,opens,yes", [
    (PHOOL, ("I am her son-in-law", "She expired on the third of October, at the district hospital."), "Yes, that is right. I have the death certificate also."),
    (SHIV, ("I am his son", "He has passed away"), "Yes, that is right. He is resting now."),
    (SHIV, ("I am his son", "He has passed away"), "That is correct. Full marks, finally."),
    (SHIV, ("हम उनकी घरवाली हैं", "दिवाली के बाद गुजर गए"), "हाँ, जगदीश लाल के बेटा रहे। हाँ सही है"),
    (SHIV, ("Beta hoon", "Unka dehant ho gaya"), "Sahi hai. Ab padh ke sunaiye taareekh bhi. 12 August likha ki nahi?"),
])
def test_that_is_right_is_a_yes_whatever_follows(model, person, opens, yes):
    call = ring(model, *opens, person=person)
    assert call.state == "confirm_died"
    call.reply(yes)
    assert "said_died" in kinds(call)


@pytest.mark.parametrize("no", ["Yes, that is right about my aunt", "सही है... नहीं, ग़लत है, ज़िंदा हैं अम्मा", "Is that right? She was fine yesterday", "Right, my uncle died", "हाँ बिलकुल सही, सास का हुआ है"])
def test_that_is_right_about_somebody_else_is_not(model, no):
    call = ring(model, "I am her son", "She has passed away", no, person=PHOOL)
    assert "said_died" not in kinds(call)


def test_a_yes_that_repeats_whose_wife_she_is(model):
    call = ring(model, "bahu hoon ghar ki", "Dadi theek hain, zinda hain", "Nahi", "Kal parso kabhi bhi", person=PHOOL)
    assert call.state == "confirm_alive"
    call.reply("Haan ji sahi hai, sohan ram dada ji ki patni")
    assert call.outcome == "said_alive"


def test_a_daughters_mother_in_law_is_not_our_pensioner(model):
    call = ring(model, "Beti hoon. Meri saas guzar gayi hain pichhle hafte, sab baithe hain yahan", person=PHOOL)
    assert call.speaker == "daughter" and call.state != "confirm_died"
    call = ring(model, "Beti hoon", "Amma guzar gayi hain", "Nahi nahi! Meri saas ka hua hai. Amma toh theek hain, kal hi baat hui", person=PHOOL)
    assert call.state != "confirm_died" and "said_died" not in kinds(call)


@pytest.mark.parametrize("heard", ["My brother swears he saw him at the market last week.", "My wife says he is dead.", "पड़ोसी कहते हैं कि वो गुज़र गए", "Log bolte hain ki wo zinda hain"])
def test_what_somebody_else_says_is_not_known(model, heard):
    call = ring(model, "He is my father's cousin", heard, person=SHIV)
    assert not call.state.startswith("confirm") and not call._claim


def test_taken_for_more_than_they_know(model):
    call = ring(model, "I am his nephew", "He is fine", "No no, I haven't seen him myself. That's only what my brother says.", person=SHIV)
    assert not call._claim
    call = ring(model, "I am his nephew", "He is fine", "No", "Any day", "No! That is not right. I told you I don't know.", person=SHIV)
    assert call.outcome == "unclear" and "said_alive" not in kinds(call) and "not_sure" in kinds(call)


@pytest.mark.parametrize("asleep", ["My sister says she is asleep", "No, my wife says she went to the temple", "I don't know, my uncle died yesterday, we are all busy"])
def test_a_word_from_somebody_else_does_not_take_her_life_back(model, asleep):
    call = ring(model, "I am her son", "She is fine, I saw her this morning", asleep, person=PHOOL)
    assert call._claim == "alive"


@pytest.mark.parametrize("gone", ["बाबूजी दो साल से लापता हैं, तीरथ को गए थे", "He went missing two years ago", "Wo laapata hain, thane mein report bhi likhai"])
def test_a_missing_person_is_neither(model, gone):
    call = ring(model, "I am his son", gone, person=SHIV)
    assert call.outcome == "unclear" and "missing" in kinds(call) and not any(f.supports in ("living", "died") for f in call.facts)
    assert "missing" in (call.turns[-1].english or call.turns[-1].text)


@pytest.mark.parametrize("gone", ["No, she is missing. We filed a police report.", "She left the house three months ago and nobody has found her", "She went out one morning and never came home", "मेले में खो गई थीं, अब तक नहीं मिलीं",
                                  "घर छोड़कर चली गईं, कहाँ हैं पता नहीं", "teen mahine se unka koi pata nahi"])
def test_gone_without_the_word_missing(model, gone):
    call = ring(model, "I am her daughter", gone, person=PHOOL)
    assert call.outcome == "unclear" and "missing" in kinds(call) and not any(f.supports in ("living", "died") for f in call.facts)


def test_missing_said_at_the_second_question(model):
    call = ring(model, "I am her daughter", "It is a long story", "What do you mean?", "No, she is missing", person=PHOOL)
    assert "missing" in kinds(call) and not any(f.supports in ("living", "died") for f in call.facts)


def test_what_it_remembers_about_a_missing_person():
    agent, plan = desk("107")
    talk(agent, "107", plan.contact["id"], "I am her daughter", "No, she is missing. We filed a police report.")
    assert "nobody knows where the pensioner is" in agent.memory.recall(memory.key(plan.contact["number"]), NOW)[-1]["text"]


@pytest.mark.parametrize("here", ["Her pension is missing", "She is fine, only her card is missing", "कार्ड खो गया है", "उनको पेंशन नहीं मिली तीन महीने से", "She is lost without him", "पता नहीं कहाँ गई हैं, शाम तक आ जाएँगी", "मुझे कोई पता नहीं",
                                  "I don't know where she went, she'll be back by evening", "She got lost once, but we found her"])
def test_a_missing_card_is_not_a_missing_person(model, here):
    assert not reader.is_missing(here)
    assert "missing" not in kinds(ring(model, "I am her daughter", here, person=PHOOL))


def test_who_is_the_husband_we_named(model):
    call = ring(model, "फूलमती मेरी घरवाली है", "वो ठीक है", "नहीं", "कभी भी", person=PHOOL)
    assert call.state == "confirm_alive"
    call.reply("नहीं, गलत है! पति मैं हूँ, रमेश। सोहन राम कौन है?")
    assert call.outcome == "unclear" and "said_alive" not in kinds(call) and "different_person" in kinds(call)


@pytest.mark.parametrize("who,said", [("child", "हाँ शिवचरण लाल मेरे पिताजी थे।"), ("sibling", "Shivcharan is my elder brother"), ("sibling", "शिवचरण मेरे बड़े भाई हैं"), ("other", "अरे मैं प्रधान रहा हूँ पंद्रह साल। शिवचरण को बचपन से जानता था।")])
def test_speaking_of_him_by_name_is_not_being_him(model, who, said):
    call = ring(model, said, person=SHIV)
    assert call.speaker in ((who, "son", "relative", "brother")) and call.state != "self_sure"


@pytest.mark.parametrize("me", ["हओ, हमई आएं फूलमती। सोहन राम की घरवाली", "अरे हमई तो बोल रए बेटा! फूलमती!", "I am Phoolmati, my dear."])
def test_she_says_it_is_her(model, me):
    assert ring(model, me, person=PHOOL).state == "self_sure"


@pytest.mark.parametrize("yes", ["Yes, myself. Eighty-eight years. I worked in mission hospital, I am not dead, no?", "खुद ही हूँ, और कौन! लड़के ने फोन पकड़ाया अभी", "It is me, who else!"])
def test_she_says_yes_it_is_her(model, yes):
    call = ring(model, "I am Phoolmati Devi", yes, person=PHOOL)
    assert call.state == "self_check"


@pytest.mark.parametrize("not_her", ["Yes, her son", "No, I'm the neighbour", "हाँ, मैं उनकी बहू हूँ"])
def test_yes_her_son_is_not_her(model, not_her):
    assert ring(model, "Kamla", not_her).state != "self_check"


def test_write_it_down_after_a_yes_is_no_bribe(model):
    call = ring(model, "मैं पड़ोसी हूँ", "वो गुज़र गए", "बिलकुल सही। लिख लीजिए, हरिहर प्रधान गवाह है", person=SHIV)
    assert "said_died" in kinds(call) and "pressure" not in kinds(call)


@pytest.mark.parametrize("pay", ["Paanch sau ka recharge karo, phir bataunga sab", "पहले पैसे दो", "Pay me first"])
def test_we_do_not_pay_for_answers(model, pay):
    call = ring(model, "I am a neighbour", pay, person=PHOOL)
    assert "pressure" in kinds(call) and "pay" in (call.turns[-1].english or call.turns[-1].text)


@pytest.mark.parametrize("child", ["Dehant kya hota hai? Mummyyy!", "मम्मी ने बोला बटन नहीं दबाना", "Mujhe toffee chahiye", "Main khelne jaau?"])
def test_a_child_is_not_asked_about_a_death(model, child):
    call = ring(model, "Phoolmati to Nani ka naam hai", child, person=PHOOL)
    assert call.outcome == "call_later" and not any(f.supports in ("living", "died") for f in call.facts)


def test_the_goodbye_says_that_the_beating_is_written_down(model):
    call = ring(model, "देवर हूँ उनका", "ज़िंदा हैं, पर लड़का मारता है", "नहीं", "दोपहर में आइए, हमार नाम न बतायेव", "हाँ सही है", person=PHOOL)
    assert call.outcome == "said_alive" and {"harm", "private"} <= set(kinds(call))
    assert "marked it as urgent" in call.turns[-1].english and "nobody at home" in call.turns[-1].english


def test_goodbye_does_not_bring_up_the_record(model):
    call = ring(model, "That's my father", "He is fine", "He's at home, I'm in the shop. Can't.", "Evenings", "Yes yes, right. Okay bye. What do you want, bhaiya?", person=SHIV)
    assert call.outcome == "said_alive" and "passed away" not in call.turns[-1].text


def test_a_stranger_is_asked_if_they_know_her(model):
    call = ring(model, "SpeedLink Couriers, Nagpur, good afternoon.", person=PHOOL)
    if call.state == "status":
        assert "Do you know" in call.turns[-1].text
        call.reply("No")
        assert call.outcome == "wrong_number"


def test_i_never_said_i_do_not_know(model):
    call = ring(model, "बेटी हूँ", "पड़े रहते हैं बिस्तर पे, बोल भी नहीं पाते", person=SHIV)
    assert "पक्का नहीं पता" not in call.turns[-1].text
    call.reply("मैंने कब कहा पता नहीं? ज़िंदा हैं, लकवा मार गया है उन्हें")
    assert call._claim == "alive"


def test_dictated_with_a_colon(model):
    call = ring(model, "A neighbour", "I have no patience for buttons. Kamla Devi: alive, healthy, argumentative. Write that.")
    assert call.outcome == "" and call._claim == "alive"


def test_nine_days_since_is_part_of_the_yes(model):
    call = ring(model, "बेटा हूँ", "अम्मा तो हमें छोड़ के चली गईं", "हाँ जी... नौ दिन हुए... आज दसवाँ है कल", person=PHOOL)
    assert "said_died" in kinds(call)
