"""Resource (worker) models matching the editor's resources JSON"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List


@dataclass
class Worker:
    """Single worker instance (resource).

    Attributes match the JSON schema used by the SOR BPMN editor:
      - id, name
      - competencies: list of competency strings ("doctor", "nurse", ...)
      - costPerMinute, costUnconditional (integers >= 0)
      - maxWorkingSessionDuration, breakDuration (integers >= 0)
    """

    id: str
    name: str
    competencies: List[str] = field(default_factory=list)
    cost_per_minute: int = 0
    cost_unconditional: int = 0
    max_working_session_duration: int = 0
    break_duration: int = 0

    def __repr__(self) -> str:
        comps = ", ".join(self.competencies)
        return (
            f"Worker(id={self.id!r}, name={self.name!r}, "
            f"competencies=[{comps}], costPerMinute={self.cost_per_minute}, "
            f"costUnconditional={self.cost_unconditional}, "
            f"maxWorkingSessionDuration={self.max_working_session_duration}, "
            f"breakDuration={self.break_duration})"
        )


@dataclass
class Resources:
    """Container for all workers loaded from resources JSON"""
    workers: List[Worker] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.workers)

    def by_id(self, worker_id: str) -> Worker | None:
        for w in self.workers:
            if w.id == worker_id:
                return w
        return None

    def by_name(self, name: str) -> Worker | None:
        for w in self.workers:
            if w.name == name:
                return w
        return None

    def all_competencies(self) -> List[str]:
        """
        Unique competencies across all workers, sorted.
        Needed for the summary, to show which competencies are available
        """
        seen = set()
        for w in self.workers:
            for c in w.competencies:
                if c:
                    seen.add(c)
        return sorted(seen)

    def __repr__(self) -> str:
        return f"Resources(workers={self.workers!r})"

