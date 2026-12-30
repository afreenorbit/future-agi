# Still Here

**In India, living people lose their pension because a record says they are dead. Still Here phones the family before the file is closed.**

Built for Future AGI Hacks, Track 06, with Future AGI and TrajectDB. Every model runs on your own computer, so no language-model key is needed.

![The case desk](docs/desk.jpg)

## The problem

Rajasthan's auditors found five living people whose pensions stopped after a home check recorded them as dead. One man in Ajmer asked for his back for two and a half years ([Auditor General of India, 2022](https://cag.gov.in/webroot/uploads/download_audit_report/2022/1.%20English%20Report%20on%20PA%20fo%20DBT%20Pdf-0632abb50b3dbe9.00350272.pdf#page=30), pages 19 and 20). Haryana stopped 63,353 old-age pensions using a database, and 44,050 of those people were later found eligible ([Al Jazeera](https://www.aljazeera.com/economy/2024/1/25/in-india-an-algorithm-declares-them-dead-they-have-to-prove-theyre)). Nobody has published how many of them had been marked dead.

**Who it is for:** the block or sub-divisional officer who signs when a pension is stopped. The [central rules](https://ssepd.odisha.gov.in/sites/default/files/2024-04/Guideline%20on%20National%20Social%20Assistance%20Programme%20-%20NSAP.pdf#page=15) already say that names should be published with reasons, and that anyone may object within 15 days. Still Here does its work inside those 15 days.

## What it does

1. **Checks the records.** Is there a death certificate, and is it really this person's, or that of somebody with a similar name?
2. **Plans who to ask, when and why.** The person who reported the death is never the one who confirms it.
3. **Phones the family** in Hindi or English. It reads back what it will write: “Kamla Devi is living. Is that right?” If it has to ask twice, it offers the phone's buttons. If the line drops, it rings once more.
4. **Builds a case file.** Every fact links to a record or a line of a call.
5. **The officer decides.** The agent only advises, and an officer can correct it.

The officer sees some things first: somebody does not want to live, is hurting the pensioner or asks for a bribe, or the family says the pensioner is missing.

**It may not** say that anyone is living or dead, change a pension, count an unanswered phone as a sign of death, call again after “stop”, or advise closing a file on one person's word. The app also stops an officer from closing a file before the registrar's office has confirmed the certificate.

**Why an agent and not a script?** Each answer changes the next step. A sister's name points to a different death record. A busy son must be called at six. A neighbour who made the report cannot confirm it. The agent plans again after every call and says why.

## Try it

You need Python 3.12 or newer.

```
python -m venv .venv
.venv\Scripts\activate          (on Mac or Linux: source .venv/bin/activate)
pip install -r requirements.txt
python get_ready.py --light
python run.py
```

Open http://127.0.0.1:8090. The nine people on the desk are made up.

| To add | Do this first | Needs |
|---|---|---|
| The language model, which understands more replies | `python get_ready.py` | 3.4 GB of disk, 3 GB of memory |
| A second screen that rings and speaks Hindi, such as a phone on a cable | `pip install -r requirements-voice.txt`, then `python get_ready.py --voice`. [Steps](docs/phone.md) | 330 MB of disk |
| Every step in Future AGI | copy `.env.example` to `.env` and add your two keys | an account |

Every download is pinned to a version and checked against its fingerprint.

## How it works

```mermaid
flowchart LR
  A[Person marked dead] --> B[Check records]
  B --> C[Plan next step]
  C -->|call| D[Phone the family]
  D --> E[Understand the reply]
  E -->|unclear| D
  E --> F[Write facts, each with its source]
  H -->|heard wrong| R[Replay from that reply]
  R --> C
  F --> C
  C -->|nothing more to learn| G[Advice]
  G --> H[Officer decides]
  M[(TrajectDB)] <-->|memory| C
  M --> R
  B & C & D & E -.-> O[Future AGI traces]
```

| Part | What it does here |
|---|---|
| **Future AGI** | Traces every record check, plan and call. Eight of its graders read 40 difficult calls and led to many of our fixes. |
| **TrajectDB** | The agent's memory: refused numbers, promised call times, sources that were wrong before. It stores every step, answers questions in SQL, and gives back a call as it stood at a reply that was heard wrong, so today's agent can go through it again. [What works and what does not](docs/trajectdb.md) |
| **Two readers** | A word list in Hindi, Hinglish and English, and a small language model (Gemma 4 E2B) that may only pick one letter. Both must agree, or the agent asks again. |
| **Record matching** | Its limits were set on 14,852 real people from Wikidata. |

## How we stop it making things up

The agent speaks only from fixed sentences, so it cannot invent a promise, a date or an amount. The language model never writes a word that anyone sees. Every fact in a case file comes from a record or a line of a call, with a link to it, and is read back to the caller before it is filed. If something was not said, such as the year, the file says so. When the two readers disagree, it asks again, and when it still does not know, it writes “not clear” and an officer must visit.

![A garbled line. The agent asks again instead of guessing](docs/call.jpg)

## Does it work?

| Test | Result |
|---|---|
| 48 new callers, written by a separate AI agent that never saw the code | 46 ended right on the first try, 2 led to a visit, none wrong. The first version we tested this way got 32 of 48 right and 5 wrong. Many replies were still clumsy |
| 100 real phone calls from villages, about other things | 30 in 100 words were heard wrong. None was heard as a death |
| 1,400 made-up cases, 709 of them living | 0 living people had a file the agent said could be closed |
| 100 plots where a whole family lies and has a certificate | 20 fooled it. That is why the registrar must confirm |
| A list of 1,000 names, 100 of them living | about 369 home visits instead of 1,000 |

**One thing we fixed because of Future AGI:** a grieving daughter said her mother died in “November”, and the case file said “11/2026”. Nobody had said the year, and none of our own tests noticed. Now the file quotes the family's words.

![One call in Future AGI, with names hidden](docs/future-agi-trace.jpg)

[All tests, how we did them and what went wrong](docs/tests.md) · [Pictures of the runs](docs/screenshots/README.md)

## What we have not shown

- No pension office has used this, and no real pensioner has been called.
- The families and callers are made up. Real people will say things nobody here thought of.
- The spoken call works between two browser windows on one computer. We have not tried it on a real phone yet, and it is not connected to a phone network.
- If a family hides a death, the agent believes them until an officer visits.
- It can miss despair or cruelty that is only hinted at.
- It knows Hindi and English only, and a native Hindi speaker still needs to check our sentences.

## Privacy

Names, villages and phone numbers are hidden before a trace leaves the computer. For real cases, what families say is never sent at all. The made-up cases do send their words, because the graders need them. The sound of a call is not kept.

[Licences of the data and models](docs/licences.md)
