"""
Plain place/transition net is used as the formal control-flow layer.
Everything else (durations, costs, competencies, guards)
is stored as plain metadata on transitions, and it doesn't become a token or a place.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional
from models.conditions import FlowConditions

SOURCE = "src"
SINK = "snk"


class TransitionKind(str, Enum):
    TASK = "task"
    TIMER = "timer"
    SILENT = "silent"


class Role(str, Enum):
    """
    A role shows which BPMN construct a transition comes from.
    This is used for traceability, and for the generator to know how to handle the transition later.
    The role is not part of the net structure, it's just metadata.
    """

    TASK = "task"
    TIMER = "timer"
    START = "start"
    END = "end"
    XOR_SPLIT = "xor_split"  # one transition per outgoing branch (carries the guard)
    XOR_MERGE = "xor_merge"  # one transition per incoming branch
    AND = "and" # one transition for all branches (no guard, no default)
    IMPLICIT_MERGE = "implicit_merge"  # several flows entering a task/timer


@dataclass
class Place:
    id: str
    origin: str = ""  # which bpmn flow/element it comes from


@dataclass
class Transition:
    id: str
    kind: TransitionKind
    role: Role
    # input/output places by id
    inflows: List[str] = field(default_factory=list)
    outflows: List[str] = field(default_factory=list)

    bpmn_ref: Optional[str] = None  # id of the bpmn element
    flow_ref: Optional[str] = None  # id of the sequence flow (XOR branches, merges)
    name: Optional[str] = None

    # metadata (isn't part of the net structure)
    duration: Optional[int] = None
    cost: Optional[int] = None
    resource_competencies: Dict[str, int] = field(default_factory=dict)
    guard: Optional[FlowConditions] = None
    is_default_branch: bool = False
    repeat_after: Optional[int] = None
    repeat_window: Optional[int] = None


    # right after construction, it is ensured that
    # the inflows and outflows are unique and ordered (set behaviour, but with deterministic order)
    def __post_init__(self) -> None:
        self.inflows = list(dict.fromkeys(self.inflows))
        self.outflows = list(dict.fromkeys(self.outflows))

    @property
    def is_silent(self) -> bool:
        return self.kind is TransitionKind.SILENT



@dataclass
class PetriNet:
    places: Dict[str, Place] = field(default_factory=dict)
    transitions: Dict[str, Transition] = field(default_factory=dict)
    source: str = SOURCE
    sink: str = SINK

    # construction
    def add_place(self, place: Place) -> Place:
        if place.id in self.places:
            raise ValueError(f"Duplicate place id {place.id!r}")
        self.places[place.id] = place
        return place


    def add_transition(self, transition: Transition) -> Transition:
        if transition.id in self.transitions:
            raise ValueError(f"Duplicate transition id {transition.id!r}")
        
        for p in (*transition.inflows, *transition.outflows):
            if p not in self.places:
                raise ValueError(f"Transition {transition.id!r} references unknown place {p!r}")

        self.transitions[transition.id] = transition
        return transition
    

    # Structure queries
    def producers(self, place_id: str) -> List[str]:
        """ Transitions that put a token into the place """
        return [tid for tid, t in self.transitions.items() if place_id in t.outflows]

    def consumers(self, place_id: str) -> List[str]:
        """ Transitions that take a token from the place """
        return [tid for tid, t in self.transitions.items() if place_id in t.inflows]

    def visible_transitions(self) -> List[str]:
        return [tid for tid, t in self.transitions.items() if not t.is_silent]

    def silent_transitions(self) -> List[str]:
        return [tid for tid, t in self.transitions.items() if t.is_silent]


    # Semantics
    def initial_marking(self) -> Dict[str, int]:
        return {self.source: 1}

    def final_marking(self) -> Dict[str, int]:
        return {self.sink: 1}

    def token_flow(self, transition_id: str) -> Dict[str, int]:
        """
        Rule for the token flow of a transition:
        -1 for places that are only inputs, +1 for places that are only outputs.
        """
        t = self.transitions[transition_id]
        ins, outs = set(t.inflows), set(t.outflows)
        flow: Dict[str, int] = {}

        for p in ins - outs:
            flow[p] = -1

        for p in outs - ins:
            flow[p] = 1

        return flow



    def summary(self) -> str:
        visible = len(self.visible_transitions())
        silent = len(self.silent_transitions())
        return (
            f"PetriNet: {len(self.places)} places, "
            f"{len(self.transitions)} transitions "
            f"({visible} visible, {silent} silent)"
        )
