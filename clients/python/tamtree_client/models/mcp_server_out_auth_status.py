from enum import Enum


class McpServerOutAuthStatus(str, Enum):
    LINKED = "linked"
    PUBLIC = "public"
    UNLINKED = "unlinked"

    def __str__(self) -> str:
        return str(self.value)
