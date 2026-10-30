"""
Provides the new deterministic names for places and transitions.
The builder works with descriptive temporary ids like "P[Flow_0s72nrd]".
canonicalize function renames everything to:
    src, snk, p_1, p_2, ...      places     (numbered in BFS order from src)
    t_<slug of task name>        visible transitions
    tau_1, tau_2, ...            silent transitions
"""

from __future__ import annotations

import re
import unicodedata
from collections import deque
from dataclasses import replace
from typing import Dict, List, Optional, Tuple
from .model import PetriNet, Place

# we need ASCII identifiers
_TRANSLIT = str.maketrans({"ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D"})


def slug(text: Optional[str]) -> str:
    """
    A lower-case identifier fragment
    """
    if not text:
        return ""
    
    text = text.translate(_TRANSLIT)
    # remove accents, replace non-alphanumerics with underscores, lowercase, remove trailing underscores
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9]+", "_", ascii_text).strip("_").lower()


def _place_sort_key(pid: str) -> Tuple[int, int]:
    """ Sort key for places: source first, sink last, numbered places in between """
    if pid == "src":
        return (0, 0)
    
    if pid == "snk":
        return (2, 0)
    
    return (1, int(pid.split("_")[1])) # we'll have (0,0), (1,1), (1,2), ..., (2,0)
                                       # for         src,   p_1,   p_2,  ...,  snk


def canonicalize(net: PetriNet) -> Tuple[PetriNet, Dict[str, str], Dict[str, str]]:
    """
    Changes the ids of places and transitions to a canonical form.
    Returns (renamed net, old->new place ids, old->new transition ids)
    """

    # for each place, determine which transitions consume from it
    consumers: Dict[str, List[str]] = {p: [] for p in net.places}
    for tid, t in net.transitions.items():
        for p in t.inflows:
            consumers[p].append(tid)

    # preparing the empty maps and counters
    place_map: Dict[str, str] = {net.source: net.source, net.sink: net.sink}
    trans_map: Dict[str, str] = {}
    used_names = set()
    counters = {"p": 0, "tau": 0}

    # if not yet renamed, assign a "next" name
    def map_place(old: str) -> None:
        if old not in place_map:
            counters["p"] += 1
            place_map[old] = f"p_{counters['p']}"

    def map_transition(tid: str) -> None:
        t = net.transitions[tid]
        if t.is_silent:
            counters["tau"] += 1
            new = f"tau_{counters['tau']}"
        else: # use the slug of the task name, or bpmn id, or t_x
            base = "t_" + (slug(t.name) or slug(t.bpmn_ref) or "x")
            new, k = base, 2
            while new in used_names:
                new = f"{base}_{k}"
                k += 1
        used_names.add(new)
        trans_map[tid] = new



    # BFS from the source place, for the numbering to follow the flow of the process
    queue = deque([net.source])
    visited = {net.source}
    while queue:
        p = queue.popleft()
        for tid in consumers.get(p, []):
            if tid in trans_map:
                continue

            map_transition(tid)
            for q in net.transitions[tid].outflows:
                map_place(q)

                if q not in visited:
                    visited.add(q)
                    queue.append(q)


    # anything unreachable (a modelling error) still gets a name
    for p in net.places:
        map_place(p)
    
    for tid in net.transitions:
        if tid not in trans_map:
            map_transition(tid)


    new_net = PetriNet(source=net.source, sink=net.sink)
    # add places in the correct order (src, p_1, p_2, ..., snk)
    for old, new in sorted(place_map.items(), key=lambda kv: _place_sort_key(kv[1])):
        new_net.add_place(Place(id=new, origin=net.places[old].origin))

    # add transitions with renamed inflows/outflows
    for old, new in trans_map.items():
        t = net.transitions[old]
        new_net.add_transition(
            replace(
                t,
                id=new,
                inflows=[place_map[p] for p in t.inflows],
                outflows=[place_map[p] for p in t.outflows],
            )
        )
    
    return new_net, place_map, trans_map
