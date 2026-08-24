"""Apps — the deployable unit and its immutable versions (D16 batch 6, D-RT8).

Two properties carry this surface, and both are the kind that pass by accident
until the day they matter:

1. **A published version never changes.** An App node pinned to `app@3` must
   mean the same bytes in a year. That is enforced as a GRANT in the migration,
   not as a convention in the API, so it is tested against the database role
   the API actually connects as.
2. **Republishing identical bytes is not a new version.** "Merge to main = new
   App version" gets wired to every push, and most pushes change nothing an App
   cares about. If each one minted a version, the picker would fill with twins
   and Pipeline B would rebuild the same image forever.

Per-role authorization is covered generically by the authz-matrix suite via the
routes' `STUDIO_AUTHZ_MATRIX` entries.
"""

import base64
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk import PluginRegistry
from tamtree_server.app import create_app
from tamtree_server.apps import content_hash
from tamtree_server.auth import AuthDeps
from tamtree_server.crypto import EnvelopeCrypto
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}
ROOT_KEY = b"\x09" * 32

MANIFEST: dict[str, Any] = {
    "name": "pricing",
    "language": "python",
    "entrypoints": ["price_order"],
    "packages": [{"name": "httpx", "version": "0.27.0"}],
}


def _files(**contents: str) -> dict[str, str]:
    return {
        path: base64.b64encode(body.encode()).decode()
        for path, body in (
            contents or {"main.py": "def price_order(items):\n    return items\n"}
        ).items()
    }


@pytest.fixture(scope="module")
def registry() -> PluginRegistry:
    reg = PluginRegistry()
    reg.discover()
    return reg


@pytest.fixture
def app(app_engine: AsyncEngine, registry: PluginRegistry) -> FastAPI:
    return create_app(
        V1Deps(
            db=app_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            crypto=EnvelopeCrypto(ROOT_KEY),
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="apps-test-secret-0123456789abc"),
    )


@pytest.fixture
async def api(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        register = await client.post(
            "/api/auth/register",
            json={
                "name": "App Publisher",
                "email": f"apps-{uuid.uuid4().hex[:10]}@example.com",
                "password": "correct horse ok",
            },
            headers=CSRF,
        )
        assert register.status_code == 201, register.text
        yield client


async def _create_app(api: httpx.AsyncClient, **overrides: Any) -> dict[str, Any]:
    body = {
        "slug": f"pricing-{uuid.uuid4().hex[:8]}",
        "name": "Pricing engine",
        "language": "python",
        **overrides,
    }
    resp = await api.post("/api/apps", json=body, headers=CSRF)
    assert resp.status_code == 201, resp.text
    return dict(resp.json())


async def _publish(
    api: httpx.AsyncClient, app_id: str, *, files: dict[str, str] | None = None, **extra: Any
) -> httpx.Response:
    return await api.post(
        f"/api/apps/{app_id}/versions",
        json={"manifest": MANIFEST, "files": files if files is not None else _files(), **extra},
        headers=CSRF,
    )


# --- the resource -------------------------------------------------------------


async def test_creating_an_app_records_it_without_publishing_anything(
    api: httpx.AsyncClient,
) -> None:
    """An App is identity. It has no code until a version is published, and the
    listing says so rather than implying a version exists."""
    created = await _create_app(api)
    assert created["latest_version"] is None

    listed = await api.get("/api/apps", headers=CSRF)
    assert listed.status_code == 200, listed.text
    assert [row["id"] for row in listed.json()] == [created["id"]]


async def test_a_slug_is_a_name_rather_than_a_suggestion(api: httpx.AsyncClient) -> None:
    created = await _create_app(api)
    clash = await api.post(
        "/api/apps",
        json={"slug": created["slug"], "name": "Another", "language": "python"},
        headers=CSRF,
    )
    assert clash.status_code == 409, clash.text


async def test_a_git_app_needs_its_binding(api: httpx.AsyncClient) -> None:
    """`source_kind='git'` without a repo is a binding that will never fire —
    refused at creation rather than discovered when no webhook ever arrives."""
    resp = await api.post(
        "/api/apps",
        json={"slug": "no-repo", "name": "No repo", "language": "python", "source_kind": "git"},
        headers=CSRF,
    )
    assert resp.status_code == 422, resp.text
    assert resp.json()["error"]["code"] == "invalid_source"


# --- publishing ---------------------------------------------------------------


async def test_publishing_records_a_pending_version_and_does_not_claim_to_run_it(
    api: httpx.AsyncClient,
) -> None:
    """Pipeline B builds; this surface only records. A 201 that reported `ready`
    would be describing an image nobody has built."""
    created = await _create_app(api)
    resp = await _publish(api, created["id"])
    assert resp.status_code == 201, resp.text

    body = resp.json()
    assert body["version"] == 1
    assert body["status"] == "pending"
    assert body["image_digest"] is None
    assert body["entrypoints"] == ["price_order"]
    assert body["created"] is True


async def test_republishing_the_same_bytes_returns_the_same_version(
    api: httpx.AsyncClient,
) -> None:
    """The property that makes "merge to main = new App version" safe to wire to
    every push: a CI run that changed nothing costs a lookup, not a build, and
    the workflows pinned to that version keep meaning what they meant."""
    created = await _create_app(api)
    first = await _publish(api, created["id"])
    again = await _publish(api, created["id"])

    assert again.status_code == 201, again.text
    assert again.json()["version"] == first.json()["version"] == 1
    assert again.json()["created"] is False

    versions = await api.get(f"/api/apps/{created['id']}/versions", headers=CSRF)
    assert len(versions.json()) == 1


async def test_changed_bytes_are_a_new_version(api: httpx.AsyncClient) -> None:
    created = await _create_app(api)
    await _publish(api, created["id"])
    second = await _publish(
        api, created["id"], files=_files(**{"main.py": "def price_order(items):\n    return []\n"})
    )
    assert second.json()["version"] == 2
    assert second.json()["created"] is True


async def test_the_listing_reports_the_latest_version_without_storing_a_pointer(
    api: httpx.AsyncClient,
) -> None:
    """There is deliberately no `current_version` column — a floating pointer
    would be dispatched against, and then a merge to main would change a running
    workflow. `latest_version` is a query for a human reading a list."""
    created = await _create_app(api)
    await _publish(api, created["id"])
    await _publish(api, created["id"], files=_files(**{"main.py": "x = 2\n"}))

    listed = await api.get("/api/apps", headers=CSRF)
    assert listed.json()[0]["latest_version"] == 2


# --- what a manifest may say --------------------------------------------------


@pytest.mark.parametrize(
    ("manifest", "fragment"),
    [
        ({"entrypoints": ["run"], "typo_key": 1}, "unknown key"),
        ({"entrypoints": []}, "at least one entrypoint"),
        ({"entrypoints": ["not a function"]}, "not a valid function name"),
        ({"entrypoints": ["run", "run"]}, "declared twice"),
        ({"entrypoints": ["run"], "language": "javascript"}, "fixed at creation"),
        ({"entrypoints": ["run"], "memory_mb": 999999}, "must be between"),
    ],
)
async def test_a_bad_manifest_is_refused_in_words_a_developer_can_act_on(
    api: httpx.AsyncClient, manifest: dict[str, Any], fragment: str
) -> None:
    created = await _create_app(api)
    resp = await api.post(
        f"/api/apps/{created['id']}/versions",
        json={"manifest": manifest, "files": _files()},
        headers=CSRF,
    )
    assert resp.status_code == 422, resp.text
    assert fragment in resp.json()["error"]["message"]


@pytest.mark.parametrize(
    "path", ["../escape.py", "/etc/passwd", "a/../../b.py", "windows\\path.py"]
)
async def test_a_path_that_escapes_the_build_context_is_refused(
    api: httpx.AsyncClient, path: str
) -> None:
    """A build context is written to a filesystem, so `../` in a path is a
    traversal against the builder. Refused at the edge, where the caller can
    still be told which file."""
    created = await _create_app(api)
    resp = await _publish(api, created["id"], files={path: base64.b64encode(b"x").decode()})
    assert resp.status_code == 422, resp.text
    assert resp.json()["error"]["code"] == "invalid_files"


async def test_content_that_is_not_base64_is_refused(api: httpx.AsyncClient) -> None:
    created = await _create_app(api)
    resp = await _publish(api, created["id"], files={"main.py": "not base64!!"})
    assert resp.status_code == 422, resp.text


async def test_publishing_to_an_app_in_another_workspace_is_a_404(
    api: httpx.AsyncClient,
) -> None:
    resp = await _publish(api, str(uuid.uuid4()))
    assert resp.status_code == 404, resp.text


# --- the content hash ---------------------------------------------------------


def test_the_content_hash_delimits_every_field() -> None:
    """Without the length in the digest, `{"a": b"xy"}` and `{"a": b"x", "b":
    b"y"}` can be made to hash alike by choosing paths whose concatenations
    agree — a collision an attacker controls both sides of, and a way to publish
    one tree under another's identity."""
    assert content_hash({"a": b"xy"}) != content_hash({"a": b"x", "b": b"y"})
    assert content_hash({"ab": b"c"}) != content_hash({"a": b"bc"})


def test_the_content_hash_does_not_depend_on_enumeration_order() -> None:
    assert content_hash({"a.py": b"1", "b.py": b"2"}) == content_hash({"b.py": b"2", "a.py": b"1"})


# --- immutability is a grant --------------------------------------------------


async def test_the_app_role_cannot_rewrite_a_published_version(
    api: httpx.AsyncClient, app_engine: AsyncEngine
) -> None:
    """The promise an App node depends on, enforced where it cannot be argued
    with. `tamtree_app` — the role the API connects as — holds INSERT and DELETE
    on `app_versions` and no UPDATE at all, so "just fix the manifest on v3" is
    a permission denied rather than a code review someone might wave through.
    """
    created = await _create_app(api)
    published = await _publish(api, created["id"])
    version_id = published.json()["id"]

    async with app_engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"),
            {"ws": str((await api.get("/api/auth/me", headers=CSRF)).json()["workspace_id"])},
        )
        with pytest.raises(ProgrammingError, match="permission denied"):
            await conn.execute(
                text("UPDATE app_versions SET content_hash = 'tampered' WHERE id = :id"),
                {"id": version_id},
            )


async def test_the_engine_role_may_write_only_what_it_built(
    api: httpx.AsyncClient, engine_role_engine: AsyncEngine
) -> None:
    """Pipeline B runs in the engine worker and writes down what it built. It
    has no business rewriting the manifest an author published, and the
    column-scoped grant is what makes that a fact rather than a comment."""
    created = await _create_app(api)
    published = await _publish(api, created["id"])
    version_id = published.json()["id"]
    workspace_id = str((await api.get("/api/auth/me", headers=CSRF)).json()["workspace_id"])

    async with engine_role_engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        await conn.execute(
            text(
                "UPDATE app_versions SET status = 'ready',"
                " image_digest = 'sha256:abc', built_at = now() WHERE id = :id"
            ),
            {"id": version_id},
        )
        with pytest.raises(ProgrammingError, match="permission denied"):
            await conn.execute(
                text("UPDATE app_versions SET entrypoints = ARRAY['other'] WHERE id = :id"),
                {"id": version_id},
            )
