"""
Process parameters (from data objects),
they are kept outside the Petri net
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from models.conditions import ConditionGroup, FlowConditions
from models.process import ProcessModel


@dataclass
class ParameterSpec:
    """
    One process parameter (e.g. color)
    The parameter is defined by one or more data object references.
    """

    name: str
    known_mode: Optional[str] = None  # "onlyRange"/"valueAndRange"
    value: Optional[str] = None
    range: List[str] = field(default_factory=list)
    data_object_refs: List[str] = field(default_factory=list)

    # BPMN task ids writing/reading it
    writers: List[str] = field(default_factory=list)  
    readers: List[str] = field(default_factory=list)



def extract_parameters(model: ProcessModel, warnings: List[str]) -> Dict[str, ParameterSpec]:
    """
    Extracting process parameters from the BPMN model's data objects.
    Returns a dict: parameter name -> ParameterSpec
    """
    params: Dict[str, ParameterSpec] = {}
    ref_to_param: Dict[str, str] = {} # data object id -> parameter name

    for ref in model.data_object_refs.values():
        if not ref.sets_parameter: # only data objects that set a parameter
            continue

        name = (ref.parameter_name or "").strip()
        if not name:
            warnings.append(
                f"Data object {ref.id}: sets a parameter but has no parameter name (ignored)."
            )
            continue

        spec = params.get(name)
        # if the parameter is new, create a new ParameterSpec
        if spec is None:
            spec = ParameterSpec(
                name=name,
                known_mode=ref.known_mode,
                value=ref.parameter_value,
                range=list(ref.parameter_range),
            )
            params[name] = spec
        else:  # several references to the same parameter: merge ranges
            for v in ref.parameter_range: # add new values to the range
                if v not in spec.range:
                    spec.range.append(v)

            if spec.value is None and ref.parameter_value: # if the parameter has no value yet,
                                                           # take the first one
                spec.value = ref.parameter_value
    
        # remembering that this data object reference sets this parameter
        spec.data_object_refs.append(ref.id)
        ref_to_param[ref.id] = name

    # who writes and who reads each parameter (from data associations)
    for assoc in model.data_associations.values():
        if not assoc.parent_id: # not a task/timer, ignore
            continue

        if assoc.association_type == "output":
            name = ref_to_param.get(assoc.target_ref or "")
            bucket = params[name].writers if name else None

        else:
            name = ref_to_param.get(assoc.source_ref or "")
            bucket = params[name].readers if name else None

        # if the parameter is known, add the task to the writers/readers list
        if bucket is not None and assoc.parent_id not in bucket:
            bucket.append(assoc.parent_id)

    return params


def guard_parameters(conditions: Optional[FlowConditions]) -> Set[str]:
    """ Names of all parameters mentioned in a guard """
    out: Set[str] = set()
    if conditions is None:
        return out
    
    for item in conditions.items:
        # if the item is a ConditionGroup, we need to check all its conditions
        atoms = item.conditions if isinstance(item, ConditionGroup) else [item]
        for atom in atoms:
            if atom.param:
                out.add(atom.param)
    return out
