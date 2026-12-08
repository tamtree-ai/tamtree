from enum import Enum


class AssetOutSource(str, Enum):
    GENERATED = "generated"
    UPLOADED = "uploaded"

    def __str__(self) -> str:
        return str(self.value)
