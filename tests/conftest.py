import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import reader  # noqa: E402


def pytest_report_header():
    return "understanding replies with the word list" + (" and the language model" if reader.available() else " alone (python get_ready.py also downloads the language model)")


class Remembered(dict):
    """The model gives the same answer to the same prompt, so a second test run need not ask again. The key is a hash of the whole prompt, instructions included."""

    def __init__(self, folder: Path):
        super().__init__()
        folder.mkdir(parents=True, exist_ok=True)
        for f in folder.glob("*.jsonl"):
            for line in f.read_text(encoding="utf-8").splitlines():
                try:
                    k, v = json.loads(line)
                    super().__setitem__(bytes.fromhex(k), v)
                except ValueError:                          # a run that was stopped in the middle of a line
                    continue
        self.file = (folder / f"{os.getpid()}.jsonl").open("a", encoding="utf-8")

    def __setitem__(self, k, v):
        super().__setitem__(k, v)
        self.file.write(json.dumps([k.hex(), v]) + "\n")
        self.file.flush()


@pytest.fixture(scope="session")
def model():
    m = reader.load(threads=6)             # everything here must hold with or without the language model
    if hasattr(m, "_seen"):
        m._seen = Remembered(ROOT / ".pytest_cache" / re.sub(r"\W+", "-", m.name))
    return m
