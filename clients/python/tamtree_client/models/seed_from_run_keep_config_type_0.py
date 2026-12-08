from enum import Enum


class SeedFromRunKeepConfigType0(str, Enum):
    ALL = "all"
    DIFFERENCES = "differences"
    NONE = "none"

    def __str__(self) -> str:
        return str(self.value)
