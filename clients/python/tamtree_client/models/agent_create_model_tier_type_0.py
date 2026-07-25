from enum import Enum


class AgentCreateModelTierType0(str, Enum):
    BALANCED = "balanced"
    DEEP = "deep"
    FAST = "fast"

    def __str__(self) -> str:
        return str(self.value)
