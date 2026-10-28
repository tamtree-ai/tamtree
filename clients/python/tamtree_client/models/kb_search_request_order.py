from enum import Enum


class KbSearchRequestOrder(str, Enum):
    EDGES = "edges"
    RANK = "rank"

    def __str__(self) -> str:
        return str(self.value)
