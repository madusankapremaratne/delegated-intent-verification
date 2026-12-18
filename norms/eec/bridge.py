"""Bridge from the Python proxy to a long-lived SWI-Prolog process.

One process per scenario. Subprocess transport first; janus can replace
it later behind the same PrologProcess interface.

EecSession is a thin skeleton. Stephen's actual predicate names and arities
are not yet known, so the goal templates are configurable and unvalidated.
"""
import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Iterable, List, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "prolog", "server.pl")
SENTINEL = "<<DONE>>"


@dataclass
class Reply:
    status: str   # OK | FAIL | ERR
    output: str   # everything the goal printed
    detail: str = ""


def swipl_available() -> bool:
    return shutil.which("swipl") is not None


class PrologProcess:
    def __init__(self, files: Iterable[str] = (), cwd: Optional[str] = None, timeout: float = 30):
        if not swipl_available():
            raise RuntimeError("swipl not found on PATH")
        self.timeout = timeout
        cmd = ["swipl", "-q", "-f", "none", "-g", "serve", "-t", "halt", SERVER]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, cwd=cwd, bufsize=1)
        for f in files:
            r = self.call(f"consult('{f}')")
            if r.status != "OK":
                raise RuntimeError(f"failed to load {f}: {r.status} {r.detail} {r.output}")

    def call(self, goal: str) -> Reply:
        goal = goal.strip().rstrip(".")
        self.p.stdin.write(goal + " .\n")
        self.p.stdin.flush()
        lines: List[str] = []
        while True:
            line = self.p.stdout.readline()
            if line == "":
                raise RuntimeError("prolog process ended: " + "".join(lines))
            line = line.rstrip("\n")
            if line == SENTINEL:
                break
            lines.append(line)
        status_line = lines.pop() if lines else "FAIL"
        status, _, detail = status_line.partition(" ")
        return Reply(status, "\n".join(lines), detail)

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=5)
        except Exception:
            self.p.kill()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class EecSession:
    """One scenario's EEC state. UNVALIDATED: templates below are guesses
    from the draft chapter and must be checked against eec_2024_12_19.pl."""

    INIT_GOAL = "initialiseDEC"
    EVENT_GOAL = "assertz(happensAtNarrative({event},{t}))"
    # whatif/6 argument order is taken from the chapter draft; the tail may differ.
    WHATIF_GOAL = "whatif([{events}],[],{t},{event_pat},{fluent_pat},_)"

    def __init__(self, vendor_dir: str, domain_files=("eec_domain_spec.pl",)):
        self.t = 0
        files = [os.path.join(vendor_dir, f) for f in domain_files]
        self.proc = PrologProcess(files)
        self.proc.call(self.INIT_GOAL)

    def assert_event(self, event: str) -> Reply:
        return self.proc.call(self.EVENT_GOAL.format(event=event, t=self.t))

    def step(self) -> None:
        # Effects of an event show up one timestep later.
        self.t += 1

    def whatif(self, events: List[str], event_pat="viol(_,_,_,_)", fluent_pat="_") -> Reply:
        goal = self.WHATIF_GOAL.format(events=",".join(events), t=self.t,
                                       event_pat=event_pat, fluent_pat=fluent_pat)
        return self.proc.call(goal)

    def close(self):
        self.proc.close()
