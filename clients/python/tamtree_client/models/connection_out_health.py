from enum import Enum


class ConnectionOutHealth(str, Enum):
    DEGRADED = "degraded"
    HEALTHY = "healthy"
    OPEN = "open"

    def __str__(self) -> str:
        return str(self.value)
