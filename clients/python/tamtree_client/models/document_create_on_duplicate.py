from enum import Enum


class DocumentCreateOnDuplicate(str, Enum):
    ASK = "ask"
    KEEP_BOTH = "keep_both"
    REPLACE = "replace"

    def __str__(self) -> str:
        return str(self.value)
