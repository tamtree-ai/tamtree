from enum import Enum


class SeedFromRunMockType0(str, Enum):
    ALL = "all"
    NONE = "none"
    SIDE_EFFECTING = "side_effecting"

    def __str__(self) -> str:
        return str(self.value)
