"""App-DB access: engine factory, tenant session scope (§10.3), bootstrap."""

from tamtree_server.db.bootstrap import DEFAULT_WORKSPACE_SLUG, ensure_default_workspace
from tamtree_server.db.engine import (
    create_engine,
    create_session_factory,
    require_non_superuser,
    workspace_session,
)

__all__ = [
    "DEFAULT_WORKSPACE_SLUG",
    "create_engine",
    "create_session_factory",
    "ensure_default_workspace",
    "require_non_superuser",
    "workspace_session",
]
