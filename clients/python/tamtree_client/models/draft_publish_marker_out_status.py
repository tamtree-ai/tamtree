from enum import Enum


class DraftPublishMarkerOutStatus(str, Enum):
    ARCHIVED = "archived"
    BLOCKED = "blocked"
    PENDING_GATE = "pending_gate"
    PUBLISHED = "published"

    def __str__(self) -> str:
        return str(self.value)
