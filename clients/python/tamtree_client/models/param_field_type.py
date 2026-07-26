from enum import Enum


class ParamFieldType(str, Enum):
    AGENT_REFERENCE = "agent_reference"
    BOOLEAN = "boolean"
    CODE = "code"
    COLLECTION = "collection"
    CREDENTIAL = "credential"
    JSON = "json"
    MULTI_OPTIONS = "multi_options"
    NOTICE = "notice"
    NUMBER = "number"
    OPTIONS = "options"
    STRING = "string"

    def __str__(self) -> str:
        return str(self.value)
