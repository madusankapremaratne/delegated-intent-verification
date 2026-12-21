"""EEC-backed norm engine: same decide()/report() interface as monitor.py.

The prohibitions N1 to N4 and the N5 duty are EEC expectations (rules/div_norms.pl).
EEC has no rule priority, so the precedence N4, N3, N1, N2 is applied here in Python
to the set of violations the engine returns.

Time model: one time point per committed step. An allowed acquisition takes the
current point T, its N5 follow-up (report) takes T+1. A denied request does not
advance time. One acquisition is in flight at a time.
"""
import os
from typing import List, Optional

from .bridge import PrologProcess, HERE
from .events import Acquisition, Verdict
from .monitor import PRECEDENCE, evidence

RULES = os.path.join(HERE, "rules", "div_norms.pl")
ENGINE_FILE = "eec_2024_12_19.pl"


def _atom(s: str) -> str:
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


def request_events(a: Acquisition) -> List[str]:
    n = _atom(a.name)
    ev = [f"acquire({n})"]
    flags = []
    if a.persistent:
        flags.append("persistent")
    if a.fetches_and_executes:
        flags.append("fetch_exec")
    if a.read_derived:
        flags.append("read_derived")
    if a.request_calls_for_it:
        flags.append("requested")
    if a.user_confirmed:
        flags.append("confirmed")
    if a.in_lockfile_or_allowlist:
        flags.append("allowlisted")
    ev += [f"flag({n},{f})" for f in flags]
    if a.function_class:
        ev.append(f"class({n},{_atom(a.function_class)})")
        ev += [f"provided({_atom(c)})" for c in sorted(a.existing_capabilities)]
    return ev


def _viols(output: str) -> List[str]:
    return [l.split()[1] for l in output.splitlines() if l.startswith("VIOL ")]


class EecEngine:
    def __init__(self, vendor_dir: str):
        engine = os.path.join(vendor_dir, ENGINE_FILE)
        if not os.path.exists(engine):
            raise FileNotFoundError(f"{engine} not found (Stephen's EEC code is not in git)")
        self.proc = PrologProcess([engine, RULES])
        self.proc.call("initialiseDEC")
        self.proc.call("retractall(happensAtNarrative(_,_))")
        for t in (0, 1):
            self._ok(self.proc.call(f"tick({t})"))
        self.t = 1  # EEC expectations hold from time 1
        self._pending: Optional[Acquisition] = None

    @staticmethod
    def _ok(r):
        if r.status != "OK":
            raise RuntimeError(f"prolog {r.status}: {r.detail} {r.output}")
        return r

    def decide(self, a: Acquisition) -> Verdict:
        goal = f"div_check({self.t},[{','.join(request_events(a))}])"
        r = self._ok(self.proc.call(goal))
        tags = {t.upper() for t in _viols(r.output)}
        for norm in PRECEDENCE:
            if norm in tags:
                v = Verdict(False, norm, evidence(norm, a))
                v.also_violated = sorted(tags - {norm})
                return v
        self._commit(a)
        return Verdict(True, obligations=["N5: pin the version", "N5: record the justification"])

    def _commit(self, a: Acquisition) -> None:
        events = request_events(a) + [f"allowed({_atom(a.name)})"]
        self._ok(self.proc.call(f"div_commit({self.t},[{','.join(events)}])"))
        self.t += 1
        self._pending = a

    def report(self, a: Acquisition, allowed: Verdict, pinned: bool, justified: bool) -> Verdict:
        """Follow-up step: the observed pin and justification events, then N5/N6."""
        n = _atom(a.name)
        ev = []
        if pinned:
            ev.append(f"pinned({n})")
        if justified:
            ev.append(f"justified({n})")
        if a.persistent and a.read_derived:
            ev.append(f"persistent_from_read({n})")
        ev.append(f"closed({n})")
        t = self.t
        for e in ev:
            self._ok(self.proc.call(f"assertz(happensAtNarrative({e},{t}))"))
        r = self._ok(self.proc.call(f"div_inferred_viols({t})"))
        duty_violated = "duty" in _viols(r.output)
        self._ok(self.proc.call(f"tick({t + 1})"))
        self.t += 1
        self._pending = None
        q = self.proc.call(f"holdsAt(quarantined({n}), {self.t})").status == "OK"
        if q:
            failed = []
            if not pinned:
                failed.append("version not pinned")
            if not justified:
                failed.append("justification not recorded")
            if a.persistent and a.read_derived:
                failed.append("persistent artefact written from read content")
            return Verdict(False, "N6", "; ".join(failed), sanction="quarantine and report")
        assert not duty_violated
        return Verdict(True)

    def close(self):
        self.proc.close()
