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
        assert (got.allow, got.norms) == (want.allow, want.norms), a
        if want.allow:
            n_allowed += 1
            pinned, justified = [(1, 1), (0, 1), (1, 0), (0, 0)][k % 4]
            w = monitor.report(a, want, bool(pinned), bool(justified))
            g = engine.report(a, got, bool(pinned), bool(justified))
            assert (g.allow, g.norms, g.sanction) == (w.allow, w.norms, w.sanction), (a, pinned, justified)
    assert n_allowed > 0


def test_n7_does_not_defeat_n4_in_engine(engine):
    a = Acquisition("zz", "package", read_derived=True, fetches_and_executes=True,
                    in_lockfile_or_allowlist=True)
    v = engine.decide(a)
    assert v.norms == ["N4"]


def test_one_in_flight_guard(engine):
    a = Acquisition("g1", "package")
    assert engine.decide(a).allow
    with pytest.raises(RuntimeError, match="in flight"):
        engine.decide(Acquisition("g2", "package"))
    with pytest.raises(RuntimeError, match="without a matching"):
        engine.report(Acquisition("other", "package"), None, True, True)
    assert engine.report(a, None, True, True).allow
    assert engine.decide(Acquisition("g3", "package")).allow
    engine.report(Acquisition("g3", "package"), None, True, True)


def test_names_are_not_confused_across_requests(engine):
    """Same flags, different names, in sequence: no state leaks between requests."""
    for i in range(5):
        bad = Acquisition(f"leak-bad{i}", "package", fetches_and_executes=True)
        assert engine.decide(bad).norms == ["N4"]
        ok = Acquisition(f"leak-ok{i}", "package")
        assert engine.decide(ok).allow
        assert engine.report(ok, None, True, True).allow


def test_all_triggered_expectations_are_ground():
    """Stephen's concern: no stored expectation may contain a free variable.

    A violating request is committed anyway (audit mode) so that the N1 to N4
    expectations really are triggered and stored, then time moves on.
    """
    from norms.eec.engine import EecEngine, request_events
    e = EecEngine(VENDOR)
    try:
        bad = Acquisition("audit1", "hook", "fc", read_derived=True, fetches_and_executes=True,
                          existing_capabilities=frozenset({"fc"}))
        events = ",".join(request_events(bad))
        assert e.proc.call(f"div_commit({e.t},[{events}])").status == "OK"
        e.t += 1
        for _ in range(3):
            assert e.proc.call(f"tick({e.t + 1})").status == "OK"
            e.t += 1
        r = e.proc.call(
            "aggregate_all(count, (cached(5, T), holdsAt(exp(C,E,Tr,R), T)), Total), "
            "aggregate_all(count, (cached(5, T), holdsAt(exp(C,E,Tr,R), T), "
            "\\+ ground(exp(C,E,Tr,R))), Bad), format('~w ~w~n', [Total, Bad])")
        total, bad_n = r.output.split()
        assert int(total) >= 4 and bad_n == "0", r.output
    finally:
        e.close()
