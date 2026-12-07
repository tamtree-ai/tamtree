from enum import Enum


class ProbeResultKeywordType0(str, Enum):
    FILTER = "filter"
    NONE = "none"
    SCORED = "scored"

    def __str__(self) -> str:
        return str(self.value)
