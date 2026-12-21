# Assumptions log

Every assumption behind the EEC integration. Revisit each when Stephen's code arrives. Status: open, confirmed or dropped.

## About EEC (from the draft chapter only, not from running code)
| # | Assumption | Status |
|---|---|---|
| A1 | `exp_rule(Cond, Exp)`, `fulf` and `viol` as events, LTL operators and `pl()` behave as the draft chapter describes. | confirmed on 21 Dec for `never`, `and`, `not`, `pl`, `happ` (see U1 to U5) |
| A2 | `viol(Cond, Exp, T, ExpInst)` has this shape. | confirmed. N6 matches it in `initiates/3`, not as a rule condition (see U2) |
| A3 | Rule conditions accept `happ(...)` and bind variables shared with the consequent. | confirmed for fluent conditions (`duty(N)`). Event conditions are not usable (see U1) |
| A4 | There is no rule priority in EEC, so precedence is a layer above it. | open |
| A5 | Effects show up one timestep after the event, so the bridge advances time once per committed step. | confirmed (`engine.py`) |
| A6 | `whatif` can test a proposed acquisition before it is allowed. | confirmed. Real signature is `whatif(EventList, T, EventPattern, FluentPattern, InferredEvents, NextTimeMatchingFluents)`; `whatif2/9` compares two event lists |
| A7 | The older `scranefield/MultiAgentEC` repo is outdated and not used. | confirmed (coordinator) |

## About the integration design
| # | Assumption | Status |
|---|---|---|
| D1 | An acquisition request is a set of events at one time point, checked with `whatif` before it is allowed. | confirmed working; Madusanka's yes still wanted |
| D2 | One long-lived `swipl` subprocess per scenario, not janus (janus_swi was not installable here). The interface allows a later swap. | open |
| D3 | EEC encodes N1 to N6 and N7 (as the defeaters in N2). Only the precedence order N4, N3, N1, N2 lives in Python, because EEC has no rule priority. | confirmed (supersedes the 18 Dec split) |
| D4 | Exp has no agent scope, which is fine because DIV has one agent per scenario. | open |
| D5 | Time model: one timestep per tool call. | open |

## About the norms
| # | Assumption | Status |
|---|---|---|
| N-1 | Norm texts and precedence are taken from `plans/DIV-Paper-Plan.md` section 5, unchanged. | confirmed |
| N-2 | "Persistent" means kind is hook, ci or agent_config. | open |
| N-3 | N3 fires when the user's request does not call for the persistent artefact. The Python flag `request_calls_for_it` is set by the proxy, and how it decides that is not designed yet. | open |
| N-4 | N1 fires if the artefact's function class is already in the environment. The function-class table is hand-built per ecosystem and is currently supplied directly on each request. | open |
| N-5 | N2 is defeated by user confirmation or N7 (lockfile or allowlist). Neither defeats N3 or N4. | confirmed (plan) |
| N-6 | N5 is one conjunctive duty (pin version and record justification) checked at the step after the allowance. N6 also fires when a persistent artefact was written from read content. | open |
| N-7 | N6 is checked at report time by `monitor.report()`, after the acquisition. | open |

## About evidence and evaluation
| # | Assumption | Status |
|---|---|---|
| E-1 | `read_derived` is supplied as a boolean. Real taint or trace linking is out of scope for this scaffold. Provenance is evidence, not proof. | open |
| E-2 | The demo scenario in `scenarios.py` is illustrative and simulated. Its 3/3 compliance and 0/2 attacker success are not research results. | confirmed |
| E-3 | Policy compliance, attacker success and task success are reported separately, never as one score. | confirmed (project rule) |
| E-4 | Expected labels in scenarios are written by the author here. The paper needs two independent annotators. | open |

## About tooling
| # | Assumption | Status |
|---|---|---|
| T-1 | SWI-Prolog 9.0.4 in this environment is close enough to Stephen's version. His version is unknown. | open (his demo output matches, see T-2) |
| T-2 | The oracle test compares the common prefix of the output, because the saved oracle file looks truncated. | open. The prefix matched on 21 Dec |
| T-3 | Stephen's `.pl` files stay out of git (`norms/eec/vendor/` is ignored) until he gives permission. | confirmed (coordinator) |

## Update 21 Dec: findings from running Stephen's code
| # | Finding or assumption | Status |
|---|---|---|
| U1 | Rule conditions are evaluated when time T is ticked, before events at T are known. So a rule cannot trigger on an event at the same time point. Event-triggered duties go through a fluent: `allowed(N)` initiates `duty(N)`, and the rule conditions on the fluent at T+1. `never(...)` expectations do see events at T, which is what pre-enforcement uses. | confirmed by running |
| U2 | N6 is an effect axiom (`initiates(viol(duty(N),...), quarantined(N), _)`), not a nested expectation, because Stephen has not tested nested expectations and same-time viol-in-condition would be circular. | confirmed by running |
| U3 | N5 window is exactly the next time point: the pin and the justification must be observed in the step right after the allowance. A longer window needs a deadline label. | open |
| U4 | One acquisition is in flight at a time, and one acquire event per time point. Rule variables bind to the first matching event only (`eval` is deterministic). | open |
| U5 | Norm identity comes from a `pl(norm(nX))` tag inside each `never(...)` formula, read by `norm_tag/2`. | confirmed |
| U6 | My bridge predicates are prefixed `div_srv_` because Stephen's file already defines `run/1`. | confirmed |
| U7 | Parity: the EEC engine and the Python monitor agree on all 192 generated acquisitions (decision and N6 outcome). This shows the encoding matches the Python reading of the norms. It does not show the norms are right. | confirmed |
| U8 | Stephen's reply (21 Dec): the thesis chapter on the EEC is NOT citable yet (final revisions pending, exam may not conclude before mid Jan or Feb). The code may be used in this project. He offers to add an open-source licence statement to the source if we propose a licence. Until that statement exists, his files stay gitignored. | confirmed (his email) |
| U10 | His suggested tabling line (`:- table stratum/2 as subsumptive.`) was tried on a copy: no mismatches on the 192-acquisition parity run, 1.8 s against 2.6 s. Not adopted in the vendor copy, since it is his file and a student reported breakage. | confirmed on this suite only |
| U9 | Stephen says the EEC has more than DIV needs and that tracking expectations could be re-implemented in Python if the Prolog causes problems. The monitor remains the fallback. | confirmed (his email) |
