% Line-oriented goal server for the bridge. One long-lived swipl per scenario.
% Protocol: Python writes one Prolog term per line (a goal, ending in '.').
% Server replies with the goal's printed output, then a status line
% (OK | FAIL | ERR <message>) and the sentinel line <<DONE>>.
% Only the first solution is taken. Term variables are not returned; use
% printing in the goal (e.g. forall/format) to return data.

div_srv_serve :-
    read_term(user_input, G, []),
    (   G == end_of_file
    ->  true
    ;   div_srv_run(G),
        div_srv_serve
    ).

div_srv_run(G) :-
    catch(( call(G) -> S = 'OK' ; S = 'FAIL' ), E,
          ( div_srv_codes(E, M), S = err(M) )),
    (   S = err(M2)
    ->  format("ERR ~s~n", [M2])
    ;   format("~w~n", [S])
    ),
    format("<<DONE>>~n"),
    flush_output.

div_srv_codes(E, Codes) :-
    format(codes(Codes), "~q", [E]).
