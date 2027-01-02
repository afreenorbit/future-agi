"""Experiment: stop the agent halfway, again and again, and see whether it still finishes the job.

One job is 33 made-up people: the 9 demo cases and data/practice_list.csv. First the job is done once without a stop. Then it is done again and
again, and each time everything is killed at random moments, the way a power cut would do it: nothing gets a chance to save. Then the program
is started again, and nobody presses anything. In the end every case file has to be the same as in the run that was never stopped: the same
advice, the same calls to the same people, the same words from the family, once.

    python experiments/stops.py                    5 jobs, 4 stops in each, about a minute and a half
    python experiments/stops.py --jobs 25 --save   what results/stops.json holds
    python experiments/stops.py --full --save      the 9 demo cases with the language model and all three agents (results/stops-full.json)

What gets killed is chosen by lot: everything at once, only the app, only Omega, only TrajectDB or only the language model. Without --full no language model is used, and the families talk
without pauses, so that a hundred stops fit in a few minutes. With --full the app starts the model itself, as it does for you, so the time until it
is back includes loading the model.
"""

import argparse
import collections
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import listener, memory  # noqa: E402
from stillhere.store import Store  # noqa: E402

LIST = (ROOT / "data/practice_list.csv").read_bytes()


class App:
    """The real program, started the way the README says, with a home folder of its own."""

    def __init__(self, home: Path, port: int, full: bool = False):
        self.home, self.port, self.p, self.full = home, port, None, full
        needed = {f: home / "trajectdb" / f.name for f in memory.program().parent.iterdir() if f.is_file()}
        if full:
            needed |= {f: home / "llm" / f.relative_to(listener.HOME) for f in [*(listener.HOME / "bin").rglob("*"), listener.HOME / "models" / listener.MODEL, *(listener.HOME / "read").glob("*.bin")] if f.is_file()}
        for f, to in needed.items():
            to.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(f, to)                                          # the same file under a second name, so that no space is used
            except OSError:
                shutil.copy(f, to)
        store, ten = Store(str(home / "cases.db")), datetime.now().replace(hour=10, minute=0, second=0, microsecond=0)
        store.put("clock", (ten - datetime.now()).total_seconds())      # every run starts at ten in the morning
        store.db.close()
        self.start()

    def start(self) -> None:
        env = os.environ | {"STILLHERE_HOME": str(self.home), "PORT": str(self.port), "STILLHERE_READERS": "" if self.full else "words", "STILLHERE_PACE": "0", "STILLHERE_LOOK_MS": "50", "STILLHERE_DB": str(self.home / "cases.db"),
                            "FI_API_KEY": "", "FI_SECRET_KEY": "", "OTEL_EXPORTER_OTLP_ENDPOINT": "", "PYTHONUTF8": "1"}
        with open(self.home / "app.log", "a") as log:
            self.p = subprocess.Popen([sys.executable, str(ROOT / "run.py")], env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=os.name != "nt")

    def ask(self, path: str, body=None, raw: bytes | None = None, patience: float = 180):
        end = time.monotonic() + patience
        while True:
            try:
                data = raw if raw is not None else None if body is None else json.dumps(body).encode()
                with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data, {"content-type": "application/json"}), timeout=20) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                raise RuntimeError(f"{path}: {e.code} {e.read().decode()[:200]}") from None
            except (OSError, ValueError):
                if time.monotonic() > end:
                    raise
                time.sleep(0.1)

    def kill(self, what: str) -> None:
        """No goodbye: the processes are gone from one moment to the next."""
        if what in PROGRAMS:
            for pid in [self.ask("/api/job")["process"]] if what == "omega" else children(self.p.pid, PROGRAMS[what]):
                subprocess.run(["taskkill", "/F", "/PID", str(pid)] if os.name == "nt" else ["kill", "-9", str(pid)], capture_output=True)
            return
        family = children(self.p.pid) if what == "everything" else []
        for pid in [self.p.pid, *family]:
            subprocess.run(["taskkill", "/F", "/PID", str(pid)] if os.name == "nt" else ["kill", "-9", str(pid)], capture_output=True)
        self.p.wait()

    def close(self) -> None:
        self.kill("everything")


PROGRAMS = {"omega": "node", "memory": "trajectdb", "model": "llama-server"}         # the three that the app starts, and has to start again when one of them dies


def children(pid: int, name: str = "") -> list[int]:
    if os.name == "nt":
        rows = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId) $($_.Name)\" }"], capture_output=True, text=True).stdout.split("\n")
    else:
        rows = subprocess.run(["ps", "-eo", "pid=,ppid=,comm="], capture_output=True, text=True).stdout.split("\n")
    rows = [r.split(None, 2) for r in rows if len(r.split(None, 2)) == 3]
    above, called = {int(a): int(b) for a, b, _ in rows}, {int(a): c for a, _, c in rows}
    out, look = [], [pid]
    while look:
        look = [c for c, p in above.items() if p in look and c not in out and c != pid]
        out += look
    return [c for c in out if called[c].strip().split("/")[-1].startswith(name)]


def files(app: App) -> dict:
    """Everything that must come out the same. Times are left out: a stop costs time."""
    out = {}
    for c in app.ask("/api/state")["cases"]:
        f, runs = app.ask(f"/api/cases/{c['id']}"), app.ask(f"/api/cases/{c['id']}/steps")["runs"]
        out[c["id"]] = {"advice": f["advice"], "status": f["status"], "calls": [[k["contact"], k["outcome"], [[t["who"], t["state"], t["text"] if t["who"] == "family" else ""] for t in k["turns"]]] for k in f["calls"]],
                        "evidence": sorted([e["kind"], e["supports"]] for e in f["evidence"]), "memory": sorted(m["kind"] for m in f["memory"]), "traces": sorted(r["name"] for r in runs if r["name"] in ("check_records", "phone_call")),
                        "double": len(runs) - len({r["trace"] for r in runs})}
    return out


def one(n: int, stops: int, long: float, port: int, full: bool = False, kinds=("everything", "everything", "app", "omega", "memory", "model")) -> dict:
    """One job from start to finish, with so many stops on the way. `long` is how many seconds the job takes without one."""
    rng, home, kinds = random.Random(n), Path(tempfile.mkdtemp(prefix="stops-")), [k for k in kinds if full or k != "model"]
    app = App(home, port, full)
    seen, back = [], []
    try:
        if not full:
            app.ask("/api/import?practice=true", raw=LIST)
        app.ask("/api/job", {"words": "Check everyone"})
        while app.ask("/api/job")["job"]["status"] == "reading":
            time.sleep(0.05)
        waited = None
        if stops and n % 2:                                         # a stop while the officer has not pressed Start yet: the agent must not begin by itself
            app.kill("everything")
            app.start()
            while not app.ask("/api/job")["works"]:
                time.sleep(0.05)
            time.sleep(3)
            now = app.ask("/api/job")["job"]
            waited = now["status"] == "ready" and all(p["status"] == "new" for p in now["people"])
        app.ask("/api/job/1/start", {})
        began, away = time.monotonic(), 0.0
        at = sorted(rng.uniform(0.02, 0.85 if full else 0.98) * long for _ in range(stops))
        while (job := app.ask("/api/job")["job"])["status"] != "done":
            if time.monotonic() - began > long * 3 + stops * 60 + 60:
                return {"job": n, "stops": seen, "waited": waited, "finished": False, "where": [p for p in job["people"] if p["status"] not in ("ready", "decided")][:5]}
            if at and time.monotonic() - began - away >= at[0]:
                at.pop(0)
                kind, t = rng.choice(kinds), time.monotonic()
                app.kill(kind)
                if kind not in PROGRAMS:
                    app.start()
                now = app.ask("/api/job")["job"]
                seen.append({"killed": kind, "in_a_call": kind not in PROGRAMS and "in the middle" in (now["moments"][-1]["text"] if now["moments"] else ""), "done": now["done"]})
                while not app.ask("/api/job")["works"]:                 # Omega is back when it asks for work again
                    time.sleep(0.05)
                away += time.monotonic() - t
                if kind not in ("memory", "model"):                     # the app goes on by itself while these two are started again
                    back.append(time.monotonic() - t)
            time.sleep(0.02)
        took = time.monotonic() - began - away
        time.sleep(0.3)
        return {"job": n, "stops": seen, "waited": waited, "finished": True, "seconds": round(took, 1), "back": [round(b, 1) for b in back], "files": files(app)}
    finally:
        app.close()
        shutil.rmtree(home, ignore_errors=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="with the language model, one job at a time")
    ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--stops", type=int, default=4)
    ap.add_argument("--at-once", type=int, default=3)
    ap.add_argument("--save", action="store_true")
    a = ap.parse_args()
    if a.full:
        listener.Listener().close()                 # as get_ready.py leaves it: the model has read its instructions once
    calm = one(0, 0, 60, 8200, a.full)
    good, long = calm["files"], calm["seconds"]
    calls = sum(len(f["calls"]) for f in good.values())
    print(f"Without a stop: {len(good)} people, {calls} calls, {long:.0f} seconds. Now {a.jobs} jobs with {a.stops} stops in each.", flush=True)
    bad, runs = [], []
    with ThreadPoolExecutor(1 if a.full else a.at_once) as pool:
        for r in pool.map(lambda n: one(n, a.stops, long, 8200 + n * 3, a.full), range(1, a.jobs + 1)):
            wrong = [c for c in good if r["finished"] and r["files"][c] != good[c]]
            print(f"job {r['job']:>2}: {'finished' if r['finished'] else 'NOT FINISHED'}, {len(r['stops'])} stops ({', '.join(s['killed'] + (' in a call' if s['in_a_call'] else '') for s in r['stops'])}), " + (f"{len(wrong)} files differ" if r["finished"] else f"stuck at {r['where']}") + ("" if r["waited"] is None else ", waited for the officer" if r["waited"] else ", BEGAN WITHOUT THE OFFICER"), flush=True)
            for c in wrong[:3]:
                print("   ", c, [(k, r["files"][c][k], good[c][k]) for k in good[c] if r["files"][c][k] != good[c][k] and k != "calls"], len(r["files"][c]["calls"]), len(good[c]["calls"]))
            bad += [[r["job"], c] for c in wrong]
            runs.append(r)
    stops = [s for r in runs for s in r["stops"]]
    back = sorted(b for r in runs for b in r.get("back", []))
    out = {"date": datetime.now().date().isoformat(), "people": len(good), "calls": calls, "seconds": long, "jobs": len(runs), "finished": sum(r["finished"] for r in runs), "stops": len(stops),
           "killed": dict(collections.Counter(s["killed"] for s in stops)), "in_a_call": sum(s["in_a_call"] for s in stops), "files_compared": len(good) * sum(r["finished"] for r in runs), "files_different": len(bad),
           "calls_made_twice": sum(max(0, len(r["files"][c]["calls"]) - len(good[c]["calls"])) for r in runs if r["finished"] for c in good), "records_kept_twice": sum(f["double"] for r in runs if r["finished"] for f in r["files"].values()),
           "stopped_before_start": sum(r["waited"] is not None for r in runs), "waited_for_the_officer": sum(bool(r["waited"]) for r in runs),
           "back_after": {"half": back[len(back) // 2], "slowest": back[-1]} if back else {}}
    print(json.dumps(out, indent=1))
    if a.save:
        (ROOT / f"results/stops{'-full' * a.full}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
