"""
Translating a BPMN model into a python representation, then into WF-net.

Usage:
    python bpmn_to_petri.py process_example.bpmn resources_example.json
    --dot net.dot
    --json net.json

    --explicit-start-end     # for Dijkman ts/te approach - will
                              keep explicit silent start/end transitions
    --no-soundness            # skipping soundness analysis
    --max-states 200000       # max states to explore for soundness analysis
    --token-cap 5            # max tokens per place for soundness analysis

Later can be used to visualize the WF-net with Graphviz:
    dot -Tpng net.dot -o net.png

"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from parser import load
from petri import BuildError, BuildOptions, build_wf_net, check_soundness, check_wf_structure
from petri.export import guard_to_text, to_dot, to_json


def main(argv=None):

    ap = argparse.ArgumentParser(description="Translating a SOR BPMN model into a WF-net")
    ap.add_argument("bpmn", type=Path)
    ap.add_argument("resources", type=Path)

    ap.add_argument("--dot", type=Path, help="writing Graphviz DOT file")
    ap.add_argument("--json", type=Path, help="writing JSON dump of net and metadata")

    ap.add_argument("--explicit-start-end", action="store_true", help="keeping explicit silent start/end transitions")
    ap.add_argument("--no-soundness", action="store_true", help="skipping soundness analysis")
    ap.add_argument("--max-states", type=int, default=200000)
    ap.add_argument("--token-cap", type=int, default=5)
    args = ap.parse_args(argv)


    for path in (args.bpmn, args.resources):
        if not path.is_file():
            print(f"File not found: {path}", file=sys.stderr)
            sys.exit(1)

    # loading BPMN and resources
    process = load(args.bpmn, args.resources)

    # building WF-net
    try:
        result = build_wf_net(process, BuildOptions(explicit_start_end=args.explicit_start_end))
    except BuildError as e:
        print(f"Cannot build WF-net: {e}", file=sys.stderr)
        sys.exit(1)

    net = result.net
    print("\n_______")
    print(result.summary())
    print("\n_______")


    print("\nTransitions")
    for tid, t in net.transitions.items():
        # arrow is like {p1, p2} -> {p3, p4}
        arrow = f"{{{', '.join(t.inflows) }}} -> {{ {', '.join(t.outflows)}}}"

        extra = []
        if t.bpmn_ref: # does this transition correspond to a task/gateway?
            extra.append(f"bpmn={t.bpmn_ref}")

        if not t.is_silent: # only for non-silent transitions
            extra.append(f"duration={t.duration} cost={t.cost} res={t.resource_competencies}")

        if t.guard is not None:
            extra.append(f"guard=[{guard_to_text(t.guard)}]")

        if t.is_default_branch: # is a default branch of a xor gateway
            extra.append("default")

        print(f"  {tid:<24} {t.role.value:<14} {arrow}   {' '.join(extra)}")

        print("Transition ID:", tid)
        print("Role:", t.role.value)
        print("Connections:", arrow)
        print("Additional information:", extra)
        print("__________________")


    print("\nParameters")
    for name, spec in result.parameters.items():
        print(f"  {name}: range={spec.range} mode={spec.known_mode} value={spec.value}")
        print(f"      writers(BPMN)={spec.writers} -> transitions={result.writer_transitions(name)}")


    if result.warnings:
        print("\nWarnings")
        for w in result.warnings:
            print(f"  - {w}")


    print("\nWF-net structure")
    problems = check_wf_structure(net)
    if problems:
        for p in problems:
            print(f"  ! {p}")
    else:
        print("  OK (one source, one sink, every node on a path src -> snk)")

    # checking soundness if it hasn't been skipped
    if not args.no_soundness:
        print("\nSoundness (control-flow only, guards ignored)")
        report = check_soundness(net, max_states=args.max_states, token_cap=args.token_cap)
        for line in report.describe():
            print("  " + line)


    # writing output files if requested
    if args.dot:
        args.dot.write_text(to_dot(net), encoding="utf-8")
        print(f"\nDOT written to {args.dot}  (dot -Tpng {args.dot} -o net.png)")
    if args.json:
        args.json.write_text(to_json(result), encoding="utf-8")
        print(f"JSON written to {args.json}")



if __name__ == "__main__":
    main()