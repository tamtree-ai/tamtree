from enum import Enum


class PublishStatusOutStatus(str, Enum):
    ARCHIVED = "archived"
    BLOCKED = "blocked"
    NONE = "none"
    PENDING_GATE = "pending_gate"
    PUBLISHED = "published"

    def __str__(self) -> str:
        return str(self.value)
