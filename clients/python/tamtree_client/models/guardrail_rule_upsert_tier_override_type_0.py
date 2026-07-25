from enum import Enum


class GuardrailRuleUpsertTierOverrideType0(str, Enum):
    ASYNC = "async"
    INLINE = "inline"

    def __str__(self) -> str:
        return str(self.value)
