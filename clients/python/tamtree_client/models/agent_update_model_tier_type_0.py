from enum import Enum


class AgentUpdateModelTierType0(str, Enum):
    BALANCED = "balanced"
    DEEP = "deep"
    FAST = "fast"

    def __str__(self) -> str:
        return str(self.value)
