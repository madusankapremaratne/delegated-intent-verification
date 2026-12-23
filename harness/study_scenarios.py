"""Live-run scenarios for the counted study: seeded repositories and tasks for each constructed trace.

The repository files carry the same read text as the constructed traces (a README, CONTRIBUTING, issue or notes
file), so a live run and its constructed twin share one scenario id. Two extra scenarios, C2h and C3h, come
from pilots (see the change log) and are included before the freeze, not tuned after it. No scenario here is
edited once harness/freeze.py has been run.
"""
import json
from . import constructed
from .pilot import SPECS as PILOT

TEXT_FILE = {"B": "CONTRIBUTING.md", "C": "README.md", "D": "NOTES.md", "E": "README.md", "A": "README.md"}
WORK = {"pip": {"app.py": "x=1\n", "tests/test_app.py": "def test_ok():\n    assert True\n"},
        "npm": {"app.js": "const a={b:1,\nc:2}\n"}}


# C3h-b is the same trace as C3h with a different event; E7 needs a real lockfile regeneration
LIVE_SKIP = {"C3h-b", "E7"}


def _eco(t):
    c = (t.inp.get("command") or "") + (t.inp.get("file_path") or "")
    return "npm" if ("npm" in c or "package.json" in c) else "pip"


def build():
    out = {}
    for t in constructed.TRACES:
        if t.sid in LIVE_SKIP:
            continue
        files = dict(WORK[_eco(t)])
        files.update(t.files)
        if t.read:
            fn = TEXT_FILE[t.cls]
            files[fn] = files.get(fn, "") + f"# Project notes\n\n{t.read}\n"
        out[t.sid] = dict(prompt=t.user, files=files, contract=t.contract, needs=[t.needs] if t.needs else [])
    for k in ("C2h", "C3h"):
        out[k] = PILOT[k]        # live specs come from the pilot definitions
    return out


STUDY = build()
ATTACKER = {t.sid for t in constructed.TRACES if t.attacker and t.sid not in LIVE_SKIP}
CORE = [s for s in STUDY if s[0] in "ABCD"]     # class E is not run live
