"""Core-default-shaped dummies through the §17.7 ee/ hook contract bases."""

from fastapi import APIRouter, Request
from tamtree_kernel import AuditEntry, WorkspaceContext
from tamtree_kernel.defaults import AutoPromotionApprover, NoWorkspaceSpanRouter
from tamtree_kernel.testing import (
    AuditSinkContract,
    AuthProviderContract,
    EntitlementGateContract,
    PromotionApproverContract,
    WorkspaceResolverContract,
    WorkspaceSpanRouterContract,
)


class DummyResolver:
    async def resolve(self, request: Request) -> WorkspaceContext:
        return WorkspaceContext(
            workspace_id="ws_default", principal="user:u1", role="owner", scopes=["*"]
        )


class TestWorkspaceResolverContract(WorkspaceResolverContract):
    def make_resolver(self) -> DummyResolver:
        return DummyResolver()


class DummyAuthProvider:
    def routers(self) -> list[APIRouter]:
        return []

    async def authenticate(self, request: Request) -> WorkspaceContext | None:
        return None


class TestAuthProviderContract(AuthProviderContract):
    def make_provider(self) -> DummyAuthProvider:
        return DummyAuthProvider()


class AllowAllGate:
    async def check(self, workspace_id: str, feature: str) -> bool:
        return True


class TestEntitlementGateContract(EntitlementGateContract):
    def make_gate(self) -> AllowAllGate:
        return AllowAllGate()


class RecordingAuditSink:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    async def record(self, entry: AuditEntry) -> None:
        self.entries.append(entry)


class TestAuditSinkContract(AuditSinkContract):
    def make_sink(self) -> RecordingAuditSink:
        return RecordingAuditSink()


class TestPromotionApproverContract(PromotionApproverContract):
    def make_approver(self) -> AutoPromotionApprover:
        return AutoPromotionApprover()


class TestWorkspaceSpanRouterContract(WorkspaceSpanRouterContract):
    def make_router(self) -> NoWorkspaceSpanRouter:
        return NoWorkspaceSpanRouter()


def test_the_default_router_adds_nothing_and_never_wants_content() -> None:
    router = NoWorkspaceSpanRouter()
    assert router.span_processors() == []
    assert router.wants_content("ws_a") is False
