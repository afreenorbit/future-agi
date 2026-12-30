"""Make dist/still-here-agent.zip: only what Future AGI's simulator needs. No keys, no news links, no test data, no results."""

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = ["Dockerfile", "compose.yaml", "requirements.txt", "get_ready.py", "run.py", "data/demo_cases.json"]

if __name__ == "__main__":
    out = ROOT / "dist/still-here-agent.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in FILES + sorted(str(p.relative_to(ROOT)).replace("\\", "/") for p in (ROOT / "stillhere").glob("*") if p.suffix in (".py", ".json")):
            z.write(ROOT / f, f)
    print(f"{out.name}: {out.stat().st_size / 1024:.0f} KB")
