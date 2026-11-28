"""
Describing repeating tasks in MiniZinc

For a task with repeat_after = R and numerical window nw (W% of R, rounded down),
after the END of an execution (time e) the next execution is due at  e + R - nw.

  - rep_due_X[s]  start of the current window (state after step s-1);
                  rep_inf_X = the task has not been executed yet

  - a repeat (every start after the first one) must begin inside the window:
        rep_due <= now <= rep_due + 2*nw          (i.e. e + R - nw .. e + R + nw)

  - can_proceed_X[s]  is true while no repetition is due yet (now < rep_due).
    From the beginning of the window on it is false until the task is repeated
    (a repeat overwrites rep_due), so the process cannot move on without it.

  - "moving on" = firing of an exit transition: a transition consuming a token
    from an output place of the task, from which the task is NOT reachable again
    (transitions leading back to the task, e.g. via a timer, are the repetition itself).

Prefixes used: rep_
               can_proceed_
               Exits_
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from .options import GenerationError
from .refine import RefinedNet


@dataclass
class RepeatBlock:
    lines: List[str] = field(default_factory=list)
    mapping: Dict[str, Any] = field(default_factory=dict)


def _reaches(consumers: Dict[str, list], places: List[str], target: str) -> bool:
    """is the transition target reachable (structurally) from the given places?"""
    seen_p = set(places)
    seen_t = set()
    stack = list(places)
    while stack:
        p = stack.pop()
        for t in consumers.get(p, []):
            if t.id == target:
                return True
            if t.id in seen_t:
                continue
            seen_t.add(t.id)
            for q in t.outflows:
                if q not in seen_p:
                    seen_p.add(q)
                    stack.append(q)
    return False



def _find_exits(consumers: Dict[str, list], outs: List[str], start_id: str) -> List[str]:
    """
    Exit transitions of a repeating task: where the process really moves on.
    Starting from the transitions that consume the outputs of the task:
    - pass-through silent transitions (one input place: XOR branch, merge) are
      walked through to their successors (they only choose a branch, don't synchronise),
    - the start of the task itself is the repetition and is skipped,
    - everything else is a stop: a join, the start of another task/timer, or a silent
      transition leading to the end. It is an exit if the task cannot be reached from it again.
    """
    exits: List[str] = []
    seen = set()
    queue = [t for p in outs for t in consumers.get(p, [])]
    while queue:
        t = queue.pop(0)
        if t.id in seen:
            continue
        seen.add(t.id)
        if t.id == start_id:
            continue
        if t.phase == "silent" and len(t.inflows) == 1:
            nxt = [c for q in t.outflows for c in consumers.get(q, [])]
            if nxt:
                queue.extend(nxt)
                continue
        if _reaches(consumers, list(t.outflows), start_id):
            continue          # leads back to the task, a repetition
        exits.append(t.id)
    return exits



def build_repeats(refined: RefinedNet, warnings: List[str]) -> RepeatBlock:
    block = RepeatBlock()
    repeating = [a for a in refined.activities if a.repeat_after is not None]
    if not repeating:
        return block

    consumers: Dict[str, list] = {}
    for t in refined.transitions:
        for p in t.inflows:
            consumers.setdefault(p, []).append(t)
    by_id = {t.id: t for t in refined.transitions}

    L = block.lines
    L += ["%%%", "% Repeating tasks", "%%%", ""]

    for a in repeating:
        b = a.base
        r = a.repeat_after
        nw = a.repeat_window
        if r < 1:
            raise GenerationError(
                f"Task {a.tid} ({a.name!r}): repeat_after must be >= 1 (got {r})."
            )
        if nw < 0 or nw > r:
            raise GenerationError(
                f"Task {a.tid} ({a.name!r}): the time window ({nw}) must be between 0 and repeat_after ({r})."
            )

        end_rt = by_id[a.end_id]
        exits = _find_exits(consumers, list(end_rt.outflows), a.start_id)

        if not exits:
            warnings.append(
                f"Repeating task {a.tid} ({a.name!r}): no exit transition found "
                f"(the task leads straight to the end or only back to itself) - repetition is not enforced."
            )
            continue
        
        p_in = by_id[a.start_id].inflows[0]   # input place of the task

        L += [
            f"% task '{a.name or a.tid}': repeats every {r} after the end of the last execution, window +-{nw}",
            f"int: rep_after_{b} = {r};",
            f"int: rep_win_{b} = {nw};",
            f"int: rep_inf_{b} = horizon + act_duration[{a.ident}] + rep_after_{b} + 1;",
            "% rep_due = from this moment on the task must be repeated before the process may go on",
            f"% (rep_inf = not executed yet)",
            f"array[Time] of var 0..rep_inf_{b}: rep_due_{b};",
            f"constraint rep_due_{b}[1] = rep_inf_{b};",
            "constraint forall(s in Step)(",
            f"  if fired[s] = {a.start_id} then",
            f"    rep_due_{b}[s + 1] = now[s] + act_duration[{a.ident}] + rep_after_{b} - rep_win_{b}",
            "  else",
            f"    rep_due_{b}[s + 1] = rep_due_{b}[s]",
            "  endif",
            ");",


            "% moment when the last token arrived in the input place of the task",
            f"array[Time] of var 0..horizon: rep_in_since_{b};",
            f"constraint rep_in_since_{b}[1] = 0;",
            "constraint forall(s in Step)(",
            f"  if markings[s + 1, {p_in}] > markings[s, {p_in}] then",
            f"    rep_in_since_{b}[s + 1] = now[s]",
            "  else",
            f"    rep_in_since_{b}[s + 1] = rep_in_since_{b}[s]",
            "  endif",
            ");",
            "% the first execution must start at most rep_win after the arrival (no idle waiting)",
            "constraint forall(s in Step)(",
            f"  (fired[s] = {a.start_id} /\\ rep_due_{b}[s] = rep_inf_{b}) ->",
            f"    now[s] <= rep_in_since_{b}[s] + rep_win_{b}",
            ");",


            "% every start after the first one is a repeat and has to be inside the window",
            "constraint forall(s in Step)(",
            f"  (fired[s] = {a.start_id} /\\ rep_due_{b}[s] < rep_inf_{b}) ->",
            f"    (now[s] >= rep_due_{b}[s] /\\ now[s] <= rep_due_{b}[s] + 2 * rep_win_{b})",
            ");",
            "% true = the process may go on without repeating the task now",
            f"array[Step] of var bool: can_proceed_{b};",
            f"constraint forall(s in Step)(can_proceed_{b}[s] <-> now[s] < rep_due_{b}[s]);",
            f"set of Transition: Exits_{b} = {{ {', '.join(exits)} }};",
            f"constraint forall(s in Step)(fired[s] in Exits_{b} -> can_proceed_{b}[s]);",
            "",
        ]
        block.mapping[a.ident] = {
            "repeat_after": r,
            "window": nw,
            "exit_transitions": exits,
        }
    return block