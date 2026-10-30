from enum import Enum


class PlanGateOutReason(str, Enum):
    NO_DATA = "no_data"
    NO_SAVED_OUTPUT = "no_saved_output"
    SENT_NOTHING = "sent_nothing"

    def __str__(self) -> str:
        return str(self.value)
