from enum import Enum


class PlanStepOutHow(str, Enum):
    MOCKED = "mocked"
    PINNED = "pinned"
    RECORDED = "recorded"
    RUN = "run"
    SKIPPED = "skipped"

    def __str__(self) -> str:
        return str(self.value)
