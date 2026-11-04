from enum import Enum


class StudioRunGroupItemKind(str, Enum):
    CONVERSATION = "conversation"
    RUN = "run"

    def __str__(self) -> str:
        return str(self.value)
