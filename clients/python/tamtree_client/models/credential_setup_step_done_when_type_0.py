from enum import Enum


class CredentialSetupStepDoneWhenType0(str, Enum):
    AUTHORIZED = "authorized"
    FIELDS = "fields"
    NEVER = "never"

    def __str__(self) -> str:
        return str(self.value)
