from enum import Enum


class StudioTestRunInScopeType0(str, Enum):
    FLOW = "flow"
    FROM = "from"
    STEP = "step"

    def __str__(self) -> str:
        return str(self.value)
