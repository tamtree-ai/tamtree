from enum import Enum


class CaseIssueFixType0(str, Enum):
    DROP_SETTING = "drop_setting"
    FORGET_STEP = "forget_step"
    REMOVE_STUB = "remove_stub"
    REMOVE_VARIABLE = "remove_variable"
    STUB_MAIN_PORT = "stub_main_port"
    USE_WORKFLOW_VALUE = "use_workflow_value"

    def __str__(self) -> str:
        return str(self.value)
