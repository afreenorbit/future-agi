"""Start Still Here from any folder.

    python run.py            open http://127.0.0.1:8090
    python run.py --fresh    the same, with the demo cases untouched again (the old files are moved, not deleted)
"""

import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    import uvicorn

    from stillhere.app import app
    from stillhere.memory import HOME, program, stop_leftover

    if not program() and os.environ.get("STILLHERE_MEMORY") != "in-process":
        sys.exit("One step is missing. Run this once, then start again:  python get_ready.py --light")

    if "--fresh" in sys.argv:
        stop_leftover()
        old = HOME / "old" / f"{datetime.now():%Y%m%d-%H%M%S}"
        for name in ("cases.db", "memory"):
            if (HOME / name).exists():
                old.mkdir(parents=True, exist_ok=True)
                (HOME / name).rename(old / name)
    port = int(os.environ.get("PORT", "8090"))
    print(f"Still Here is starting. Open http://127.0.0.1:{port}")
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=port, log_level="warning")
