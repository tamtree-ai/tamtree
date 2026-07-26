from enum import Enum


class HttpAuthSpecKind(str, Enum):
    BASIC = "basic"
    BEARER = "bearer"
    HEADER = "header"
    QUERY = "query"

    def __str__(self) -> str:
        return str(self.value)
