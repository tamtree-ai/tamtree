"""Kernel contract-test bases and fakes (D17).

The plugin-family bases, `NodeTestKit` and the plugin fakes are in
`tamtree_plugin_sdk.testing`. What is here covers what only the application
implements (S7, C3) and the engine's own context (C1).
Requires the `testing` extra (`pip install tamtree-kernel[testing]`).
"""

from tamtree_kernel.testing.contracts import (
    AssetStoreContract,
    AuditSinkContract,
    AuthorizationPolicyContract,
    AuthProviderContract,
    EntitlementGateContract,
    IdempotencyStoreContract,
    PromotionApproverContract,
    WorkspaceResolverContract,
    WorkspaceSpanRouterContract,
)
from tamtree_kernel.testing.fakes import FakeRunContext

__all__ = [
    "AssetStoreContract",
    "AuditSinkContract",
    "AuthProviderContract",
    "AuthorizationPolicyContract",
    "EntitlementGateContract",
    "FakeRunContext",
    "IdempotencyStoreContract",
    "PromotionApproverContract",
    "WorkspaceResolverContract",
    "WorkspaceSpanRouterContract",
]
