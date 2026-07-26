from enum import Enum


class ExtensionManifestTier(str, Enum):
    CODE = "code"
    DECLARATIVE = "declarative"

    def __str__(self) -> str:
        return str(self.value)
