from enum import Enum


class PlanOptionOutSource(str, Enum):
    CASE = "case"
    PREVIEW = "preview"
    REUSE = "reuse"
    RUN = "run"
    SEND = "send"
    STOP = "stop"

    def __str__(self) -> str:
        return str(self.value)
