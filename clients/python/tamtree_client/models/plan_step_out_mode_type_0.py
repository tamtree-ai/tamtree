from enum import Enum


class PlanStepOutModeType0(str, Enum):
    BLOCKED = "blocked"
    DRY_RUN = "dry_run"
    LIVE = "live"

    def __str__(self) -> str:
        return str(self.value)
