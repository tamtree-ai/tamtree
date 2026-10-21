from enum import Enum


class StepTestOutStatus(str, Enum):
    FAILED = "failed"
    NEEDS_RUN = "needs_run"
    SUCCEEDED = "succeeded"

    def __str__(self) -> str:
        return str(self.value)
