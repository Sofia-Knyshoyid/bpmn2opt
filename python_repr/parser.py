"""
Parser is turning BPMN XML and resources JSON into a ProcessModel
"""

from __future__ import annotations
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from models.resources import Worker, Resources
from models.conditions import (
    RelationalCondition,
    SetCondition,
    ConditionGroup,
    FlowConditions,
    AtomicCondition,
    ConditionItem,
)
from models.elements import (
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
)
from models.process import ProcessModel


# Namespaces used in the exported BPMN.
# sor for the SOR editor extensions, bpmn for standard BPMN, dc/di for diagram info,
# xsi for schema location, bpmndi for BPMN diagram interchange
NS = {
    "bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL",
    "bpmndi": "http://www.omg.org/spec/BPMN/20100524/DI",
    "dc": "http://www.omg.org/spec/DD/20100524/DC",
    "di": "http://www.omg.org/spec/DD/20100524/DI",
    "sor": "https://sor-project.org/schema",
    "xsi": "http://www.w3.org/2001/XMLSchema-instance",
}


def _local(tag: str) -> str:
    """
    Returns local name of an ElementTree tag ({ns}local -> local).
    For example, "{http://www.omg.org/spec/BPMN/20100524/MODEL}task" -> "task"
    """
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _attr(el: ET.Element, name: str, default: Optional[str] = None) -> Optional[str]:
    """
    Gets attribute by local name (handles namespaced and plain attributes).
    Useful when some attributes are namespaced and some aren't
    """
    if name in el.attrib:
        return el.attrib[name]
    
    # namespaced form: {uri}name
    for k, v in el.attrib.items():
        if _local(k) == name:
            return v
    return default


def _sor_attr(el: ET.Element, name: str, default: Optional[str] = None) -> Optional[str]:
    """
    Get sor: attribute (editor stores them as attributes on the element)
    """

    # preferred: full namespace
    key = f"{{{NS['sor']}}}{name}"
    if key in el.attrib:
        return el.attrib[key]
    
    # fallback: prefix form or plain
    return _attr(el, name, default)


def _text(el: Optional[ET.Element]) -> Optional[str]:
    """Returns stripped text of an element, None if it has no text"""
    if el is None or el.text is None:
        return None
    t = el.text.strip()
    return t if t else None


def _child(el: ET.Element, local_name: str) -> Optional[ET.Element]:
    for c in el:
        if _local(c.tag) == local_name:
            return c
    return None


def _children(el: ET.Element, local_name: str) -> List[ET.Element]:
    return [c for c in el if _local(c.tag) == local_name]


def _docs(el: ET.Element) -> Optional[str]:
    d = _child(el, "documentation")
    return _text(d)


def _flow_refs(el: ET.Element, tag: str) -> List[str]:
    return [(_text(c) or "").strip() for c in _children(el, tag) if _text(c)]



# Conditions JSON
def _parse_atomic(raw: Dict[str, Any]) -> AtomicCondition:
    t = raw.get("type", "relational")
    if t == "set":
        return SetCondition(
            param=str(raw.get("param", "")),
            mode=str(raw.get("mode", "in")),
            values=str(raw.get("values", "")),
        )
    return RelationalCondition(
        param=str(raw.get("param", "")),
        op=str(raw.get("op", "=")),
        value=str(raw.get("value", "")),
    )


def _parse_item(raw: Dict[str, Any]) -> ConditionItem:
    t = raw.get("type", "relational")
    if t == "group":
        conds = [_parse_atomic(c) for c in (raw.get("conditions") or [])]
        return ConditionGroup(op=str(raw.get("op", "AND")), conditions=conds)
    return _parse_atomic(raw)


def parse_sor_conditions(raw_json: Optional[str]) -> Optional[FlowConditions]:
    if not raw_json or not str(raw_json).strip(): # empty or None
        return None
    try:
        data = json.loads(raw_json)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    
    items_raw = data.get("items") or []
    items = [_parse_item(it) for it in items_raw if isinstance(it, dict)]
    if not items:
        return None

    # build from raw data, preserving mainOp and items
    return FlowConditions(
        main_op=str(data.get("mainOp", "OR")),
        items=items,
    )



# Resources JSON
def parse_resources(path: Union[str, Path]) -> Resources:
    path = Path(path)
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    workers: List[Worker] = []
    # parse each worker, using defaults for missing fields
    for i, w in enumerate(data.get("resources") or []):
        # filter out empty strings for competencies
        comps = [str(c).strip() for c in (w.get("competencies") or []) if str(c).strip()]
        workers.append(
            Worker(
                id=str(w.get("id") or f"worker_{i}"),
                name=str(w.get("name") or ""),
                competencies=comps,
                cost_per_minute=int(w.get("costPerMinute") or 0),
                cost_unconditional=int(w.get("costUnconditional") or 0),
                max_working_session_duration=int(w.get("maxWorkingSessionDuration") or 0),
                break_duration=int(w.get("breakDuration") or 0),
            )
        )
    return Resources(workers=workers)



# resourceCompetencies string: "doctor:1,nurse:0"
def _parse_resource_competencies(raw: Optional[str]) -> Dict[str, int]:
    result: Dict[str, int] = {}
    # parse comma-separated key:value pairs,
    # ignoring empty keys and invalid values
    if not raw:
        return result
    
    for part in str(raw).split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            key, _, val = part.partition(":") # split into key and value
            key = key.strip()
            try:
                n = int(val.strip()) # parse value as int
            except ValueError:
                n = 0
            if key:
                result[key] = n
        else:
            result[part] = 0
    return result


def _to_int(val: Optional[str], default: Optional[int] = None) -> Optional[int]:
    if val is None or val == "":
        return default
    try:
        return int(val)
    except ValueError:
        return default






# Element parsers
def _parse_start(el: ET.Element) -> StartEvent:
    return StartEvent(
        id=_attr(el, "id") or "",
        name=_attr(el, "name"),
        documentation=_docs(el),
        outgoing=_flow_refs(el, "outgoing"), # list of sequence flow ids
    )


def _parse_end(el: ET.Element) -> EndEvent:
    return EndEvent(
        id=_attr(el, "id") or "",
        name=_attr(el, "name"),
        documentation=_docs(el),
        incoming=_flow_refs(el, "incoming"),
    )


def _parse_task(el: ET.Element) -> Task:
    task = Task(
        id=_attr(el, "id") or "",
        name=_attr(el, "name"),
        documentation=_docs(el),
        duration=_to_int(_sor_attr(el, "duration")),
        cost=_to_int(_sor_attr(el, "cost")),
        # resource competencies are stored as a string in the sor:resourceCompetencies attribute
        resource_competencies=_parse_resource_competencies(_sor_attr(el, "resourceCompetencies")),
        repeats=str(_sor_attr(el, "repeats")).lower() in ("true", "1"),
        repeat_after=_to_int(_sor_attr(el, "repeatAfter")),
        time_window=_to_int(_sor_attr(el, "timeWindow")),
        incoming=_flow_refs(el, "incoming"),
        outgoing=_flow_refs(el, "outgoing"),
    )

    # parse data associations attached to this task and store their ids in the task
    for assoc in _children(el, "dataOutputAssociation"):
        aid = _attr(assoc, "id")
        if aid:
            task.data_output_associations.append(aid)

    for assoc in _children(el, "dataInputAssociation"):
        aid = _attr(assoc, "id")
        if aid:
            task.data_input_associations.append(aid)

    return task


def _parse_exclusive_gateway(el: ET.Element) -> ExclusiveGateway:
    return ExclusiveGateway(
        id=_attr(el, "id") or "",
        name=_attr(el, "name"),
        documentation=_docs(el),
        incoming=_flow_refs(el, "incoming"),
        outgoing=_flow_refs(el, "outgoing"),
    )


def _parse_parallel_gateway(el: ET.Element) -> ParallelGateway:
    return ParallelGateway(
        id=_attr(el, "id") or "",
        name=_attr(el, "name"),
        documentation=_docs(el),
        incoming=_flow_refs(el, "incoming"),
        outgoing=_flow_refs(el, "outgoing"),
    )


def _parse_timer_event(el: ET.Element) -> IntermediateTimerEvent:
    # parse sor:timerValue (int) and bpmn:timeDuration (string)
    timer_value = _to_int(_sor_attr(el, "timerValue"), default=0) or 0

    time_duration = None
    for ed in _children(el, "timerEventDefinition"):
        td = _child(ed, "timeDuration")
        if td is not None:
            time_duration = _text(td)
            break
    
    return IntermediateTimerEvent(
        id=_attr(el, "id") or "",
        name=_attr(el, "name"),
        documentation=_docs(el),
        timer_value=timer_value,
        time_duration=time_duration,
        incoming=_flow_refs(el, "incoming"),
        outgoing=_flow_refs(el, "outgoing"),
    )


def _parse_data_object(el: ET.Element) -> DataObject:
    return DataObject(
        id=_attr(el, "id") or "",
        name=_attr(el, "name"),
        documentation=_docs(el),
    )


def _parse_data_object_ref(el: ET.Element) -> DataObjectReference:
    sets = _sor_attr(el, "setsParameter") # "true" or "false" string
    sets_parameter = str(sets).lower() in ("true", "1") if sets is not None else False

    # parameter range is a list of strs split by commas
    range_raw = _sor_attr(el, "parameterRange")
    parameter_range: List[str] = []
    if range_raw:
        parameter_range = [p.strip() for p in str(range_raw).split(",") if p.strip()]

    return DataObjectReference(
        id=_attr(el, "id") or "",
        name=_attr(el, "name"),
        documentation=_docs(el),
        data_object_ref=_attr(el, "dataObjectRef"),
        sets_parameter=sets_parameter,
        known_mode=_sor_attr(el, "knownMode"),
        parameter_name=_sor_attr(el, "parameterName"),
        parameter_value=_sor_attr(el, "parameterValue"),
        parameter_range=parameter_range,
    )


def _parse_sequence_flow(el: ET.Element) -> SequenceFlow:
    cond_raw = _sor_attr(el, "sorConditions")
    return SequenceFlow(
        id=_attr(el, "id") or "",
        name=_attr(el, "name"),
        documentation=_docs(el),
        source_ref=_attr(el, "sourceRef") or "",
        target_ref=_attr(el, "targetRef") or "",
        conditions=parse_sor_conditions(cond_raw),
    )


def _parse_data_associations_from_task(task_el: ET.Element, parent_id: str) -> List[DataAssociation]:
    result: List[DataAssociation] = []

    # parse dataOutputAssociation and dataInputAssociation elements,
    # create DataAssociation objects
    for assoc in _children(task_el, "dataOutputAssociation"):
        target = _child(assoc, "targetRef") # output associations have targetRef
        result.append(
            DataAssociation(
                id=_attr(assoc, "id") or "",
                association_type="output",
                target_ref=_text(target),
                parent_id=parent_id,
            )
        )

    for assoc in _children(task_el, "dataInputAssociation"):
        # input associations may have sourceRef
        source = _child(assoc, "sourceRef")
        target = _child(assoc, "targetRef")
        result.append(
            DataAssociation(
                id=_attr(assoc, "id") or "",
                association_type="input",
                source_ref=_text(source),
                target_ref=_text(target),
                parent_id=parent_id,
            )
        )
    
    return result






# Main BPMN parse

def parse_bpmn(path: Union[str, Path]) -> ProcessModel:
    path = Path(path)
    tree = ET.parse(path)
    root = tree.getroot() # <bpmn:definitions> element

    model = ProcessModel(definitions_id=_attr(root, "id"))

    # find process element (direct child of definitions)
    process_el = None
    for child in root:
        if _local(child.tag) == "process":
            process_el = child
            break

    if process_el is None:
        raise ValueError("No <bpmn:process> element found in the BPMN file")

    model.id = _attr(process_el, "id") or "Process_1"
    model.name = _attr(process_el, "name")
    exec_attr = _attr(process_el, "isExecutable")
    model.is_executable = str(exec_attr).lower() == "true" if exec_attr else False

    # parse all child elements of the process and create corresponding model objects
    for el in process_el:
        local = _local(el.tag)

        if local == "startEvent":
            obj = _parse_start(el)
            model.start_events[obj.id] = obj

        elif local == "endEvent":
            obj = _parse_end(el)
            model.end_events[obj.id] = obj

        elif local == "task":
            obj = _parse_task(el)
            model.tasks[obj.id] = obj
            for assoc in _parse_data_associations_from_task(el, obj.id):
                if assoc.id:
                    model.data_associations[assoc.id] = assoc

        elif local == "exclusiveGateway":
            obj = _parse_exclusive_gateway(el)
            model.exclusive_gateways[obj.id] = obj

        elif local == "parallelGateway":
            obj = _parse_parallel_gateway(el)
            model.parallel_gateways[obj.id] = obj

        elif local == "intermediateCatchEvent":
            # editor only supports timer intermediate catch events
            obj = _parse_timer_event(el)
            model.timer_events[obj.id] = obj

        elif local == "dataObject":
            obj = _parse_data_object(el)
            model.data_objects[obj.id] = obj

        elif local == "dataObjectReference":
            obj = _parse_data_object_ref(el)
            model.data_object_refs[obj.id] = obj

        elif local == "sequenceFlow":
            obj = _parse_sequence_flow(el)
            model.sequence_flows[obj.id] = obj

        # other element types are intentionally ignored, as they are not taken into account by the editor

    return model





def load(bpmn_path: Union[str, Path], resources_path: Union[str, Path],) -> ProcessModel:
    """Load BPMN XML + resources JSON into a single ProcessModel"""
    model = parse_bpmn(bpmn_path)
    model.resources = parse_resources(resources_path)
    return model