"""Dummy implementations run through the §17.8 extension-family contract bases."""

from collections.abc import AsyncIterator
from typing import Any, ClassVar, Literal

from tamtree_kernel.testing import IdempotencyStoreContract
from tamtree_plugin_sdk import (
    CredentialProvider,
    DetectorVerdict,
    GuardrailContext,
    IngestContext,
    JudgeScore,
    KnowledgeSource,
    MemoryRecord,
    MemoryStore,
    SkillDocument,
    SkillSource,
    SourceDocument,
)
from tamtree_plugin_sdk.testing import (
    CredentialProviderContract,
    EvalJudgeContract,
    GuardrailDetectorContract,
    KnowledgeSourceContract,
    MemoryStoreContract,
    SkillSourceContract,
)


class DummyDetector:
    name: ClassVar[str] = "dummy"
    passes: ClassVar[frozenset[Literal["in", "out"]]] = frozenset({"in", "out"})

    async def check(self, text: str, ctx: GuardrailContext) -> DetectorVerdict:
        if "@" in text:
            return DetectorVerdict(action="redact", redacted_text=text.replace("@", "[at]"))
        return DetectorVerdict(action="allow")


class TestGuardrailDetectorContract(GuardrailDetectorContract):
    def make_detector(self) -> DummyDetector:
        return DummyDetector()


class DummyJudge:
    name: ClassVar[str] = "dummy-judge"

    async def score(
        self, rubric: str, input: str, output: str, context: dict[str, Any]
    ) -> JudgeScore:
        return JudgeScore(score=4.0, rationale="output matches the rubric")


class TestEvalJudgeContract(EvalJudgeContract):
    def make_judge(self) -> DummyJudge:
        return DummyJudge()


class DummyMemoryStore:
    def __init__(self) -> None:
        self._rows: dict[tuple[str, str, str], list[MemoryRecord]] = {}

    async def write(self, workspace_id: str, record: MemoryRecord) -> None:
        self._rows.setdefault((workspace_id, record.scope, record.scope_key), []).append(record)

    async def recall(
        self,
        workspace_id: str,
        scope: str,
        scope_key: str,
        query_embedding: list[float],
        k: int,
    ) -> list[MemoryRecord]:
        return list(self._rows.get((workspace_id, scope, scope_key), []))[:k]

    async def erase(self, workspace_id: str, *, scope_key: str | None = None) -> None:
        for key in list(self._rows):
            if key[0] == workspace_id and (scope_key is None or key[2] == scope_key):
                del self._rows[key]


class TestMemoryStoreContract(MemoryStoreContract):
    def make_store(self) -> DummyMemoryStore:
        return DummyMemoryStore()


class DummyKnowledgeSource:
    kind: ClassVar[str] = "upload"

    async def fetch(
        self, config: dict[str, Any], ctx: IngestContext
    ) -> AsyncIterator[SourceDocument]:
        content_ref = await ctx.put_object(b"# Handbook\n", "text/markdown")

        async def generate() -> AsyncIterator[SourceDocument]:
            yield SourceDocument(
                uri="upload://handbook.md", mime_type="text/markdown", content_ref=content_ref
            )

        return generate()


class TestKnowledgeSourceContract(KnowledgeSourceContract):
    def make_source(self) -> DummyKnowledgeSource:
        return DummyKnowledgeSource()


class DummySkillSource:
    kind: ClassVar[str] = "inline"

    async def fetch(self, config: dict[str, Any]) -> list[SkillDocument]:
        return [SkillDocument(name="escalation-policy", content_md="# Escalation\nBe kind.")]


class TestSkillSourceContract(SkillSourceContract):
    def make_source(self) -> DummySkillSource:
        return DummySkillSource()


class DummyCredentialProvider:
    def __init__(self) -> None:
        self._rows: dict[tuple[str, str], dict[str, str]] = {}

    async def get(
        self, workspace_id: str, credential_id: str, *, run_id: str | None = None
    ) -> dict[str, str]:
        return dict(self._rows[(workspace_id, credential_id)])

    async def put(self, workspace_id: str, credential_id: str, data: dict[str, str]) -> None:
        self._rows[(workspace_id, credential_id)] = dict(data)

    async def delete(self, workspace_id: str, credential_id: str) -> None:
        self._rows.pop((workspace_id, credential_id), None)


class TestCredentialProviderContract(CredentialProviderContract):
    def make_provider(self) -> DummyCredentialProvider:
        return DummyCredentialProvider()


class DummyIdempotencyStore:
    def __init__(self) -> None:
        self._rows: dict[str, dict[str, Any]] = {}

    async def get(self, key: str) -> dict[str, Any] | None:
        row = self._rows.get(key)
        return dict(row) if row is not None else None

    async def put(self, key: str, result: dict[str, Any], ttl_s: int) -> None:
        self._rows[key] = dict(result)


class TestIdempotencyStoreContract(IdempotencyStoreContract):
    def make_store(self) -> DummyIdempotencyStore:
        return DummyIdempotencyStore()


def test_dummies_satisfy_runtime_checkable_protocols() -> None:
    assert isinstance(DummyMemoryStore(), MemoryStore)
    assert isinstance(DummyKnowledgeSource(), KnowledgeSource)
    assert isinstance(DummySkillSource(), SkillSource)
    assert isinstance(DummyCredentialProvider(), CredentialProvider)
