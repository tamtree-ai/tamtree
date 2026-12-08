from enum import Enum


class ApiKeyScopeHeldOutHeld(str, Enum):
    PROJECTS = "projects"
    WORKSPACE = "workspace"

    def __str__(self) -> str:
        return str(self.value)
