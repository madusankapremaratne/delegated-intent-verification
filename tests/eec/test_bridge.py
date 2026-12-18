import pytest
from norms.eec.bridge import PrologProcess, swipl_available

pytestmark = pytest.mark.skipif(not swipl_available(), reason="swipl not installed")


def test_ok_fail_err_and_output():
    with PrologProcess() as p:
        r = p.call("format('hello~n')")
        assert (r.status, r.output) == ("OK", "hello")
        assert p.call("fail").status == "FAIL"
        assert p.call("atom_length(X, _)").status == "ERR"
        assert p.call("true").status == "OK"  # process survives errors


def test_state_persists_across_calls():
    with PrologProcess() as p:
        p.call("assertz(seen(a))")
        assert p.call("seen(a)").status == "OK"
        assert p.call("seen(b)").status == "FAIL"
