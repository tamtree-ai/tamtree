"""Tamtree MCP M1.2/M1.3: the scope table — implications and role narrowing."""

from tamtree_server.key_scopes import SCOPE_MIN_ROLE, effective_scopes, scopes_above_role
from tamtree_server.v1 import V1_SCOPES


def test_every_v1_scope_has_a_minimum_role() -> None:
    assert set(SCOPE_MIN_ROLE) == set(V1_SCOPES)


def test_write_flows_still_carries_the_routes_it_had() -> None:
    """Additive split: a key minted before `draft:flows`/`read:workspace`
    existed keeps reading and saving flows."""
    scopes = effective_scopes(["write:flows"], None)
    assert {"write:flows", "draft:flows", "read:workspace"} <= set(scopes)


def test_draft_flows_does_not_imply_publishing() -> None:
    scopes = effective_scopes(["draft:flows"], None)
    assert "write:flows" not in scopes
    assert "read:workspace" in scopes


def test_a_key_shrinks_to_its_creators_current_role() -> None:
    declared = ["read:workspace", "draft:flows", "write:settings", "manage:keys", "admin"]
    assert effective_scopes(declared, "owner") == effective_scopes(declared, None)
    assert set(effective_scopes(declared, "admin")) >= {"write:settings", "manage:keys", "admin"}
    editor = effective_scopes(declared, "editor")
    assert "draft:flows" in editor
    assert not {"write:settings", "manage:keys", "admin"} & set(editor)
    viewer = effective_scopes(declared, "viewer")
    assert viewer == ["read:workspace"]


def test_an_unknown_role_keeps_nothing() -> None:
    assert effective_scopes(["read:runs"], "stranger") == []


def test_mint_check_names_what_the_role_cannot_grant() -> None:
    assert scopes_above_role(["run:flow", "write:settings"], "editor") == ["write:settings"]
    assert scopes_above_role(["admin"], "owner") == []
    assert scopes_above_role(["read:runs"], "viewer") == []
