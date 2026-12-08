from enum import Enum


class RunDefinitionOutSource(str, Enum):
    SNAPSHOT = "snapshot"
    VERSION = "version"

    def __str__(self) -> str:
        return str(self.value)
