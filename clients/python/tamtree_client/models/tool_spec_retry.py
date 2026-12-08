from enum import Enum


class ToolSpecRetry(str, Enum):
    IDEMPOTENT = "idempotent"
    SIDE_EFFECT = "side_effect"

    def __str__(self) -> str:
        return str(self.value)
