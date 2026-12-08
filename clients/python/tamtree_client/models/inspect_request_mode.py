from enum import Enum


class InspectRequestMode(str, Enum):
    INSTALL = "install"
    PROMOTE = "promote"

    def __str__(self) -> str:
        return str(self.value)
