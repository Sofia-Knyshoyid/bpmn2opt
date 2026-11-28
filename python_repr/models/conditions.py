"""Condition models for sequence-flow sor:sorConditions (JSON).

Structure produced by the editor's ConditionsProps:

{
  "mainOp": "OR" | "AND",
  "items": [
    { "type": "relational", "param": "...", "op": "=", "value": "..." },
    { "type": "set", "param": "...", "mode": "in"|"not in", "values": "el1 el2" },
    { "type": "group", "op": "AND"|"OR", "conditions": [ atomic ... ] }
  ]
}

Maximal nesting depth is 2:
FlowConditions -> ConditionGroup -> AtomicCondition
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Union


# Allowed relational operators (from conditions editor dropdown)
REL_OPS = ("=", "!=", "<", "<=", ">", ">=")
NUMERIC_OPS = ("<", "<=", ">", ">=")


@dataclass
class RelationalCondition:
    """Atomic relational condition: param op value"""

    param: str = ""
    op: str = "=" # one of REL_OPS
    value: str = ""

    @property
    def type(self) -> str:
        return "relational"

    def is_numeric(self) -> bool:
        return self.op in NUMERIC_OPS

    def __repr__(self) -> str:
        return f"RelationalCondition({self.param!r} {self.op} {self.value!r})"


@dataclass
class SetCondition:
    """Atomic set membership condition: param in / not in {values}"""

    param: str = ""
    mode: str = "in" # in / not in
    values: str = ""  # space-separated, as stored in the editor

    @property
    def type(self) -> str:
        return "set"

    def values_list(self) -> List[str]:
        return [v for v in self.values.split() if v]

    def __repr__(self) -> str:
        return f"SetCondition({self.param!r} {self.mode} {self.values_list()!r})"


AtomicCondition = Union[RelationalCondition, SetCondition]




@dataclass
class ConditionGroup:
    """Group of atomic conditions combined with AND or OR"""

    op: str = "AND"  # and / or
    conditions: List[AtomicCondition] = field(default_factory=list)

    @property
    def type(self) -> str:
        return "group"

    def __repr__(self) -> str:
        return f"ConditionGroup(op={self.op!r}, conditions={self.conditions!r})"


ConditionItem = Union[RelationalCondition, SetCondition, ConditionGroup]



@dataclass
class FlowConditions:
    """Top-level conditions object stored on a SequenceFlow (sor:sorConditions)"""

    main_op: str = "OR"  # or / and
    items: List[ConditionItem] = field(default_factory=list)

    def is_empty(self) -> bool:
        return len(self.items) == 0

    def __repr__(self) -> str:
        return f"FlowConditions(mainOp={self.main_op!r}, items={self.items!r})"

