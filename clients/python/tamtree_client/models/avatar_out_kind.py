from enum import Enum


class AvatarOutKind(str, Enum):
    INITIALS = "initials"
    PHOTO = "photo"
    PRESET = "preset"

    def __str__(self) -> str:
        return str(self.value)
