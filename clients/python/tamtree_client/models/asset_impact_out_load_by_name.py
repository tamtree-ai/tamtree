from enum import Enum


class AssetImpactOutLoadByName(str, Enum):
    MISSING = "missing"
    REPOINTS = "repoints"
    UNCHANGED = "unchanged"

    def __str__(self) -> str:
        return str(self.value)
