from enum import Enum


class SchemaDriftKind(str, Enum):
    EXTRA = "extra"
    MISSING = "missing"
    TYPE_CHANGED = "type_changed"

    def __str__(self) -> str:
        return str(self.value)
