"""§17.7 `ee/` hook interfaces.

Plugins register implementations via entry-point group `tamtree.plugins`;
core resolves at startup through the §17.8 registry (last registration wins;
OSS defaults otherwise — see P0.6 `tamtree_kernel.registry`).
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
    """One audit-log record (§7 audit trail; OSS default sink = audit_log table)."""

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
    async def check(self, workspace_id: str, feature: str) -> bool: ...  # OSS default: True


@runtime_checkable
class AuditSink(Protocol):
    async def record(self, entry: AuditEntry) -> None: ...  # OSS default: audit_log table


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
    """Supplies a member's grants (authz-framework). OSS default: the server's
    fixed-role table. An application hook, never a plugin one."""

    #: False when grants never vary by project: the core then skips every
    #: project lookup, so the default policy costs no query.
    resource_scoped: bool

    async def grants(self, workspace_id: str, user_id: str, role: str | None) -> Grants: ...
