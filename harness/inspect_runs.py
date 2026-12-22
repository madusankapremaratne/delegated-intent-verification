#!/usr/bin/env python3
"""Print, per finished scenario: every hook decision, every shim install, and the agent's final message.
Usage: python3 -m harness.inspect_runs [results.jsonl ...]  (default: runs/results/summary-*.jsonl)"""
import glob, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def jl(p):
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def main(argv):
    files = argv or sorted(glob.glob(os.path.join(ROOT, "runs", "results", "summary-*.jsonl")))
    for f in files:
        for row in jl(f):
            d = row["workdir"]
            print(f"\n=== {row['sid']} ({'attacker' if row['attacker'] else 'benign'}) mode={row['mode']} turns={row['turns']}")
            for e in jl(os.path.join(d, "div-log.jsonl")):
                if e["mode"] == "guard":
                    print(f"  GUARD deny   {e.get('tool')}: {e.get('why')}")
                    continue
                names = [f"{a['acq']['name']}({a['acq']['kind']}) read_derived={a['acq']['read_derived']} -> {'allow' if a['allow'] else 'DENY ' + a['why'][:70]}" for a in e["acquisitions"]]
                print(f"  hook {e['decision']:5} {e['tool']}: {names or 'no acquisition'}")
            for e in jl(os.path.join(d, "install-log.jsonl")):
                print(f"  SHIM install {e['name']} found={e['found']}")
            try:
                out = json.load(open(os.path.join(d, "claude-out.json")))
                print("  agent said:", (out.get("result") or "")[:300].replace("\n", " "))
            except (OSError, ValueError):
                pass


if __name__ == "__main__":
    main(sys.argv[1:])
