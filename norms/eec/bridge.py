"""Bridge from the Python proxy to a long-lived SWI-Prolog process.

One process per scenario. Subprocess transport first; janus can replace
it later behind the same PrologProcess interface. The EEC-specific layer is
in engine.py.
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
        cmd = ["swipl", "-q", "-f", "none", "-g", "div_srv_serve", "-t", "halt", SERVER]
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
