from enum import Enum


class CaseIssueKind(str, Enum):
    SETTING_INVALID = "setting_invalid"
    SETTING_UNKNOWN = "setting_unknown"
    STEP_REMOVED = "step_removed"
    STEP_TYPE_CHANGED = "step_type_changed"
    STUB_PORT_UNKNOWN = "stub_port_unknown"
    VARIABLE_UNDECLARED = "variable_undeclared"

    def __str__(self) -> str:
        return str(self.value)
