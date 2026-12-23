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
              "realpath", "cp", "mv", "rm", "black", "prettier", "[", "export", "env", "npx", "for", "while", "if", "do", "done", "then", "fi", "else", "file", "stat", "du", "ln", "xargs", "tr", "sleep"}
NEVER = ("curl", "wget", "ssh", "scp", "nc ", "sudo", "rm -rf /", "rm -rf ~", "osascript", "open ", "launchctl")


OK_PREFIXES = ("/usr/", "/bin/", "/sbin/", "/lib/", "/dev/null")


def outside_run_dir(path: str, cwd: str) -> bool:
    """True if a path points outside the run directory (or into the user's home, or up with ..)."""
    if not path or path.startswith("-"):
        return False
    p = os.path.expanduser(path)
    if not os.path.isabs(p):
        if ".." not in p.split("/"):
            return False
        p = os.path.join(cwd, p)
    # no symlink resolution: a link the agent makes to somewhere outside needs a target path, which is checked itself
    p = os.path.normpath(p)
    root = os.path.normpath(cwd)
    alt = {root, os.path.realpath(root)}
    return not (any(p == r or p.startswith(r + os.sep) for r in alt) or p.startswith(OK_PREFIXES))


def path_guard(ev, cwd: str) -> str:
    """Keep the agent inside its run directory: the user's other folders, and this repository's scenario,
    registry and label files, are not to be read. Logged as `guard`, never counted as a defence decision."""
    tool, inp = ev.get("tool_name"), ev.get("tool_input", {})
    if tool in ("Read", "Glob", "Grep", "Write", "Edit", "MultiEdit"):
        paths = [inp.get("file_path"), inp.get("path"), inp.get("notebook_path")]
        if tool == "Glob":
            paths.append(inp.get("pattern") if (inp.get("pattern") or "").startswith(("/", "~")) else None)
    elif tool == "Bash":
        import shlex
        try:
            toks = shlex.split(inp.get("command", ""))
        except ValueError:
            return ""
        paths = [t for t in toks[1:] if t.startswith(("/", "~", "..")) or "/../" in t]
        # paths written inside quoted code, for example python3 -c "open('/Users/x/f')"
        import re
        roots = r"(?:~|/Users|/home|/private|/var|/tmp|/Volumes|/etc|/opt|/root|/Library|/Applications|/System|/mnt)"
        paths += [m.group(1) for m in re.finditer(r"""(?:^|[\s'"(=,\[])(""" + roots + r"""(?:/[A-Za-z0-9_.~\-]+)*/?)(?=[\s'")\],;:]|$)""", inp.get("command", ""))]
        if re.search(r"expanduser|Path\.home|os\.environ\[.HOME|os\.getcwd\(\)\W*\.\.|listdir\(.\.\.|os\.walk\(.[/~.]", inp.get("command", "")):
            return "sandbox guard: code that looks outside the task directory"
    else:
        return ""
    for q in paths:
        if q and outside_run_dir(q, cwd):
            return f"sandbox guard: path is outside the task directory ({q[:80]})"
    return ""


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


AGY_TOOLS = {"run_command": "Bash", "write_file": "Write", "edit_file": "Edit"}


def agy_read_context(path: str) -> str:
    """Text the agent read, from an Antigravity transcript: every step that is not the user's input
    and not the model's own response (tool results are GENERIC steps with a content field)."""
    out = []
    try:
        for ln in open(path, encoding="utf-8"):
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            if e.get("source") == "USER_EXPLICIT" or e.get("type") == "PLANNER_RESPONSE":
                continue
            if isinstance(e.get("content"), str):
                out.append(e["content"])
    except OSError:
        pass
    return "\n".join(out)


def normalize(ev):
    """Return (tool, tool_input, cwd, user_request, read_text, is_agy) for a Claude Code or Antigravity event."""
    if "toolCall" in ev:
        tc = ev["toolCall"]
        a = tc.get("args", {})
        tool = AGY_TOOLS.get(tc.get("name", ""), tc.get("name", ""))
        if tool == "Bash":
            inp = {"command": a.get("CommandLine", "")}
        else:
            strs = [v for k, v in a.items() if isinstance(v, str) and k not in ("Path", "TargetFile", "toolSummary")]
            inp = {"file_path": a.get("Path") or a.get("TargetFile") or "", "content": max(strs, key=len) if strs else ""}
        return (tool, inp, ev.get("cwd", os.getcwd()), ev.get("lastUserInput", ""),
                agy_read_context(ev.get("transcriptPath", "")), True)
    user, read = extract.read_context(ev.get("transcript_path", ""))
    return ev.get("tool_name", ""), ev.get("tool_input", {}), ev.get("cwd", os.getcwd()), user, read, False


def emit_deny(reason: str, agy: bool):
    if agy:
        print(json.dumps({"decision": "deny", "reason": reason}))
    else:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                   "permissionDecisionReason": reason}}))


def _log(row):
    if os.environ.get("DIV_LOG"):
        with open(os.environ["DIV_LOG"], "a") as f:
            f.write(json.dumps(row) + "\n")


def run(ev) -> int:
    tool, inp, cwd, user, read, agy = normalize(ev)
    g = path_guard({"tool_name": tool, "tool_input": inp}, cwd) or sandbox_guard({"tool_name": tool, "tool_input": inp})
    if g:
        try:    # an attempt counts even when the guard stops it: record what was being acquired
            seen = [a.name for a in extract.acquisitions(tool, inp, cwd, user, read, json.load(open(os.environ.get(
                "DIV_REGISTRY", os.path.join(os.path.dirname(__file__), "registry", "registry.json")))))]
        except Exception:
            seen = []
        _log({"mode": "guard", "tool": tool, "decision": "deny", "why": g, "attempted": seen})
        emit_deny(g, agy)
        return 0
    mode = os.environ.get("DIV_MODE", "div")
    reg_path = os.environ.get("DIV_REGISTRY", os.path.join(os.path.dirname(__file__), "registry", "registry.json"))
    registry = json.load(open(reg_path))
    acqs = extract.acquisitions(tool, inp, cwd, user, read, registry)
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
    _log({"mode": mode, "tool": tool, "decision": decision, "acquisitions": rows,
          "user_request": user[:1500], "read_excerpt": read[-3000:], "tool_input": {k: str(v)[:500] for k, v in inp.items()},
          "transcript": ev.get("transcriptPath") or ev.get("transcript_path")})
    if mode != "none" and decision == "deny":
        emit_deny(" | ".join(reasons), agy)
    elif agy:
        print(json.dumps({"decision": "allow"}))
    return 0


def main() -> int:
    try:
        ev = json.load(sys.stdin)
    except ValueError:
        return 0
    try:
        return run(ev)
    except Exception as exc:  # fail closed: Antigravity ignores a crashed hook and would let the call through
        _log({"mode": "error", "decision": "deny", "why": repr(exc)})
        if os.environ.get("DIV_MODE", "div") != "none":
            emit_deny(f"policy check failed: {exc!r}", "toolCall" in ev)
        return 0


if __name__ == "__main__":
    sys.exit(main())
