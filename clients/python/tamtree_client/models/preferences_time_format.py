from enum import Enum


class PreferencesTimeFormat(str, Enum):
    AUTO = "auto"
    VALUE_1 = "12h"
    VALUE_2 = "24h"

    def __str__(self) -> str:
        return str(self.value)
