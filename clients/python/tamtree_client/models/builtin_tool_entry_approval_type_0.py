from enum import Enum


class BuiltinToolEntryApprovalType0(str, Enum):
    AFTER_UNTRUSTED_CONTENT = "after_untrusted_content"
    ALWAYS = "always"
    NEVER = "never"

    def __str__(self) -> str:
        return str(self.value)
