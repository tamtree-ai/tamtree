from enum import Enum


class PolicyCreateEnforcement(str, Enum):
    ADVISORY = "advisory"
    MANDATORY = "mandatory"

    def __str__(self) -> str:
        return str(self.value)
