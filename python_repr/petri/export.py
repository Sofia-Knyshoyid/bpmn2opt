"""
The helpers:
- Graphviz DOT,
- JSON,
- readable guards
"""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any, Dict, Optional
from models.conditions import ConditionGroup, FlowConditions, SetCondition
from .model import PetriNet
from .result import PetriModel


def _atom_text(c) -> str:
    """ Takes one atom condition and makes it a str """
    if isinstance(c, SetCondition):
        return f"{c.param} {c.mode} {{{', '.join(c.values_list())}}}"
    return f"{c.param} {c.op} {c.value}"


def guard_to_text(g: Optional[FlowConditions]) -> str:
    """
    Provides a readable form,
    e.g. "(color = WHITE AND color in {WHITE}) OR color = RED"
    """
    if g is None or g.is_empty():
        return ""
    
    parts = []
    for item in g.items:
        if isinstance(item, ConditionGroup):
            # if it is a group, gather all parts
            parts.append("(" + f" {item.op} ".join(_atom_text(c) for c in item.conditions) + ")")
        else:
            parts.append(_atom_text(item))

    # join using the main operator and/or
    return f" {g.main_op} ".join(parts)


def _esc(s: str) -> str:
    """ Escaping for Graphviz """
    return s.replace("\\", "\\\\").replace('"', '\\"')


def to_dot(net: PetriNet) -> str:
    """
    Transforms the net to the input for transformation to graphical representation.
    Graphviz source: dot -Tpng net.dot -o net.png
    """
    # left to right, font
    lines = ["digraph WFNet {", "  rankdir=LR;", '  node [fontname="Helvetica"];']

    for pid in net.places: # src and snk are blue
        extra = ', peripheries=2, style=filled, fillcolor="#e8f0fe"' if pid in (net.source, net.sink) else ""
        lines.append(f'  "{_esc(pid)}" [shape=circle, label="{_esc(pid)}"{extra}];')

    # transitions
    for tid, t in net.transitions.items():
        label = tid
        if not t.is_silent and t.name:
            label += f"\\n{_esc(t.name)}"

        if t.guard is not None:
            label += f"\\n[{_esc(guard_to_text(t.guard))}]"

        style = 'style=filled, fillcolor="#dddddd"' if t.is_silent else 'style=filled, fillcolor="#fff3bf"'
        lines.append(f'  "{_esc(tid)}" [shape=box, {style}, label="{label}"];')

        # arrows
        for p in t.inflows:
            lines.append(f'  "{_esc(p)}" -> "{_esc(tid)}";')
        for p in t.outflows:
            lines.append(f'  "{_esc(tid)}" -> "{_esc(p)}";')
    
    lines.append("}")
    return "\n".join(lines)


def to_dict(model: PetriModel) -> Dict[str, Any]:
    """
    Petri net to disctionary transformation
    """
    net = model.net
    return {
        "process_id": model.process_id,
        "source": net.source,
        "sink": net.sink,
        "places": [{"id": p.id, "origin": p.origin} for p in net.places.values()],

        "transitions": [
            {
                "id": t.id,
                "kind": t.kind.value,
                "role": t.role.value,
                "inflows": list(t.inflows),
                "outflows": list(t.outflows),
                "bpmn_ref": t.bpmn_ref,
                "flow_ref": t.flow_ref,
                "name": t.name,
                "duration": t.duration,
                "cost": t.cost,
                "resource_competencies": dict(t.resource_competencies),
                "guard": guard_to_text(t.guard) or None,
                "guard_raw": asdict(t.guard) if t.guard is not None else None,
                "is_default_branch": t.is_default_branch,
            }
            for t in net.transitions.values()
        ],

        "parameters": {name: asdict(spec) for name, spec in model.parameters.items()},
        "workers": [asdict(w) for w in model.resources.workers] if model.resources else [],
        "flow_to_place": dict(model.flow_to_place),
        "element_to_transitions": {k: list(v) for k, v in model.element_to_transitions.items()},
        "warnings": list(model.warnings),
    }


def to_json(model: PetriModel, indent: int = 2) -> str:
    """ Transformation to JSON """
    return json.dumps(to_dict(model), indent=indent, ensure_ascii=False)
