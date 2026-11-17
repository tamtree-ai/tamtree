"""authz-framework A3: the permission table reproduces the role ladder exactly.

`fixtures/authz_snapshot.json` was generated once, at the authz-framework
branch point (`3cd51016`, commit `5cd836a4`), from the role matrix and scope
table this framework replaced. It is never regenerated: these tests compare
today's route table, role sets and key narrowing against that record, so a
change of who may call what fails here rather than shipping silently.
"""

import json
from pathlib import Path

import pytest
from tamtree_kernel.hooks import Grants, WorkspaceContext
from tamtree_server.app import create_app
from tamtree_server.authz import ROUTE_TABLE, Authz, RoleTablePolicy
from tamtree_server.key_scopes import key_grants
from tamtree_server.permissions import ANY_MEMBER, FIXED_ROLES, IMPLIED, ROLE_PERMISSIONS

from .test_api_keys import _v1_api_routes

SNAPSHOT = json.loads((Path(__file__).parent / "fixtures" / "authz_snapshot.json").read_text())

# Routes added after the snapshot was frozen, with the roles each must reach.
# The golden file stays untouched; a new route is reviewed here instead, so
# who may call it is still a deliberate, visible decision.
ADDED_SINCE_SNAPSHOT: dict[str, list[str]] = {
    "GET /api/search": ["viewer", "editor", "admin", "owner"],  # search-box S2
    "GET /api/search/recent": ["viewer", "editor", "admin", "owner"],  # search-box S2
    "POST /api/search/recent": ["viewer", "editor", "admin", "owner"],  # search-box S2
}
EXPECTED_API: dict[str, list[str]] = {**SNAPSHOT["api"], **ADDED_SINCE_SNAPSHOT}


def _authz(role: str) -> Authz:
    ctx = WorkspaceContext(workspace_id="ws", principal="user:u", role=role, scopes=[])
    return Authz(ctx, Grants(workspace=ROLE_PERMISSIONS[role]), resource_scoped=False)


def test_the_route_table_has_the_snapshots_keys() -> None:
    assert {f"{m} {p}" for m, p in ROUTE_TABLE} == set(EXPECTED_API)


@pytest.mark.parametrize("role", FIXED_ROLES)
def test_each_role_reaches_exactly_the_routes_it_did(role: str) -> None:
    authz = _authz(role)
    drift: list[str] = []
    for (method, path), rule in ROUTE_TABLE.items():
        allowed = rule.permission == ANY_MEMBER or authz.can(rule.permission)
        if allowed != (role in EXPECTED_API[f"{method} {path}"]):
            drift.append(f"{method} {path}: {rule.permission} -> {allowed}")
    assert not drift, "\n".join(drift)


def test_any_member_is_only_where_every_role_was_allowed() -> None:
    for (method, path), rule in ROUTE_TABLE.items():
        if rule.permission == ANY_MEMBER:
            assert EXPECTED_API[f"{method} {path}"] == list(FIXED_ROLES)
        assert not rule.wide, "phase 1 marks no route wide (A6 does)"


def test_v1_routes_declare_the_scopes_they_did() -> None:
    declared: dict[str, str | None] = {}
    for route in _v1_api_routes(create_app()):
        scopes = [
            required
            for dep in route.dependencies
            if (required := getattr(dep.dependency, "required_scope", None)) is not None
        ]
        for method in (route.methods or set()) - {"HEAD", "OPTIONS"}:
            declared[f"{method} {route.path_format}"] = scopes[0] if scopes else None
    assert declared == SNAPSHOT["v1"]


@pytest.mark.parametrize("role", FIXED_ROLES)
async def test_a_single_scope_key_holds_it_exactly_when_its_creator_could(role: str) -> None:
    for scope, minimum in SNAPSHOT["scope_min_role"].items():
        grants = await key_grants(RoleTablePolicy(), "ws", "creator", role, [scope])
        expected = FIXED_ROLES.index(role) >= FIXED_ROLES.index(minimum)
        assert (scope in grants.workspace) is expected, f"{scope} for a {role}'s key"


def test_implications_match() -> None:
    assert {k: list(v) for k, v in IMPLIED.items()} == SNAPSHOT["implied"]
