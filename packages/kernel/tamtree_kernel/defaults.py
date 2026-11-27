"""Core default implementations of the §17.7 ee/ hooks.

Registered via the `tamtree.plugins` entry point declared by tamtree-kernel
itself; any later registration by the application wins (§17.7). Only the
application may register hooks — a plugin's registrar refuses them (D17 S7) —
so this unwraps its registrar, as the kernel's own code may.
`NullAuthProvider` / `DefaultWorkspaceResolver` are dev-grade placeholders —
real session auth replaces their registration at P2.2.
"""

import logging
from typing import TYPE_CHECKING, Any

from tamtree_kernel.hooks import AuditEntry, PromotionReview, WorkspaceContext

if TYPE_CHECKING:
    from fastapi import APIRouter, Request
    from tamtree_plugin_sdk.registrar import PluginRegistrar

logger = logging.getLogger("tamtree.audit")

DEFAULT_WORKSPACE_ID = "00000000-0000-0000-0000-000000000000"


class NullAuthProvider:
    def routers(self) -> list["APIRouter"]:
        return []

    async def authenticate(self, request: "Request") -> WorkspaceContext | None:
        return None


class DefaultWorkspaceResolver:
    """Resolves every request to the bootstrap default workspace (dev-only)."""

    def __init__(self, workspace_id: str = DEFAULT_WORKSPACE_ID) -> None:
        self._workspace_id = workspace_id

    async def resolve(self, request: "Request") -> WorkspaceContext:
        return WorkspaceContext(
            workspace_id=self._workspace_id,
            principal="user:dev",
            role="owner",
            scopes=["*"],
        )


class AllowAllEntitlementGate:
    async def check(self, workspace_id: str, feature: str) -> bool:
        return True


class LoggingAuditSink:
    """Structured-log sink; the server's `PgAuditSink` (audit_log table)
    replaces this registration at API/worker boot (P9.5, SEC-H1)."""

    async def record(self, entry: AuditEntry) -> None:
        logger.info(
            "audit action=%s workspace=%s principal=%s resource=%s/%s",
            entry.action,
            entry.workspace_id,
            entry.principal,
            entry.resource_type,
            entry.resource_id,
        )


class AutoPromotionApprover:
    """The community approver: a candidate that passed its gates goes live."""

    async def review(self, review: PromotionReview) -> bool:
        return True


class NoWorkspaceSpanRouter:
    """The community router: no workspace destinations, so no processor is
    added, nothing polls, and no span carries content on a workspace's behalf."""

    def span_processors(self) -> list[Any]:
        return []

    def wants_content(self, workspace_id: str) -> bool:
        return False


def register(registrar: "PluginRegistrar") -> None:
    from tamtree_kernel.registry import unwrap_registrar

    registry = unwrap_registrar(registrar)
    registry.register_hook("auth_provider", NullAuthProvider())
    registry.register_hook("workspace_resolver", DefaultWorkspaceResolver())
    registry.register_hook("entitlement_gate", AllowAllEntitlementGate())
    registry.register_hook("audit_sink", LoggingAuditSink())
    registry.register_hook("promotion_approver", AutoPromotionApprover())
    registry.register_hook("workspace_span_router", NoWorkspaceSpanRouter())
