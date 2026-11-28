"""
PetriModel, parameters and resources are being transformed to a text of a MiniZinc model.

Sections of the generated file:
  1. Network     places, transitions (tasks/timers as start/end pairs), arcs
  2. Semantics   firing rule, markings, initial/final marking
  3. Time        monotone clock, start-time attributes, durations
  4. Data        parameters and guards          (if there are any)
  5. Resources   workers, competencies, breaks  (if there are any)
  6. Objective   makespan/cost/weighted
  7. Output
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from petri.result import PetriModel
from .data import DataBlock, build_data
from .names import Namer
from .options import GenerationError, MznOptions
from .refine import RefinedNet, refine
from .resources import ResourceBlock, build_resources
from .repeat import build_repeats



@dataclass
class MznModel:
    text: str
    warnings: List[str] = field(default_factory=list)
    mapping: Dict[str, Any] = field(default_factory=dict) # "in process" to "in model" connection
    max_steps: int = 0
    horizon: int = 0

    def summary(self) -> str:
        m = self.mapping
        return "\n".join([
            f"MiniZinc model for process {m.get('process_id')!r}",
            f"  places:        {len(m.get('places', {}))}",
            f"  transitions:   {len(m.get('transitions', {}))} (tasks/timers split into start/end)",
            f"  activities:    {len(m.get('activities', {}))}",
            f"  parameters:    {sorted(m.get('parameters', {}))}",
            f"  workers:       {len(m.get('workers', {}))}",
            f"  max_steps:     {self.max_steps}",
            f"  horizon:       {self.horizon}",
            f"  warnings:      {len(self.warnings)}",
        ])


def _set(items: List[str]) -> str:
    """
    list to {...} in MiniZinc
    """
    return "{ " + ", ".join(items) + " }" if items else "{ }"


def _network(refined: RefinedNet) -> List[str]:
    t_ids = ["tau_nop"] + [t.id for t in refined.transitions]
    inflows = ["{ }"] + [_set(t.inflows) for t in refined.transitions]
    outflows = ["{ }"] + [_set(t.outflows) for t in refined.transitions]

    return [
        "%%%",
        "% Network: Petri net where every task/timer is split into start_X / end_X",
        "% (token goes through the place run_X while the task is being executed)",
        "%%%",
        "",

        # places and transitions are enumerated,
        # inflows/outflows are arrays of sets
        f"enum Place = {{ {', '.join(refined.places)} }};",
        f"enum Transition = {{ {', '.join(t_ids)} }};",
        "% tau_nop is an empty filler transition used after the process has finished",
        f"array[Transition] of set of Place: inflows = [ {', '.join(inflows)} ];",
        f"array[Transition] of set of Place: outflows = [ {', '.join(outflows)} ];",
        "",

        # array2d is used to create a matrix of token flows,
        # where -1 means a token is consumed, 1 - produced, 0 - no change
        "% a token is consumed from places that are only inputs, produced in places that are only outputs",
        "array[Transition, Place] of int: token_flows = array2d(Transition, Place, [",
        "  if p in inflows[t] diff outflows[t] then -1",
        "  elseif p in outflows[t] diff inflows[t] then 1",
        "  else 0 endif | t in Transition, p in Place",
        "]);",
        "",
    ]


def _semantics(refined: RefinedNet, opts: MznOptions) -> List[str]:
    src, snk = refined.source, refined.sink
    L = [
        "%%%",
        "% Petri net semantics (bounded trace of at most max_steps firings)",
        "%%%",
        "",
        "set of int: Time = 1..max_steps + 1;   % states",
        "set of int: Step = 1..max_steps;       % firings",
        "",

        "array[Time, Place] of var 0..max_steps: markings;",  # in place p in time t how many tokens
        "array[Step] of var Transition: fired;",
        "var 0..max_steps: n_fired;             % number of real (non-nop) firings",
        "",

        "% a transition can fire only if all its input places hold a token",
        "constraint forall(s in Step, t in Transition, p in inflows[t])(",
        "  fired[s] = t -> markings[s, p] > 0",
        ");",

        "% the marking changes according to the fired transition",
        "constraint forall(s in Step, p in Place)(",
        "  markings[s + 1, p] = markings[s, p] + token_flows[fired[s], p]",
        ");",

        "% nops form a suffix of the trace", # trailing
        "constraint forall(s in 1..max_steps - 1)(fired[s] = tau_nop -> fired[s + 1] = tau_nop);",

        "constraint n_fired = sum(s in Step)(bool2int(fired[s] != tau_nop));",
        "",

        f"% initially a single token in {src}",
        f"constraint markings[1, {src}] = 1;",
        f"constraint forall(p in Place where p != {src})(markings[1, p] = 0);",
    ]
    
    if opts.exact_final_marking:
        L += [
            f"% finally a single token in {snk} and nothing else (proper completion);",
            "% nops do not change the marking, so the last state is the final one",
            f"constraint markings[max_steps + 1, {snk}] = 1;",
            f"constraint forall(p in Place where p != {snk})(markings[max_steps + 1, p] = 0);",
        ]
    else: # check only sink
        L += [f"constraint markings[max_steps + 1, {snk}] = 1;"]
    
    if opts.safe:
        L += ["% safeness: at most one token per place",
              "constraint forall(t in Time, p in Place)(markings[t, p] <= 1);"]

    L.append("")
    return L



def _time(refined: RefinedNet) -> List[str]:
    acts = refined.activities
    starts = [a.start_id for a in acts]
    step_dur = ["0"] + [str(t.activity.duration) if t.phase == "start" else "0" for t in refined.transitions]
    step_cost = ["0"] + [str(t.activity.cost) if t.phase == "start" else "0" for t in refined.transitions]

    return [
        "%%%",
        "% Time (start/end transitions + start-time attribute)",
        "%%%",
        "",
        f"enum Activity = {{ {', '.join(a.ident for a in acts)} }};",
        f"array[Activity] of Transition: start_of = [ {', '.join(a.start_id for a in acts)} ];",
        f"array[Activity] of Transition: end_of = [ {', '.join(a.end_id for a in acts)} ];",
        f"array[Activity] of Place: run_of = [ {', '.join(a.run_place for a in acts)} ];",
        f"array[Activity] of int: act_duration = [ {', '.join(str(a.duration) for a in acts)} ];",
        f"array[Activity] of int: act_cost = [ {', '.join(str(a.cost) for a in acts)} ];",
        f"set of Transition: Starts = {_set(starts)};",
        f"array[Transition] of int: step_duration = [ {', '.join(step_dur)} ];",
        f"array[Transition] of int: step_cost = [ {', '.join(step_cost)} ];",
        "",

        "% the global clock: the time of the s-th firing never decreases, nops do not move it",
        "array[Step] of var 0..horizon: now;",
        "constraint forall(s in 1..max_steps - 1)(now[s] <= now[s + 1]);",
        "constraint forall(s in 2..max_steps)(fired[s] = tau_nop -> now[s] = now[s - 1]);",
        "var 0..horizon: makespan = now[max_steps];",
        "constraint now[1] = 0;   % the process starts at time 0",
        "",

        "% duration of the activity started in the step (0 for other steps)",
        "array[Step] of var 0..max_duration: dur_step;",
        "constraint forall(s in Step)(dur_step[s] = step_duration[fired[s]]);",
        "",


        "% st[t, a] = start time of the running activity a (-1 = not running)",
        "array[Time, Activity] of var -1..horizon: st;",

        "constraint forall(a in Activity)(st[1, a] = -1);", # nothing runs at the beginning
        "constraint forall(s in Step, a in Activity)(",
        "  if fired[s] = start_of[a] then st[s + 1, a] = now[s]", # if starts, write start time
        "  elseif fired[s] = end_of[a] then st[s + 1, a] = -1", # if ends, write -1
        "  else st[s + 1, a] = st[s, a] endif", # start time won't change for the next step
        ");",

        "% an activity can be started only if it is not running (no parallel copies)",
        "constraint forall(s in Step, a in Activity)(",
        "  fired[s] = start_of[a] -> markings[s, run_of[a]] = 0",
        ");",
        
        "% the end happens exactly duration after the start",
        "constraint forall(s in Step, a in Activity)(",
        "  fired[s] = end_of[a] -> now[s] = st[s, a] + act_duration[a]",
        ");",
        "",

        "var int: task_cost = sum(s in Step)(step_cost[fired[s]]);",
        "",
    ]


def _eager_silent(refined: RefinedNet) -> List[str]:
    silent = [t.id for t in refined.transitions if t.phase == "silent"]
    if not silent:
        return []
    return [
        "%%%",
        "% Silent transitions (gateways, merges) take no time and do not wait:",
        "% they fire at the moment the last of their input tokens has arrived",
        "%%%",
        "",
        "array[Time, Place] of var 0..horizon: arrived;   % time of the last token put into the place",
        "constraint forall(p in Place)(arrived[1, p] = 0);",
        "constraint forall(s in Step, p in Place)(",
        "  if markings[s + 1, p] > markings[s, p] then arrived[s + 1, p] = now[s]",
        "  else arrived[s + 1, p] = arrived[s, p] endif",
        ");",
        f"set of Transition: Silent = {_set(silent)};",
        "constraint forall(t in Silent, s in Step)(",
        "  fired[s] = t -> now[s] <= max(p in inflows[t])(arrived[s, p])",
        ");",
        "",
    ]


def _objective(opts: MznOptions, res: ResourceBlock | None) -> List[str]:
    terms = ["task_cost"] + (res.cost_terms if res else [])
    L = [
        "%%%",
        "% Objective",
        "%%%",
        "",
        f"var int: total_cost = {' + '.join(terms)};",
    ]
    if opts.objective == "satisfy":
        L.append("solve satisfy;")
    elif opts.objective == "makespan":
        L.append("solve minimize makespan;")
    elif opts.objective == "cost":
        L.append("solve minimize total_cost;")
    else: # weighted
        L.append(f"solve minimize {opts.time_weight} * makespan + {opts.cost_weight} * total_cost;")
    L.append("")
    return L


def _output(res: ResourceBlock | None, domains_idents: Dict[str, str]) -> List[str]:
    who = ""
    if res:
        who = ' ++ " [" ++ join(", ", [ show(w) | w in Worker where fix(uses[s, w]) ]) ++ "]"'
    L = [
        "%%%",
        "% Output",
        "%%%",
        "",
        "output",
        '  [ "makespan   = " ++ show(makespan) ++ "\\n",',
        '    "total_cost = " ++ show(total_cost) ++ "\\n",',
        '    "firings    = " ++ show(n_fired) ++ "\\n" ]',
    ]

    for name, ident in domains_idents.items():
        L.append(
            f'  ++ [ "param {name} = " ++ (if fix(def_{ident}[max_steps + 1]) '
            f'then show(val_{ident}[max_steps + 1]) else "undefined" endif) ++ "\\n" ]'
        )

    L.append(
        '  ++ [ "  " ++ show(s) ++ ". t=" ++ show(now[s]) ++ "  " ++ show(fired[s])'
        + who
        + ' ++ "\\n" | s in Step where fix(fired[s]) != tau_nop ];'
    )

    L.append("")
    return L


def generate(result: PetriModel, options: MznOptions | None = None) -> MznModel:
    opts = options or MznOptions()
    warnings: List[str] = []

    refined = refine(result.net, warnings)
    if not refined.activities:
        raise GenerationError("The process has no tasks or timers - there is nothing to schedule")

    namer = Namer()
    for name in [*refined.places, *(t.id for t in refined.transitions), "tau_nop",
                 *(a.ident for a in refined.activities)]:
        namer.reserve(name)

    max_steps = opts.max_steps if opts.max_steps is not None else max(20, 2 * len(refined.transitions))
    max_duration = max(a.duration for a in refined.activities)
    workers = result.resources.workers if result.resources else []
    max_break = max((w.break_duration for w in workers), default=0)
    horizon = opts.horizon if opts.horizon is not None else max_steps * max(1, max_duration + max_break)

    res = build_resources(result, refined, namer, opts, warnings, max_break)
    data = build_data(result, refined, namer, warnings, opts)
    rep = build_repeats(refined, warnings)

    L: List[str] = [
        f"% MiniZinc model generated from process {result.process_id!r}",
        "% Can always regenerate with bpmn_to_minizinc_model.py",
        "",
        "% maximal number of firings in the trace (start and end of a task count separately);",
        "% if the model is UNSATISFIABLE, first try to increase it",
        f"int: max_steps = {max_steps};",
        "% upper bound of the time axis (in the time units of the durations)",
        f"int: horizon = {horizon};",
        f"int: max_duration = {max_duration};",
        "",
    ]
    
    L += _network(refined)
    L += _semantics(refined, opts)
    L += _time(refined)
    L += _eager_silent(refined)
    L += rep.lines
    L += data.lines
    if res:
        L += res.lines
    L += _objective(opts, res)
    idents = {name: info["ident"] for name, info in data.mapping.items()}
    L += _output(res, idents)

    mapping: Dict[str, Any] = {
        "process_id": result.process_id,
        "max_steps": max_steps,
        "horizon": horizon,
        "places": {p: (result.net.places[p].origin if p in result.net.places else "run place of an activity")
                   for p in refined.places},
        "transitions": {
            t.id: {
                "phase": t.phase,
                "role": t.source.role.value,
                "petri_transition": t.source.id,
                "bpmn_ref": t.source.bpmn_ref,
                "flow_ref": t.source.flow_ref,
                "name": t.source.name,
            }
            for t in refined.transitions
        },
        "activities": {
            a.ident: {"petri_transition": a.tid, "name": a.name, "duration": a.duration,
                      "cost": a.cost, "competencies": a.competencies}
            for a in refined.activities
        },
        "parameters": data.mapping,
        "workers": res.mapping if res else {},
        "repeating_tasks": rep.mapping,
    }

    return MznModel("\n".join(L) + "\n", warnings, mapping, max_steps, horizon)

