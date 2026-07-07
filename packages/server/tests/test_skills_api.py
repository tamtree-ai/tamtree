"""P4.8 skills API tests."""

import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk import PluginRegistry
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}

CLEAN_SKILL = """---
name: hello-skill
description: A harmless skill.
---

# Hello

Do helpful things.
"""

QUARANTINED_SKILL = """---
name: leaky-skill
description: Has a secret.
---

AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
"""

AWS_KEY = "AKIAIOSFODNN7EXAMPLE"


@pytest.fixture
def ws_app(app_engine: AsyncEngine) -> FastAPI:
    return create_app(
        V1Deps(
            db=app_engine,
            registry=PluginRegistry(),
            workspace_id=str(uuid.uuid4()),
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="ws3-test-secret-0123456789abcdef"),
    )


@pytest.fixture
async def api(ws_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=ws_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        register = await client.post(
            "/api/auth/register",
            json={
                "name": "Skills Tester",
                "email": f"skills-{uuid.uuid4().hex[:10]}@example.com",
                "password": "correct horse ok",
            },
            headers=CSRF,
        )
        assert register.status_code == 201, register.text
        yield client


async def test_create_clean_skill(api: httpx.AsyncClient) -> None:
    create = await api.post("/api/skills", json={"content_md": CLEAN_SKILL}, headers=CSRF)
    assert create.status_code == 201, create.text
    skill = create.json()
    assert skill["name"] == "hello-skill"
    assert skill["description"] == "A harmless skill."
    assert skill["scan_status"] == "clean"
    assert skill["scan_findings"] == []
    assert skill["version"] == 1
    assert skill["skill_version_id"]

    listed = await api.get("/api/skills")
    assert listed.status_code == 200
    assert any(item["id"] == skill["id"] for item in listed.json()["items"])


async def test_create_quarantined_skill(api: httpx.AsyncClient) -> None:
    create = await api.post("/api/skills", json={"content_md": QUARANTINED_SKILL}, headers=CSRF)
    assert create.status_code == 201, create.text
    skill = create.json()
    assert skill["scan_status"] == "quarantined"
    assert any(finding["rule"] == "aws_access_key_id" for finding in skill["scan_findings"])
    for finding in skill["scan_findings"]:
        assert AWS_KEY not in finding["detail"]


async def test_create_missing_frontmatter_rejected(api: httpx.AsyncClient) -> None:
    create = await api.post(
        "/api/skills",
        json={"content_md": "# Just markdown\n"},
        headers=CSRF,
    )
    assert create.status_code == 422


async def test_patch_bumps_version_and_updates_name(api: httpx.AsyncClient) -> None:
    create = await api.post("/api/skills", json={"content_md": CLEAN_SKILL}, headers=CSRF)
    assert create.status_code == 201, create.text
    skill_id = create.json()["id"]

    updated_content = """---
name: renamed-skill
description: Updated description.
---

# Updated

Still harmless.
"""
    updated = await api.patch(
        f"/api/skills/{skill_id}",
        json={"content_md": updated_content},
        headers=CSRF,
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["version"] == 2
    assert body["name"] == "renamed-skill"
    assert body["description"] == "Updated description."
    assert body["scan_status"] == "clean"
    assert body["scan_findings"] == []


async def test_patch_clean_to_quarantined(api: httpx.AsyncClient) -> None:
    create = await api.post("/api/skills", json={"content_md": CLEAN_SKILL}, headers=CSRF)
    assert create.status_code == 201, create.text
    skill_id = create.json()["id"]

    updated = await api.patch(
        f"/api/skills/{skill_id}",
        json={"content_md": QUARANTINED_SKILL},
        headers=CSRF,
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["version"] == 2
    assert body["scan_status"] == "quarantined"
    assert any(finding["rule"] == "aws_access_key_id" for finding in body["scan_findings"])


async def test_delete_skill(api: httpx.AsyncClient) -> None:
    create = await api.post("/api/skills", json={"content_md": CLEAN_SKILL}, headers=CSRF)
    assert create.status_code == 201, create.text
    skill_id = create.json()["id"]

    deleted = await api.delete(f"/api/skills/{skill_id}", headers=CSRF)
    assert deleted.status_code == 204

    listed = await api.get("/api/skills")
    assert listed.status_code == 200
    assert listed.json()["items"] == []
