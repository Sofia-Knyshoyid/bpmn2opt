% MiniZinc model generated from process 'Process_1'
% Can always regenerate with bpmn_to_minizinc_model.py

% maximal number of firings in the trace (start and end of a task count separately);
% if the model is UNSATISFIABLE, first try to increase it
int: max_steps = 52;
% upper bound of the time axis (in the time units of the durations)
int: horizon = 1300;
int: max_duration = 10;

%%%
% Network: Petri net where every task/timer is split into start_X / end_X
% (token goes through the place run_X while the task is being executed)
%%%

enum Place = { src, p_1, p_2, p_3, p_4, p_5, p_6, p_7, p_8, p_9, p_10, p_11, p_12, p_13, p_14, p_15, p_16, p_17, p_18, snk, run_triage, run_register, run_check, run_visit, run_diagnostic, run_event_0ccz54h, run_prepare, run_decide };
enum Transition = { tau_nop, start_triage, end_triage, start_register, end_register, tau_1, tau_2, tau_3, tau_4, tau_5, start_check, end_check, start_visit, end_visit, start_diagnostic, end_diagnostic, start_event_0ccz54h, end_event_0ccz54h, tau_6, tau_7, tau_8, start_prepare, end_prepare, start_decide, end_decide, tau_9, tau_10 };
% tau_nop is an empty filler transition used after the process has finished
array[Transition] of set of Place: inflows = [ { }, { src }, { run_triage }, { p_1 }, { run_register }, { p_2 }, { p_2 }, { p_3 }, { p_4 }, { p_5, p_17 }, { p_6 }, { run_check }, { p_7 }, { run_visit }, { p_8 }, { run_diagnostic }, { p_9 }, { run_event_0ccz54h }, { p_10, p_18 }, { p_11, p_12 }, { p_13 }, { p_14 }, { run_prepare }, { p_15 }, { run_decide }, { p_16 }, { p_16 } ];
array[Transition] of set of Place: outflows = [ { }, { run_triage }, { p_1 }, { run_register }, { p_2 }, { snk }, { p_3 }, { p_4, p_5 }, { p_6 }, { p_7, p_8 }, { run_check }, { p_9, p_10 }, { run_visit }, { p_11 }, { run_diagnostic }, { p_12 }, { run_event_0ccz54h }, { p_13 }, { p_14 }, { p_15 }, { p_6 }, { run_prepare }, { snk }, { run_decide }, { p_16 }, { p_17 }, { p_18 } ];

% a token is consumed from places that are only inputs, produced in places that are only outputs
array[Transition, Place] of int: token_flows = array2d(Transition, Place, [
  if p in inflows[t] diff outflows[t] then -1
  elseif p in outflows[t] diff inflows[t] then 1
  else 0 endif | t in Transition, p in Place
]);

%%%
% Petri net semantics (bounded trace of at most max_steps firings)
%%%

set of int: Time = 1..max_steps + 1;   % states
set of int: Step = 1..max_steps;       % firings

array[Time, Place] of var 0..max_steps: markings;
array[Step] of var Transition: fired;
var 0..max_steps: n_fired;             % number of real (non-nop) firings

% a transition can fire only if all its input places hold a token
constraint forall(s in Step, t in Transition, p in inflows[t])(
  fired[s] = t -> markings[s, p] > 0
);
% the marking changes according to the fired transition
constraint forall(s in Step, p in Place)(
  markings[s + 1, p] = markings[s, p] + token_flows[fired[s], p]
);
% nops form a suffix of the trace
constraint forall(s in 1..max_steps - 1)(fired[s] = tau_nop -> fired[s + 1] = tau_nop);
constraint n_fired = sum(s in Step)(bool2int(fired[s] != tau_nop));

% initially a single token in src
constraint markings[1, src] = 1;
constraint forall(p in Place where p != src)(markings[1, p] = 0);
% finally a single token in snk and nothing else (proper completion);
% nops do not change the marking, so the last state is the final one
constraint markings[max_steps + 1, snk] = 1;
constraint forall(p in Place where p != snk)(markings[max_steps + 1, p] = 0);

%%%
% Time (start/end transitions + start-time attribute)
%%%

enum Activity = { act_triage, act_register, act_check, act_visit, act_diagnostic, act_event_0ccz54h, act_prepare, act_decide };
array[Activity] of Transition: start_of = [ start_triage, start_register, start_check, start_visit, start_diagnostic, start_event_0ccz54h, start_prepare, start_decide ];
array[Activity] of Transition: end_of = [ end_triage, end_register, end_check, end_visit, end_diagnostic, end_event_0ccz54h, end_prepare, end_decide ];
array[Activity] of Place: run_of = [ run_triage, run_register, run_check, run_visit, run_diagnostic, run_event_0ccz54h, run_prepare, run_decide ];
array[Activity] of int: act_duration = [ 1, 2, 2, 1, 4, 10, 2, 3 ];
array[Activity] of int: act_cost = [ 0, 0, 0, 0, 0, 0, 0, 0 ];
set of Transition: Starts = { start_triage, start_register, start_check, start_visit, start_diagnostic, start_event_0ccz54h, start_prepare, start_decide };
array[Transition] of int: step_duration = [ 0, 1, 0, 2, 0, 0, 0, 0, 0, 0, 2, 0, 1, 0, 4, 0, 10, 0, 0, 0, 0, 2, 0, 3, 0, 0, 0 ];
array[Transition] of int: step_cost = [ 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 ];

% the global clock: the time of the s-th firing never decreases, nops do not move it
array[Step] of var 0..horizon: now;
constraint forall(s in 1..max_steps - 1)(now[s] <= now[s + 1]);
constraint forall(s in 2..max_steps)(fired[s] = tau_nop -> now[s] = now[s - 1]);
var 0..horizon: makespan = now[max_steps];

% duration of the activity started in the step (0 for other steps)
array[Step] of var 0..max_duration: dur_step;
constraint forall(s in Step)(dur_step[s] = step_duration[fired[s]]);

% st[t, a] = start time of the running activity a (-1 = not running)
array[Time, Activity] of var -1..horizon: st;
constraint forall(a in Activity)(st[1, a] = -1);
constraint forall(s in Step, a in Activity)(
  if fired[s] = start_of[a] then st[s + 1, a] = now[s]
  elseif fired[s] = end_of[a] then st[s + 1, a] = -1
  else st[s + 1, a] = st[s, a] endif
);
% an activity can be started only if it is not running (no parallel copies)
constraint forall(s in Step, a in Activity)(
  fired[s] = start_of[a] -> markings[s, run_of[a]] = 0
);
% the end happens exactly duration after the start
constraint forall(s in Step, a in Activity)(
  fired[s] = end_of[a] -> now[s] = st[s, a] + act_duration[a]
);

var int: task_cost = sum(s in Step)(step_cost[fired[s]]);

%%%
% Data: process parameters and XOR guards
%%%

% parameter 'color' (enumerated, only range)
% v_color_red = RED, v_color_yellow = YELLOW, v_color_green = GREEN, v_color_white = WHITE
enum Dom_color = { v_color_red, v_color_yellow, v_color_green, v_color_white };
array[Time] of var Dom_color: val_color;
array[Time] of var bool: def_color;
constraint forall(t in Time)(not def_color[t] -> val_color[t] = min(Dom_color));
set of Transition: Writes_color = { end_triage };
constraint not def_color[1];
constraint forall(s in Step)(
  if fired[s] in Writes_color then
    def_color[s + 1]
  else
    def_color[s + 1] = def_color[s] /\ val_color[s + 1] = val_color[s]
  endif
);

% guards of the XOR branches (the branch without condition = no other guard holds)
predicate guard_tau_1(int: s) =
  ((def_color[s] /\ val_color[s] = v_color_white) /\ (def_color[s] /\ val_color[s] in {v_color_white})) \/ (def_color[s] /\ val_color[s] = v_color_white) \/ ((def_color[s] /\ val_color[s] = v_color_white) \/ (def_color[s] /\ val_color[s] in {v_color_white}));
predicate guard_tau_2(int: s) =
  (def_color[s] /\ val_color[s] != v_color_white);

constraint forall(s in Step)(fired[s] = tau_1 -> guard_tau_1(s));
constraint forall(s in Step)(fired[s] = tau_2 -> guard_tau_2(s));

%%%
% Resources
%%%

enum Worker = { w_doctor_1, w_doctor_2, w_nurse_1, w_nurse_2, w_nurse_3 };
enum Comp = { c_administrator, c_doctor, c_nurse, c_senior_doctor, c_senior_nurse, c_specialist, c_student };
array[Worker, Comp] of bool: has_comp = array2d(Worker, Comp, [ false, true, false, false, false, true, false, false, true, false, true, false, false, false, false, false, true, false, false, false, false, true, false, true, false, true, false, false, false, false, true, false, false, false, true ]);
array[Worker] of int: cost_per_minute = [ 41, 55, 35, 38, 1 ];
array[Worker] of int: fixed_cost = [ 10, 10, 10, 10, 10 ];
array[Worker] of int: max_session = [ 180, 180, 180, 180, 1 ];
array[Worker] of int: break_len = [ 15, 15, 10, 12, 1 ];
array[Activity, Comp] of int: required = array2d(Activity, Comp, [ 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0 ]);

array[Step, Worker, Comp] of var bool: assign;
array[Step, Worker] of var bool: uses;
array[Worker] of var bool: used;

% a worker can only serve competences he has, and one competence at a time
constraint forall(s in Step, w in Worker, c in Comp)(assign[s, w, c] -> has_comp[w, c]);
constraint forall(s in Step, w in Worker)(sum(c in Comp)(bool2int(assign[s, w, c])) <= 1);
constraint forall(s in Step, w in Worker)(uses[s, w] <-> exists(c in Comp)(assign[s, w, c]));
constraint forall(w in Worker)(used[w] <-> exists(s in Step)(uses[s, w]));

% workers are assigned when a task starts: exactly the required number per competence
constraint forall(s in Step, a in Activity)(
  fired[s] = start_of[a] ->
    forall(c in Comp)(sum(w in Worker)(bool2int(assign[s, w, c])) = required[a, c])
);
constraint forall(s in Step)(
  not (fired[s] in Starts) -> forall(w in Worker)(not uses[s, w])
);

% a worker cannot do two overlapping tasks (steps are ordered by time)
constraint forall(w in Worker, s1, s2 in Step where s1 < s2)(
  (uses[s1, w] /\ uses[s2, w]) -> now[s2] >= now[s1] + dur_step[s1]
);

% work sessions and breaks
int: never = -16;
array[Time, Worker] of var never..horizon + max_duration: last_end;
array[Time, Worker] of var 0..horizon: sess_begin;
constraint forall(w in Worker)(last_end[1, w] = never /\ sess_begin[1, w] = 0);
constraint forall(s in Step, w in Worker)(
  if uses[s, w] then
    last_end[s + 1, w] = now[s] + dur_step[s]
    /\ sess_begin[s + 1, w] = (if now[s] - last_end[s, w] >= break_len[w] then now[s] else sess_begin[s, w] endif)
    /\ (max_session[w] > 0 -> last_end[s + 1, w] - sess_begin[s + 1, w] <= max_session[w])
  else
    last_end[s + 1, w] = last_end[s, w] /\ sess_begin[s + 1, w] = sess_begin[s, w]
  endif
);

% costs of the resources
var int: worker_time_cost = sum(s in Step, w in Worker)(
  cost_per_minute[w] * dur_step[s] * bool2int(uses[s, w]));
var int: worker_fixed_cost = sum(w in Worker)(fixed_cost[w] * bool2int(used[w]));

%%%
% Objective
%%%

var int: total_cost = task_cost + worker_time_cost + worker_fixed_cost;
solve minimize makespan;

%%%
% Output
%%%

output
  [ "makespan   = " ++ show(makespan) ++ "\n",
    "total_cost = " ++ show(total_cost) ++ "\n",
    "firings    = " ++ show(n_fired) ++ "\n" ]
  ++ [ "param color = " ++ (if fix(def_color[max_steps + 1]) then show(val_color[max_steps + 1]) else "undefined" endif) ++ "\n" ]
  ++ [ "  " ++ show(s) ++ ". t=" ++ show(now[s]) ++ "  " ++ show(fired[s]) ++ " [" ++ join(", ", [ show(w) | w in Worker where fix(uses[s, w]) ]) ++ "]" ++ "\n" | s in Step where fix(fired[s]) != tau_nop ];

