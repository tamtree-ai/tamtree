from enum import Enum


class FlowDefinitionFlowType(str, Enum):
    CREW = "crew"
    PIPELINE = "pipeline"

    def __str__(self) -> str:
        return str(self.value)
