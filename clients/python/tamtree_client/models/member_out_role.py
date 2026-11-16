from enum import Enum


class MemberOutRole(str, Enum):
    ADMIN = "admin"
    EDITOR = "editor"
    NONE = "none"
    OWNER = "owner"
    VIEWER = "viewer"

    def __str__(self) -> str:
        return str(self.value)
