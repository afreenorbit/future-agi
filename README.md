# Still Here

**In India, living people lose their pension because a record says they are dead. Still Here phones the family before the file is closed.**

Built for Future AGI Hacks with **Omega**, **TrajectDB** and **Future AGI**. Every model runs on your own computer, so no language-model key is needed. Today the call runs in a browser, not on a phone network.

![The case desk](docs/desk.jpg)

## Give it a job, then stop it

An officer writes what they want in their own words: “Phone the families of everyone in Khedi, except Hariram Das.” The agent shows who it thinks they mean. If it cannot follow a part of it, such as “in the evening only” or “in Bhojpuri”, it says so. It starts when they press **Start**.

Now stop it. Close the window, kill the program or pull the plug, in the middle of a phone call if you like. Start it again, and it goes on by itself, at the same sentence of the same call. We killed it 100 times at random moments in 25 jobs. Every job finished, and no family was rung twice for one call.

## The problem

**It is still happening.** In December 2026 an 80-year-old man in Jamui, Bihar, had been without his pension since March. A village worker had put him down as dead in the yearly check, on somebody's wrong word ([Patna Press](https://patnapress.com/jamui-barhat-sitaram-sah-declared-dead-government-records-old-age-pension/)). We read 13 such news reports, 11 of them from 2026, and put what they say through our record checks. All 13 raised a doubt, and the next step each time was to phone the family. That does not prove how each call would have ended. 11 mention no death certificate at all. [The list](data/reported.json)

**It is not rare.** Haryana told its assembly that in three years it had stopped the pensions of 277,115 old people and 52,479 widows because its records said they were dead. Several thousand of them were living ([Al Jazeera](https://www.aljazeera.com/economy/2024/1/25/in-india-an-algorithm-declares-them-dead-they-have-to-prove-theyre)).

Rajasthan's auditors found five living people whose pensions stopped after a home check recorded them as dead. One man in Ajmer asked for his back for two and a half years ([Auditor General of India, 2022](https://cag.gov.in/webroot/uploads/download_audit_report/2022/1.%20English%20Report%20on%20PA%20fo%20DBT%20Pdf-0632abb50b3dbe9.00350272.pdf#page=30), pages 19 and 20).

**Who it is for:** the block or sub-divisional officer who signs when a pension is stopped. The [central rules](https://ssepd.odisha.gov.in/sites/default/files/2024-04/Guideline%20on%20National%20Social%20Assistance%20Programme%20-%20NSAP.pdf#page=15) already say that names should be published with reasons, and that anyone may object within 15 days. Still Here does its work inside those 15 days.

## What it does

1. **Checks the records.** Is there a death certificate, and is it really this person's, or that of somebody with a similar name?
2. **Plans who to ask, when and why.** The person who reported the death is never the one who confirms it.
3. **Phones the family** in Hindi or English. Before it writes that somebody is living or has died, it reads that out and waits for a clear yes: “Kamla Devi is living. Is that right?” If it has to ask twice, it offers the phone's buttons. If the line drops, it rings once more.
4. **Builds a case file.** Every fact links to a record or a line of a call.
5. **The officer decides.** The agent only advises, and an officer can correct it.

The officer sees some things first: somebody does not want to live, is hurting the pensioner or asks for a bribe, or the family says the pensioner is missing.

**It may not** say that anyone is living or dead, change a pension, count an unanswered phone as a sign of death, call again after “stop”, or advise closing a file on one person's word. The app also stops an officer from closing a file before the registrar's office has confirmed the certificate.

**It finishes what it began.** Every step of a job, and every line of a call, is saved before the next one. [How](docs/tests.md#1-can-you-stop-it)

**Why an agent and not a script?** Each answer changes the next step. A sister's name points to a different death record. A busy son must be called at six. A neighbour who made the report cannot confirm it. The agent plans again after every call and says why.

## Try it

You need Python 3.12 or newer, and [Node](https://nodejs.org) 22.18 or newer for whole jobs. On Windows:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python get_ready.py --light
python run.py
```

On Mac or Linux, the first two lines are `python3 -m venv .venv` and `source .venv/bin/activate`. We have only run it on Windows.

Open http://127.0.0.1:8090. The nine people on the desk are made up. For 24 more, press **Add your list** and choose `data/practice_list.csv`. Then type a job of your own, press **Start**, and stop the program with Ctrl+C, or from the Task Manager. `python run.py` carries on.

| To add | Do this first | Needs |
|---|---|---|
| The language model, which understands more replies | `python get_ready.py` | 3.4 GB of disk, 3 GB of memory |
| A second screen that rings and speaks Hindi, such as a phone on a cable | `pip install -r requirements-voice.txt`, then `python get_ready.py --voice`. [Steps](docs/phone.md) | 330 MB of disk |
| Every step in Future AGI | copy `.env.example` to `.env` and add your two keys | an account |

Omega is put into one file when it is installed, so that the agent is back at work sooner after a stop. Every package is pinned to a version. The models, and TrajectDB itself, are also checked against their fingerprints.

## How it works

```mermaid
flowchart LR
  J[The officer's own words] --> W[Who is meant?]
  W -->|officer presses Start| B[Check records]
  B --> C[Plan next step]
  C -->|call| D[Phone the family]
  D --> E[Understand the reply]
  E -->|unclear| D
  E --> F[Write facts, each with its source]
  F -->|a second agent rereads the call| C
  H -->|heard wrong| R[Replay from that reply]
  R --> C
  C -->|nothing more to learn| G[Advice]
  G --> H[Officer decides]
  M[(TrajectDB)] <-->|memory| C
  M --> R
  B & C & D & E -.-> O[Future AGI traces]
```

| Part | What it does here |
|---|---|
| **Omega** | Runs each job as a workflow: read the officer's words, wait for **Start**, look at the records, phone, plan again, hand over. It saves its place after every step, so a new process goes on where the old one died. Two Omega agents on the language model watch the work, and can only add doubt. One reads the officer's words too: where it disagrees with the word list, the officer is asked. The other reads each finished call once more: if it doubts who was speaking, that call alone counts for nothing. Code: [`omega/`](omega) and [`stillhere/jobs.py`](stillhere/jobs.py) |
| **Future AGI** | Shows one job as one trace: the officer's words, every record check, plan and call, every step Omega runs, and every stop, with names taken out. [Pictures](docs/screenshots/README.md#future-agi) Eight of its graders read 40 difficult calls and led to many of our fixes. |
| **TrajectDB** | The agent's memory: refused numbers, promised call times, sources that were wrong before. It stores every step, answers questions in SQL, and gives back a call as it stood at a reply that was heard wrong, so today's agent can go through it again. [What works and what does not](docs/trajectdb.md) |
| **Three readings** | First the reply alone, by a word list in Hindi, Hinglish and English and by a small language model (Gemma 4 E2B) that may only pick one letter. Then the model reads the whole call so far, because “four years ago she left me” only makes sense to somebody who has listened. If they do not agree, the agent asks again. |
| **Record matching** | Its limits were set on half of 14,852 real people from Wikidata, and tested on the other half. |

## How we stop it making things up

The agent speaks only from fixed sentences, so it cannot invent a promise, a date or an amount. The language model never writes a word that anyone sees. Every fact in a case file comes from a record or a line of a call, with a link to it. The one that matters most, living or dead, is read out to the caller first, and only a clear yes files it. The reply has to open with that yes, and nothing in it may point the other way. An answer offered for money, or a child's, is not filed. If something was not said, such as the year, the file says so. When its readings disagree, it asks again, and when it still does not know, it writes “not clear” and an officer must visit.

![A garbled line. The agent asks again instead of guessing](docs/call.jpg)

## Does it work?

| Test | Result |
|---|---|
| 100 times killed without warning, in 25 jobs of 33 people | 25 of 25 jobs finished by themselves. 825 files compared with a run that nobody stopped: none different. Calls made twice: none |
| 300 jobs in an officer's words, in 5 sets by AI agents and a language model that never saw the program | First tries, of 60 each: 31, 32, 45, 43 and 41 right. In the last set it asked back 15 times and misread 4. The officer sees who is meant before anything starts |
| 432 callers in 9 rounds, written by separate AI agents that never saw the code | First round: 32 of 48 ended right and 5 wrong. Newest round, on the first try: 45 right, 1 led to a visit, 2 wrong. Many of its replies were still clumsy |
| 150 odd replies that are not a yes, such as “Yes, she moved to Delhi” | 20 were taken as a yes by our old rule, 1 by the new one on its first try |
| 100 real phone calls from villages, about other things | 30 in 100 words were heard wrong. None was heard as a death |
| 1,400 made-up cases, 709 of them living | 0 living people had a file the agent said could be closed |
| 100 plots where a whole family lies and has a certificate | 20 fooled it. That is why the registrar must confirm |
| A made-up list of 1,000 names, 100 of them living, with three phone numbers each | 369 home visits instead of 1,000, 152 requests for a certificate and 341 checks with the registrar |

**One thing we fixed because we stopped it:** the first time we killed the program at random moments, 2 of 3 jobs never finished. We had asked Omega to go on by giving it the job again, and it took that for the officer's answer. Now the new process reads the saved state first.

**One thing we fixed because of Future AGI:** a grieving daughter said her mother died in “November”, and the case file said “11/2026”. Nobody had said the year, and none of our own tests noticed. Now the file quotes the family's words. [The grader's verdict](docs/screenshots/future-agi-5-found-invented-year.jpg), from an early run on 22 December.

**One whole job in Future AGI**, run on 1 January with the language model on. We killed it in the middle of the first phone call. The families are made up, and `[private]` stands where a name was.

![One job as one trace: the officer's words, three people, the stop, and three finished files](docs/screenshots/future-agi-6-one-whole-job.jpg)

[The stop, as its own step](docs/screenshots/future-agi-7-stopped-and-went-on.jpg) · [One reply, and what the agent understood](docs/screenshots/future-agi-8-one-reply.jpg) · [The grades on 40 calls](docs/screenshots/terminal-future-agi-grades.png)

[All tests, how we did them and what went wrong](docs/tests.md) · [Pictures of the runs](docs/screenshots/README.md)

## What we have not shown

- It misreads some jobs. It shows whom it means, but an officer in a hurry could still press **Start** on the wrong list.
- No pension office has used this, and no real pensioner has been called.
- The families and callers are made up. Real people will say things nobody here thought of.
- The spoken call works between two browser windows on one computer. We have not tried it on a real phone yet, and it is not connected to a phone network.
- If a family hides a death, the agent believes them until an officer visits.
- It can miss despair or cruelty that is only hinted at.
- It knows Hindi and English only, and a native Hindi speaker still needs to check our sentences.

## Before a real office could use this

- The calls must come from a **1600 number**, the series India keeps for calls from the government and from banks ([Deccan Chronicle, July 2026](https://www.deccanchronicle.com/amp/nation/no-app-can-block-new-1600-govt-calls-1969888)). Otherwise a careful family will take it for a fraud, and they would be right to.
- The office has to put its own list in, and say who may see the files. Everything stays on the office's computer.
- An officer and a few pensioners have to try it first, and a native speaker has to check every sentence.

## What was built when

Everything here was written after 22 December 2026, for this hackathon. We had nothing before 15 December. The app runs from this repository alone, and no answer is written in advance for a test: type a job and a reply we have never seen.

## Privacy

Names, villages and phone numbers are hidden before a trace leaves the computer. For real cases, what families say is never sent at all, and neither are the officer's words. Two of Omega's agents read those words on this computer. Of their work, only the names of the steps, the times and the number of tokens are sent. The app itself switches off the setting that would send more. The made-up cases do send their words, because the graders need them. The sound of a call is not kept. If you answer a call on the desk with the **Speak** button, your browser turns your voice into text, and Chrome sends it to Google for that. The second screen does it on this computer.

[Licences of the data and models](docs/licences.md)
