"""Plugin contract-test bases and fakes (§20.5).

Subclass the base for the Protocol you implement, override its `make_*`
factory and name the subclass `Test...`; `tamtree plugin test` runs exactly
these suites. Requires the `testing` extra
(`pip install tamtree-plugin-sdk[testing]`).
"""

from tamtree_plugin_sdk.testing.contracts import (
    CredentialProviderContract,
    CuratedBackendContract,
    EmbeddingProviderContract,
    EvalJudgeContract,
    GuardrailDetectorContract,
    KnowledgeSourceContract,
    MemoryStoreContract,
    NodeContract,
    RerankerContract,
    SkillSourceContract,
    TelemetryExporterContract,
    ToolRuntimeContract,
    VectorStoreAdapterContract,
)
from tamtree_plugin_sdk.testing.fakes import (
    FakeExecutionContext,
    FakeIndexer,
    FakeIngestContext,
    FakeRetriever,
)
from tamtree_plugin_sdk.testing.node_test_kit import (
    Cassette,
    FakeContext,
    NodeTestKit,
    RecordingTransport,
)
from tamtree_plugin_sdk.testing.registrar import RecordingRegistrar, Registration

__all__ = [
    "Cassette",
    "CredentialProviderContract",
    "CuratedBackendContract",
    "EmbeddingProviderContract",
    "EvalJudgeContract",
    "FakeContext",
    "FakeExecutionContext",
    "FakeIndexer",
    "FakeIngestContext",
    "FakeRetriever",
    "GuardrailDetectorContract",
    "KnowledgeSourceContract",
    "MemoryStoreContract",
    "NodeContract",
    "NodeTestKit",
    "RecordingRegistrar",
    "RecordingTransport",
    "Registration",
    "RerankerContract",
    "SkillSourceContract",
    "TelemetryExporterContract",
    "ToolRuntimeContract",
    "VectorStoreAdapterContract",
]
