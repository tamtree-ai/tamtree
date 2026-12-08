from enum import Enum


class HttpPaginationSpecMode(str, Enum):
    CURSOR = "cursor"
    NONE = "none"
    OFFSET = "offset"
    PAGE = "page"

    def __str__(self) -> str:
        return str(self.value)
