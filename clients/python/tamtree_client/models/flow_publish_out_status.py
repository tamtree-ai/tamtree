from enum import Enum


class FlowPublishOutStatus(str, Enum):
    PENDING_GATE = "pending_gate"
    PUBLISHED = "published"

    def __str__(self) -> str:
        return str(self.value)
