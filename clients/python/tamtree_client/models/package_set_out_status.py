from enum import Enum


class PackageSetOutStatus(str, Enum):
    FAILED = "failed"
    READY = "ready"
    RESOLVING = "resolving"

    def __str__(self) -> str:
        return str(self.value)
