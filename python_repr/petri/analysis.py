"""
Checks soundness considering the control-flow layer only.
Guards are ignored on purpose: every XOR branch is treated as possible
(standard soundness assumption).
So "sound" here means that the process
structure is correct for some data, not for every concrete case.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple
from .model import PetriNet


# Structure
def _reachable(net: PetriNet, start_place: str, forward: bool) -> Tuple[Set[str], Set[str]]:
    """
    Walks the net starting from a given place.
    forward=True - follows the arcs (from src forward).
    """
    seen_places = {start_place}
    seen_trans: Set[str] = set()

    queue = deque([start_place])
    while queue:
        p = queue.popleft()
        for tid, t in net.transitions.items():
            if tid in seen_trans:
                continue

            # Looking at transitions that touch the current place:
            # forward - place is an input of the transition
            # backward - place is an output of the transition
            touches = (p in t.inflows) if forward else (p in t.outflows)
            if not touches:
                continue

            seen_trans.add(tid)
            for q in (t.outflows if forward else t.inflows):
                if q not in seen_places:
                    seen_places.add(q)
                    queue.append(q)

    return seen_places, seen_trans


def check_wf_structure(net: PetriNet) -> List[str]:
    """
    WF-net conditions: one source, one sink, every node on a path src -> snk.
    Returns a list of problems (empty = OK).
    """
    problems: List[str] = []
    if net.source not in net.places:
        problems.append("Missing source place.")
    if net.sink not in net.places:
        problems.append("Missing sink place.")
    if problems:
        return problems

    # who produces / consumes places
    has_producer = {p: False for p in net.places}
    has_consumer = {p: False for p in net.places}
    for tid, t in net.transitions.items():
        if not t.inflows:
            problems.append(f"Transition {tid} has no input places.")
        if not t.outflows:
            problems.append(f"Transition {tid} has no output places.")
        for p in t.outflows:
            has_producer[p] = True
        for p in t.inflows:
            has_consumer[p] = True

    # rules for src and snk
    for p in net.places:
        if p == net.source:
            if has_producer[p]:
                problems.append("Source place has incoming arcs.")
        elif not has_producer[p]:
            problems.append(f"Place {p} has no incoming arcs (a second source).")
        if p == net.sink:
            if has_consumer[p]:
                problems.append("Sink place has outgoing arcs.")
        elif not has_consumer[p]:
            problems.append(f"Place {p} has no outgoing arcs (a dead end).")

    # is everything on a path from source to sink?
    fwd_p, fwd_t = _reachable(net, net.source, forward=True)
    bwd_p, bwd_t = _reachable(net, net.sink, forward=False)
    for p in net.places:
        if p not in fwd_p:
            problems.append(f"Place {p} is not reachable from the source.")
        if p not in bwd_p:
            problems.append(f"Place {p} cannot reach the sink.")
    for tid in net.transitions:
        if tid not in fwd_t:
            problems.append(f"Transition {tid} is not reachable from the source.")
        if tid not in bwd_t:
            problems.append(f"Transition {tid} cannot reach the sink.")
    return problems








# Soundness
@dataclass
class SoundnessReport:
    explored_states: int = 0
    exploration_complete: bool = True
    bounded: bool = True
    option_to_complete: Optional[bool] = None
    proper_completion: Optional[bool] = None
    dead_transitions: Optional[List[str]] = None
    deadlocks: int = 0
    counterexamples: Dict[str, List[str]] = field(default_factory=dict)
    problems: List[str] = field(default_factory=list)

    @property
    def is_sound(self) -> bool:
        return (
            self.exploration_complete
            and self.bounded
            and self.option_to_complete is True
            and self.proper_completion is True
            and self.dead_transitions == []
        )

    def describe(self) -> List[str]:
        lines = [
            f"states explored:      {self.explored_states}",
            f"exploration complete: {self.exploration_complete}",
            f"bounded:              {self.bounded}",
            f"option to complete:   {self.option_to_complete}",
            f"proper completion:    {self.proper_completion}",
            f"dead transitions:     {self.dead_transitions}",
            f"deadlock markings:    {self.deadlocks}",
            f"SOUND:                {self.is_sound}",
        ]
        for p in self.problems:
            lines.append(f"  ! {p}")
        for key, trace in self.counterexamples.items():
            lines.append(f"  trace to '{key}': {' > '.join(trace) if trace else '(initial marking)'}")
        return lines


def check_soundness(net: PetriNet, max_states: int = 200_000, token_cap: int = 5) -> SoundnessReport:
    """
    Bounded reachability analysis (WF-net soundness, van der Aalst):
      1. option to complete: from every reachable marking snk is reachable
      2. proper completion: a token in snk implies no other token anywhere
      3. no dead transitions
    A marking with more than token_cap tokens in one place is treated as a sign
    of an unbounded net (exploration of that branch stops).
    """
    rep = SoundnessReport()

    pids = list(net.places)
    pidx = {p: i for i, p in enumerate(pids)}
    tids = list(net.transitions)
    # for each transition get from which places it gets tokens and to which it gives
    pre = {t: [pidx[p] for p in net.transitions[t].inflows] for t in tids}
    post = {t: [pidx[p] for p in net.transitions[t].outflows] for t in tids}


    init_list = [0] * len(pids)
    init_list[pidx[net.source]] = 1
    init = tuple(init_list)
    final_list = [0] * len(pids)
    final_list[pidx[net.sink]] = 1
    final = tuple(final_list)

    states: List[Tuple[int, ...]] = [init]
    index: Dict[Tuple[int, ...], int] = {init: 0}
    parent: List[Optional[Tuple[int, str]]] = [None]
    succ: List[List[int]] = [[]]
    fired: Set[str] = set()
    dead_ends: List[int] = []
    truncated = False

    def trace(i: int) -> List[str]:
        seq: List[str] = []
        while parent[i] is not None:
            prev, tid = parent[i]
            seq.append(tid)
            i = prev
        seq.reverse()
        return seq

    queue = deque([0])
    while queue:
        i = queue.popleft()
        m = states[i]
        enabled_any = False
        for t in tids:
            if not pre[t]:
                continue  # reported by check_wf_structure
            if any(m[p] <= 0 for p in pre[t]):
                continue
            enabled_any = True
            fired.add(t)
            nm = list(m)
            for p in pre[t]:
                nm[p] -= 1
            for p in post[t]:
                nm[p] += 1
            new = tuple(nm)
            if max(new) > token_cap:
                if rep.bounded:
                    rep.bounded = False
                    rep.counterexamples["unbounded"] = trace(i) + [t]
                continue
            j = index.get(new)
            if j is None:
                if len(states) >= max_states:
                    truncated = True
                    continue
                j = len(states)
                index[new] = j
                states.append(new)
                parent.append((i, t))
                succ.append([])
                queue.append(j)
            succ[i].append(j)
        if not enabled_any:
            dead_ends.append(i)

    rep.explored_states = len(states)
    final_idx = index.get(final)

    real_deadlocks = [i for i in dead_ends if i != final_idx]
    rep.deadlocks = len(real_deadlocks)
    if real_deadlocks:
        rep.counterexamples["deadlock"] = trace(real_deadlocks[0])
        rep.problems.append(f"{len(real_deadlocks)} deadlock marking(s) reachable.")

    if truncated:
        rep.exploration_complete = False
        rep.problems.append(f"State limit {max_states} reached - verdict incomplete.")
    if not rep.bounded:
        rep.problems.append(
            f"A place exceeded {token_cap} tokens - the net looks unbounded "
            f"(e.g. a loop that emits a token on every lap)."
        )
    if truncated or not rep.bounded:
        return rep  # remaining verdicts would be unreliable

    # proper completion
    sink_i = pidx[net.sink]
    rep.proper_completion = True
    for i, m in enumerate(states):
        if m[sink_i] >= 1 and m != final:
            rep.proper_completion = False
            rep.counterexamples["improper_completion"] = trace(i)
            rep.problems.append("A token reaches the sink while other tokens remain.")
            break

    # option to complete: reverse reachability from the final marking
    can_finish = [False] * len(states)
    if final_idx is not None:
        pred: List[List[int]] = [[] for _ in states]
        for i, targets in enumerate(succ):
            for j in targets:
                pred[j].append(i)
        can_finish[final_idx] = True
        dq = deque([final_idx])
        while dq:
            j = dq.popleft()
            for i in pred[j]:
                if not can_finish[i]:
                    can_finish[i] = True
                    dq.append(i)
    rep.option_to_complete = all(can_finish)
    if not rep.option_to_complete:
        bad = next(i for i, ok in enumerate(can_finish) if not ok)
        rep.counterexamples["cannot_complete"] = trace(bad)
        rep.problems.append("Some reachable marking cannot reach the final marking.")

    rep.dead_transitions = [t for t in tids if t not in fired]
    if rep.dead_transitions:
        rep.problems.append(f"Dead transitions: {rep.dead_transitions}")
    return rep

