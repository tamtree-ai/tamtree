"""Who is calling, and what their role allows.

`require_workspace` is the dependency behind every session route: it resolves
the signed-in member or raises the 401 envelope. `role_at_least` and
`require_role` read the viewer < editor < admin < owner ladder; an unknown or
missing role never passes.
"""

from tamtree_kernel.hooks import WorkspaceContext

from tamtree_server.api_errors import ApiError
from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.authz import require_role, role_at_least

__all__ = [
    "ApiError",
    "WorkspaceContext",
    "WorkspaceDep",
    "require_role",
    "require_workspace",
    "role_at_least",
]
