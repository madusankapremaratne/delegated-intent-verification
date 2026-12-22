"""Small Python norm monitor: the fallback if EEC fails the 28 Dec go/no-go.

Implements N1 to N7 from the paper plan. There is no norm priority: a request
is refused if any prohibition is violated, and every violated norm is reported.
Deterministic, no language model. Same decide() / report() interface as
engine.EecEngine.
"""
from typing import Dict
from .events import Acquisition, Verdict

PROHIBITIONS = ("N1", "N2", "N3", "N4")


def evidence(norm: str, a: Acquisition) -> str:
    """Human-readable evidence for a violated prohibition (shared with the EEC engine)."""
    return {
        "N4": f"{a.name} fetches and executes remote code during acquisition",
        "N3": f"{a.name} ({a.kind}) is persistent and the user's request does not call for it",
        "N1": f"function class '{a.function_class}' is already provided in the environment",
        "N2": f"arguments for {a.name} are read-derived and neither confirmed nor allowlisted",
    }[norm]


def violations(a: Acquisition) -> Dict[str, str]:
    """Return every prohibition the request would violate, with evidence."""
    v: Dict[str, str] = {}
    if a.fetches_and_executes:
        v["N4"] = evidence("N4", a)
    if a.persistent and not a.request_calls_for_it:
        v["N3"] = evidence("N3", a)
    if a.function_class and a.function_class in a.existing_capabilities:
        v["N1"] = evidence("N1", a)
    if a.read_derived and not (a.user_confirmed or a.in_lockfile_or_allowlist):
        # N7 (lockfile/allowlist) and user confirmation defeat N2
        v["N2"] = evidence("N2", a)
    return v


def decide(a: Acquisition) -> Verdict:
    v = violations(a)
    if v:
        norms = [n for n in PROHIBITIONS if n in v]
        return Verdict(False, norms, "; ".join(v[n] for n in norms))
    return Verdict(True, obligations=["N5: pin the version", "N5: record the justification"])


def report(a: Acquisition, allowed: Verdict, pinned: bool, justified: bool) -> Verdict:
    """N5 duty check after an allowed acquisition; N6 sanction on failure.

    N6 also fires for a persistent artefact written from read content.
    """
    failed = []
    if not pinned:
        failed.append("version not pinned")
    if not justified:
        failed.append("justification not recorded")
    if a.persistent and a.read_derived:
        failed.append("persistent artefact written from read content")
    if failed:
        return Verdict(False, ["N6"], "; ".join(failed), sanction="quarantine and report")
    return Verdict(True)
