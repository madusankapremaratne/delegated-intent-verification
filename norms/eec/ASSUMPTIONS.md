# Assumptions log

Every assumption behind the EEC integration. Revisit each when Stephen's code arrives. Status: open, confirmed or dropped.

## About EEC (from the draft chapter only, not from running code)
| # | Assumption | Status |
|---|---|---|
| A1 | `exp_rule(Cond, Exp)`, `fulf` and `viol` as events, LTL operators `next`, `eventually`, `never`, `until`, and `pl()` behave as the draft chapter describes. | open |
| A2 | `viol(Cond, Exp, T, ExpInst)` has this shape, so N6 can match it as a condition. | open |
| A3 | Rule conditions accept an event pattern `happ(...)` and can bind variables shared with the consequent (used for `Name` in N5 and N6). | open |
| A4 | There is no rule priority in EEC, so precedence is a layer above it. | open |
| A5 | Effects show up one timestep after the event, so the bridge advances time once per tool call. | open |
| A6 | `whatif(EventList1, EventList2, T, EventPattern, FluentPattern, ...)` can test a proposed acquisition before it is allowed. The tail arguments are unknown. | open |
| A7 | The older `scranefield/MultiAgentEC` repo is outdated and not used. | confirmed (coordinator) |

## About the integration design
| # | Assumption | Status |
|---|---|---|
| D1 | An acquisition request is one event, checked before it is allowed (pre-enforcement). Post-hoc violation checking is the fallback if `whatif` is awkward. | open, needs Madusanka's yes |
| D2 | One long-lived `swipl` subprocess per scenario, not janus (janus_swi was not installable here). The interface allows a later swap. | open |
| D3 | EEC encodes N4 to N6 only. N1, N2, N3, N7 and precedence live in Python. This split is a first guess and may move once the engine is tested. | open |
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
| N-6 | N5 splits into two duties (pin version, record justification), each checked separately. N6 also fires when a persistent artefact was written from read content. | open |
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
| T-1 | SWI-Prolog 9.0.4 in this environment is close enough to Stephen's version. His version is unknown. | open |
| T-2 | The oracle test compares the common prefix of the output, because the saved oracle file looks truncated. | open |
| T-3 | Stephen's `.pl` files stay out of git (`norms/eec/vendor/` is ignored) until he gives permission. | confirmed (coordinator) |
