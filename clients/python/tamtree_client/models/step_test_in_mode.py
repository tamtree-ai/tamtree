from enum import Enum


class StepTestInMode(str, Enum):
    DRY_RUN = "dry_run"
    LIVE = "live"
    PINNED = "pinned"

    def __str__(self) -> str:
        return str(self.value)
