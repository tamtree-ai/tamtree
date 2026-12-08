from enum import Enum


class AgentUsageReferenceRole(str, Enum):
    LEAD = "lead"
    MEMBER = "member"
    STEP = "step"

    def __str__(self) -> str:
        return str(self.value)
