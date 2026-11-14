"""
Generation options and the error type
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional


OBJECTIVES = ("satisfy", "makespan", "cost", "weighted")


class GenerationError(ValueError):
    """ The model cannot be translated into MiniZinc """



@dataclass(frozen=True)
class MznOptions:
    # maximal number of fired transitions,
    # start/end of a task count separately
    max_steps: Optional[int] = None # none means automatic estimate

    # upper bound of the time axis
    horizon: Optional[int] = None

    objective: str = "makespan"
    time_weight: int = 1
    cost_weight: int = 1

    safe: bool = False                       # at most one token per place
    exact_final_marking: bool = True         # final marking is only a token in snk
    allow_missing_competencies: bool = False
    prune_unused_params: bool = True          # leaving out parameters no guard reads

    def __post_init__(self):
        if self.objective not in OBJECTIVES:
            raise GenerationError(f"Unknown objective {self.objective!r}, expected one of {OBJECTIVES}")
        
        if self.max_steps is not None and self.max_steps < 1:
            raise GenerationError("max_steps must be >= 1")
        
        if self.horizon is not None and self.horizon < 0:
            raise GenerationError("horizon must be >= 0")
        
        if self.time_weight < 0 or self.cost_weight < 0:
            raise GenerationError("Objective weights must be >= 0")

