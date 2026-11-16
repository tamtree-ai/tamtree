from enum import Enum


class FeedbackListOutSource(str, Enum):
    END_USER = "end_user"
    STUDIO = "studio"

    def __str__(self) -> str:
        return str(self.value)
