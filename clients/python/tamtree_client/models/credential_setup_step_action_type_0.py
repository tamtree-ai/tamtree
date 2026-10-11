from enum import Enum


class CredentialSetupStepActionType0(str, Enum):
    AUTHORIZE = "authorize"
    TEST = "test"

    def __str__(self) -> str:
        return str(self.value)
