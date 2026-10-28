"""Plugin contract-test bases and fakes (§20.5).

Subclass the base for the Protocol you implement, override its `make_*`
factory and name the subclass `Test...`; `tamtree plugin test` runs exactly
these suites. Requires the `testing` extra
(`pip install tamtree-plugin-sdk[testing]`).
"""

from tamtree_plugin_sdk.testing.contracts import (
    CredentialProviderContract,
    CredentialSetupProviderContract,
    CuratedBackendContract,
    EmbeddingProviderContract,
    EvalJudgeContract,
    FunctionProviderContract,
    FunctionScenario,
    GuardrailDetectorContract,
    KnowledgeProviderContract,
    KnowledgeSourceContract,
    MemoryStoreContract,
    NodeContract,
    RecordSourceContract,
    RerankerContract,
    SkillSourceContract,
    TelemetryExporterContract,
    ToolRuntimeContract,
    VectorStoreAdapterContract,
)
from tamtree_plugin_sdk.testing.fakes import (
    FakeExecutionContext,
    FakeFunctionConnection,
    FakeIndexer,
    FakeIngestContext,
    FakeRetriever,
    FakeSetupContext,
)
from tamtree_plugin_sdk.testing.knowledge import InMemoryKnowledgeProvider
from tamtree_plugin_sdk.testing.node_test_kit import (
    Cassette,
    FakeContext,
    NodeTestKit,
    RecordingTransport,
)
from tamtree_plugin_sdk.testing.records import InMemoryRecordSource
from tamtree_plugin_sdk.testing.registrar import RecordingRegistrar, Registration

__all__ = [
    "Cassette",
    "CredentialProviderContract",
    "CredentialSetupProviderContract",
    "CuratedBackendContract",
    "EmbeddingProviderContract",
    "EvalJudgeContract",
    "FakeContext",
    "FakeExecutionContext",
    "FakeFunctionConnection",
    "FakeIndexer",
    "FakeIngestContext",
    "FakeRetriever",
    "FakeSetupContext",
    "FunctionProviderContract",
    "FunctionScenario",
    "GuardrailDetectorContract",
    "InMemoryKnowledgeProvider",
    "InMemoryRecordSource",
    "KnowledgeProviderContract",
    "KnowledgeSourceContract",
    "MemoryStoreContract",
    "NodeContract",
    "NodeTestKit",
    "RecordSourceContract",
    "RecordingRegistrar",
    "RecordingTransport",
    "Registration",
    "RerankerContract",
    "SkillSourceContract",
    "TelemetryExporterContract",
    "ToolRuntimeContract",
    "VectorStoreAdapterContract",
]
