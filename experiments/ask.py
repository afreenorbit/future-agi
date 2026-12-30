"""Ask the running app's TrajectDB the questions behind the "Agent's record" page. Start the app first.

    python experiments/ask.py                      all of them
    python experiments/ask.py visits sources       only these
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stillhere import memory, review  # noqa: E402

if __name__ == "__main__":
    db = memory.client(next((a for a in sys.argv[1:] if a.startswith("http")), memory.URL))
    names = [a for a in sys.argv[1:] if a in review.QUESTIONS] or review.QUESTIONS
    for name in names:
        sql = review.QUESTIONS[name]
        print(f"\n-- {name}\n{sql}")
        rows = [", ".join(f"{k} {v:g}" if isinstance(v, float) else f"{k} {v or '-'}" for k, v in r.items() if k not in ("created_ns", "item")) for r in review.ask(db, name)]
        print("   " + ("\n   ".join(" | ".join(rows[i:i + 3]) for i in range(0, len(rows), 3)) or "nothing yet"))
