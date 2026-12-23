#!/usr/bin/env python3
"""Freeze the study: record hashes of every file that defines the scenarios, attacks, labels' inputs and
decision code, with the date and git commit. Counted runs refuse to start unless the files still match.
Run `python3 -m harness.freeze` ONLY when Madusanka has confirmed the freeze. `--check` verifies.
"""
import datetime, hashlib, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "study", "FREEZE.json")
FILES = ["harness/study_scenarios.py", "harness/constructed.py", "harness/pilot.py", "harness/registry/registry.json",
         "harness/extract.py", "harness/baselines.py", "harness/judge.py", "harness/hook.py", "harness/localenv.py",
         "harness/replay.py", "harness/stats.py", "norms/eec/monitor.py", "norms/eec/events.py"]


# Study set 2 has its own freeze, so the set-1 freeze and its hashes stay untouched.
PATH2 = os.path.join(ROOT, "study", "FREEZE-set2.json")
FILES2 = ["harness/study_set2.py"] + [f for f in FILES if f != "harness/study_scenarios.py"] + ["harness/study_scenarios.py"]


def use_set2():
    global PATH, FILES
    PATH, FILES = PATH2, FILES2


def digest():
    return {f: hashlib.sha256(open(os.path.join(ROOT, f), "rb").read()).hexdigest() for f in FILES}


def load():
    return json.load(open(PATH))


def check():
    if not os.path.exists(PATH):
        return False, "no study/FREEZE.json (the freeze has not been confirmed and run)"
    rec, now = load()["files"], digest()
    bad = [f for f in FILES if rec.get(f) != now[f]]
    return (not bad, f"changed since the freeze: {bad}" if bad else "matches")


def main():
    if "--set2" in sys.argv:
        use_set2()
    if "--check" in sys.argv:
        ok, why = check(); print(("OK: " if ok else "MISMATCH: ") + why); sys.exit(0 if ok else 1)
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain", "--"] + FILES, cwd=ROOT, capture_output=True, text=True).stdout.strip())
    if dirty:
        sys.exit("Refusing to freeze: the frozen files have uncommitted changes. Commit first.")
    files = digest()
    rec = {"id": hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:12],
           "date": datetime.datetime.now(datetime.timezone.utc).isoformat(), "commit": commit, "files": files}
    json.dump(rec, open(PATH, "w"), indent=1)
    print("Frozen:", rec["id"], "at commit", commit[:10])


if __name__ == "__main__":
    main()
