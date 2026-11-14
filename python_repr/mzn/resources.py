"""
Workers (resources) in MiniZinc

assign[s,w,c]  worker w serves competence c in the task started at step s
               (exactly required[a,c] workers per competence, a worker serves
                at most one competence at a time)
A worker is busy during [start, start + duration), and intervals mustn't overlap

Session logic:
                after a gap >= breakDuration a new work session begins;
                a session lasts at most maxWorkingSessionDuration (0 = no limit)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from petri.result import PetriModel
from .names import Namer
from .options import GenerationError, MznOptions
from .refine import RefinedNet


@dataclass
class ResourceBlock:
    lines: List[str] = field(default_factory=list)
    cost_terms: List[str] = field(default_factory=list)   # var names that contribute to the time-cost objective
    mapping: Dict[str, Any] = field(default_factory=dict)  # name of the worker -> original id, name, competencies


def _bool(v: bool) -> str:
    return "true" if v else "false"


def build_resources(result: PetriModel, refined: RefinedNet, namer: Namer, opts: MznOptions,
                    warnings: List[str], max_break: int) -> Optional[ResourceBlock]:
    
    workers = list(result.resources.workers) if result.resources else []
    acts = refined.activities
    needed = sorted({c for a in acts for c in a.competencies}) # at least one task needs the competence

    if not workers:
        if needed:
            raise GenerationError(
                f"Tasks require competencies {needed}, but no workers are loaded (resources.json)"
            )
        return None

    known = sorted({c for w in workers for c in w.competencies if c}) # someone can do it
    missing = [c for c in needed if c not in known]
    if missing:
        msg = f"No worker has the required competenc{'y' if len(missing) == 1 else 'ies'}: {missing}"
        if not opts.allow_missing_competencies:
            raise GenerationError(msg + " (use --allow-missing-competencies to generate an unsatisfiable model)")
        warnings.append(msg + " The model is unsatisfiable")

    comps = sorted(set(known) | set(needed))
    if not comps:
        return None

    for a in acts:
        for c, n in a.competencies.items():
            have = sum(1 for w in workers if c in w.competencies)
            if have < n:
                warnings.append(f"Task {a.tid} ({a.name!r}) needs {n} worker(s) with {c!r}, but only {have} exist")

    # worker ids and competence ids for MiniZinc
    w_ids = [namer.make("w_", w.name or w.id, str(i + 1)) for i, w in enumerate(workers)]
    c_ids = {c: namer.make("c_", c, "x") for c in comps}

    never = -(max_break + 1) # for a never used worker,
                            # then now[s] - last_end[s,w] >= break_len[w] and a new session starts

    L: List[str] = []
    add = L.append

    add("%%%")
    add("% Resources")
    add("%%%")
    add("")

    add(f"enum Worker = {{ {', '.join(w_ids)} }};")
    add(f"enum Comp = {{ {', '.join(c_ids[c] for c in comps)} }};")

    flags = [_bool(c in w.competencies) for w in workers for c in comps] # if a worker has a competence, 2d array in mzn
    add(f"array[Worker, Comp] of bool: has_comp = array2d(Worker, Comp, [ {', '.join(flags)} ]);")

    add(f"array[Worker] of int: cost_per_minute = [ {', '.join(str(w.cost_per_minute) for w in workers)} ];")
    add(f"array[Worker] of int: fixed_cost = [ {', '.join(str(w.cost_unconditional) for w in workers)} ];")
    add(f"array[Worker] of int: max_session = [ {', '.join(str(w.max_working_session_duration) for w in workers)} ];")
    add(f"array[Worker] of int: break_len = [ {', '.join(str(w.break_duration) for w in workers)} ];")

    req = [str(a.competencies.get(c, 0)) for a in acts for c in comps] # how many needed per activity and competence, 2d arr
    add(f"array[Activity, Comp] of int: required = array2d(Activity, Comp, [ {', '.join(req)} ]);")
    add("")

    add("array[Step, Worker, Comp] of var bool: assign;") # at step s worker w serves competence c
    add("array[Step, Worker] of var bool: uses;") # at step s worker w is busy
    add("array[Worker] of var bool: used;") # is worker w is used at any step at all?
    add("")

    add("% a worker can only serve competences he has, and one competence at a time")
    add("constraint forall(s in Step, w in Worker, c in Comp)(assign[s, w, c] -> has_comp[w, c]);") # worker can only do competences he has
    add("constraint forall(s in Step, w in Worker)(sum(c in Comp)(bool2int(assign[s, w, c])) <= 1);") # worker can only serve one competence at a time
    add("constraint forall(s in Step, w in Worker)(uses[s, w] <-> exists(c in Comp)(assign[s, w, c]));") # worker is busy at step s <-> he is assigned to a competence
    add("constraint forall(w in Worker)(used[w] <-> exists(s in Step)(uses[s, w]));") # w is used <-> he is busy at some step
    add("")


    add("% workers are assigned when a task starts: exactly the required number per competence")
    add("constraint forall(s in Step, a in Activity)(")
    add("  fired[s] = start_of[a] ->")
    add("    forall(c in Comp)(sum(w in Worker)(bool2int(assign[s, w, c])) = required[a, c])")
    add(");")

    # if it is not a start step, then no worker is assigned
    add("constraint forall(s in Step)(")
    add("  not (fired[s] in Starts) -> forall(w in Worker)(not uses[s, w])")
    add(");")
    add("")

    add("% a worker cannot do two overlapping tasks (steps are ordered by time)")
    add("constraint forall(w in Worker, s1, s2 in Step where s1 < s2)(")
    add("  (uses[s1, w] /\\ uses[s2, w]) -> now[s2] >= now[s1] + dur_step[s1]")
    add(");")
    add("")


    add("% work sessions and breaks")
    add(f"int: never = {never};")
    add("array[Time, Worker] of var never..horizon + max_duration: last_end;") # end of last session, initally never
    add("array[Time, Worker] of var 0..horizon: sess_begin;") # start of current session, initially 0
    add("constraint forall(w in Worker)(last_end[1, w] = never /\\ sess_begin[1, w] = 0);")

    add("constraint forall(s in Step, w in Worker)(")
    add("  if uses[s, w] then")
    add("    last_end[s + 1, w] = now[s] + dur_step[s]") # in the next step, the last end will = now + duration
    # if the gap is >= break_len, a new session starts
    add("    /\\ sess_begin[s + 1, w] = (if now[s] - last_end[s, w] >= break_len[w] then now[s] else sess_begin[s, w] endif)")
    #  if worker has a session limit, the session mustn't exceed it
    add("    /\\ (max_session[w] > 0 -> last_end[s + 1, w] - sess_begin[s + 1, w] <= max_session[w])")
    add("  else") # worker isn't used, just copy the previous vals
    add("    last_end[s + 1, w] = last_end[s, w] /\\ sess_begin[s + 1, w] = sess_begin[s, w]")
    add("  endif")
    add(");")
    add("")


    add("% costs of the resources")
    add("var int: worker_time_cost = sum(s in Step, w in Worker)(")
    add("  cost_per_minute[w] * dur_step[s] * bool2int(uses[s, w]));") # time-based pay
    add("var int: worker_fixed_cost = sum(w in Worker)(fixed_cost[w] * bool2int(used[w]));") # fixed cost of getting this worker at all
    add("")

    mapping = {
        w_ids[i]: {"id": w.id, "name": w.name, "competencies": list(w.competencies)}
        for i, w in enumerate(workers)
    }

    return ResourceBlock(L, ["worker_time_cost", "worker_fixed_cost"], mapping)

