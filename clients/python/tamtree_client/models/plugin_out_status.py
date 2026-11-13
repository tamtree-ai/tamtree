from enum import Enum


class PluginOutStatus(str, Enum):
    FAILED = "failed"
    LOADED = "loaded"

    def __str__(self) -> str:
        return str(self.value)
