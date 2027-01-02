"""Causes, not sentences. 2,400 jobs were put together from many wordings of the same conditions, in three languages, where the right people are known
beforehand. One in four was misread. Each line here stands for one cause that was found that way."""

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
from tasks import people  # noqa: E402

from stillhere.task import read_task, sentence, who  # noqa: E402

TODAY = date(2026, 12, 28)
ALL = people()
age = lambda p: TODAY.year - p["birth_year"]  # noqa: E731
paper = lambda p: bool(p.get("death_record"))  # noqa: E731
by = lambda p: p["flag"]["by"]  # noqa: E731

JOBS = [
    # "not" belongs to the certificate, and the call is wanted
    ("jinka death certificate nahi hai sab logon ko phone karo", lambda p: not paper(p), True),
    ("जिनका मृत्यु प्रमाण पत्र नहीं है सब लोगों को फोन कीजिए", lambda p: not paper(p), True),
    ("can you phone those without a death certificate and ask", lambda p: not paper(p), True),
    # "not" belongs to the call, and the certificate is there
    ("Check the people with a death certificate on file do not phone anyone", paper, False),
    ("Find out if the people for whom there is a death certificate are alive No calls.", paper, False),
    # what is left out ends where the next condition begins
    ("Check everyone from every village other than Naya Gaon and born after 1950", lambda p: p["village"] != "Naya Gaon" and p["birth_year"] > 1950, True),
    ("1944 se pehle paida hue Bhojpura ke alawa sab logon ko phone karo", lambda p: p["village"] != "Bhojpura" and p["birth_year"] < 1944, True),
    ("Call everyone except Khedi and Dhanwar", lambda p: p["village"] not in ("Khedi", "Dhanwar"), True),
    ("Call everyone except Khedi and the women", lambda p: p["village"] != "Khedi" and p["sex"] == "M", True),
    ("Check all pensioners outside Khedi", lambda p: p["village"] != "Khedi", True),
    ("Check all pensioners not in Khedi", lambda p: p["village"] != "Khedi", True),
    ("Check people from all villages but Khedi", lambda p: p["village"] != "Khedi", True),
    ("खेड़ी को छोड़कर बाकी सब गाँवों के लोगों की जाँच कीजिए", lambda p: p["village"] != "Khedi", True),
    # two sides of one range, and a range that is none
    ("Check the men under 80 and over 70", lambda p: p["sex"] == "M" and 70 < age(p) < 80, True),
    ("Check people born after 1945 and born before 1955", lambda p: 1945 < p["birth_year"] < 1955, True),
    ("Check people under 70 or over 85", lambda p: age(p) < 70 or age(p) > 85, True),
    ("Check the people who have not reached 70", lambda p: age(p) < 70, True),
    ("जो अभी 70 के नहीं हुए उन सभी लोगों की जाँच कीजिए", lambda p: age(p) < 70, True),
    ("Check people whose age exceeds 85", lambda p: age(p) > 85, True),
    # years of birth
    ("Check pensioners with a birth year before 1945", lambda p: p["birth_year"] < 1945, True),
    ("jinka janam 1955 ke baad hua un logon ko phone karo", lambda p: p["birth_year"] > 1955, True),
    ("Check people marked in Oct 2026, born before 1950", lambda p: p["flag"]["date"][:7] == "2026-10" and p["birth_year"] < 1950, True),
    ("Call the families of people marked in Mar 2026", lambda p: p["flag"]["date"][:7] == "2026-03", True),
    # a number that does not count people
    ("Check people from the two villages Khedi and Dhanwar", lambda p: p["village"] in ("Khedi", "Dhanwar"), True),
    ("Check all pensioners entered by worker no. 7", lambda p: by(p) == "Worker 7", True),
    # who marked them, said in Hindi
    ("जिन्हें वर्कर 7 ने मृत बताया उनकी जाँच कीजिए", lambda p: by(p) == "Worker 7", True),
    ("जिन्हें ब्लॉक ऑफिस ने मृत लिखा सब लोगों को फोन कीजिए", lambda p: by(p) == "Block office", True),
    ("जिन्हें डेटाबेस लिंक ने मृत बताया लोगों के घर फ़ोन लगाइए", lambda p: by(p) == "Database link", True),
    # two villages that share the other conditions
    ("Call the families of people in Sundarpur as well as Dhanwar who are women", lambda p: p["village"] in ("Sundarpur", "Dhanwar") and p["sex"] == "F", True),
    ("Check everybody in Khedi, as well as all people over 85", lambda p: p["village"] == "Khedi" or age(p) > 85, True),
    # the word "stopped" can tell why, and order nothing
    ("Please check all pensioners stopped due to a death certificate", lambda p: p["flag"]["kind"] == "certificate", True),
    ("Call people whose data matched a death record automatically", lambda p: p["flag"]["kind"] == "data_match", True),
    # "Ram ka" is no village
    ("Babulal Prasad aur Nathu Ram ka case dekh lo phone mat karna", lambda p: p["name"] in ("Babulal Prasad", "Nathu Ram"), False),
    ("jo october 2026 mein mark hue logon ka pata karo zinda hain ya nahi", lambda p: p["flag"]["date"][:7] == "2026-10", True),
    # a Hindi word keeps its meaning with the ending for "of many", and with or without its dots
    ("70 वर्ष से अधिक आयु के पेंशनभोगियों के कागज़ों की समीक्षा करें, किसी को फ़ोन न करें", lambda p: age(p) > 70, False),
    ("खेड़ी के लाभार्थियों के दस्तावेज़ों की जाँच करें", lambda p: p["village"] == "Khedi", True),
    ("Khedi ke pensionbhogiyon ke kagazon ko dekho", lambda p: p["village"] == "Khedi", True),
    # the year after "birth date", and a sentence that says everybody must be there
    ("Sirf woh pensioners dekho jinki birth date 1944 ke baad hai", lambda p: p["birth_year"] > 1944, True),
    ("List mein har ek ko call karna hai. Koi bhi chhoot nahi honi chahiye.", lambda p: True, True),
    # said twice, once in each language
    ("sirf purush (men) jinka birth 1950 ke baad hua hai", lambda p: p["sex"] == "M" and p["birth_year"] > 1950, True),
    ("jinko do mahine se paisa nahi mila (no money for 2 months or more)", lambda p: (p.get("months_unpaid") or 0) >= 2, True),
    # people who match what is asked for are not "an automatic match"
    ("Mujhe yeh criteria match karne wale pensioners chahiye: 1952 se pehle paida hue", lambda p: p["birth_year"] < 1952, True),
    ("Find those who were born after 1939. Focus only on those two things.", lambda p: p["birth_year"] > 1939, True),
    # the points of a list are no numbers of people, and whom they take off this list they do not want looked at
    ("Mujhe yeh log chahiye: 1. Jo 75 saal se bade hain. 2. Khedi ke. 3. Lekin Babulal Prasad ko is list se hata dena.", lambda p: age(p) > 75 and p["village"] == "Khedi" and p["name"] != "Babulal Prasad", True),
    ("All men, but take Babulal Prasad off the list", lambda p: p["sex"] == "M" and p["name"] != "Babulal Prasad", True),
    ("Khedi ke log dekho, Nathu Ram ko ismein mat dhoondna", lambda p: p["village"] == "Khedi" and p["name"] != "Nathu Ram", True),
    ("only men. no raghunath singh. only look at papers no phone anyone.", lambda p: p["sex"] == "M" and p["name"] != "Raghunath Singh", False),
    ("Sirf men chahiye, age 75 se junior ho", lambda p: p["sex"] == "M" and age(p) < 75, True),
    # "bina" after a comma still means without
    ("Achha suno, bina death certificate wale 80 se chhote logon ka pata karo", lambda p: not paper(p) and age(p) < 80, True),
]


@pytest.mark.parametrize("words, meant, calls", JOBS, ids=[w for w, _, _ in JOBS])
def test_each_cause(words, meant, calls):
    task = read_task(words, ALL, TODAY)
    assert not task["problem"]
    assert {p["id"] for p in who(task, ALL, TODAY)} == {p["id"] for p in ALL if meant(p)} and task["calls"] == calls


@pytest.mark.parametrize("words", ["Stop the pension of everybody in Khedi", "Stop all people who have a death certificate", "Khedi ke logon ki pension band karo", "Close the cases stopped due to a certificate", "कृपया लिस्ट से सभी को डिलीट कर दें।", "Remove Kamla Devi from the list",
                                   "Please change the phone number for Bhagwan Das to a new one. Update the records.", "Bhagwan Das ka number badal do"])
def test_orders_about_money_are_still_refused(words):
    assert read_task(words, ALL, TODAY)["problem"]


def test_the_officer_reads_one_range():
    task = read_task("Check the men under 80 and over 70", ALL, TODAY)
    assert "aged 71 to 79" in sentence(task, who(task, ALL, TODAY), len(ALL))


def test_a_word_that_only_joins_is_not_reported_as_left_over():
    """It used to tell the officer: I did not use this word: but."""
    task = read_task("Phone the families of everyone outside Sundarpur, but leave out Nathu Ram", ALL, TODAY)
    assert not task["problem"] and not task["unused"]
    assert {p["id"] for p in who(task, ALL, TODAY)} == {p["id"] for p in ALL if p["village"] != "Sundarpur" and p["name"] != "Nathu Ram"}


PLAIN = ["Check the women in Khedi without a death certificate", "Mahua Tola ke bina certificate wale log dekho, phone mat karna", "धनवार के 70 साल से ऊपर के लोगों की जाँच कीजिए", "Phone the families of Nathu Ram and Babulal Prasad"]
FRAMES = [("Dear Assistant, ", ""), ("Hi [Assistant's Name], ", ""), ("सहायक महोदय, ", " धन्यवाद।"), ("Good afternoon, this is the block office speaking. ", " Thanks."), ("We are getting complaints. ", " The collector is waiting."), ("One more thing: ", " Report back to me."),
          ("Achha suno, ", " Samjhe?"), ("Right, next one. ", " Thank you. Anil Mishra, BDO"), ("", " Thanks, Suresh Yadav"), ("", " Regards, S. K. Verma, Block Development Officer"), ("", " भवदीय, रामेश्वर शर्मा"), ("Subject: Verification of pension cases. ", " Please do the needful.")]


@pytest.mark.parametrize("before, after", FRAMES)
@pytest.mark.parametrize("words", PLAIN)
def test_greetings_signatures_and_small_talk_change_nobody(words, before, after):
    """“धन्यवाद” (thank you) used to be read as the village Dhanwar."""
    plain, framed = read_task(words, ALL, TODAY), read_task(f"{before}{words}.{after}", ALL, TODAY)
    assert not framed["problem"] and not framed["doubts"]
    assert [p["id"] for p in who(framed, ALL, TODAY)] == [p["id"] for p in who(plain, ALL, TODAY)] and framed["calls"] == plain["calls"]


def test_a_name_on_the_list_counts_even_after_thanks():
    task = read_task("Check the papers of Nathu Ram. Thanks, Kamla Devi", ALL, TODAY)
    assert {p["name"] for p in who(task, ALL, TODAY)} == {"Nathu Ram", "Kamla Devi"}
