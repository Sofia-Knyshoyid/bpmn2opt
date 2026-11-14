"""
Identifiers for MiniZinc: ASCII, unique, with a prefix that tells what they are.
Prefixes used by the generator:
    t_ - transition
    tau_ - silent transition
    p_ - place
    ___________________________________
    run_ - run place                   |
    start_ - start place               | for a task after refining the WF-net into a "run" net
    end_ - end place                   |
    ___________________________________|
    act_ - Activity enum element
    w_ - worker
    c_ - competency
    v_ - constant representing a parameter value (e.g., v_color_red)
    val_ - array representing the parameter value
    def_ - array representing whether a parameter is defined
    Dom_ - parameter domain
    Writes_ - set of transitions that write to a parameter
    guard_ - predicate for a condition on an XOR branch
"""

from __future__ import annotations
from typing import Set
from petri.naming import slug


class Namer:
    def __init__(self) -> None:
        self._used: Set[str] = set()

    def reserve(self, name: str) -> None:
        self._used.add(name)

    def make(self, prefix: str, text: str, fallback: str) -> str:
        base = prefix + (slug(text) or fallback) # like "w_doctor_1"
        name, k = base, 2
        while name in self._used:
            name = f"{base}_{k}"
            k += 1
        self._used.add(name)
        return name


def comment_safe(text: object) -> str:
    """
    Text that is safe inside a one-line MiniZinc comment
    """
    return " ".join(str(text).split())

