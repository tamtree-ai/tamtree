from enum import Enum


class KbAnswerRequestOrder(str, Enum):
    EDGES = "edges"
    RANK = "rank"

    def __str__(self) -> str:
        return str(self.value)
