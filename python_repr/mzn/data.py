"""
Process parameters (data objects) and XOR guards in MiniZinc

For each parameter p used by a guard we create:
    Dom_p            enum or set (of int), shows the possible values
    val_p[t], def_p[t]   value and "is it defined" at time-point t

A guarded XOR branch gets    predicate guard_<tau>(int: s)
and the constraint          fired[s] = <tau> -> guard_<tau>(s)

The default branch with no condition means that no sibling guard holds
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from models.conditions import (
    NUMERIC_OPS,
    REL_OPS,
    ConditionGroup,
    FlowConditions,
    SetCondition,
)
from petri.model import Role
from petri.parameters import ParameterSpec
from petri.result import PetriModel
from .names import Namer, comment_safe
from .options import GenerationError, MznOptions
from .refine import RefinedNet, RTrans


def _as_int(text: object) -> Optional[int]:
    try:
        return int(str(text).strip())
    except (TypeError, ValueError):
        return None


def _is_number(text: object) -> bool:
    try:
        float(str(text).strip())
        return True
    except (TypeError, ValueError):
        return False


@dataclass
class ParamDomain:
    name: str
    ident: str        # safe id for mzn
    numeric: bool
    labels: List[str]                              # original text, ["RED", "YELLOW", ...]
    consts: Dict[str, str] = field(default_factory=dict)   # label -> MiniZinc constant, like "RED" -> "v_color_red"
    ints: List[int] = field(default_factory=list)   # numeric domain
    fixed: Optional[str] = None                    # concrete value (if valueAndRange)


    def domain_decl(self) -> str:
        if self.numeric:
            lo, hi = min(self.ints), max(self.ints)
            if self.ints == list(range(lo, hi + 1)):
                return f"set of int: Dom_{self.ident} = {lo}..{hi};" # 1..3 for 1,2,3
            return f"set of int: Dom_{self.ident} = {{ {', '.join(str(i) for i in self.ints)} }};" # like 1,3,9
        # or non-numeric, like with colors
        return f"enum Dom_{self.ident} = {{ {', '.join(self.consts[l] for l in self.labels)} }};"

    def fixed_literal(self) -> Optional[str]:
        if self.fixed is None:
            return None
        if self.numeric:
            return str(int(self.fixed)) # get numeric as str
        return self.consts[self.fixed] # or the constant for the label




def build_domain(spec: ParameterSpec, namer: Namer, warnings: List[str]) -> ParamDomain:
    ident = namer.make("", spec.name, "param")
    raw = [str(v).strip() for v in spec.range if str(v).strip() != ""]
    value = str(spec.value).strip() if spec.value is not None else ""

    # is there a known value?
    fixed: Optional[str] = None
    if spec.known_mode == "valueAndRange":
        if value:
            fixed = value
        else:
            warnings.append(f"Parameter {spec.name!r}: mode 'value and range' without a value - treated as 'only range'")

    labels = list(dict.fromkeys(raw)) # remove duplicates, keep order
    if fixed is not None and fixed not in labels:
        warnings.append(f"Parameter {spec.name!r}: value {fixed!r} is not in its range - added to the range")
        labels.append(fixed)
    if not labels and value:
        labels = [value]
    if not labels:
        raise GenerationError(f"Parameter {spec.name!r} has neither a range nor a value")

    # for integers we create a numeric domain
    ints = [_as_int(v) for v in labels]
    if all(i is not None for i in ints):
        numeric_values = sorted(set(i for i in ints if i is not None))
        fixed_norm = str(_as_int(fixed)) if fixed is not None else None
        return ParamDomain(spec.name,
                           ident,
                           True,
                           [str(i) for i in numeric_values],
                           {},
                           numeric_values,
                           fixed_norm)

    # if the numbers aren't integers
    if all(_is_number(v) for v in labels):
        raise GenerationError(
            f"Parameter {spec.name!r}: non-integer numeric values are not supported "
            f"(scale them to integers, e.g. 0.5 -> 5)"
        )

    # if the values are not numeric, we create an enum with constants
    # like v_color_red, v_color_yellow, ...
    consts = { label: namer.make(f"v_{ident}_", label, str(i + 1)) for i, label in enumerate(labels) }

    return ParamDomain(spec.name,
                       ident,
                       False,
                       labels,
                       consts,
                       [],
                       fixed)



class GuardCompiler:
    """
    turns FlowConditions into a MiniZinc boolean expression
    over the arrays at step s
    """

    def __init__(self, domains: Dict[str, ParamDomain], warnings: List[str]):
        self.domains = domains
        self.warnings = warnings
        self.used: Set[str] = set() # params actually used in guards

    def compile(self, guard: FlowConditions, ctx: str) -> str:
        parts = [self._item(it, ctx) for it in guard.items]
        glue = " /\\ " if str(guard.main_op).strip().upper() == "AND" else " \\/ "
        return glue.join(f"({p})" for p in parts)

    def _item(self, item, ctx: str) -> str:
        """
        Compiling a single item of a FlowConditions,
        a ConditionGroup or a SetCondition
        """
        if isinstance(item, ConditionGroup):
            is_and = str(item.op).strip().upper() == "AND"
            parts = [self._atom(c, ctx) for c in item.conditions]
            if not parts: # empty AND is true, empty OR is false
                return "true" if is_and else "false"
            glue = " /\\ " if is_and else " \\/ "
            return glue.join(f"({p})" for p in parts)
        return self._atom(item, ctx)
    

    def _literal(self, dom: ParamDomain, token: str, ctx: str) -> Optional[str]:
        """
        Turns a token into a MiniZinc literal
        """
        token = str(token).strip()
        if token == "":
            raise GenerationError(f"{ctx}: empty value in a condition on {dom.name!r}")

        if dom.numeric:
            n = _as_int(token)
            if n is None:
                raise GenerationError(
                    f"{ctx}: {token!r} is not an integer, but parameter {dom.name!r} is numeric"
                )
            return str(n) # str of int for numeric

        const = dom.consts.get(token)
        if const is None:
            self.warnings.append(
                f"{ctx}: value {token!r} is not in the range of parameter {dom.name!r} "
                f"(comparison with it is treated as never equal)"
            )
        return const # const, like v_color_red


    def _atom(self, c, ctx: str) -> str:
        param = str(c.param).strip()
        if not param:
            raise GenerationError(f"{ctx}: a condition has no parameter name")

        # is the parameter defined by any data object?
        dom = self.domains.get(param)
        if dom is None:
            raise GenerationError(
                f"{ctx}: parameter {param!r} is not defined by any data object "
                f"(defined: {sorted(self.domains)})"
            )
        self.used.add(param) # for prune_unused_params option

        # if the parameter is not defined at step s,
        # and the value of the param at this step
        d = f"def_{dom.ident}[s]"
        v = f"val_{dom.ident}[s]"

        if isinstance(c, SetCondition):
            lits = [self._literal(dom, tok, ctx) for tok in c.values_list()]
            known = [l for l in lits if l is not None]
            negative = str(c.mode).strip().lower().replace(" ", "") == "notin"

            if not negative: # in
                if not known:
                    return "false"
                return f"{d} /\\ {v} in {{{', '.join(known)}}}"

            if not known: # not in
                return d # being defined check
            return f"{d} /\\ not ({v} in {{{', '.join(known)}}})"

        # Relational Condition
        op = str(c.op).strip()
        if op not in REL_OPS:
            raise GenerationError(f"{ctx}: unknown operator {op!r}.")
        
        if op in NUMERIC_OPS and not dom.numeric:
            raise GenerationError(f"{ctx}: operator {op!r} needs a numeric parameter, but {dom.name!r} is enumerated")
        
        lit = self._literal(dom, c.value, ctx)
        if lit is None:                         # value outside the enum range
            return "false" if op == "=" else d # the = comparison with a value outside the range is always false,
                                               # for other operations we just leave a check if it is defined
    
        return f"{d} /\\ {v} {op} {lit}"


@dataclass
class DataBlock:
    lines: List[str] = field(default_factory=list)
    mapping: Dict[str, Any] = field(default_factory=dict) # name -> {ident for MiniZinc, numeric, values}
    guarded: int = 0
    params: List[str] = field(default_factory=list)  # params included in mzn model (not pruned)


def _writer_ends(result: PetriModel, refined: RefinedNet, name: str) -> List[str]:
    """
    end_* transitions of the tasks that write the parameter
    element_to_transitions of a task also lists its silent implicit-merge transitions,
    but they aren't activities, they are skipped
    """
    # a dict of original transition id -> act (only "real" from refined.activities)
    by_tid = {a.tid: a for a in refined.activities}

    out: List[str] = []
    for tid in result.writer_transitions(name):
        act = by_tid.get(tid)
        if act is not None and act.end_id not in out: # skip silent transitions
                                                       # and avoid duplicates
            out.append(act.end_id)
    return out


def _guards(refined: RefinedNet, compiler: GuardCompiler):
    """
    Gets the XOR guards of the refined net,
    then turns them into MiniZinc predicates and constraints   
    """

    groups: Dict[str, List[RTrans]] = {}
    for t in refined.transitions:
        if t.phase == "silent" and t.source.role is Role.XOR_SPLIT: # silent transitions that are
                                                                    # the end of a XOR split
            groups.setdefault(t.source.bpmn_ref or t.id, []).append(t) # group by the gateway id (or transition id)

    preds: List[str] = []
    cons: List[str] = []
    # for each XOR gateway
    for gw, members in groups.items():
        guarded = [t for t in members if t.source.guard is not None]
        if not guarded:
            continue                       # no conditions at all, free choice

        for t in guarded:
            expr = compiler.compile(t.source.guard, f"flow {t.source.flow_ref} (gateway {gw})")
            preds.append(f"predicate guard_{t.id}(int: s) =\n  {expr};")

        others = " \\/ ".join(f"guard_{g.id}(s)" for g in guarded) # OR of all guards of the gateway, so no other guard holds
        for t in members:
            if t.source.guard is None: # def branch
                preds.append(f"predicate guard_{t.id}(int: s) =\n  not ({others});")

            # for all branches write constraints of guards
            cons.append(f"constraint forall(s in Step)(fired[s] = {t.id} -> guard_{t.id}(s));")
    return preds, cons


def _emit_param(dom: ParamDomain, writers: List[str], lines: List[str], warnings: List[str]) -> None:
    """
    Emits the MiniZinc declarations and constraints for a parameter
    """
    i = dom.ident
    kind = "numeric" if dom.numeric else "enumerated"
    mode = "value and range" if dom.fixed is not None else "only range"

    lines.append(f"% parameter '{comment_safe(dom.name)}' ({kind}, {mode})")
    if not dom.numeric:
        lines.append("% " + ", ".join(f"{dom.consts[l]} = {comment_safe(l)}" for l in dom.labels)) # original label and its MiniZinc constant

    lines.append(dom.domain_decl())
    # val and def arrays for each step, 
    lines.append(f"array[Time] of var Dom_{i}: val_{i};")
    lines.append(f"array[Time] of var bool: def_{i};")
    # if parameter is undefined - write the minimal value for now
    lines.append(f"constraint forall(t in Time)(not def_{i}[t] -> val_{i}[t] = min(Dom_{i}));")

    fixed = dom.fixed_literal()
    if not writers:
        warnings.append(
            f"Parameter {dom.name!r} has no writer task - it is treated as a case input known from the start"
        )
        lines.append(f"constraint def_{i}[1];") # defined from the beginning

        if fixed is not None:
            lines.append(f"constraint val_{i}[1] = {fixed};") # value is known
        lines.append( # and it will remain the same
            f"constraint forall(s in Step)(def_{i}[s + 1] = def_{i}[s] /\\ val_{i}[s + 1] = val_{i}[s]);"
        )

    else: # there are transitions that write it
        lines.append(f"set of Transition: Writes_{i} = {{ {', '.join(writers)} }};")
        lines.append(f"constraint not def_{i}[1];") # it is not defined right away

        # if fixed value is certain, specify it when it is defined
        assign = f"def_{i}[s + 1]" + (f" /\\ val_{i}[s + 1] = {fixed}" if fixed is not None else "")

        lines.append(f"constraint forall(s in Step)(")
        lines.append(f"  if fired[s] in Writes_{i} then")
        lines.append(f"    {assign}")
        lines.append("  else")
        lines.append(f"    def_{i}[s + 1] = def_{i}[s] /\\ val_{i}[s + 1] = val_{i}[s]") # keep the same one
        lines.append("  endif")
        lines.append(");")
    lines.append("")



def build_data(result: PetriModel, refined: RefinedNet, namer: Namer,
               warnings: List[str], opts: MznOptions) -> DataBlock:
    block = DataBlock()
    domains = {name: build_domain(spec, namer, warnings) for name, spec in result.parameters.items()}
    compiler = GuardCompiler(domains, warnings)
    preds, cons = _guards(refined, compiler)

    if not domains and not preds:
        return block

    block.guarded = len(cons)
    lines = block.lines
    lines += ["%%%", "% Data: process parameters and XOR guards", "%%%", ""]


    for name, dom in domains.items():
        if opts.prune_unused_params and name not in compiler.used:
            warnings.append(f"Parameter {name!r} is not read by any guard - left out of the model")
            continue

        _emit_param(dom, _writer_ends(result, refined, name), lines, warnings)
        block.params.append(name)
        block.mapping[name] = {
            "ident": dom.ident,
            "numeric": dom.numeric,
            "values": {l: dom.consts.get(l, l) for l in dom.labels},
        }

    if preds:
        lines.append("% guards of the XOR branches (the branch without condition means no other guard holds)")
        lines += preds
        lines.append("")
        lines += cons
        lines.append("")
    
    return block


