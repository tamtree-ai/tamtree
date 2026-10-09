from enum import Enum


class NoticeBlockTone(str, Enum):
    ERROR = "error"
    INFO = "info"
    WARN = "warn"

    def __str__(self) -> str:
        return str(self.value)
