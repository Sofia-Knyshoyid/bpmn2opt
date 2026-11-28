"""
Transforming ProcessModel to a WF-net.

Rules follow Dijkman et al., Information and Software Technology 50 (2008), Fig. 3:
every sequence flow is a place, every node is a module of transitions.
    Start        src -> ts -> P(s,y)
    End          P(x,e) -> te -> snk
    Task/Timer   P(x,T) -> T -> P(T,y)           (one transition per node)
    AND          one transition, all in-places -> all out-places
    XOR split    one place, one transition per outgoing branch (guard on it)
    XOR merge    one transition per incoming branch, shared out-place

Additions:
  - BPMN semantics of implicit gateways:
    a task/timer with several incoming flows is an implicit XOR-merge,
    with several outgoing flows an AND-split.

  - Reductions (behaviour preserving):
      - start/end places are merged with src/snk (no ts/te) unless
        BuildOptions.explicit_start_end is set;
      - AND join + fork are fused into one transition;
      - the implicit fork of a task is fused into the task transition.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List
from models.elements import SequenceFlow
from models.process import ProcessModel
from .model import SINK, SOURCE, PetriNet, Place, Role, Transition, TransitionKind
from .naming import canonicalize
from .parameters import extract_parameters, guard_parameters
from .result import PetriModel


class BuildError(ValueError):
    """The ProcessModel cannot be turned into a WF-net"""


@dataclass(frozen=True)
class BuildOptions:
    # True = like in Dijkman: explicit silent ts (src -> flow) and te (flow -> snk)
    explicit_start_end: bool = False


def build_wf_net(model: ProcessModel, options: BuildOptions | None = None) -> PetriModel:
    return _Builder(model, options or BuildOptions()).run()


class _Builder:
    def __init__(self, model: ProcessModel, options: BuildOptions) -> None:
        self.model = model
        self.options = options
        self.warnings: List[str] = []

        self.transitions: Dict[str, Transition] = {}
        self.place_origin: Dict[str, str] = {}
        self.flow_place_id: Dict[str, str] = {}

        self.node_kind: Dict[str, str] = {}
        self.incoming: Dict[str, List[SequenceFlow]] = {}
        self.outgoing: Dict[str, List[SequenceFlow]] = {}

        self.start_id = ""
        self.start_reduced = False

    # Run
    def run(self) -> PetriModel:
        self._index_nodes()
        self._validate()
        self._check_flow_conditions()
        self._check_resources()

        self._build_start()
        for task in self.model.tasks.values():
            self._build_activity(task, TransitionKind.TASK)
        for timer in self.model.timer_events.values():
            self._build_activity(timer, TransitionKind.TIMER)
        for gw in self.model.exclusive_gateways.values():
            self._build_xor(gw)
        for gw in self.model.parallel_gateways.values():
            self._build_and(gw)
        for end in self.model.end_events.values():
            self._build_end(end)

        for flow in self.model.sequence_flows.values():
            self._flow_place(flow)  # make sure every flow has a place

        raw = PetriNet()
        raw.add_place(Place(SOURCE, f"source place (start event {self.start_id})"))
        raw.add_place(Place(SINK, "sink place (end event(s))"))
        for pid, origin in self.place_origin.items():
            if pid not in raw.places:
                raw.add_place(Place(pid, origin))
        for t in self.transitions.values():
            raw.add_transition(t)

        net, place_map, _ = canonicalize(raw)

        flow_to_place = {fid: place_map[pid] for fid, pid in self.flow_place_id.items()}
        element_to_transitions: Dict[str, List[str]] = {}
        for tid, t in net.transitions.items():
            if t.bpmn_ref:
                element_to_transitions.setdefault(t.bpmn_ref, []).append(tid)

        params = extract_parameters(self.model, self.warnings)
        for tid, t in net.transitions.items():
            for name in sorted(guard_parameters(t.guard)):
                if name not in params:
                    self.warnings.append(
                        f"Guard of flow {t.flow_ref} ({tid}): parameter {name!r} "
                        f"is not defined by any data object."
                    )

        return PetriModel(
            process_id=self.model.id,
            net=net,
            parameters=params,
            resources=self.model.resources,
            flow_to_place=flow_to_place,
            element_to_transitions=element_to_transitions,
            warnings=self.warnings,
        )


    # Preparation
    def _index_nodes(self) -> None:
        m = self.model
        groups = (
            (m.start_events, "start"),
            (m.end_events, "end"),
            (m.tasks, "task"),
            (m.timer_events, "timer"),
            (m.exclusive_gateways, "xor"),
            (m.parallel_gateways, "and"),
        )

        for elements, kind in groups:
            for nid in elements:
                self.node_kind[nid] = kind
                self.incoming[nid] = []
                self.outgoing[nid] = []

        for f in m.sequence_flows.values():
            for ref, label in ((f.source_ref, "source"), (f.target_ref, "target")):
                if ref not in self.node_kind:
                    raise BuildError(f"Sequence flow {f.id}: unknown {label} element {ref!r}.")
            self.outgoing[f.source_ref].append(f)
            self.incoming[f.target_ref].append(f)

    def _validate(self) -> None:
        m = self.model
        if len(m.start_events) != 1:
            raise BuildError(f"Exactly 1 start event required, found {len(m.start_events)}.")
        if not m.end_events:
            raise BuildError("At least 1 end event required.")
        if len(m.end_events) > 1:
            self.warnings.append(
                f"{len(m.end_events)} end events: all are merged into the single sink place."
            )

        self.start_id = next(iter(m.start_events))
        if self.incoming[self.start_id]:
            raise BuildError("The start event must not have incoming flows.")
        start_out = self.outgoing[self.start_id]
        if not start_out:
            raise BuildError("The start event has no outgoing flow.")
        for end_id in m.end_events:
            if self.outgoing[end_id]:
                raise BuildError(f"End event {end_id} must not have outgoing flows.")

        # start place can be merged with src only if the start has exactly one flow
        # and that flow does not go straight to an end event
        self.start_reduced = (
            not self.options.explicit_start_end
            and len(start_out) == 1
            and self.node_kind[start_out[0].target_ref] != "end"
        )

    def _check_flow_conditions(self) -> None:
        for f in self.model.sequence_flows.values():
            if not f.has_condition():
                continue
            leaves_opening_xor = (
                self.node_kind[f.source_ref] == "xor" and len(self.outgoing[f.source_ref]) >= 2
            )
            if not leaves_opening_xor:
                self.warnings.append(
                    f"Flow {f.id}: has a condition but does not leave an opening XOR "
                    f"- the condition is ignored."
                )

    def _check_resources(self) -> None:
        if self.model.resources is None:
            self.warnings.append("No resources loaded.")
            return
        known = set(self.model.resources.all_competencies())
        for task in self.model.tasks.values():
            for comp in task.required_competencies():
                if comp not in known:
                    self.warnings.append(
                        f"Task {task.id} ({task.name!r}) requires competency {comp!r} "
                        f"which no worker has."
                    )



    # Helpers
    def _new_place(self, pid: str, origin: str) -> str:
        self.place_origin.setdefault(pid, origin)
        return pid

    def _flow_place(self, f: SequenceFlow) -> str:
        """Dijkman: every sequence flow is a place."""
        pid = self.flow_place_id.get(f.id)
        if pid is None:
            if self.node_kind[f.target_ref] == "end" and not self.options.explicit_start_end:
                pid = SINK
            elif self.start_reduced and f.source_ref == self.start_id:
                pid = SOURCE
            else:
                pid = f"P[{f.id}]"
            self.flow_place_id[f.id] = pid
            self.place_origin.setdefault(pid, f"flow {f.id} ({f.source_ref} -> {f.target_ref})")
        return pid

    def _add(self, t: Transition) -> None:
        if t.id in self.transitions:
            raise BuildError(f"Internal error: duplicate transition {t.id}.")
        for p in (*t.inflows, *t.outflows):
            self.place_origin.setdefault(p, "")
        self.transitions[t.id] = t


    # Modules
    def _build_start(self) -> None:
        if self.start_reduced:
            return  # P(s,y) is merged with src
        start = self.model.start_events[self.start_id]
        self._add(
            Transition(
                id=f"T[{start.id}]",
                kind=TransitionKind.SILENT,
                role=Role.START,
                inflows=[SOURCE],
                outflows=[self._flow_place(f) for f in self.outgoing[start.id]],
                bpmn_ref=start.id,
                name=start.name,
            )
        )

    def _build_end(self, end) -> None:
        if not self.options.explicit_start_end:
            return  # incoming flow places are merged with snk
        for f in self.incoming[end.id]:
            self._add(
                Transition(
                    id=f"T[{end.id}<-{f.id}]",
                    kind=TransitionKind.SILENT,
                    role=Role.END,
                    inflows=[self._flow_place(f)],
                    outflows=[SINK],
                    bpmn_ref=end.id,
                    flow_ref=f.id,
                    name=end.name,
                )
            )

    def _build_activity(self, el, kind: TransitionKind) -> None:
        """
        Task / intermediate timer event:
        P(x,T) -> T -> P(T,y)
        """
        ins, outs = self.incoming[el.id], self.outgoing[el.id]
        if not ins:
            self.warnings.append(f"{el.id}: no incoming flow (unreachable).")
        if not outs:
            self.warnings.append(f"{el.id}: no outgoing flow (dead end).")

        if len(ins) == 1:
            p_in = self._flow_place(ins[0])
        else:
            # several incoming flows = implicit XOR merge
            p_in = self._new_place(f"P[in:{el.id}]", f"input of {el.id} (implicit XOR merge)")
            for f in ins:
                self._add(
                    Transition(
                        id=f"T[{el.id}<-{f.id}]",
                        kind=TransitionKind.SILENT,
                        role=Role.IMPLICIT_MERGE,
                        inflows=[self._flow_place(f)],
                        outflows=[p_in],
                        bpmn_ref=el.id,
                        flow_ref=f.id,
                    )
                )

        # several outgoing flows = implicit AND split, fused into this transition
        outflows = [self._flow_place(f) for f in outs]

        if kind is TransitionKind.TASK:
            if el.duration is None:
                self.warnings.append(f"Task {el.id} ({el.name!r}) has no duration.")
            if el.cost is None:
                self.warnings.append(f"Task {el.id} ({el.name!r}) has no cost.")
            if not el.required_competencies():
                self.warnings.append(
                    f"Task {el.id} ({el.name!r}) requires no resource competency."
                )
            
            t = Transition(
                id=f"T[{el.id}]",
                kind=TransitionKind.TASK,
                role=Role.TASK,
                inflows=[p_in],
                outflows=outflows,
                bpmn_ref=el.id,
                name=el.name,
                duration=el.duration,
                cost=el.cost,
                resource_competencies=el.required_competencies(),
                repeat_after=el.repeat_after if el.repeats else None,
                repeat_window=el.numerical_time_window if el.repeats else None,
            )

        else:
            t = Transition(
                id=f"T[{el.id}]",
                kind=TransitionKind.TIMER,
                role=Role.TIMER,
                inflows=[p_in],
                outflows=outflows,
                bpmn_ref=el.id,
                name=el.name,
                duration=el.timer_value,
                cost=0,
            )
        self._add(t)

    def _build_xor(self, gw) -> None:
        ins, outs = self.incoming[gw.id], self.outgoing[gw.id]
        if not ins:
            self.warnings.append(f"XOR {gw.id}: no incoming flow (unreachable).")
        if not outs:
            self.warnings.append(f"XOR {gw.id}: no outgoing flow (dead end).")

        if len(outs) >= 2:
            # opening XOR (decision): one place, one transition per branch
            if len(ins) == 1:
                decision = self._flow_place(ins[0])
            else:  # mixed XOR: merge first, then decide
                decision = self._new_place(f"P[xor:{gw.id}]", f"decision place of XOR {gw.id}")
                self._xor_merges(gw, ins, decision)
            self._xor_splits(gw, outs, decision)
        else:
            # closing XOR (merge) or pass-through
            if len(outs) == 1:
                target = self._flow_place(outs[0])
            else:
                target = self._new_place(f"P[xor:{gw.id}]", f"dead-end place of XOR {gw.id}")
            self._xor_merges(gw, ins, target)

    def _xor_merges(self, gw, ins: List[SequenceFlow], target: str) -> None:
        for f in ins:
            self._add(
                Transition(
                    id=f"T[{gw.id}<-{f.id}]",
                    kind=TransitionKind.SILENT,
                    role=Role.XOR_MERGE,
                    inflows=[self._flow_place(f)],
                    outflows=[target],
                    bpmn_ref=gw.id,
                    flow_ref=f.id,
                    name=gw.name,
                )
            )

    def _xor_splits(self, gw, outs: List[SequenceFlow], decision: str) -> None:
        default_branches = 0
        for f in outs:
            guard = f.conditions if f.has_condition() else None
            if guard is None:
                default_branches += 1
            self._add(
                Transition(
                    id=f"T[{gw.id}->{f.id}]",
                    kind=TransitionKind.SILENT,
                    role=Role.XOR_SPLIT,
                    inflows=[decision],
                    outflows=[self._flow_place(f)],
                    bpmn_ref=gw.id,
                    flow_ref=f.id,
                    name=f.name,
                    guard=guard,
                    is_default_branch=guard is None,
                )
            )
        if default_branches != 1:
            self.warnings.append(
                f"XOR {gw.id}: expected exactly one branch without condition (default), "
                f"found {default_branches}."
            )

    def _build_and(self, gw) -> None:
        """
        Fork and join fused:
        all in-places -> one transition -> all out-places
        """
        ins, outs = self.incoming[gw.id], self.outgoing[gw.id]
        if not ins:
            self.warnings.append(f"AND {gw.id}: no incoming flow (unreachable).")
        if not outs:
            self.warnings.append(f"AND {gw.id}: no outgoing flow (dead end).")
        self._add(
            Transition(
                id=f"T[{gw.id}]",
                kind=TransitionKind.SILENT,
                role=Role.AND,
                inflows=[self._flow_place(f) for f in ins],
                outflows=[self._flow_place(f) for f in outs],
                bpmn_ref=gw.id,
                name=gw.name,
            )
        )

