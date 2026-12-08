from enum import Enum


class ParamFieldType(str, Enum):
    AGENT_REFERENCE = "agent_reference"
    BOOLEAN = "boolean"
    CODE = "code"
    COLLECTION = "collection"
    CREDENTIAL = "credential"
    CREW_REFERENCE = "crew_reference"
    JSON = "json"
    LOOP_BODY_REFERENCE = "loop_body_reference"
    MULTI_OPTIONS = "multi_options"
    NOTICE = "notice"
    NUMBER = "number"
    OPTIONS = "options"
    STRING = "string"

    def __str__(self) -> str:
        return str(self.value)
