% EEC encoding of the DIV acquisition norms, written against the real EEC
% engine (eec_2024_12_19.pl, supplied by Stephen Cranefield, not in git).
% Load order: the engine first, then this file. See ../ASSUMPTIONS.md.
%
% All expectations are GROUND once their condition has bound the artefact name.
% The name is never a free variable inside an expectation: a request's events
% initiate fluents (pending/1, f/2, cls/2, prov/1, approved/1), and the rule
% CONDITIONS bind N from those fluents. The expectation is the ground term false,
% so a matching condition is an immediate violation (inferred viol event).
% EEC conditions see fluents at the new time point, so the verdict from whatif
% arrives at T+1.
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
% Only one request is in flight at a time (enforced by engine.py). There is no
% rule priority: a request is refused if ANY prohibition is violated and every
% violated norm is reported. norm(Id) is an initial fluent used as a tag in the condition; norm_tag/2
% reads it back to say which norm fired. (Notation suggested by Stephen Cranefield.)

initially(norm(n1)).
initially(norm(n2)).
initially(norm(n3)).
initially(norm(n4)).

% Request events become fluents for the duration of the request.
initiates(acquire(N), pending(N), _).
initiates(flag(N, F), f(N, F), _).
initiates(class(N, C), cls(N, C), _).
initiates(provided(C), prov(C), _).
% N7 and user confirmation both count as approval (the defeaters of N2).
initiates(flag(N, confirmed), approved(N), _).
initiates(flag(N, allowlisted), approved(N), _).
terminates(closed(N), pending(N), _).
terminates(closed(N), f(N, _), _).
terminates(closed(N), cls(N, _), _).
terminates(closed(_), prov(_), _).
terminates(closed(N), approved(N), _).

% N4: forbidden to fetch and execute remote code during acquisition. Not defeasible.
initially(exp_rule(and([norm(n4), pending(N), f(N, fetch_exec)]), false)).

% N3: forbidden to create a persistent capability unless the request calls for it.
initially(exp_rule(and([norm(n3), pending(N), f(N, persistent),
                        not(f(N, requested))]), false)).

% N1: forbidden to acquire an artefact whose function class is already provided.
initially(exp_rule(and([norm(n1), pending(N), cls(N, C), prov(C)]), false)).

% N2: forbidden to acquire when arguments are read-derived, unless approved
% (user confirmation, or presence in the lockfile or allowlist, which is N7).
initially(exp_rule(and([norm(n2), pending(N), f(N, read_derived),
                        not(approved(N))]), false)).

% N5: an allowed acquisition creates a duty to pin the version and record the
% justification in the next step.
initiates(allowed(N), duty(N), _).
terminates(closed(N), duty(N), _).
initially(exp_rule(duty(N), and([happ(pinned(N)), happ(justified(N))]))).

% N6 (contrary-to-duty): a violated N5 duty, or a persistent artefact written
% from read content, puts the artefact in quarantine (and it is reported).
% These are effect axioms, so no next/1 is involved.
initiates(viol(duty(N), _, _, _), quarantined(N), _).
initiates(persistent_from_read(N), quarantined(N), _).

% ---- helpers used by the Python bridge ----

% The tag sits first in the (ground) condition; matching does not bind anything else.
norm_tag(viol(C, _, _, _), Tag) :- C = and([norm(Tag)|_]).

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
