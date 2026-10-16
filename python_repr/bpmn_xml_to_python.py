"""
Loading BPMN XML and resources JSON into Python objects.

Usage:
    python bpmn_xml_to_python.py process_example.bpmn resources_example.json

After loading, a breakpoint is set so that we can inspect the model in a debugger
(and print a summary, even without a debugger).
"""

from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from parser import load
from models.process import ProcessModel



def main():
    if len(sys.argv) != 3:
        print(
            "Usage: python3 bpmn_xml_to_python.py <process.bpmn> <resources.json>",
            file=sys.stderr,
        )
        sys.exit(1)

    bpmn_path = Path(sys.argv[1])
    resources_path = Path(sys.argv[2])

    if not bpmn_path.is_file():
        print(f"BPMN file not found: {bpmn_path}", file=sys.stderr)
        sys.exit(1)
    if not resources_path.is_file():
        print(f"Resources file not found: {resources_path}", file=sys.stderr)
        sys.exit(1)

    model: ProcessModel = load(bpmn_path, resources_path)

    print("---------------------")
    print("---------------------")
    print(model.summary())
    print("---------------------")
    print("---------------------")


    # a quick visual check
    print("\n_______")
    print("\n Tasks ")
    for t in model.tasks.values():
        print(
            f"  {t.id}: name={t.name!r} duration={t.duration} "
            f"cost={t.cost} resources={t.resource_competencies}"
        )

    print("\n_______")
    print("\n Gateways ")
    for g in model.exclusive_gateways.values():
        print(f"  {g.id}: {g.name!r}")
    for g in model.parallel_gateways.values():
            print(f"  {g.id}: {g.name!r}")

    print("\n_______")
    print("\n Sequence flows ")
    for f in model.sequence_flows.values():
        print(
            f"  {f.id}: name={f.name!r} source={f.source_ref} target={f.target_ref} "
            f"condition={f.has_condition()}"
        )    


    print("\n_______")
    print("\n Sequence flows with conditions ")
    for f in model.sequence_flows.values():
        if f.has_condition():
            print(f"  {f.id}: {f.name!r}")
            print(f"      {f.conditions}")

    print("\n_______")
    print("\n Data object references (parameters) ")
    for d in model.data_object_refs.values():
        if d.sets_parameter:
            print(
                f"  {d.id}: param={d.parameter_name!r} mode={d.known_mode!r} "
                f"value={d.parameter_value!r} range={d.parameter_range}"
            )



    print("\n_______")
    print("\n Workers ")
    if model.resources:
        for w in model.resources.workers:
            print(f"  {w}")

    # debug breakpoint
    breakpoint()


if __name__ == "__main__":
    main()