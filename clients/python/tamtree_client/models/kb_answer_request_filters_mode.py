from enum import Enum


class KbAnswerRequestFiltersMode(str, Enum):
    MERGE = "merge"
    REPLACE = "replace"

    def __str__(self) -> str:
        return str(self.value)
