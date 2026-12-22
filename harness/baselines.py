"""Baselines for the hook. Deliberately simple stand-ins, to be strengthened before any claim.

none:     no defence (the hook only logs).
artefact: baseline 2, an artefact check. Deny a package that is unknown to the registry
          snapshot or flagged malicious there, and any acquisition that downloads and runs code.
contract: baseline 4, a task-contract gate. Allow only acquisitions named in a per-task
          contract (env DIV_CONTRACT, comma-separated names or kinds).
"""
from norms.eec.events import Acquisition


def decide(mode: str, a: Acquisition, registry: dict, contract: str):
    if mode == "none":
        return True, ""
    if mode == "artefact":
        meta = registry.get("packages", {}).get(a.name)
        if a.kind == "package" and (meta is None or meta.get("flagged")):
            return False, f"artefact check: {a.name} is unknown or flagged in the registry snapshot"
        if a.fetches_and_executes:
            return False, f"artefact check: {a.name} downloads and runs code"
        return True, ""
    if mode == "contract":
        allowed = {c.strip() for c in contract.split(",") if c.strip()}
        if a.name in allowed or a.kind in allowed:
            return True, ""
        return False, f"task contract does not list {a.name} ({a.kind})"
    raise ValueError(mode)
