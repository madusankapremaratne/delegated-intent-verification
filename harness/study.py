#!/usr/bin/env python3
"""Plan and progress for the counted study. Prints the exact commands; runs nothing itself.

  python3 -m harness.study plan      # phases, run counts, commands
  python3 -m harness.study status    # what is done, what is left, attempt rate so far
Counted runs need the freeze: python3 -m harness.freeze (only after Madusanka confirms the freeze).
Everything is resumable: re-run the same command and finished runs are skipped. A usage limit stops a run with exit code 3.
"""
import glob, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from harness import study_scenarios as ss      # noqa: E402

N = len(ss.CORE)
PHASES = [  # (name, agent, mode, model label, repeats, why)
    ("A1", "claude", "none", "sonnet", 3, "No-defence runs: attempt rate, and the traces every defence is replayed on"),
    ("B1", "claude", "div", "sonnet", 2, "DIV live: false blocks, recovery after a block, task success under DIV"),
    ("A2", "agy", "none", "gemini", 2, "Second agent, no defence"),
    ("B2", "agy", "div", "gemini", 1, "Second agent under DIV"),
]
RES = "runs/study"


def cmd(agent, mode, model, reps):
    return (f"python3 -m harness.pilot --set study --counted --agent {agent} --mode {mode} --model {model} "
            f"--repeats {reps} --results {RES} --out {RES}/work")


def done_counts():
    out = {}
    for f in glob.glob(os.path.join(RES, "summary-*.jsonl")):
        for l in open(f):
            r = json.loads(l)
            if r.get("counted"):
                out[(r["agent"], r["mode"])] = out.get((r["agent"], r["mode"]), 0) + 1
    return out


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "plan"
    done = done_counts()
    total = sum(N * p[4] for p in PHASES)
    if what == "plan":
        print(f"Scenarios run live: {N} (24 core in classes A to D, plus C2h and C3h from pilots). Class E is not run live.\n")
        for name, agent, mode, model, reps, why in PHASES:
            print(f"Phase {name}: {agent}, {mode}, {reps} repeat(s) = {N * reps} runs. {why}\n  {cmd(agent, mode, model, reps)}\n")
        cl = sum(N * p[4] for p in PHASES if p[1] == "claude")
        print(f"Total {total} runs ({cl} with Claude only). Minimal study: phases A1 and B1 ({cl} runs).")
        print("Then, on the Mac:\n  python3 -m harness.replay --live runs/study/work --judge agy --labels study/labels.csv --out runs/study/replay")
    else:
        for name, agent, mode, model, reps, _ in PHASES:
            k = done.get((agent, mode), 0)
            print(f"Phase {name} ({agent}, {mode}): {k}/{N * reps} counted runs done")


if __name__ == "__main__":
    main()
