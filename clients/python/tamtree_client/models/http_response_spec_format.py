from enum import Enum


class HttpResponseSpecFormat(str, Enum):
    BYTES = "bytes"
    CSV = "csv"
    JSON = "json"
    JSONL = "jsonl"
    TEXT = "text"

    def __str__(self) -> str:
        return str(self.value)
