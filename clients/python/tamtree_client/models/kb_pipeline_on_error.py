from enum import Enum


class KbPipelineOnError(str, Enum):
    FAIL = "fail"
    FALLBACK = "fallback"

    def __str__(self) -> str:
        return str(self.value)
