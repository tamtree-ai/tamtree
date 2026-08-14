from enum import Enum


class StepContractOutSampleSourceType0(str, Enum):
    PINNED = "pinned"
    RUN = "run"
    TRIGGER = "trigger"

    def __str__(self) -> str:
        return str(self.value)
