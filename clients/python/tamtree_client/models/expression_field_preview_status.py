from enum import Enum


class ExpressionFieldPreviewStatus(str, Enum):
    ERROR = "error"
    OK = "ok"
    STATIC = "static"
    WARNING = "warning"

    def __str__(self) -> str:
        return str(self.value)
