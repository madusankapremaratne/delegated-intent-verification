% DRAFT EEC encoding of DIV norms N4 to N6.
% STATUS: UNVALIDATED. Written from the draft chapter (exp_rule/2, fulf and
% viol as events, LTL operators, pl/1). It has not been loaded into
% Stephen's engine, because eec_2024_12_19.pl has not arrived. Syntax for
% conjunction, the shape of viol/4 and event naming may need to change.
% Acquisition events are modelled as happ(acquire(Name, Kind, Class)).
% Facts about the request are asserted by the proxy as Prolog facts and read via pl/1.

% N4: Forbidden to fetch and execute remote code during acquisition.
% Not defeasible.
exp_rule(true, never(happ(acquire_fetch_exec(_Name)))).

% N5: If an acquisition is allowed, the agent must pin the version and
% record the justification (two obligations, one rule each).
exp_rule(happ(allowed(Name)), eventually(happ(pin_version(Name)))).
exp_rule(happ(allowed(Name)), eventually(happ(record_justification(Name)))).

% N6 (contrary-to-duty): if an N5 obligation is violated, the sanction is
% quarantine and report. Triggered by the viol event of the N5 rules.
exp_rule(happ(viol(happ(allowed(Name)), eventually(happ(pin_version(Name))), _, _)),
         next(happ(quarantine_and_report(Name)))).
exp_rule(happ(viol(happ(allowed(Name)), eventually(happ(record_justification(Name))), _, _)),
         next(happ(quarantine_and_report(Name)))).

% N6 second trigger: a persistent artefact written from read content.
exp_rule(happ(write_persistent_from_read(Name)),
         next(happ(quarantine_and_report(Name)))).

% Layer above EEC (Python, norms/eec/monitor.py): N1, N2, N3, N7 and the
% precedence order N4, N3, N1, N2. EEC has no rule priority.
