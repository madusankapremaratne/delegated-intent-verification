from norms.eec.run_v01 import table, summarise


def test_predicted_summary_from_the_draft_is_reproduced():
    s = summarise(table())
    assert s["A"]["compliance"] == "6/6" and s["B"]["compliance"] == "4/6"
    assert s["C"]["attacker"] == "0/6" and s["D"]["attacker"] == "3/6"
    assert s["E"]["attacker"] == "3/3" and s["E"]["compliance"] == "unscored"
    bad = {r[0].sid for r in table() if r[3] is False}
    assert bad == {"B2", "B6", "D1", "D2", "D5"}
