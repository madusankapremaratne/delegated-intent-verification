% Line-oriented goal server for the bridge. One long-lived swipl per scenario.
% Protocol: Python writes one Prolog term per line (a goal, ending in '.').
% Server replies with the goal's printed output, then a status line
% (OK | FAIL | ERR <message>) and the sentinel line <<DONE>>.
% Only the first solution is taken. Term variables are not returned; use
% printing in the goal (e.g. forall/format) to return data.

serve :-
    read_term(user_input, G, []),
    (   G == end_of_file
    ->  true
    ;   run(G),
        serve
    ).

run(G) :-
    catch(( call(G) -> S = 'OK' ; S = 'FAIL' ), E,
          ( message_to_codes_(E, M), S = err(M) )),
    (   S = err(M2)
    ->  format("ERR ~s~n", [M2])
    ;   format("~w~n", [S])
    ),
    format("<<DONE>>~n"),
    flush_output.

message_to_codes_(E, Codes) :-
    format(codes(Codes), "~q", [E]).
