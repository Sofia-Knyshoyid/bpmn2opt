"""
Time refinement of the WF-net.
For each task or timer transition T, the following change is applied:
    the regular task form  P(x,T) -> T -> P(T,y)
    becomes a three-step process with a run place:
    P(x,T) -> start_T -> run_T -> end_T -> P(T,y)

Silent transitions (gateways, merges, start/end) keep zero duration and aren't split.
The original net is not modified - this refinement lives only inside the generator.
"""


from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional
from petri.model import PetriNet, Transition, TransitionKind
from .options import GenerationError


@dataclass
class Activity:
    tid: str                         # id of the original transition (t_triage)
    base: str                        # without t_ prefix
    kind: TransitionKind             # task or timer
    name: Optional[str]
    duration: int
    cost: int
    competencies: Dict[str, int]     # competencies and num needed, > 0
    ident: str = ""               # act_triage, run_triage, start_triage and end_triage
    run_place: str = ""
    start_id: str = ""
    end_id: str = ""
    repeat_after: Optional[int] = None
    repeat_window: int = 0


@dataclass
class RTrans:
    """ Refined transition """
    id: str 
    phase: str                # silent/start/end, so that the generator can handle it correctly
    inflows: List[str]
    outflows: List[str]
    source: Transition                   # the original Petri transition
    activity: Optional[Activity] = None


@dataclass
class RefinedNet:
    places: List[str]
    transitions: List[RTrans]
    activities: List[Activity]
    source: str
    sink: str


def refine(net: PetriNet, warnings: List[str]) -> RefinedNet:
    # copy the original places
    places: List[str] = list(net.places)     
    transitions: List[RTrans] = []
    activities: List[Activity] = []
    used = set(net.places) | set(net.transitions) | {"tau_nop"}
    # counting tasks without duration or cost, to warn the user
    no_duration = 0
    no_cost = 0

    # for each transition we create a refined version
    for tid, t in net.transitions.items():

        # silent transitions are kept as is
        if t.is_silent:
            transitions.append(RTrans(tid, "silent", list(t.inflows), list(t.outflows), t))
            continue

        is_task = t.kind is TransitionKind.TASK
        base = tid[2:] if tid.startswith("t_") and len(tid) > 2 else tid

        duration = t.duration
        if duration is None:
            duration = 0
            no_duration += 1
        if duration < 0:
            raise GenerationError(f"{tid}: negative duration {duration}")

        cost = 0
        if is_task: # timer transitions don't have cost
            if t.cost is None:
                no_cost += 1
            else:
                cost = t.cost
            if cost < 0:
                raise GenerationError(f"{tid}: negative cost {cost}")

        act = Activity(
            tid=tid,
            base=base,
            kind=t.kind,
            name=t.name,
            duration=duration,
            cost=cost,
            competencies=dict(t.resource_competencies) if is_task else {},
            ident=f"act_{base}",
            run_place=f"run_{base}",
            start_id=f"start_{base}",
            end_id=f"end_{base}",
            repeat_after=t.repeat_after if is_task else None,
            repeat_window=(t.repeat_window or 0) if is_task else 0,
        )
        for name in (act.ident, act.run_place, act.start_id, act.end_id):
            if name in used:
                raise GenerationError(f"Identifier clash while refining {tid}: {name!r} is already used")
            used.add(name)

        places.append(act.run_place)
        # start takes from the old , puts to run, end takes from run, puts to the old outflows
        transitions.append(RTrans(act.start_id, "start", list(t.inflows), [act.run_place], t, act))
        transitions.append(RTrans(act.end_id, "end", [act.run_place], list(t.outflows), t, act))
        activities.append(act)

    if no_duration:
        warnings.append(f"{no_duration} task(s) without duration are treated as duration 0")
    if no_cost:
        warnings.append(f"{no_cost} task(s) without cost are treated as cost 0")

    return RefinedNet(places, transitions, activities, net.source, net.sink)


