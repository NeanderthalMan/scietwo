"""The one control pattern every ScientistTwo stage shares (paper, Listing 1).

    candidate -> critic -> accept | refine(candidate, feedback) | reject

with a cap on refine rounds. We add one option the paper's prose needs but its
pseudocode omits: some stages (limitation extraction) keep the last candidate
when the cap is hit instead of discarding it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Callable, Generic, TypeVar

from .state import Run

T = TypeVar("T")


class Verdict(StrEnum):
    ACCEPT = "accept"
    REFINE = "refine"
    REJECT = "reject"


@dataclass
class Judgement:
    verdict: Verdict
    feedback: str = ""


@dataclass
class StageResult(Generic[T]):
    value: T | None
    rounds: int
    verdicts: list[Judgement] = field(default_factory=list)

    @property
    def accepted(self) -> bool:
        return bool(self.verdicts) and self.verdicts[-1].verdict == Verdict.ACCEPT


def stage(
    name: str,
    candidate: T,
    critic: Callable[[T], Judgement],
    refine: Callable[[T, str], T],
    max_rounds: int,
    run: Run | None = None,
    keep_last_on_exhaust: bool = False,
) -> StageResult[T]:
    verdicts: list[Judgement] = []
    for i in range(1, max_rounds + 1):
        j = critic(candidate)
        verdicts.append(j)
        if run:
            run.log(f"stage.{name}.round", round=i, verdict=j.verdict.value, feedback=j.feedback)
        if j.verdict == Verdict.ACCEPT:
            return StageResult(candidate, i, verdicts)
        if j.verdict == Verdict.REJECT:
            return StageResult(None, i, verdicts)
        # On the last round a refinement only matters if we are going to keep it.
        if i < max_rounds or keep_last_on_exhaust:
            candidate = refine(candidate, j.feedback)
    if run:
        run.log(f"stage.{name}.exhausted", rounds=max_rounds, kept=keep_last_on_exhaust)
    return StageResult(candidate if keep_last_on_exhaust else None, max_rounds, verdicts)
