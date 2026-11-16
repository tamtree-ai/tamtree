from enum import Enum


class EmailSettingsBodySecurity(str, Enum):
    NONE = "none"
    SSL = "ssl"
    STARTTLS = "starttls"

    def __str__(self) -> str:
        return str(self.value)
