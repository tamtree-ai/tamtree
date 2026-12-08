from enum import Enum


class NodeSettingsOnError(str, Enum):
    CONTINUE = "continue"
    ERROR_OUTPUT = "error_output"
    STOP = "stop"

    def __str__(self) -> str:
        return str(self.value)
