"""Tamtree MCP M1.2/M1.3: what an API key may actually do.

A key's authority is its declared scopes, widened by the implications below
(so a key minted before a scope existed keeps working), then narrowed to what
the person who minted it may do *today*. Demote that person and their keys
shrink on the next request; remove them and their keys stop verifying. This is
the GitHub fine-grained-PAT model: a token is never more than its owner.

`effective_scopes` is pure, so the table is tested without a database; the
membership lookup lives in `auth.api_key_context`.
"""

from collections.abc import Iterable

from tamtree_server.authz import ROLE_ORDER

__all__ = [
    "IMPLIED_SCOPES",
    "SCOPE_MIN_ROLE",
    "effective_scopes",
    "scopes_above_role",
]

#: The lowest membership role whose keys may hold each scope. Mirrors the
#: studio matrix (`authz.py`): reads are viewer, building and running are
#: editor, workspace configuration and key management are admin.
SCOPE_MIN_ROLE: dict[str, str] = {
    "read:workspace": "viewer",
    "read:runs": "viewer",
    "read:usage": "viewer",
    "read:assets": "viewer",
    "read:apps": "viewer",
    "draft:flows": "editor",
    "run:flow": "editor",
    "write:flows": "editor",
    "write:skills": "editor",
    "write:credentials": "editor",
    "publish:app": "editor",
    "write:settings": "admin",
    "manage:keys": "admin",
    "admin": "admin",
}

#: Scopes that carry others. `write:flows` predates the split into reading,
#: drafting and publishing, and its routes (list, get, save) moved to the
#: narrower scopes; implying them keeps every existing key and CI job working.
IMPLIED_SCOPES: dict[str, tuple[str, ...]] = {
    "write:flows": ("draft:flows", "read:workspace"),
    "draft:flows": ("read:workspace",),
    "write:skills": ("read:workspace",),
    "write:credentials": ("read:workspace",),
    "write:settings": ("read:workspace",),
}


def _expand(scopes: Iterable[str]) -> list[str]:
    out: list[str] = []
    pending = list(scopes)
    while pending:
        scope = pending.pop(0)
        if scope in out:
            continue
        out.append(scope)
        pending.extend(IMPLIED_SCOPES.get(scope, ()))
    return out


def _allowed(scope: str, role: str) -> bool:
    minimum = SCOPE_MIN_ROLE.get(scope)
    if minimum is None:  # unknown to the table: only the top role keeps it
        minimum = "admin"
    return ROLE_ORDER.get(role, -1) >= ROLE_ORDER[minimum]


def effective_scopes(scopes: Iterable[str], role: str | None) -> list[str]:
    """The key's declared scopes plus what they imply, minus anything the
    creator's current `role` could not hold. `role=None` means the key has no
    recorded creator (minted before M1) and is not narrowed."""
    expanded = _expand(scopes)
    if role is None:
        return expanded
    return [scope for scope in expanded if _allowed(scope, role)]


def scopes_above_role(scopes: Iterable[str], role: str) -> list[str]:
    """The requested scopes `role` may not put on a key (mint-time check)."""
    return [scope for scope in scopes if not _allowed(scope, role)]
