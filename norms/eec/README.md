# norms/eec: EEC norm engine for DIV (draft)

Status: working draft. The EEC engine runs Stephen Cranefield's code (supplied 21 Dec, kept out of git) and agrees with the Python monitor on 192 generated acquisitions. It is not yet evaluated on real agent traces.

- `monitor.py`: Python monitor implementing N1 to N7. There is no norm priority: a request is refused if any prohibition is violated, and every violated norm is reported. This is the fallback if EEC fails the 28 Dec go/no-go, and it is what the tests exercise today.
- `rules/div_norms.pl`: EEC encoding of N1 to N6 (N7 as the defeaters in N2). Pre-enforcement uses `whatif`.
- `engine.py`: `EecEngine`, same `decide()` / `report()` interface as the monitor; refuses on any violation, binds artefact names from fluents so no expectation has a free variable, and raises if a second request arrives while one is in flight.
- `bridge.py` and `prolog/server.pl`: one long-lived `swipl` subprocess per scenario, goals in, output and status out. 
- `scenarios.py`: reports policy compliance, attacker success and task success as separate numbers.
- `vendor/`: gitignored. Put Stephen's `eec_2024_12_19.pl`, `eec_domain_spec.pl`, `narrative1.pl` here. Do not commit them until he gives permission.

Tests: `python3 -m pytest tests/eec`. The demo-oracle and parity tests skip until the vendor files exist.

See `ASSUMPTIONS.md` for every assumption made so far.
