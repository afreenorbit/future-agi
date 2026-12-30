# How Still Here uses TrajectDB

TrajectDB holds what the agent remembers and every step it takes. The app starts it, on this computer only, and stops it again.

The official case file is kept apart, in SQLite: cases, evidence, calls and officers' decisions. If TrajectDB were lost, no decision would be lost.

## What it does in the app

| When | What happens | Where in the code |
|---|---|---|
| Before each call | The agent asks what it remembers about this phone number **as of now**: refused, wrong number, "call after six", no answer. This changes who it rings and when. | `agent.py`, `_contact` |
| After each call | It stores what it learned. A promised time has an end date, so it is forgotten once it has passed. | `agent.py`, `end_call` |
| On every step | Records checked, plans, replies understood, rules checked. The same steps go to Future AGI, with names hidden. | `record.py` |
| On the case page | "Every step the agent took" is read back from TrajectDB. | `review.py`, `steps` |
| On the "Agent's record" page | Who needs a visit, who marks living people as dead, how calls ended. Each answer shows the SQL behind it. | `review.py`, `QUESTIONS` |
| When an officer says "heard wrong" | See below. | `agent.py`, `heard_wrong` |
| When the program is killed | What the agent wants to remember is written into the case file first and passed on to TrajectDB right after. After a stop, whatever was left is passed on once. | `carry_on.py`, `Outbox` |

## When a reply was heard wrong

1. An officer reads a call and presses "Heard wrong?" beside a reply.
2. The whole call is set aside in the case file, and the family is asked again.
3. TrajectDB gives back the conversation as it stood at that reply.
4. Today's agent goes through it again. Its reading is stored as a second trace, forked from the first, and both are scored.
5. Every later version can be put through all the kept replies, and TrajectDB compares the versions.

We use the same comparison for new calls. On 30 calls that neither version had heard, it found 14 better with the new version and 2 worse. Those two showed us what to fix next. Run it: `python experiments/future_agi.py rounds`

A correction can never make a file easier to close. If a sign of life is set aside, someone must still visit.

## Works, and does not work

Checked on TrajectDB 1.12.0, on Windows. Run it yourself: `python experiments/trajectdb_check.py`

| Works, and we use it | Does not work in this release, so we do not use it |
|---|---|
| Memory with an end date, asked as of any moment | Writing into a branch. The docs in the repository describe four ways. One answers 404. The other three answer "201 created" but write to `main`. |
| SQL over steps, memory and scores | Comparing two versions when both scores sit on one trace. In our check it reported 1.0 for the version that scored 0. We give each version its own trace. |
| A call as a tree of steps (without tool results, so we store those as attributes) | |
| Giving back a conversation at one reply | |
| Traces forked from another trace | |
| Comparing two versions by score, and versioned datasets | |

Branches can be created and compared, but in this release nothing can be put in them over HTTP. We use forked traces instead.
