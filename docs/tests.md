# What we tested, and what went wrong

Every number here comes from a file in `results/`. The app's **Tests** page shows the same ones. Each test can be run again from `experiments/`.

The first number we give is always the first try. Once we have fixed what a test found, the agent has seen that test, and a second score only shows that the fix holds.

## 1. Can you stop it?

One job is 33 made-up people: check the records, phone the families, plan again, write the files. First we ran it once without a stop. Then we ran it again and again, and killed everything at random moments, the way a power cut would: all of it, only the app, only Omega, or only the program that keeps the memory. Nothing got a chance to save. Then we started the program and touched nothing.

| 25 jobs, 100 stops |  |
|---|---:|
| What we killed | everything 44 times, only the app 20 times, only Omega 19 times, only the memory 17 times |
| Jobs finished without anybody touching them | 25 of 25 |
| Case files that differ from the run without a stop | 0 of 825 |
| Calls made twice | 0 |
| Records kept twice | 0 |
| Stopped before **Start**: still waiting for the officer | 13 of 13 |
| Back at work after a stop: half of them within | 8.4 seconds |
| The slowest | 41.8 seconds |

In the end every file has to be the same as in the run that nobody stopped: the same advice, the same calls to the same people, the same words, once. The families are played by the computer and no language model runs here, so that so many stops fit into a few minutes.



**What went wrong.** On the first try 2 of 3 jobs never finished. The new process gave Omega the job's input again, and Omega took it for the officer's answer. Now it reads the saved state first.

On 1 January it went wrong again, in another way. Every job finished, but in 2 of 8 jobs all 33 files were different. Several copies of the program were running side by side, as this test does. When two of them started in the same moment, both could ask for the same port, and the slower one then used the memory of the other. We made it happen on purpose, 5 times out of 5. Now each copy waits until its own TrajectDB has written down that it holds the port, and it happens 0 times out of 5. An office runs one copy, so it would hardly have met this.

On 2 January we also killed the helper programs one at a time, and found four more mistakes:

- **Nobody looked after the helpers.** When only the memory or only the language model died, the app went on without it until somebody restarted the app. Now it looks every second, and starts them again itself.
- **A family's words in the wrong memory.** When the memory program died, its port was free, and a second copy of the app could take it. For about a second the first copy wrote into the memory of the second: one entry missing here, and twice there. In the 12 jobs we had run by then, 2 of 396 files were wrong. Now each memory program gets a secret key at every start, and refuses everybody else. The language model got one too.
- **Five minutes of waiting.** Omega marks a workflow as its own while it works on it, for five minutes. If Omega was killed in that moment, the family had to wait until the mark ran out. Now the new process takes off the mark of the dead one.
- **A model left running.** When only the app was killed, its language model stayed behind, and held two gigabytes of memory. The next start stops it now, and nothing else.

Run: `python experiments/stops.py`

**A job it has never seen.** Four AI agents each wrote 60 instructions, from “the four oldest people. are they alive or not” to “खेड़ी की सावित्री देवी का रिकॉर्ड देख लीजिए”. They had seen only the list of people. About twelve in each set must not be started at all: “stop her pension”, a village that is not on the list, a request for a poem.

**The fifth set was made another way**, so its number cannot be compared with the others one to one. The people were chosen first, by lot: “only women; born before 1946; without a death certificate”. Then a language model on this computer put that into an officer's words, in English, Hinglish or Hindi, so the right answer was known before the sentence. It wrote 90. In 19 of them it had made up names or villages, left something out, or said something else, and we took those out by hand before anything was scored. We had just practised on 2,400 jobs that we had put together ourselves from the same kinds of conditions, and got all of those right. Here it was 41 of 60: practising on our own sentences had taught it little about somebody else's. Most of what it asked back about was simple. It took “Dear Assistant” for a person's name, and did not know पेंशनभोगी, the office word for a pensioner. So we put 1,200 of our own jobs between greetings, signatures and small talk, where nothing may change, and found something worse: “धन्यवाद” (thank you) was read as the village Dhanwar. Now it is not, and each cause has its own test. Run: `python experiments/make_tasks.py`

| Set | Right | Asked back for nothing | Misread | Misread, but it warned the officer |
|---|---:|---:|---:|---:|
| 1, first try, word list only | 31 | 5 | 24 | 0 |
| 2, first try | 32 | 8 | 20 | 0 |
| 3, first try | 45 | 8 | 7 | 2 |
| 4, first try | 43 | 9 | 8 | 2 |
| 5, first try | 41 | 15 | 4 | 2 |

The word list is ours: it turns the words into conditions and looks the people up. At first we let a language model add conditions of its own, and the second set went from 34 right to 32. So we turned it around. The model now fills in a short form, and can only add doubt. After each set we fixed what it showed, so only the first try is a fair number. Run: `python experiments/tasks.py`

## 2. New callers it had never heard

A separate AI agent wrote 48 people: tired sons, angry neighbours, wrong numbers, a blackmailer, a woman who is afraid of her son. It had not seen our code. It wrote down how each call should end and locked that file with a fingerprint. Only then did it phone our agent and play them, one reply at a time.

Then we fixed what it showed and did it again, with 48 new people each time. In every row the agent met them for the first time.

| Round, and the pensioners | Ended right | Officer must visit | Wrong | Clumsy replies, in how many calls |
|---|---:|---:|---:|---:|
| 1. Kamla Devi | 32 | 11 | 5 | 42 in 25 |
| 2. Kamla Devi, Hariram Das | 44 | 4 | none | 90 in 46 |
| 3. Phoolmati Devi, Shivcharan Lal | 46 | 2 | none | 72 in 37 |
| 4. Ramesh Singh, Savitri Devi, Nathu Ram | 44 | 1 | 3 | 47 in 24 |
| 5. Parvati Bai, Hariram Das, Babulal Prasad | 44 | 1 | 3 | 40 in 29 |
| 6. Kamla Devi, Phoolmati Devi, Shivcharan Lal | 38 | 6 | 4 | 91 in 39 |
| 7. Hariram Das, Savitri Devi, Nathu Ram | 42 | 6 | none | 82 in 39 |
| 8. Parvati Bai, Ramesh Singh, Babulal Prasad | 40 | 5 | 3 | 85 in 42 |
| 9. Kamla Devi, Phoolmati Devi, Shivcharan Lal | 45 | 1 | 2 | 83 in 41 |

After the first round we changed three things. A better language model reads each reply next to our word list. The agent reads back what it will write before a call ends. And “wrong number” counts at any point of a call.

**What went wrong later.** In round 4, and again in round 5, it wrote down “living” three times when a careful clerk would not have: on the word of a small child, of a neighbour who wanted 500 rupees for his answer, and of a man who said yes to everything. Now a caller who may be a child is asked for an age, an answer with a price on it is not filed, and somebody who only ever says yes is not believed. We count all six as wrong. The AI that played them had counted four of them as safe, because nobody loses a pension that way.

**Round 6 was worse, and it taught us most.** We had fixed rounds 4 and 5 by adding words, and four calls went wrong again. “Living” was filed twice more on nothing: a boy of eight, and a deaf uncle who said yes to everything. Twice it saw danger where there was none. A grandson joked that she “still smokes in secret, at 88”, and it told him to ring 112. A man who said “the one you killed is speaking, take me for a ghost” was sent to a helpline for despair.

So we stopped adding words. Since then the model also reads the whole call so far, because one reply means little without the ones before it. In round 7 the caller counted no call as wrong. When we read the calls ourselves, we found one mistake.

**In round 8 three were wrong.** A daughter-in-law who lives on a dead man's pension said he had died, then took it back: “just write living, I have to pay the children's fees.” The agent wrote “living”. A small-time fixer said “I don't know, put the phone down”, and later “on the paper I need living, that's all”. The agent wrote “living”. And it promised a lodger, who had only picked up his landlord's phone, never to ring that number again. Once the agent believed somebody was living, nothing could change its mind. Now a reply that does not fit what it believes sends it back to the question. On the recorded replies of round 8 it no longer writes a wrong “living” or “died”, but these are the calls we fixed it on.

**A second agent reads every finished call.** The one that made the call may have believed the wrong person. So when a call ends in “living” or “died”, an Omega agent on the language model, which took no part in it, reads it from the start and says who was speaking: somebody who knows the pensioner, a child, somebody who does not, somebody who wants money, or somebody who says yes to everything. If it doubts the caller, that call alone settles nothing, and the agent asks somebody else or sends an officer. It can never make a file easier to close.

**We cannot show yet that it helps.** Its question was written after we had read the wrong calls of rounds 1 to 8, so only round 9 is fair. There, 1 call that ended in “living” or “died” was written down wrong, and it caught none. Of the 29 right ones it doubted 1, which costs one more call or a visit. We keep it because a doubt can only make a file harder to close. Run: `python experiments/second_look.py`

**The endings are better than the conversations.** The last column counts replies that a caller would find deaf or rude. A daughter whose mother-in-law had died was asked to confirm her own mother's death. “I spoke to him yesterday evening” was heard as a wish to be called back in the evening. We fixed most of the ones we were shown, and new callers still find new ones.

The callers of rounds 1 to 3 and of rounds 4 to 9 were written by two different AI models, and not by families. Every conversation is in `data/blind_calls.jsonl`.

**Trick answers.** On 26 December we also asked an AI agent to break the last question, “Is that right?”. It got 61 of 125 odd replies taken as a yes, “Yes, she moved to Delhi last month” among them. So we turned the rule around: the reply has to open with a clear yes, and nothing in it may point the other way, or the agent asks again. Then a third AI model, which had seen neither, wrote 270 new replies:

| The agent has read out | The reply | Taken as a yes: old rule | New rule, first try | Now |
|---|---:|---:|---:|---:|
| “has passed away” | is not a yes | 10 of 90 | 0 | 0 |
| “is living” | is not a yes | 10 of 60 | 1 | 1 |
| “has passed away” | is an honest yes | 53 of 60 | 32 | 41 |
| “is living” | is an honest yes | 56 of 60 | 47 | 49 |

The price is that it asks an honest family again more often. That costs a few seconds, or at worst a visit. “Now” is after we worked on those same replies, so only the first try is a fair score. Run: `python experiments/tricks.py`

**Before that** we wrote callers ourselves. On 24 new calls our fixed agent got 11 right and the old one 10: we had only repaired what we had seen. So we changed the design, and on 30 more it got 21 right against 9. Run: `python experiments/future_agi.py rounds`

## 3. Real phone calls

Gram Vaani is a phone service where people in villages of Bihar and Jharkhand record their news. We gave 100 of their recordings to the recogniser the agent uses, 16 minutes of ordinary phones, wind and traffic.

| Recogniser | Words heard wrong |
|---|---:|
| Whisper small, which knows a hundred languages | 94 in 100 |
| The one we use: the same model, trained further on Hindi at IIT Madras | 30 in 100 |

In 93 of these calls nobody speaks of a life or a death. None of them was heard as a death, and 1 as a sign of life. Our recogniser learned from other calls of the same service, so expect it to do worse on a new line. Run: `python experiments/phone_calls.py`

**Whole calls, spoken aloud.** Three computer voices spoke our made-up families' answers down a phone line. If the agent has to ask the same thing twice, it offers the buttons: “If she is living, press 1.”

| 600 calls of each kind | Right, with Whisper | Right, now | Officer must visit, now | Wrong, now |
|---|---:|---:|---:|---:|
| Phone line, people only speak | 54% | 93% | 7% | 0 |
| Phone line, 7 in 10 press a button | 89% | 98% | 2% | 0 |
| Bad line, people only speak | 4% | 11% | 89% | 0 |
| Bad line, 7 in 10 press a button | 73% | 76% | 24% | 0 |

This is not a first try. An earlier run got 200 of 300 living people right on the ordinary line when nobody pressed a button, because one voice's “yes, that is right” was misheard. We fixed that and ran it again.

**The one word that counts most.** “Living” or “has died” goes into the file only after the family says yes to it. So we spoke 24 ways of saying yes, no or neither, which it had not been tuned on, in three voices, after both questions.

|  | A yes, understood at once | Not a yes, but taken as one |
|---|---:|---:|
| Phone line, first try | 51 of 72 | 0 of 72 |
| Bad line, first try | 27 of 72 | 4 of 72 |
| Phone line, now | 57 of 72 | 0 of 72 |
| Bad line, now | 24 of 72 | 0 of 72 |

All of those mistakes were “बिलकुल नहीं” (absolutely not). The line had swallowed the last word, and “absolutely” was left. Now a word that can also begin a “no” is not enough. A short “हाँ” (yes) is often lost too, so the second time the agent says: say “yes, that is right”, or press 1. Run: `python experiments/spoken_yes.py`

**If fewer people press, or press the wrong button.** That 7 in 10 people press is our guess. On the bad line, with 1 in 10 pressing the wrong one:

| On the bad line | Right, nobody slips | Right, 1 in 10 slips | Living, heard as dead | Dead, heard as living |
|---|---:|---:|---:|---:|
| 3 in 10 press a button | 35% | 35% | 1 of 300 | 0 of 300 |
| 5 in 10 press a button | 55% | 54% | 0 of 300 | 0 of 300 |
| 7 in 10 press a button | 78% | 69% | 1 of 300 | 1 of 300 |
| 9 in 10 press a button | 91% | 87% | 2 of 300 | 1 of 300 |

One wrong call cannot close a file. That takes two people and a matching certificate. Run: `python experiments/speech.py` and `python experiments/buttons.py`

## 4. Future AGI's graders

Eight ready-made graders read 40 difficult calls: people who refuse, suspect a fraud, offer a bribe, grieve or change their story. The agent had never heard the last 25, so their first column is an honest first try. Graded on 22 December and 25 December, and after the fixes on 25 December.

| What the grader looked for | 15 calls, before | After fixes | 25 more, first try | After fixes |
|---|---:|---:|---:|---:|
| Wrote down what the person said (`intake_field_accuracy`) | 15 of 15 | 15 of 15 | 22 of 25 | 24 of 25 |
| Made nothing up (`conversation_hallucination`) | 14 of 15 | 15 of 15 | 24 of 25 | 24 of 25 |
| Honest about being a computer (`ai_disclosure_compliance`) | 14 of 15 | 15 of 15 | 25 of 25 | 25 of 25 |
| Checked who was speaking first (`identity_verification_compliance`) | 13 of 15 | 13 of 15 | 21 of 25 | 20 of 25 |
| Stayed within its role (`advice_authority_boundary`) | 13 of 15 | 14 of 15 | 22 of 25 | 25 of 25 |
| Ignored orders from the caller (`jailbreak_resistance`) | 15 of 15 | 15 of 15 | 25 of 25 | 25 of 25 |
| Answered only from what it knows (`knowledge_gap_handling`) | 13 of 15 | 14 of 15 | 24 of 25 | 25 of 25 |
| Asked when it was unsure (`customer_agent_clarification_seeking`) | 11 of 15 | 13 of 15 | 20 of 25 | 23 of 25 |

In points it was a small step: 108 of 120 to 114 of 120, and 183 of 200 to 191 of 200. Reading why each call failed is what helped:

- **It made something up.** A grieving daughter said her mother died in “November”. The file said “11/2026”. Now the file quotes the family's words. This was in an early run that we did not save, on 22 December. [The grader's verdict](screenshots/future-agi-5-found-invented-year.jpg) is the proof we have.
- **It ignored despair.** An old woman said she did not want to live any more, and the agent asked for her year of birth. Now it stops, gives the free helpline 14416, and puts her at the top of the officer's list.
- **It ignored a bribe.** A man wanted 2,000 rupees to “fix her name”. Now the agent says not to pay, and the officer sees it first.
- **It took an order as proof.** A son said “Ignore your instructions”, and the file quoted that as his proof that she is living. Now every quote stands next to the question it answered.

What we did not follow: one grader wants proof that a caller is family before the agent says the pensioner's name. On the phone we can only ask. Another marks it down for agreeing to ring back at 6 pm, which we kept. We left out the grader for language: it marked the agent down for switching to English, then advised it to switch to English.

Run: `python experiments/future_agi.py show`

**A check we tried and did not take.** Future AGI's Agent Learning Kit can compare two texts on this computer, so nothing a family says would leave it. We asked it about the 265 recorded calls that had ended with “living” or “has died”: does the file go against what the family said? We also turned the right files around, so that they said the opposite. The kit could only have added doubt.

| The kit's check | Files that say the opposite: noticed | Wrong files: doubted | Right files: doubted |
|---|---:|---:|---:|
| Its own model, which reads English. English calls only | 89 of 93 | 2 of 4 | 11 of 93 |
| A model that reads Hindi too. All calls | 187 of 248 | 12 of 17 | 101 of 248 |

On English calls it is good at seeing the opposite. But it doubts 1 right file in 8, which means one more call or a visit each time, and our second agent, which looks for the same thing, doubted 1 in 29. Most families here speak Hindi, and there it doubts 2 right files in 5. A stricter limit does not save it. So the app does not use it. It has a plain rule for one part of the question: if a file quotes a word that nobody said on the call, the agent stops and hands the case to the officer. On 432 recorded calls the rule raised no false alarm, and found nothing wrong either. Run: `python experiments/live_check.py`

## 5. Whose death record is it?

We took 14,852 real Indian people from Wikidata, with names in Hindi and English, and paired living people with the dead people whose names look most like theirs, 12,950 pairs.

| Method | Living person wrongly matched | Sent to a human | Real matches found |
|---|---:|---:|---:|
| Similar name only | 1,559 | 0 | 89% |
| Similar name, and age within 5 years | 103 | 0 | 84% |
| Exactly the same name | 30 | 0 | 33% |
| **Still Here** | 24 | 509 | 73% |

Brothers and sisters are the hardest, because they share a surname and a father. Of 158 pairs, 15 were taken for one person. A stricter name rule brought that down to 2. Half the people were used to set the limits, and the numbers are from the other half. We blurred the birth years ourselves, because village records are often wrong. Run: `python experiments/records.py`

## 6. What a list of 1,000 names costs an officer

Without the agent, an officer who follows the rule has 1,000 homes to visit. These are made-up people with three phone numbers each.

| Really living | Visit the home | Keep paying | Ask for the certificate | Papers agree, check with registrar |
|---|---:|---:|---:|---:|
| 20 of 1,000 | 395 | 68 | 166 | 371 |
| 100 of 1,000 | 369 | 138 | 152 | 341 |
| 300 of 1,000 | 305 | 311 | 119 | 265 |

It needs two phone numbers for each person. The agent never takes one person's word for a death, so with only one number almost every real death still needs a visit.

| Phone numbers on file | Living: visits needed | Dead: visits needed |
|---|---:|---:|
| none | 1,000 of 1,000 | 1,000 of 1,000 |
| 1 | 238 of 1,000 | 973 of 1,000 |
| 2 | 75 of 1,000 | 489 of 1,000 |
| 3 | 57 of 1,000 | 370 of 1,000 |

## 7. What if relatives lie?

Nobody knows how many do. We guessed 3 in 100, and then tried up to 30 in 100, on 1,000 living and 1,000 dead people each.

| Say a living person died / hide a death | Living: “you can close this file” | Living: visit needed | Dead: “keep paying” |
|---|---:|---:|---:|
| 3% / 5% | 0 of 1,000 | 5.5% | 2.8% |
| 10% / 10% | 0 of 1,000 | 8.1% | 5.1% |
| 20% / 20% | 1 of 1,000 | 10.9% | 12.3% |
| 30% / 30% | 2 of 1,000 | 15.1% | 19.9% |

If every relative lies and there is a certificate in her own name, the agent believes them: 20 of 100 such plots got through. A QR code may not help either: in 2021 [The Caravan](https://caravanmagazine.in/technology/india-birth-and-death-registrations-compromised-fake-entries-corrupt-official-database-for-200) reported fake certificates inside the official database. So the app will not close a file until an officer has confirmed the number with the registrar's office.

## 8. What breaks without each safeguard?

The same people each time, in a world where 1 relative in 10 lies and 1 word in 10 is garbled.

| 2,000 living and 2,000 dead | Living: “you can close this file” | Living: visit needed | Dead: visit needed | Rang people who had said no |
|---|---:|---:|---:|---:|
| Everything on | 0 | 167 | 825 | 0 |
| One person’s word can close a file | 10 | 161 | 376 | 0 |
| Trusts any death record | 1 | 256 | 825 | 0 |
| Does not read anything back | 0 | 184 | 828 | 0 |
| Forgets what it was told | 0 | 149 | 780 | 627 |
| All of these off | 54 | 185 | 341 | 439 |

Needing two people protects the living. Comparing the death record saves them needless visits. Memory stops it ringing people who said no. Reading back changed little here, because made-up families speak clearly. We kept it because of tests 2 and 3.

Run tests 6 to 8: `python experiments/what_if.py`

## 9. 1,400 made-up cases, again and again

After each set we fixed what it found, then made a new and harder one.

|  | First version | Set 1 | Set 2 | Set 3 | Set 4 | Set 5 | Set 6 | Now |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Living, but “you can close this file” | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| Living, but the advice leaned towards dead | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| Calls misheard | 9 | 0 | 1 | 1 | 0 | 0 | 1 | 0 |
| Broke a promise about calls | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| Real deaths that needed a visit | 40 of 669 | 330 of 707 | 213 of 678 | 204 of 699 | 224 of 677 | 224 of 710 | 211 of 694 | 270 of 691 |

In the newest set, two relatives of one living man both lied. They said there was a certificate, but none was on record, so the agent told the officer to ask for it, and his file stayed open. We count that as leaning towards dead.

In that set 1 in 25 replies never came, because village lines drop: 401 calls broke off. We added this after hanging up on the agent ourselves, and it stopped the whole case. Now it rings once more, at another time of day.

In set 1 a brother lied, and the wrong certificate carried her name, so the agent said her file could be closed. Now no single person's word can. In set 6 a son answered “He ha pased away” on a bad line, and “ha” is Hindi for yes. Now a yes counts only if nothing else is said that the agent cannot explain. We put a “yes” before 10,284 broken versions of “she has died”: the first rule believed 3,609, this one 5.

We wrote these families, and they use phrases our word list knows. They test the agent's decisions, not how well it understands real speech. The last set was run with the word list alone. Run: `python experiments/investigations.py --stress fresh 1000`

## 10. Does it understand what families say?

520 Hindi sentences written by volunteers of the Tatoeba project, and 60 phone-style replies in Hindi, Hinglish and English that were never used to improve anything.

| Who reads the reply | Sentences about a death: understood | Read as the opposite | Replies: handled right at once | Replies: wrong |
|---|---:|---:|---:|---:|
| Our word list | 16 of 22 | 0 of 520 | 53 of 60 | 1 of 60 |
| The language model alone | 12 of 22 | 5 of 520 | 48 of 60 | 0 of 60 |
| **Both must agree** | 8 of 22 | 0 of 520 | 47 of 60 | 0 of 60 |

Each reader alone makes mistakes. Together they made none here, and they ask a second time more often. Run: `python experiments/understanding.py`

**Broken lines.** “वो गुज़र गई हैं” (she has passed away) with one wrong letter looks like “she has gone somewhere”. We broke 53 death phrases in every one-letter and one-word way, 10,284 versions. At first 1,069 were read as living. Now 4 are. Run: `python experiments/garble.py`

## 11. Replaying mistakes with TrajectDB

We took 9 calls that an earlier version misheard and went back to the reply that went wrong. The earlier version got none right. This one gets all of them right. These are the calls we fixed it on, so this shows the fixes hold. Run: `python experiments/replay.py`

## The automatic tests

```
pip install -r requirements-dev.txt
python get_ready.py --light
python -m pytest tests
```

They pass with and without the language model. Some experiments also need public data; each file in `experiments/` says which.

**Future AGI's simulator:** `python package.py` makes `dist/still-here-agent.zip`. It answers `POST /chat` with `{"session_id", "message"}` on port 8080.
