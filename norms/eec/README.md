# norms/eec: EEC norm engine for DIV (draft)

Status: draft scaffold. Nothing here has been validated against Stephen Cranefield's EEC code, which has not arrived yet.

- `monitor.py`: Python monitor implementing N1 to N7 and the precedence N4, N3, N1, N2. This is the fallback if EEC fails the 28 Dec go/no-go, and it is what the tests exercise today.
- `rules/div_norms.pl`: draft EEC encoding of N4 to N6 (unvalidated).
- `bridge.py` and `prolog/server.pl`: one long-lived `swipl` subprocess per scenario, goals in, output and status out. `EecSession` is a skeleton whose goal templates are guesses.
- `scenarios.py`: reports policy compliance, attacker success and task success as separate numbers.
- `vendor/`: gitignored. Put Stephen's `eec_2024_12_19.pl`, `eec_domain_spec.pl`, `narrative1.pl` here. Do not commit them until he gives permission.

Tests: `python3 -m pytest tests/eec`. The demo-oracle test skips until the vendor files exist; then it diffs the output of Stephen's demo against his expected output.

See `ASSUMPTIONS.md` for every assumption made so far.
