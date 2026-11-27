"""§17.7 application hook interfaces (the seams of architecture §8.3).

Plugins register implementations via entry-point group `tamtree.plugins`;
core resolves at startup through the §17.8 registry (last registration wins;
Core defaults otherwise — see P0.6 `tamtree_kernel.registry`).
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from fastapi import APIRouter, Request


def _utcnow() -> datetime:
    return datetime.now(UTC)


class WorkspaceContext(BaseModel):
    workspace_id: str
    principal: str  # "user:{id}" | "apikey:{id}" | "visitor:{id}"
    role: str | None
    scopes: list[str]


class AuditEntry(BaseModel):
    """One audit-log record (§7 audit trail; core default sink = audit_log table)."""

    ts: datetime = Field(default_factory=_utcnow)
    workspace_id: str | None = None
    principal: str | None = None
    action: str
    resource_type: str | None = None
    resource_id: str | None = None
    detail: dict[str, Any] = Field(default_factory=dict)


@runtime_checkable
class WorkspaceResolver(Protocol):
    async def resolve(self, request: "Request") -> WorkspaceContext: ...  # raises 401/403


@runtime_checkable
class AuthProvider(Protocol):
    def routers(self) -> list["APIRouter"]: ...  # login/callback routes

    async def authenticate(self, request: "Request") -> WorkspaceContext | None: ...


@runtime_checkable
class EntitlementGate(Protocol):
    async def check(self, workspace_id: str, feature: str) -> bool: ...  # Core default: True


@runtime_checkable
class AuditSink(Protocol):
    async def record(self, entry: AuditEntry) -> None: ...  # Core default: audit_log table


class Grants(BaseModel):
    """What one member holds in one workspace (authz-framework, ruling R1).

    Built by the `AuthorizationPolicy`, read only by the core's evaluator. The
    policy says *what* a member holds; the core decides every request from it,
    so a policy can never build a decision or a list filter of its own."""

    model_config = ConfigDict(frozen=True)

    #: Permission names held on every resource in the workspace.
    workspace: frozenset[str]
    #: Project id -> permission names held there in addition. Only
    #: `project`-kind names count; the core strips the rest.
    by_project: dict[str, frozenset[str]] = Field(default_factory=dict)


@runtime_checkable
class AuthorizationPolicy(Protocol):
    """Supplies a member's grants (authz-framework). Core default: the server's
    fixed-role table. An application hook, never a plugin one."""

    #: False when grants never vary by project: the core then skips every
    #: project lookup, so the default policy costs no query.
    resource_scoped: bool

    async def grants(self, workspace_id: str, user_id: str, role: str | None) -> Grants: ...


class PromotionReview(BaseModel):
    """What a `PromotionApprover` is shown: a candidate whose evaluation gates
    have all passed."""

    workspace_id: str
    flow_id: str
    version_id: str
    candidate_version: int
    eval_score: float | None = None


@runtime_checkable
class PromotionApprover(Protocol):
    """Decides whether a gate-passing candidate goes live now (licensing S6).

    Asked only after every evaluation gate has passed, so it can hold a
    publish but never publish one a gate refused. `True` publishes; `False`
    holds it: the version stays `pending_gate` and the flow's active version
    does not move. Community default: always `True`."""

    async def review(self, review: PromotionReview) -> bool: ...


@runtime_checkable
class WorkspaceSpanRouter(Protocol):
    """Sends a workspace's spans to destinations the workspace chose (S10).

    The core asks it once, after the application extension has booted, for
    span processors to add beside the operator's own pipeline, and asks it on
    every span whether that workspace's spans may carry prompt text. Both are
    synchronous: they run while a span is being made. Processors are typed
    `Any` because the kernel does not import OpenTelemetry. Community
    default: no processors, never content."""

    def span_processors(self) -> list[Any]: ...

    def wants_content(self, workspace_id: str) -> bool: ...
