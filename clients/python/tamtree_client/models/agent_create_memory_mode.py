from enum import Enum


class AgentCreateMemoryMode(str, Enum):
    CONVERSATION = "conversation"
    LONG_TERM = "long_term"
    NONE = "none"
    SUMMARY = "summary"

    def __str__(self) -> str:
        return str(self.value)
