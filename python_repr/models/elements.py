"""BPMN element models used by the SOR process editor.

Supported element types (from ALLOWED_ELEMENT_TYPES):
  - StartEvent, EndEvent
  - Task (with sor:duration, sor:cost, sor:resourceCompetencies)
  - ExclusiveGateway (XOR), ParallelGateway (AND)
  - IntermediateEvent with TimerEventDefinition (sor:timerValue)
  - DataObject, DataObjectReference (parameter metadata)
  - SequenceFlow (optional sor:sorConditions)
  - DataInputAssociation / DataOutputAssociation
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from .conditions import FlowConditions

@dataclass
class BaseElement:
    """Common fields for every BPMN element"""

    id: str
    name: Optional[str] = None
    documentation: Optional[str] = None

    def __repr__(self) -> str:
        n = f", name={self.name!r}" if self.name else ""
        return f"{self.__class__.__name__}(id={self.id!r}{n})"



# Events
@dataclass
class StartEvent(BaseElement):
    outgoing: List[str] = field(default_factory=list)  # sequence flow ids


@dataclass
class EndEvent(BaseElement):
    incoming: List[str] = field(default_factory=list)


@dataclass
class IntermediateTimerEvent(BaseElement):
    """Intermediate catch event with timer (the only type supported by the editor)"""

    timer_value: int = 0  # time units, from sor:timerValue
    time_duration: Optional[str] = None  # e.g. "PT10M" from bpmn:timeDuration
    incoming: List[str] = field(default_factory=list)
    outgoing: List[str] = field(default_factory=list)



# Tasks
@dataclass
class Task(BaseElement):
    """Task with SOR extensions: duration, cost, resourceCompetencies"""

    duration: Optional[int] = None
    cost: Optional[int] = None

    # competence - required count, {"nurse": 1, "doctor": 0}
    resource_competencies: Dict[str, int] = field(default_factory=dict)
    incoming: List[str] = field(default_factory=list)
    outgoing: List[str] = field(default_factory=list)

    # ids of data associations attached to this task
    data_input_associations: List[str] = field(default_factory=list)
    data_output_associations: List[str] = field(default_factory=list)

    # repeating task
    repeats: bool = False
    repeat_after: Optional[int] = None   # time units, >= 1
    time_window: Optional[int] = None    # percent of repeat_after, 1..100

    @property
    def numerical_time_window(self) -> int:
        """time_window percent of repeat_after in time units (rounded down)"""
        if not self.repeats or not self.repeat_after or not self.time_window:
            return 0
        return (self.repeat_after * self.time_window) // 100


    def required_competencies(self) -> Dict[str, int]:
        """Only competencies with count > 0"""
        return {k: v for k, v in self.resource_competencies.items() if v > 0}



# Gateways
@dataclass
class ExclusiveGateway(BaseElement):
    """XOR gateway"""
    incoming: List[str] = field(default_factory=list)
    outgoing: List[str] = field(default_factory=list)


@dataclass
class ParallelGateway(BaseElement):
    """AND gateway"""
    incoming: List[str] = field(default_factory=list)
    outgoing: List[str] = field(default_factory=list)


# Data
@dataclass
class DataObject(BaseElement):
    """bpmn:dataObject (usually just an id reference target)"""
    pass


@dataclass
class DataObjectReference(BaseElement):
    """Data object reference"""
    data_object_ref: Optional[str] = None
    sets_parameter: bool = False
    known_mode: Optional[str] = None  # only range / range and value
    parameter_name: Optional[str] = None
    parameter_value: Optional[str] = None

    # list of possible values, comma separated
    parameter_range: List[str] = field(default_factory=list)


# Flows & associations
@dataclass
class SequenceFlow(BaseElement):
    source_ref: str = ""
    target_ref: str = ""
    conditions: Optional[FlowConditions] = None

    def has_condition(self) -> bool:
        return self.conditions is not None and not self.conditions.is_empty()

@dataclass
class DataAssociation(BaseElement):
    """Data input or output association"""
    association_type: str = "output"
    source_ref: Optional[str] = None  # for input: data object; for output: usually implicit
    target_ref: Optional[str] = None  # for output: data object ref id
    
    # parent element id (task that owns this association)
    parent_id: Optional[str] = None

