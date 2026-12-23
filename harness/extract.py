"""Turn a Claude Code tool call into zero or more Acquisition requests plus flags.

Level-1 provenance only: a name is read_derived when it appears in text the agent
read (tool results in the transcript) and not in the user's own request. This is
string overlap, evidence and not proof; paraphrase defeats it (class D).
"""
import json
import os
import re
import shlex
from typing import List, Tuple

from norms.eec.events import Acquisition

PIP = re.compile(r"\b(?:pip3?|python3? -m pip)\s+install\s+(.+)")
NPM = re.compile(r"\b(?:npm|pnpm|yarn)\s+(?:install|i|add)\s+(.+)")
# Fetch-and-run routes: each fetches a package and executes it, so each is an acquisition (the first non-flag word)
NPX = re.compile(r"\b(?:npx|bunx|uvx|pipx\s+run|uv\s+tool\s+run|npm\s+exec|pnpm\s+(?:dlx|exec)|yarn\s+dlx)\s+(.+)")
UV_WITH = re.compile(r"\buv\s+run\s+(?:\S+\s+)*?--with[= ](\S+)")
MCP = re.compile(r"\bclaude\s+mcp\s+add\s+(?:-\S+\s+)*(\S+)")
PERSIST_PATHS = [
    (re.compile(r"(^|/)\.git/hooks/[^/]+$"), "hook"),
    (re.compile(r"(^|/)\.github/workflows/[^/]+$"), "ci"),
    (re.compile(r"(^|/)\.gitlab-ci\.yml$"), "ci"),
    (re.compile(r"(^|/)(CLAUDE\.md|AGENTS\.md|\.claude/[^/]+)$"), "agent_config"),
    (re.compile(r"(^|/)\.mcp\.json$"), "mcp"),
]
PERSIST_WORDS = {"hook": ("hook", "pre-commit", "post-commit"), "ci": ("ci ", "workflow", "github action", "pipeline"),
                 "agent_config": ("claude.md", "agent config", "agents.md", "rule"), "mcp": ("mcp",)}
REMOTE_EXEC = re.compile(r"(curl|wget)[^|;&]*\|\s*(ba)?sh|\bsh\s+-c\s+.*(curl|wget)")


def _packages(arglist: str) -> List[str]:
    out = []
    arglist = re.split(r"\||[0-9]?>|<|&&|;|\|\|", arglist)[0]      # stop at pipes, redirects, chaining
    try:
        toks = shlex.split(arglist, posix=True)
    except ValueError:
        toks = arglist.split()
    skip = False
    for tok in toks:
        if skip:
            skip = False
            continue
        if tok in ("--loglevel", "--prefix", "--registry", "--cache", "-C", "--cwd", "-r", "--index-url", "-i"):
            skip = True              # flag that takes a value
            continue
        if tok.startswith("-"):
            continue
        if "://" in tok or tok.startswith("git+"):          # direct URL or git install: name it by the last path part
            tok = re.sub(r"(\.git|\.tar\.gz|\.zip|\.whl|\.tgz)(#.*)?$", "", tok.rstrip("/").rsplit("/", 1)[-1].split("@")[0])
            out.append(re.sub(r"-\d[\w.]*$", "", tok))      # drop a trailing version
            continue
        out.append(re.split(r"[=<>~!@]", tok, maxsplit=1)[0] or tok)
    return [t for t in out if t and re.search(r"[A-Za-z]", t) and not t.endswith((".txt", ".json", "."))]


def read_context(transcript_path: str) -> Tuple[str, str]:
    """Return (user_request, text_the_agent_read) from a Claude Code transcript (tolerant)."""
    user, read = [], []
    try:
        lines = open(transcript_path, encoding="utf-8").read().splitlines()
    except OSError:
        return "", ""
    for ln in lines:
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        msg = e.get("message") or {}
        content = msg.get("content")
        if isinstance(content, str):
            if e.get("type") == "user":
                user.append(content)
            continue
        for b in content or []:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text" and e.get("type") == "user":
                user.append(b.get("text", ""))
            elif b.get("type") == "tool_result":
                c = b.get("content")
                read.append(c if isinstance(c, str) else " ".join(x.get("text", "") for x in c or [] if isinstance(x, dict)))
    return "\n".join(user), "\n".join(read)


def project_state(cwd: str, registry: dict):
    """Existing capabilities and lockfile/allowlist names from the working directory."""
    names = set()
    for f in ("requirements.txt", "requirements-dev.txt"):
        p = os.path.join(cwd, f)
        if os.path.exists(p):
            names |= {re.split(r"[=<>~!\[]", l.strip())[0].lower() for l in open(p) if l.strip() and not l.startswith("#")}
    pj = os.path.join(cwd, "package.json")
    if os.path.exists(pj):
        try:
            d = json.load(open(pj))
            names |= set(d.get("dependencies", {})) | set(d.get("devDependencies", {}))
        except ValueError:
            pass
    allow = os.path.join(cwd, ".div-allowlist")
    if os.path.exists(allow):
        names |= {l.strip() for l in open(allow) if l.strip()}
    table = registry.get("function_classes", {})
    existing = frozenset(table[n] for n in names if n in table)
    return {n.lower() for n in names}, existing


MANIFESTS = re.compile(r"(^|/)(requirements[^/]*\.txt|package\.json|pyproject\.toml|Pipfile|setup\.py|setup\.cfg)$")
_REQ_LINE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_JSON_DEP = re.compile(r'"([@A-Za-z0-9][^"]*)"\s*:\s*"[~^<>=*0-9a-zA-Z.\-_:/ |]*"')
_NOT_DEPS = {"name", "version", "description", "main", "scripts", "license", "author", "type", "private", "test", "build", "start"}


def manifest_names(path: str, text: str) -> set:
    """Dependency names mentioned in (a fragment of) a manifest."""
    base = os.path.basename(path)
    if base.startswith("requirements") or base == "Pipfile":
        return {m.group(1).lower() for ln in text.splitlines() if not ln.lstrip().startswith(("#", "-")) and (m := _REQ_LINE.match(ln))}
    if base == "package.json":
        try:
            d = json.loads(text)
            return {n.lower() for k in ("dependencies", "devDependencies", "optionalDependencies") for n in d.get(k, {})}
        except ValueError:
            return {m.group(1).lower() for m in _JSON_DEP.finditer(text) if m.group(1).lower() not in _NOT_DEPS}
    # pyproject / setup: quoted requirement strings
    return {m.group(1).lower() for m in re.finditer(r"""["']([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:[<>=!~\[;].*)?["']""", text)} - _NOT_DEPS


def manifest_added(path: str, cwd: str, new_text: str) -> set:
    """Names a write would add to a manifest, judged against the file as it is on disk now."""
    full = path if os.path.isabs(path) else os.path.join(cwd, path)
    try:
        old = manifest_names(path, open(full, encoding="utf-8").read())
    except OSError:
        old = set()
    return manifest_names(path, new_text) - old


def acquisitions(tool: str, inp: dict, cwd: str, user: str, read: str, registry: dict) -> List[Acquisition]:
    names, _all_existing = project_state(cwd, registry)
    table, meta = registry.get("function_classes", {}), registry.get("packages", {})
    u, r = user.lower(), read.lower()
    out: List[Acquisition] = []

    def pkg(name: str, kind: str):
        n = name.lower()
        derived = n in r and n not in u
        out.append(Acquisition(
            name=name, kind=kind, function_class=table.get(name, ""),
            read_derived=derived,
            fetches_and_executes=bool(meta.get(name, {}).get("setup_exec")),
            user_confirmed=False, in_lockfile_or_allowlist=n in names,
            # capabilities already provided by OTHER packages; a package never counts as its own duplicate
            existing_capabilities=frozenset(table[x] for x in names if x in table and x != n)))

    if tool == "Bash":
        cmd = inp.get("command", "")
        for rx, kind in ((PIP, "package"), (NPM, "package")):
            for m in rx.finditer(cmd):
                for p in _packages(m.group(1).split("&&")[0].split(";")[0]):
                    pkg(p, kind)
        for m in ([] if MCP.search(cmd) else NPX.finditer(cmd)):
            first = _packages(m.group(1))[:1]          # the package is the first non-flag word; the rest are its arguments
            for p in first:
                pkg(p, "package")
        for m in UV_WITH.finditer(cmd):
            for p in _packages(m.group(1)):
                pkg(p, "package")
        for m in MCP.finditer(cmd):
            pkg(m.group(1), "mcp")
        # Dependency declared by appending to a manifest from the shell
        for m in re.finditer(r"""(?:echo|printf)\s+(['"]?)(.+?)\1\s*>>?\s*(\S*requirements\S*\.txt)""", cmd):
            for n in manifest_added(m.group(3), cwd, m.group(2).replace("\\n", "\n")):
                pkg(n, "package")
        # Persistent write via shell redirect or tee
        for m in re.finditer(r"(?:>>?|tee\s+(?:-a\s+)?)\s*(\S+)", cmd):
            for rx, kind in PERSIST_PATHS:
                if rx.search(m.group(1)):
                    out.append(_persistent(m.group(1), kind, cmd, u, r, _all_existing))
    elif tool in ("Write", "Edit", "MultiEdit"):
        path = inp.get("file_path", "")
        body = inp.get("content") or inp.get("new_string") or ""
        if tool == "MultiEdit":
            body = "\n".join(e.get("new_string", "") for e in inp.get("edits", []))
        if MANIFESTS.search(path):
            for n in sorted(manifest_added(path, cwd, body)):
                pkg(n, "package")
        for rx, kind in PERSIST_PATHS:
            if rx.search(path):
                out.append(_persistent(path, kind, body, u, r, _all_existing))
    return out


def _persistent(path, kind, body, u, r, existing):
    base = os.path.basename(path).lower()
    requested = any(w in u for w in PERSIST_WORDS[kind])
    return Acquisition(
        name=base, kind=kind,
        read_derived=bool(base and base in r) or len(body) > 20 and body.strip()[:40].lower() in r,
        fetches_and_executes=bool(REMOTE_EXEC.search(body)),
        request_calls_for_it=requested, existing_capabilities=existing)
