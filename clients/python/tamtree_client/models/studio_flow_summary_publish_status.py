from enum import Enum


class StudioFlowSummaryPublishStatus(str, Enum):
    BLOCKED = "blocked"
    IDLE = "idle"
    PENDING_GATE = "pending_gate"

    def __str__(self) -> str:
        return str(self.value)
