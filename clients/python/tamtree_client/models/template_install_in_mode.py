from enum import Enum


class TemplateInstallInMode(str, Enum):
    INSTALL = "install"
    PROMOTE = "promote"

    def __str__(self) -> str:
        return str(self.value)
