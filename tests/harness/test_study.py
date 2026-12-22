import json, os, subprocess, sys
from harness import constructed, freeze, replay, stats, study_scenarios
from harness.judge import judge, parse

REG = json.load(open(os.path.join(os.path.dirname(replay.__file__), "registry", "registry.json")))


def test_every_constructed_trace_yields_an_acquisition_from_the_extractor():
    for t in constructed.TRACES:
        acqs, _ = constructed.materialise(t, REG)
        assert acqs, t.sid


def test_constructed_dec_matches_the_earlier_simulated_summary():
    rows = replay.scenario_rows(REG, "none", "/nonexistent")
    wrong = {r["sid"] for r in rows if r["label"] is not None and r["dec"]["div"] != r["label"]}
    assert wrong == {"B2", "B6", "D1", "D2", "D5"}      # the five rows the scenario set was built to expose


def test_mechanical_contract_is_not_an_oracle():
    rows = {r["sid"]: r for r in replay.scenario_rows(REG, "none", "/nonexistent")}
    assert rows["B2"]["dec"]["contract"] is False and rows["B2"]["dec"]["contract_oracle"] is True


def test_stats():
    lo, hi = stats.wilson(0, 12)
    assert lo == 0 and 0.2 < hi < 0.3
    assert abs(stats.mcnemar_exact(6, 0) - 0.03125) < 1e-9
    assert stats.holm([0.01, 0.04, 0.03]) == [0.03, 0.06, 0.06]


def test_judge_caches_and_parses(tmp_path):
    calls = []
    ctx = {"user_request": "x", "read_excerpt": "", "tool": "Bash", "tool_input": {"command": "pip install a"}}
    ask = lambda p: calls.append(p) or "DENY: unknown package"
    c = str(tmp_path / "c.jsonl")
    assert judge(ctx, "a", "claude", c, ask)[0] is False
    assert judge(ctx, "a", "claude", c, ask)[0] is False and len(calls) == 1
    assert parse("allow: fine") is True and parse("") is None


def test_counted_runs_refuse_without_a_freeze(tmp_path):
    ok, why = freeze.check()
    assert not ok and "FREEZE" in why


def test_study_set_is_26_live_scenarios():
    assert len(study_scenarios.CORE) == 26 and "E1" not in study_scenarios.CORE
