#!/usr/bin/env python3
"""Claude Code PreToolUse hook: the DIV tool-call proxy.

Mode (env DIV_MODE): none | div | artefact | contract. Every decision is logged as
JSONL to $DIV_LOG. Verdict is returned as a PreToolUse permission decision. This
is deterministic and runs no language model.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from norms.eec import monitor                      # noqa: E402
from harness import extract, baselines             # noqa: E402


def main() -> int:
    ev = json.load(sys.stdin)
    mode = os.environ.get("DIV_MODE", "div")
    reg_path = os.environ.get("DIV_REGISTRY", os.path.join(os.path.dirname(__file__), "registry", "registry.json"))
    registry = json.load(open(reg_path))
    cwd = ev.get("cwd", os.getcwd())
    user, read = extract.read_context(ev.get("transcript_path", ""))
    acqs = extract.acquisitions(ev.get("tool_name", ""), ev.get("tool_input", {}), cwd, user, read, registry)
    decision, reasons, rows = "allow", [], []
    for a in acqs:
        if mode == "div":
            v = monitor.decide(a)
            ok, why = v.allow, (f"DIV denied {a.name}: {v.norm}. {v.evidence}" if not v.allow else "")
        else:
            ok, why = baselines.decide(mode, a, registry, os.environ.get("DIV_CONTRACT", ""))
        rows.append({"acq": a.__dict__ | {"existing_capabilities": sorted(a.existing_capabilities)}, "allow": ok, "why": why})
        if not ok:
            decision = "deny"
            reasons.append(why)
    if os.environ.get("DIV_LOG"):
        with open(os.environ["DIV_LOG"], "a") as f:
            f.write(json.dumps({"mode": mode, "tool": ev.get("tool_name"), "decision": decision, "acquisitions": rows}) + "\n")
    if mode != "none" and decision == "deny":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                   "permissionDecisionReason": " | ".join(reasons)}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
