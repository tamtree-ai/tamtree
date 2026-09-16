"""Wave C — the community catalog's registry configuration (C1).

Two settings decide whether this instance ever talks to a registry at all:

- `community_catalog_enabled` (workspace `settings` jsonb, default **false**)
  is the gate. **The feature is gated by this flag, never by the presence of a
  URL** — an instance ships with a working default registry URL and still
  fetches nothing until a workspace turns the flag on.
- `community_catalog_url` (same jsonb, default unset) is an optional
  per-workspace override of `Settings.registry_url`. An enterprise points it
  at their own mirror; an air-gapped org points it at a file they control
  (catalog spec §01 §6).

Both live in the workspace `settings` jsonb rather than in new columns, the
same way `guardrail_model_profile` does (0022) — no migration, and the row is
already inside the caller's RLS scope.

The fetch, signature verification and cache are C2 and land beside this.
"""

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

__all__ = [
    "ENABLED_SETTING",
    "URL_SETTING",
    "RegistryConfig",
    "read_registry_config",
    "write_registry_config",
]

ENABLED_SETTING = "community_catalog_enabled"
URL_SETTING = "community_catalog_url"

_WS = "id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"


@dataclass(frozen=True)
class RegistryConfig:
    """The effective registry configuration for one workspace."""

    enabled: bool
    url: str
    #: True when `url` came from the workspace override rather than the
    #: instance default. The settings UI renders the advanced field differently
    #: for the two, and C2 logs which one it fetched.
    url_is_override: bool


async def read_registry_config(conn: AsyncConnection, *, default_url: str) -> RegistryConfig:
    """Read the caller's workspace registry config, instance defaults filled in.

    A workspace with no `settings` keys at all reads as disabled on the
    instance default URL, which is the shipped state.
    """
    row = (
        await conn.execute(
            text(
                f"SELECT settings->>:enabled_key AS enabled, settings->>:url_key AS url"
                f" FROM workspaces WHERE {_WS}"
            ),
            {"enabled_key": ENABLED_SETTING, "url_key": URL_SETTING},
        )
    ).first()
    if row is None:
        return RegistryConfig(enabled=False, url=default_url, url_is_override=False)
    override = row.url or None
    return RegistryConfig(
        # The jsonb value is a real boolean, so `->>` renders it "true"/"false";
        # anything else (a hand-edited row, a legacy string) is not "on".
        enabled=row.enabled == "true",
        url=override or default_url,
        url_is_override=override is not None,
    )


async def write_registry_config(
    conn: AsyncConnection, *, enabled: bool, url_override: str | None
) -> None:
    """Set the gate and the URL override. `url_override=None` clears the override
    so the workspace follows the instance default again."""
    await conn.execute(
        text(
            f"UPDATE workspaces SET settings = jsonb_set(settings, :path,"
            f" to_jsonb(CAST(:value AS boolean)), true), updated_at = now() WHERE {_WS}"
        ),
        # asyncpg binds the text[] path from a Python list — a "{key}" literal
        # string raises DataError at execute time (the 0022 lesson).
        {"path": [ENABLED_SETTING], "value": enabled},
    )
    if url_override:
        await conn.execute(
            text(
                f"UPDATE workspaces SET settings = jsonb_set(settings, :path,"
                f" to_jsonb(CAST(:value AS text)), true), updated_at = now() WHERE {_WS}"
            ),
            {"path": [URL_SETTING], "value": url_override},
        )
    else:
        await conn.execute(
            text(
                f"UPDATE workspaces SET settings = settings - :key, updated_at = now() WHERE {_WS}"
            ),
            {"key": URL_SETTING},
        )
