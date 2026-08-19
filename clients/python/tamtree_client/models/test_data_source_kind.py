from enum import Enum


class TestDataSourceKind(str, Enum):
    CAPTURED = "captured"
    LAST_DELIVERY = "last_delivery"
    MANUAL = "manual"
    PREVIOUS_RUN = "previous_run"

    def __str__(self) -> str:
        return str(self.value)
