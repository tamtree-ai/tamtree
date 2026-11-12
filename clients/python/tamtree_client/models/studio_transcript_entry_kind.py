from enum import Enum


class StudioTranscriptEntryKind(str, Enum):
    ANSWER = "answer"
    ERROR = "error"
    NOTICE = "notice"
    QUESTION = "question"
    USER = "user"

    def __str__(self) -> str:
        return str(self.value)
