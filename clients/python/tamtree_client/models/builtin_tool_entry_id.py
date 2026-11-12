from enum import Enum


class BuiltinToolEntryId(str, Enum):
    CODE_RUN = "code_run"
    CURRENT_DATETIME = "current_datetime"
    HTTP_REQUEST = "http_request"
    WEB_FETCH = "web_fetch"
    WEB_SEARCH = "web_search"

    def __str__(self) -> str:
        return str(self.value)
