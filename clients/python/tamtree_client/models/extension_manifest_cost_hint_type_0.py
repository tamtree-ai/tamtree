from enum import Enum


class ExtensionManifestCostHintType0(str, Enum):
    FREE = "free"
    LLM_PER_CHUNK = "llm_per_chunk"
    LLM_PER_QUERY = "llm_per_query"
    PAID_API = "paid_api"

    def __str__(self) -> str:
        return str(self.value)
