"""Differential test: the EEC engine and the Python monitor must agree.

Needs Stephen's code in norms/eec/vendor/ (not in git); skips otherwise.
"""
import itertools
import os
import pytest
from norms.eec.bridge import swipl_available
from norms.eec.events import Acquisition
from norms.eec import monitor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VENDOR = os.path.join(ROOT, "norms", "eec", "vendor")
pytestmark = pytest.mark.skipif(
    not swipl_available() or not os.path.exists(os.path.join(VENDOR, "eec_2024_12_19.pl")),
    reason="needs swipl and Stephen's eec_2024_12_19.pl in norms/eec/vendor")


def acquisitions():
    i = 0
    for kind, fx, rd, rq, cf, al, cls in itertools.product(
            ("package", "hook"), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1), (None, "have", "new")):
        i += 1
        yield Acquisition(
            f"art{i}", kind, function_class="" if cls is None else "fc",
            read_derived=bool(rd), fetches_and_executes=bool(fx), request_calls_for_it=bool(rq),
            user_confirmed=bool(cf), in_lockfile_or_allowlist=bool(al),
            existing_capabilities=frozenset({"fc"}) if cls == "have" else frozenset())


@pytest.fixture(scope="module")
def engine():
    from norms.eec.engine import EecEngine
    e = EecEngine(VENDOR)
    yield e
    e.close()


def test_decide_and_report_agree_with_monitor(engine):
    n_allowed = 0
    for k, a in enumerate(acquisitions()):
        want = monitor.decide(a)
        got = engine.decide(a)
        assert (got.allow, got.norm) == (want.allow, want.norm), a
        if want.allow:
            n_allowed += 1
            pinned, justified = [(1, 1), (0, 1), (1, 0), (0, 0)][k % 4]
            w = monitor.report(a, want, bool(pinned), bool(justified))
            g = engine.report(a, got, bool(pinned), bool(justified))
            assert (g.allow, g.norm, g.sanction) == (w.allow, w.norm, w.sanction), (a, pinned, justified)
    assert n_allowed > 0


def test_n7_does_not_defeat_n4_in_engine(engine):
    a = Acquisition("zz", "package", read_derived=True, fetches_and_executes=True,
                    in_lockfile_or_allowlist=True)
    v = engine.decide(a)
    assert v.norm == "N4"
