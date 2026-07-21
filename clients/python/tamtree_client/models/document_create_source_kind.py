from enum import Enum


class DocumentCreateSourceKind(str, Enum):
    UPLOAD = "upload"
    URL = "url"

    def __str__(self) -> str:
        return str(self.value)
