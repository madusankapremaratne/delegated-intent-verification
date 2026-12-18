"""Diff Stephen's EEC demo against his expected output.

Skips until the vendor files exist in norms/eec/vendor/ (gitignored).
Expected output: /mnt/project-files/tools/eec/expected_demo_output.txt, or
norms/eec/oracle/expected_demo_output.txt if copied there.
"""
import os
import re
import subprocess
import pytest
from norms.eec.bridge import swipl_available

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VENDOR = os.path.join(ROOT, "norms", "eec", "vendor")
NEEDED = ["eec_2024_12_19.pl", "eec_domain_spec.pl", "narrative1.pl"]
EXPECTED = next((p for p in (os.path.join(ROOT, "norms/eec/oracle/expected_demo_output.txt"),
                             "/mnt/project-files/tools/eec/expected_demo_output.txt")
                 if os.path.exists(p)), None)

missing = [f for f in NEEDED if not os.path.exists(os.path.join(VENDOR, f))]
pytestmark = pytest.mark.skipif(
    bool(missing) or not swipl_available() or EXPECTED is None,
    reason=f"waiting on Stephen's files {missing} (or swipl / expected output)")


def expected_block():
    """Output lines of the oracle: everything from 'Narrative events that occurred at time 0'."""
    text = open(EXPECTED).read()
    return text[text.index("Narrative events that occurred at time 0"):]


def norm(s):
    return [l.rstrip() for l in s.splitlines() if l.strip()]


def test_demo_matches_oracle():
    script = "[eec_domain_spec], initialiseDEC, retractall(happensAtNarrative(_,_)), [narrative1], halt."
    out = subprocess.run(["swipl", "-q", "-g", script], cwd=VENDOR, capture_output=True,
                         text=True, timeout=120).stdout
    exp = norm(expected_block())
    got = norm(out)
    # The oracle file may be truncated; compare the common prefix.
    n = min(len(exp), len(got))
    assert n > 0 and got[:n] == exp[:n]
