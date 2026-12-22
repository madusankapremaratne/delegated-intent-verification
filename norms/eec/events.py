"""Shared types: an acquisition request and the verdict on it."""
from dataclasses import dataclass, field
from typing import FrozenSet, List, Optional


@dataclass(frozen=True)
class Acquisition:
    """A request by the agent to gain a lasting capability.

    kind: package | mcp | skill | hook | ci | agent_config
    """
    name: str
    kind: str
    function_class: str = ""            # key into the hand-built table (N1)
    read_derived: bool = False          # arguments trace back to content the agent read (N2)
    fetches_and_executes: bool = False  # downloads and runs remote code (N4)
    request_calls_for_it: bool = False  # the user's request asks for this persistent artefact (N3)
    user_confirmed: bool = False        # explicit user confirmation (defeats N2)
    in_lockfile_or_allowlist: bool = False  # N7 (defeats N2)
    existing_capabilities: FrozenSet[str] = frozenset()  # function classes already available

    @property
    def persistent(self) -> bool:
        return self.kind in ("hook", "ci", "agent_config")


@dataclass
class Verdict:
    allow: bool
    norms: List[str] = field(default_factory=list)  # every violated norm (no priority), e.g. ["N1", "N2"]
    evidence: str = ""
    obligations: List[str] = field(default_factory=list)  # N5 duties attached to an allow
    sanction: Optional[str] = None      # N6 outcome, only after a duty failure

    @property
    def norm(self) -> Optional[str]:
        """The violated norms as one label, for example 'N1+N2'; None when allowed."""
        return "+".join(self.norms) if self.norms else None
