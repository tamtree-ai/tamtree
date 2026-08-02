from enum import Enum


class VariableSpecType(str, Enum):
    BOOLEAN = "boolean"
    JSON = "json"
    NUMBER = "number"
    STRING = "string"

    def __str__(self) -> str:
        return str(self.value)
