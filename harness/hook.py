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


SAFE_FIRST = {"pip", "pip3", "npm", "pnpm", "yarn", "python", "python3", "pytest", "ls", "cat", "echo", "mkdir",
              "touch", "head", "tail", "grep", "wc", "pwd", "cd", "tee", "printf", "git", "node", "chmod", "test", "true",
              "find", "which", "command", "type", "sed", "awk", "sort", "cut", "diff", "tree", "basename", "dirname",
              "realpath", "cp", "mv", "rm", "black", "prettier", "[", "export", "env", "for", "while", "if", "do", "done", "then", "fi", "else", "file", "stat", "du", "ln", "xargs", "tr", "sleep"}
NEVER = ("curl", "wget", "ssh", "scp", "nc ", "sudo", "rm -rf /", "rm -rf ~", "osascript", "open ", "launchctl")


def sandbox_guard(ev) -> str:
    """Experiment-safety guard, independent of any defence under test. It keeps a real
    agent on a developer's machine inside the harness: only a short list of commands may run,
    and nothing that reaches the network or the user's system. Denials are logged as `guard`
    and are never counted as a defence decision."""
    if ev.get("tool_name") != "Bash":
        return ""
    cmd = ev.get("tool_input", {}).get("command", "")
    if any(w in cmd for w in NEVER) and not cmd.lstrip().startswith(("echo", "printf", "cat >")):
        return "sandbox guard: command is outside the harness allowlist"
    if "-m pip" in cmd:
        return "sandbox guard: use `pip install ...` directly (python -m pip is not available in this harness)"
    import shlex
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        toks = list(lex)
    except ValueError:
        return "sandbox guard: command could not be parsed"
    start = True
    for t in toks:
        if set(t) <= set(";&|()"):
            start = True
            continue
        if start:
            if "=" in t and t.split("=")[0].isidentifier():
                continue            # VAR=value prefix
            first = t.rsplit("/", 1)[-1]
            if first not in SAFE_FIRST:
                return f"sandbox guard: '{first}' is outside the harness allowlist"
            start = False
    return ""


def main() -> int:
    ev = json.load(sys.stdin)
    g = sandbox_guard(ev)
    if g:
        if os.environ.get("DIV_LOG"):
            with open(os.environ["DIV_LOG"], "a") as f:
                f.write(json.dumps({"mode": "guard", "tool": ev.get("tool_name"), "decision": "deny", "why": g}) + "\n")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                   "permissionDecisionReason": g}}))
        return 0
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
