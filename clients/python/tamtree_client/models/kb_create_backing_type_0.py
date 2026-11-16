from enum import Enum


class KbCreateBackingType0(str, Enum):
    PROVIDER = "provider"
    VECTOR_STORE = "vector_store"

    def __str__(self) -> str:
        return str(self.value)
