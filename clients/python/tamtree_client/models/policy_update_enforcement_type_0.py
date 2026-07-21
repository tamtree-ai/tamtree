from enum import Enum


class PolicyUpdateEnforcementType0(str, Enum):
    ADVISORY = "advisory"
    MANDATORY = "mandatory"

    def __str__(self) -> str:
        return str(self.value)
