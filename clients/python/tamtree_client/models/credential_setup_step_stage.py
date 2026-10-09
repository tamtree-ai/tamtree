from enum import Enum


class CredentialSetupStepStage(str, Enum):
    CREATE = "create"
    SETUP = "setup"

    def __str__(self) -> str:
        return str(self.value)
