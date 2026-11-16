from enum import Enum


class ExtensionOutHealthType0(str, Enum):
    DEGRADED = "degraded"
    HEALTHY = "healthy"
    OPEN = "open"

    def __str__(self) -> str:
        return str(self.value)
