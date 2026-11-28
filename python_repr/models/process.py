"""
Top-level process model holding all parsed BPMN elements and resources
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, Optional

from .resources import Resources
from .elements import (
    StartEvent,
    EndEvent,
    Task,
    ExclusiveGateway,
    ParallelGateway,
    IntermediateTimerEvent,
    DataObject,
    DataObjectReference,
    SequenceFlow,
    DataAssociation,
    BaseElement,
)


@dataclass
class ProcessModel:
    """Complete representation of one BPMN process and resources"""

    id: str = "Process_1"
    is_executable: bool = False
    name: Optional[str] = None

    # element collections keyed by id
    start_events: Dict[str, StartEvent] = field(default_factory=dict)
    end_events: Dict[str, EndEvent] = field(default_factory=dict)
    tasks: Dict[str, Task] = field(default_factory=dict)
    exclusive_gateways: Dict[str, ExclusiveGateway] = field(default_factory=dict)
    parallel_gateways: Dict[str, ParallelGateway] = field(default_factory=dict)
    timer_events: Dict[str, IntermediateTimerEvent] = field(default_factory=dict)
    data_objects: Dict[str, DataObject] = field(default_factory=dict)
    data_object_refs: Dict[str, DataObjectReference] = field(default_factory=dict)
    sequence_flows: Dict[str, SequenceFlow] = field(default_factory=dict)
    data_associations: Dict[str, DataAssociation] = field(default_factory=dict)

    resources: Optional[Resources] = None # loaded from resources json
    definitions_id: Optional[str] = None # from bpmn:definitions/@id


    # helpers
    def all_elements(self) -> Dict[str, BaseElement]:
        """
        Flat map id -> element for every known element type.
        Useful for looking up elements by id without knowing their type
        """
        out: Dict[str, BaseElement] = {}
        for d in (
            self.start_events,
            self.end_events,
            self.tasks,
            self.exclusive_gateways,
            self.parallel_gateways,
            self.timer_events,
            self.data_objects,
            self.data_object_refs,
            self.sequence_flows,
            self.data_associations,
        ):
            out.update(d)
        return out

    def get(self, element_id: str) -> Optional[BaseElement]:
        return self.all_elements().get(element_id)

    def summary(self) -> str:
        lines = [
            f"ProcessModel id={self.id!r}",
            f"  start_events:          {len(self.start_events)}",
            f"  end_events:            {len(self.end_events)}",
            f"  tasks:                 {len(self.tasks)}",
            f"  exclusive_gateways:    {len(self.exclusive_gateways)}",
            f"  parallel_gateways:     {len(self.parallel_gateways)}",
            f"  timer_events:          {len(self.timer_events)}",
            f"  data_objects:          {len(self.data_objects)}",
            f"  data_object_refs:      {len(self.data_object_refs)}",
            f"  sequence_flows:        {len(self.sequence_flows)}",
            f"  data_associations:     {len(self.data_associations)}",
        ]
        if self.resources is not None:
            lines.append(f"  resources (workers):   {len(self.resources)}")
            lines.append(f"  competencies:          {self.resources.all_competencies()}")
        else:
            lines.append("  resources:             (none)")
        return "\n".join(lines)

    def __repr__(self) -> str:
        return self.summary()

