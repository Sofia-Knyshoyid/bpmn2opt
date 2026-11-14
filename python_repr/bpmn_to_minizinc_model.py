"""
The full translation:
BPMN -> Python representation -> WF-net -> MiniZinc model

Usage:
    python bpmn_to_minizinc_model.py process_example.bpmn resources_example.json
        --dot net.dot
        --json net.json
        --mzn model.mzn           # by default it's <bpmn_name>.mzn
        --mapping mapping.json    # mapping ids of the mzn model to BPMN elements
        --objective makespan      # the corresponding objective, one of the following:
                                  # satisfy - find any solution
                                  # makespan - minimize only makespan
                                  # cost - minimize only cost
                                  # weighted - take both time and cost into consideration,
                                  # with weights given by --time-weight and --cost-weight
        --time-weight 1
        --cost-weight 1                

        --max-steps 40            # maximal number of firings, by default automatic
        --horizon 500             # maximal time, by default automatic
        
        --safe                    # at most 1 token per place
        --allow-leftover-tokens   # in the final marking snk=1, but other tokens can still be elsewhere
        --keep-unused-params      # keep params that no guard reads
        --allow-missing-competencies # allow tasks to be executed even if no resource has the required competency,
                                     # but the model will be unsatisfiable if such a task is reachable
        --force                   # generate even if the WF-net structure is broken

        Soundness analysis options:
        --explicit-start-end      # don't merge the start event with src, same for the end event and snk
        --no-soundness            # don't check soundness of the WF-net
        --max-states N            # maximum number of states to explore for soundness analysis
        --token-cap N             # maximum number of tokens per place for soundness analysis

        --print                   # print the model
        --solve                   # run the minizinc executable on the result,
                                    requires MiniZinc to be installed and in PATH
        --solver gecode
        --time-limit 60
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from parser import load
from petri import BuildError, BuildOptions, build_wf_net, check_soundness, check_wf_structure
from petri.export import to_dot, to_json
from mzn import GenerationError, MznOptions, generate


def run_minizinc(path: Path, solver: str, time_limit: int) -> int:
    exe = shutil.which("minizinc")
    if exe is None:
        print("\nMinizinc executable not found in PATH - you can open the .mzn in the MiniZinc IDE instead",
              file=sys.stderr)
        return 2
    
    cmd = [exe, "--solver", solver, "--time-limit", str(time_limit * 1000), str(path)] # s to ms for minizinc

    print("\n$ " + " ".join(cmd))
    proc = subprocess.run(cmd, text=True, capture_output=True)
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr, file=sys.stderr)
    return proc.returncode


def main(argv=None):
    ap = argparse.ArgumentParser(description="Translating a SOR BPMN model into a MiniZinc model")
    ap.add_argument("bpmn", type=Path)
    ap.add_argument("resources", type=Path)

    ap.add_argument("--dot", type=Path, help="writing Graphviz DOT file of the WF-net")
    ap.add_argument("--json", type=Path, help="writing JSON dump of the WF-net")
    ap.add_argument("--mzn", type=Path, help="output .mzn file")
    ap.add_argument("--mapping", type=Path, help="JSON with the mapping model ids to BPMN elements")

    ap.add_argument("--objective", choices=["satisfy", "makespan", "cost", "weighted"], default="makespan")
    ap.add_argument("--time-weight", type=int, default=1)
    ap.add_argument("--cost-weight", type=int, default=1)

    ap.add_argument("--max-steps", type=int, default=None)
    ap.add_argument("--horizon", type=int, default=None)

    ap.add_argument("--safe", action="store_true")
    ap.add_argument("--allow-leftover-tokens", action="store_true")
    ap.add_argument("--keep-unused-params", action="store_true")
    ap.add_argument("--allow-missing-competencies", action="store_true")
    ap.add_argument("--force", action="store_true", help="continue even if the WF-net structure is broken")

    ap.add_argument("--explicit-start-end", action="store_true")
    ap.add_argument("--no-soundness", action="store_true")
    ap.add_argument("--max-states", type=int, default=200000)
    ap.add_argument("--token-cap", type=int, default=5)

    ap.add_argument("--print", dest="print_model", action="store_true", help="print the generated model")
    ap.add_argument("--solve", action="store_true", help="run the minizinc executable on the result")
    ap.add_argument("--solver", default="gecode")
    ap.add_argument("--time-limit", type=int, default=60, help="seconds, for --solve")
    args = ap.parse_args(argv)

    for path in (args.bpmn, args.resources):
        if not path.is_file():
            print(f"File not found: {path}", file=sys.stderr)
            sys.exit(1)

    # BPMN + resources -> python representation
    process = load(args.bpmn, args.resources)

    # build WF-net
    try:
        result = build_wf_net(process, BuildOptions(explicit_start_end=args.explicit_start_end))
    except BuildError as e:
        print(f"Cannot build WF-net: {e}", file=sys.stderr)
        sys.exit(1)

    net = result.net
    print("\n_______")
    print(result.summary())

    if result.warnings:
        print("\nWF-net warnings")
        for w in result.warnings:
            print(f"  - {w}")

    print("\nWF-net structure")
    problems = check_wf_structure(net)
    if problems:
        for p in problems:
            print(f"  ! {p}")
        if not args.force:
            print("\nThe WF-net is broken, stopping (use --force to generate anyway)", file=sys.stderr)
            sys.exit(1)
    else:
        print("  OK (one source, one sink, every node on a path src -> snk)")

    
    # checking soundness if it hasn't been skipped
    if not args.no_soundness:
        print("\nSoundness (control-flow only, guards ignored)")
        report = check_soundness(net, max_states=args.max_states, token_cap=args.token_cap)
        for line in report.describe():
            print("  " + line)
        if not report.is_sound:
            print("  ! The net is not sound: the MiniZinc model may be unsatisfiable "
                  "or may need a larger --max-steps.")

    # writing output files if requested
    if args.dot:
        args.dot.write_text(to_dot(net), encoding="utf-8")
        print(f"\nDOT written to {args.dot}")
    if args.json:
        args.json.write_text(to_json(result), encoding="utf-8")
        print(f"JSON written to {args.json}")

    
    
    #  creating a MiniZinc model
    try:
        options = MznOptions(
            max_steps=args.max_steps,
            horizon=args.horizon,
            objective=args.objective,
            time_weight=args.time_weight,
            cost_weight=args.cost_weight,
            safe=args.safe,
            exact_final_marking=not args.allow_leftover_tokens, # if true, the final marking must be exactly snk=1,
                                                                # no other tokens anywhere else
            allow_missing_competencies=args.allow_missing_competencies,
            prune_unused_params=not args.keep_unused_params,
        )
        model = generate(result, options)
    except GenerationError as e:
        print(f"\nCannot generate MiniZinc model: {e}", file=sys.stderr)
        sys.exit(1)

    # filename from mzn, if not then from bpmn
    out = args.mzn or Path(args.bpmn.stem + ".mzn")
    out.write_text(model.text, encoding="utf-8")

    print("\n_______")
    print(model.summary())
    if model.warnings:
        print("\nGeneration warnings")
        for w in model.warnings:
            print(f"  - {w}")
    print(f"\nMiniZinc model written to {out}")

    if args.mapping:
        args.mapping.write_text(json.dumps(model.mapping, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Mapping written to {args.mapping}")

    if args.print_model:
        print("\n" + model.text)

    if args.solve:
        sys.exit(run_minizinc(out, args.solver, args.time_limit))


if __name__ == "__main__":
    main()