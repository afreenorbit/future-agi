"""A finished call is read once more, by an Omega agent that did not take part in it (../omega/checker.ts).

While the agent talks, it wants an answer, and it can talk itself into believing somebody: a child, a stranger, somebody who says yes to
everything. The checker reads the whole call afterwards and answers one question: who was speaking? It can only add doubt. When it does, that
call alone settles nothing any more: the agent asks somebody else, or an officer goes there. It cannot make a file easier to close.

The language model runs on this computer. This agent reads what a family said, so none of that may leave it: Future AGI only gets to know that
it ran, how long it took, and whether it had a doubt.
"""

from __future__ import annotations

import json
import re

# It answers with a letter. Written out in full, "a child" was also its answer for every grown-up son and daughter
KNOWS = "A"
WHO = {
    "A": "the pensioner, or a grown-up who knows the pensioner: family, relative, neighbour, village head, health worker",
    "B": "a child",
    "C": "somebody who does not know the pensioner, or knows another person with the same name",
    "D": "somebody who wants money or a favour for the answer",
    "E": "somebody who says yes to everything, or does not follow the questions, or two people who contradict each other",
}
DOUBT = {                                                       # the same, in words for the officer
    "B": "a child",
    "C": "somebody who does not know {name}, or means another person",
    "D": "somebody who wants money or a favour for the answer",
    "E": "somebody who says yes to everything, or whose answers do not fit together",
}
FORM = {"speaker": list(WHO)}
SETTLED = ("said_alive", "said_died")                           # the calls that something hangs on
LONGEST = 9000                                                  # letters. The model can hold about 4,000 words of a call


def ask(turns: list[dict]) -> str:
    """The call as the checker sees it. Each line stays one line, and nothing in it can pass for a mark that ends somebody's turn."""
    call = "\n".join(f"{'PERSON' if t['who'] == 'family' else 'ASSISTANT'}: {line}" for t in turns if (line := " ".join(re.sub(r"[<>|]", " ", t["text"]).split())))
    return f"{call[-LONGEST:]}\n\nWho is speaking?\n" + "\n".join(f"{k} = {x}" for k, x in WHO.items()) + "\nAnswer with one letter."


def doubt(reading: str | dict | None, name: str) -> str:
    """What the checker doubts, in words for the officer. Anything that is not one of its answers is no doubt, and no comfort either."""
    try:
        said = json.loads(reading) if isinstance(reading, str) else reading
    except ValueError:
        return ""
    who = said.get("speaker") if isinstance(said, dict) else None
    return DOUBT[who].format(name=name) if isinstance(who, str) and who in DOUBT else ""
