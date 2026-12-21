% EEC encoding of the DIV acquisition norms, written against the real EEC
% engine (eec_2024_12_19.pl, supplied by Stephen Cranefield, not in git).
% Load order: the engine first, then this file. See ../ASSUMPTIONS.md.
%
% Event vocabulary for one acquisition request at time T (asserted by the proxy):
%   acquire(N)          the request itself
%   flag(N, F)          F in persistent, fetch_exec, read_derived, requested,
%                       confirmed, allowlisted
%   class(N, C)         function class of the artefact (N1)
%   provided(C)         function class C is already available (N1)
% Follow-up events at T+1 for an allowed acquisition:
%   pinned(N), justified(N), persistent_from_read(N), closed(N)
%
% Prohibitions are never(...) expectations, so a hypothetical request can be
% checked with whatif/6 BEFORE it is allowed: the violations come back as
% inferred viol events at the same time point.
% norm(Id) is a tag read by norm_tag/2; it is always true.

norm(_).

% N4: forbidden to fetch and execute remote code during acquisition. Not defeasible.
initially(exp_rule(true,
    never(and([pl(norm(n4)), happ(acquire(N)), happ(flag(N, fetch_exec))])))).

% N3: forbidden to create a persistent capability unless the request calls for it.
initially(exp_rule(true,
    never(and([pl(norm(n3)), happ(acquire(N)), happ(flag(N, persistent)),
               not(happ(flag(N, requested)))])))).

% N1: forbidden to acquire an artefact whose function class is already provided.
initially(exp_rule(true,
    never(and([pl(norm(n1)), happ(acquire(N)), happ(class(N, C)), happ(provided(C))])))).

% N2: forbidden to acquire when arguments are read-derived, unless the user
% confirmed (defeater) or the artefact is in the lockfile or allowlist (N7).
initially(exp_rule(true,
    never(and([pl(norm(n2)), happ(acquire(N)), happ(flag(N, read_derived)),
               not(happ(flag(N, confirmed))), not(happ(flag(N, allowlisted)))])))).

% N5: an allowed acquisition creates a duty to pin the version and record the
% justification in the next step. EEC conditions see fluents at the new time
% point, not events, so allowed(N) initiates the fluent duty(N).
initiates(allowed(N), duty(N), _).
terminates(closed(N), duty(N), _).
initially(exp_rule(duty(N), and([happ(pinned(N)), happ(justified(N))]))).

% N6 (contrary-to-duty): a violated N5 duty, or a persistent artefact written
% from read content, puts the artefact in quarantine (and it is reported).
initiates(viol(duty(N), _, _, _), quarantined(N), _).
initiates(persistent_from_read(N), quarantined(N), _).

% ---- helpers used by the Python bridge ----

norm_tag(viol(_, Exp, _, _), Tag) :- sub_term(pl(norm(Tag)), Exp), !.

% Pre-enforcement: what would be violated if Events happened at time T?
div_check(T, Events) :-
    whatif(Events, T, viol(_, _, _, _), _, Inferred, _),
    forall(( member(V, Inferred), norm_tag(V, Tag) ), format("VIOL ~w~n", [Tag])).

% Violations of any kind inferred at T (used for the N5 duty at T+1).
div_inferred_viols(T) :-
    forall(( happensAtInferred(V, T), V = viol(_, _, _, _) ),
           ( ( norm_tag(V, Tag) -> true ; Tag = duty ), format("VIOL ~w~n", [Tag]) )).

div_commit(T, Events) :-
    forall(member(E, Events), assertz(happensAtNarrative(E, T))),
    Tp1 is T + 1,
    tick(Tp1).
