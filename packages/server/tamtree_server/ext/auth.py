"""Who is calling, and what they may do.

`require_workspace` is the dependency behind every session route: it resolves
the signed-in member or raises the 401 envelope. `AuthzDep` gives a handler the
caller's `Authz`, the only place access is decided: `authz.can(permission)`,
`authz.require(permission, ref)`. An extension never compares role names
(ADR 0027).
"""

from tamtree_kernel.hooks import WorkspaceContext

from tamtree_server.api_errors import ApiError
from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.authz import Authz, AuthzDep, ResourceRef

__all__ = [
    "ApiError",
    "Authz",
    "AuthzDep",
    "ResourceRef",
    "WorkspaceContext",
    "WorkspaceDep",
    "require_workspace",
]
