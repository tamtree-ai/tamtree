"""App-DB access: engine factory, tenant session scope (§10.3), bootstrap."""

from tamtree_server.db.bootstrap import (
    DEFAULT_WORKSPACE_SLUG,
    ensure_default_workspace,
    find_default_workspace,
    resolve_default_workspace,
)
from tamtree_server.db.engine import (
    create_engine,
    create_session_factory,
    require_non_superuser,
    workspace_session,
)
from tamtree_server.db.preflight import (
    SKIP_ENV_VAR,
    SchemaDriftError,
    check_schema_revision,
    head_revision,
    packaged_heads,
)
from tamtree_server.db.tenant import set_app_setting, set_tenant, tenant_tx

__all__ = [
    "DEFAULT_WORKSPACE_SLUG",
    "SKIP_ENV_VAR",
    "SchemaDriftError",
    "check_schema_revision",
    "create_engine",
    "create_session_factory",
    "ensure_default_workspace",
    "find_default_workspace",
    "head_revision",
    "packaged_heads",
    "require_non_superuser",
    "resolve_default_workspace",
    "set_app_setting",
    "set_tenant",
    "tenant_tx",
    "workspace_session",
]
