"""
The net and the metadata around it
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional
from models.resources import Resources
from .model import PetriNet
from .parameters import ParameterSpec


@dataclass
class PetriModel:
    process_id: str
    net: PetriNet
    parameters: Dict[str, ParameterSpec] = field(default_factory=dict)
    resources: Optional[Resources] = None
    flow_to_place: Dict[str, str] = field(default_factory=dict)  # BPMN flow id -> place id
    element_to_transitions: Dict[str, List[str]] = field(default_factory=dict)  # BPMN id -> transition ids
    warnings: List[str] = field(default_factory=list)

    def transitions_of(self, bpmn_id: str) -> List[str]:
        return list(self.element_to_transitions.get(bpmn_id, []))

    def writer_transitions(self, parameter: str) -> List[str]:
        """ Transitions that write the parameter """
        spec = self.parameters.get(parameter)
        if spec is None:
            return []
        
        out: List[str] = []
        for task_id in spec.writers:
            out.extend(self.transitions_of(task_id))

        return out


    def guarded_transitions(self) -> List[str]:
        """ Transitions that have a guard """
        return [tid for tid, t in self.net.transitions.items() if t.guard is not None]


    def summary(self) -> str:
        lines = [
            f"PetriModel process={self.process_id!r}",
            f"  {self.net.summary()}",
            f"  parameters: {sorted(self.parameters)}",
            f"  guarded transitions: {len(self.guarded_transitions())}",
            f"  workers: {len(self.resources) if self.resources else 0}",
            f"  warnings: {len(self.warnings)}",
        ]
        return "\n".join(lines)