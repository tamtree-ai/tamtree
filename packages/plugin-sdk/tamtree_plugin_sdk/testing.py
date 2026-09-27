"""Contract-test bases, fakes, and the node test kit for plugin authors (§20.5).

Subclass the `*Contract` base matching the Protocol you implement, override
its `make_*` factory, and name the subclass `Test...` — pytest then collects
the conformance suite, and `tamtree plugin test` (P9.8) runs exactly these
suites against your plugin. Requires the `testing` extra
(`pip install tamtree-plugin-sdk[testing]`).
"""

from tamtree_sdk.testing import AssetStoreContract as AssetStoreContract
from tamtree_sdk.testing import AuditSinkContract as AuditSinkContract
from tamtree_sdk.testing import AuthProviderContract as AuthProviderContract
from tamtree_sdk.testing import Cassette as Cassette
from tamtree_sdk.testing import CredentialProviderContract as CredentialProviderContract
from tamtree_sdk.testing import CuratedBackendContract as CuratedBackendContract
from tamtree_sdk.testing import EmbeddingProviderContract as EmbeddingProviderContract
from tamtree_sdk.testing import EntitlementGateContract as EntitlementGateContract
from tamtree_sdk.testing import EvalJudgeContract as EvalJudgeContract
from tamtree_sdk.testing import FakeContext as FakeContext
from tamtree_sdk.testing import FakeExecutionContext as FakeExecutionContext
from tamtree_sdk.testing import FakeIndexer as FakeIndexer
from tamtree_sdk.testing import FakeIngestContext as FakeIngestContext
from tamtree_sdk.testing import FakeRetriever as FakeRetriever
from tamtree_sdk.testing import GuardrailDetectorContract as GuardrailDetectorContract
from tamtree_sdk.testing import IdempotencyStoreContract as IdempotencyStoreContract
from tamtree_sdk.testing import KnowledgeSourceContract as KnowledgeSourceContract
from tamtree_sdk.testing import MemoryStoreContract as MemoryStoreContract
from tamtree_sdk.testing import NodeContract as NodeContract
from tamtree_sdk.testing import NodeTestKit as NodeTestKit
from tamtree_sdk.testing import RecordingTransport as RecordingTransport
from tamtree_sdk.testing import RerankerContract as RerankerContract
from tamtree_sdk.testing import SkillSourceContract as SkillSourceContract
from tamtree_sdk.testing import TelemetryExporterContract as TelemetryExporterContract
from tamtree_sdk.testing import ToolRuntimeContract as ToolRuntimeContract
from tamtree_sdk.testing import VectorStoreAdapterContract as VectorStoreAdapterContract
from tamtree_sdk.testing import WorkspaceResolverContract as WorkspaceResolverContract

__all__ = [
    "AssetStoreContract",
    "AuditSinkContract",
    "AuthProviderContract",
    "Cassette",
    "CredentialProviderContract",
    "CuratedBackendContract",
    "EmbeddingProviderContract",
    "EntitlementGateContract",
    "EvalJudgeContract",
    "FakeContext",
    "FakeExecutionContext",
    "FakeIndexer",
    "FakeIngestContext",
    "FakeRetriever",
    "GuardrailDetectorContract",
    "IdempotencyStoreContract",
    "KnowledgeSourceContract",
    "MemoryStoreContract",
    "NodeContract",
    "NodeTestKit",
    "RecordingTransport",
    "RerankerContract",
    "SkillSourceContract",
    "TelemetryExporterContract",
    "ToolRuntimeContract",
    "VectorStoreAdapterContract",
    "WorkspaceResolverContract",
]
