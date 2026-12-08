from enum import Enum


class DraftRevisionDetailOutSource(str, Enum):
    API = "api"
    BASELINE = "baseline"
    EDITOR = "editor"
    IMPORT = "import"
    PROPOSAL = "proposal"
    PUSH = "push"
    RESTORE = "restore"
    ROLLBACK = "rollback"

    def __str__(self) -> str:
        return str(self.value)
