from enum import Enum


class StepContractOutProvenanceType0(str, Enum):
    AUTHORED = "authored"
    DECLARED = "declared"
    INFERRED = "inferred"
    OBSERVED = "observed"

    def __str__(self) -> str:
        return str(self.value)
