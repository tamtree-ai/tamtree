"""P8.4 (WS6) acceptance for the public widget runtime `/v1/widgets/{id}`:

- **origin allowlist (SEC-E4):** a disallowed `Origin` → 403 at session mint;
  a `"*"` widget accepts any origin.
- **visitor token (SEC-E4):** a forged/foreign/expired `vt_` → 401; an
  `Origin` that does not match the token claim → 403.
- **per-widget rate limit:** a second message within the window → 429.
- **end-to-end:** session → conversation → message → SSE stream to
  `run_complete`, with the visitor bound as an `end_users` identity so the run
  is an untrusted channel (§6.8).

Runs the real crew vertical in injected mode (API → Postgres → Temporal
time-skipping → tq-crew worker) exactly like `test_conversations`.
"""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator, Callable
from typing import Any, ClassVar

import httpx
import pytest
from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine import TQ_CREW, EngineSettings, InMemoryObjectStore, RuntimeContext
from tamtree_engine.temporal import create_worker
from tamtree_sdk import NodeManifest, PluginRegistry
from tamtree_sdk.groups import GROUP_NODES
from tamtree_server.app import create_app
from tamtree_server.auth import mint_visitor_token
from tamtree_server.events import RedisRunEventStream
from tamtree_server.flowprovider import PostgresFlowProvider
from tamtree_server.ratelimit import KeyRateLimiter
from tamtree_server.runstore import PostgresRunStore
from tamtree_server.v1 import V1Deps
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

JWT_SECRET = "widget-test-secret-0123456789abcdef"
ORIGIN = "https://shop.example.com"


class AgentRootNode:
    # Registered under the real `tamtree.agent` type so §17.10 crew validation
    # recognizes the crew lead (Task 1.2) — a minimal Agent stand-in.
    manifest: ClassVar[NodeManifest] = NodeManifest.model_validate(
        {
            "name": "tamtree.agent",
            "display_name": "Agent",
            "description": "crew root",
            "category": "AI",
            "kind": "ai_root",
            "inputs": [],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )

    async def execute(self, ctx: Any) -> dict[str, list[Any]]:
        raise NotImplementedError


CREW_DEFINITION: dict[str, Any] = {
    "flow_type": "crew",
    "nodes": [{"id": "lead", "type": "tamtree.agent", "position": [0.0, 0.0], "params": {}}],
    "connections": [],
    "nodes_in_order": ["lead"],
}


class AnswerImmediatelyRunner:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def run_segment(
        self, segment: dict[str, Any], *, heartbeat: Callable[[], None]
    ) -> dict[str, Any]:
        heartbeat()
        self.calls.append(segment)
        return {"kind": "final_answer", "turns_used": 1, "answer": "done"}

    async def extract_memory(self, payload: dict[str, Any]) -> None:  # SegmentRunner protocol
        return None

    async def erase_threads(self, workspace_id: str, conversation_ids: list[str]) -> None:
        return None


@pytest.fixture(scope="module")
async def temporal_env() -> AsyncIterator[WorkflowEnvironment]:
    environment = await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    )
    try:
        yield environment
    finally:
        await environment.shutdown()


@pytest.fixture(scope="module")
def registry() -> PluginRegistry:
    reg = PluginRegistry()
    reg.discover()
    root = AgentRootNode()
    reg.register(GROUP_NODES, root.manifest.name, root, plugin="test-plugin")
    return reg


@pytest.fixture
async def workspace_id(admin_engine: AsyncEngine) -> str:
    ws_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": ws_id, "slug": f"widget-{ws_id[:8]}"},
        )
    return ws_id


@pytest.fixture
async def stack(
    temporal_env: WorkflowEnvironment,
    registry: PluginRegistry,
    engine_role_engine: AsyncEngine,
    redis_client: Redis,
    workspace_id: str,
) -> AsyncIterator[tuple[httpx.AsyncClient, AsyncEngine, str, AnswerImmediatelyRunner, FastAPI]]:
    runner = AnswerImmediatelyRunner()
    # One store shared by the API (widget uploads land here) and the worker (the
    # harness reads attachment bytes from it) so P8.7 refs round-trip end-to-end.
    object_store = InMemoryObjectStore()
    worker_ctx = RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=object_store,
        flows=PostgresFlowProvider(engine_role_engine),
        runs=PostgresRunStore(engine_role_engine),
        crew=runner,
        events=RedisRunEventStream(redis_client),
    )
    app = create_app(
        V1Deps(
            db=engine_role_engine,
            registry=registry,
            workspace_id=workspace_id,
            temporal=temporal_env.client,
            events=RedisRunEventStream(redis_client),
            object_store=object_store,
        ),
    )
    # Injected mode (no key auth on `/v1/flows`); pin the widget-token secret so
    # mint/verify agree and the direct-mint tests below can forge with it.
    app.state.widget_jwt_secret = JWT_SECRET
    transport = httpx.ASGITransport(app=app)
    async with (
        create_worker(temporal_env.client, worker_ctx, TQ_CREW),
        httpx.AsyncClient(transport=transport, base_url="http://test") as client,
    ):
        yield client, engine_role_engine, workspace_id, runner, app


async def _crew_flow(api: httpx.AsyncClient) -> str:
    flow = await api.post("/v1/flows", json={"name": "crew", "definition": CREW_DEFINITION})
    assert flow.status_code == 201, flow.text
    return str(flow.json()["id"])


async def _make_widget(
    engine: AsyncEngine,
    workspace_id: str,
    flow_id: str,
    *,
    origins: list[str],
    is_active: bool = True,
    rate_limit_rpm: int | None = None,
) -> str:
    widget_id = str(uuid.uuid4())
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        await conn.execute(
            text(
                "INSERT INTO widgets (id, workspace_id, flow_id, name, allowed_origins,"
                " config, rate_limit_rpm, is_active)"
                " VALUES (:id, :ws, :flow, :name, CAST(:origins AS jsonb),"
                " CAST(:config AS jsonb), :rpm, :active)"
            ),
            {
                "id": widget_id,
                "ws": workspace_id,
                "flow": flow_id,
                "name": "Shop assistant",
                "origins": json.dumps(origins),
                "config": json.dumps({"mode": "bubble", "greeting": "Hi!"}),
                "rpm": rate_limit_rpm,
                "active": is_active,
            },
        )
    return widget_id


def _parse_sse(payload: str) -> list[dict[str, str]]:
    frames = []
    for block in payload.strip().split("\n\n"):
        frame: dict[str, str] = {}
        for line in block.splitlines():
            key, _, value = line.partition(": ")
            frame[key] = value
        if frame:
            frames.append(frame)
    return frames


# -- config -------------------------------------------------------------------


async def test_config_is_public_and_hides_inactive(stack: Any) -> None:
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
    config = await api.get(f"/v1/widgets/{widget_id}/config")
    assert config.status_code == 200, config.text
    body = config.json()
    assert body["widget_id"] == widget_id
    assert body["type"] == "chat"
    assert body["config"]["greeting"] == "Hi!"

    assert (await api.get(f"/v1/widgets/{uuid.uuid4()}/config")).status_code == 404

    inactive = await _make_widget(engine, ws, flow_id, origins=[ORIGIN], is_active=False)
    assert (await api.get(f"/v1/widgets/{inactive}/config")).status_code == 404


# -- session mint + origin allowlist (SEC-E4) ---------------------------------


async def test_session_rejects_disallowed_origin(stack: Any) -> None:
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])

    denied = await api.post(
        f"/v1/widgets/{widget_id}/session",
        json={},
        headers={"Origin": "https://evil.example.com"},
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "forbidden"

    no_origin = await api.post(f"/v1/widgets/{widget_id}/session", json={})
    assert no_origin.status_code == 403


async def test_session_mints_token_for_allowed_origin(stack: Any) -> None:
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])

    session = await api.post(
        f"/v1/widgets/{widget_id}/session",
        json={"visitor_id": "visitor-42"},
        headers={"Origin": ORIGIN},
    )
    assert session.status_code == 201, session.text
    body = session.json()
    assert body["visitor_id"] == "visitor-42"
    assert body["token"].startswith("vt_")
    assert body["expires_in"] > 0


async def test_wildcard_origin_accepts_any(stack: Any) -> None:
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=["*"])
    session = await api.post(
        f"/v1/widgets/{widget_id}/session",
        json={},
        headers={"Origin": "https://anywhere.example.org"},
    )
    assert session.status_code == 201, session.text
    assert session.json()["token"].startswith("vt_")


# -- token verification (SEC-E4) ----------------------------------------------


async def test_forged_and_foreign_tokens_are_rejected(stack: Any) -> None:
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
    headers = {"Origin": ORIGIN}

    # No token.
    assert (
        await api.post(f"/v1/widgets/{widget_id}/conversation", headers=headers)
    ).status_code == 401
    # Garbage token.
    bad = await api.post(
        f"/v1/widgets/{widget_id}/conversation",
        headers={**headers, "Authorization": "Bearer vt_not-a-jwt"},
    )
    assert bad.status_code == 401

    # A valid token minted for a *different* widget.
    foreign = mint_visitor_token(
        JWT_SECRET,
        widget_id=str(uuid.uuid4()),
        visitor_id="v",
        workspace_id=ws,
        origin=ORIGIN,
    )
    resp = await api.post(
        f"/v1/widgets/{widget_id}/conversation",
        headers={**headers, "Authorization": f"Bearer {foreign}"},
    )
    assert resp.status_code == 401


async def test_origin_must_match_token_claim(stack: Any) -> None:
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(
        engine, ws, flow_id, origins=[ORIGIN, "https://other.example.com"]
    )
    token = mint_visitor_token(
        JWT_SECRET, widget_id=widget_id, visitor_id="v", workspace_id=ws, origin=ORIGIN
    )
    # A different (still-allowlisted) origin than the token was minted for.
    resp = await api.post(
        f"/v1/widgets/{widget_id}/conversation",
        headers={"Origin": "https://other.example.com", "Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


# -- end-to-end converse + stream ---------------------------------------------


async def _session(api: httpx.AsyncClient, widget_id: str) -> str:
    resp = await api.post(
        f"/v1/widgets/{widget_id}/session", json={"visitor_id": "e2e"}, headers={"Origin": ORIGIN}
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["token"])


async def test_converse_and_stream_to_completion(stack: Any) -> None:
    api, engine, ws, runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
    token = await _session(api, widget_id)
    auth = {"Origin": ORIGIN, "Authorization": f"Bearer {token}"}

    conv = await api.post(f"/v1/widgets/{widget_id}/conversation", headers=auth)
    assert conv.status_code == 201, conv.text
    conversation_id = conv.json()["conversation_id"]

    message = await api.post(
        f"/v1/widgets/{widget_id}/message",
        json={"conversation_id": conversation_id, "content": "hello there"},
        headers=auth,
    )
    assert message.status_code == 202, message.text
    run_id = message.json()["run_id"]

    async with api.stream(
        "GET",
        f"/v1/widgets/{widget_id}/stream",
        params={"run_id": run_id, "token": token},
        headers={"Origin": ORIGIN},
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        frames = _parse_sse((await response.aread()).decode())
    names = [frame["event"] for frame in frames]
    assert names[-1] == "run_complete"

    # The visitor was bound as an untrusted-channel end user (§6.8).
    assert runner.calls and runner.calls[0]["run"]["untrusted_channel"] is True
    async with engine.begin() as conn:
        await conn.execute(text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": ws})
        identity = (
            await conn.execute(
                text(
                    "SELECT external_id FROM end_user_identities"
                    " WHERE channel = 'widget' AND workspace_id = :ws"
                ),
                {"ws": ws},
            )
        ).first()
    assert identity is not None and identity.external_id == "e2e"


async def test_conversation_new_flag_bypasses_reuse(stack: Any) -> None:
    """Widget 'New chat' button (additive): a bare POST still reuses the
    visitor's latest thread (back-compat); `{"new": true}` always opens a
    fresh one, and a later bare POST then reuses *that* one."""
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
    token = await _session(api, widget_id)
    auth = {"Origin": ORIGIN, "Authorization": f"Bearer {token}"}

    first = await api.post(f"/v1/widgets/{widget_id}/conversation", headers=auth)
    assert first.status_code == 201, first.text
    first_id = first.json()["conversation_id"]

    reused = await api.post(f"/v1/widgets/{widget_id}/conversation", headers=auth)
    assert reused.status_code == 201, reused.text
    assert reused.json()["conversation_id"] == first_id

    fresh = await api.post(
        f"/v1/widgets/{widget_id}/conversation", json={"new": True}, headers=auth
    )
    assert fresh.status_code == 201, fresh.text
    fresh_id = fresh.json()["conversation_id"]
    assert fresh_id != first_id

    reused_fresh = await api.post(f"/v1/widgets/{widget_id}/conversation", headers=auth)
    assert reused_fresh.status_code == 201, reused_fresh.text
    assert reused_fresh.json()["conversation_id"] == fresh_id


async def test_stream_rejects_run_from_another_visitor(stack: Any) -> None:
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
    token = await _session(api, widget_id)
    # A run id this visitor never started is not streamable by them.
    resp = await api.get(
        f"/v1/widgets/{widget_id}/stream",
        params={"run_id": str(uuid.uuid4()), "token": token},
        headers={"Origin": ORIGIN},
    )
    assert resp.status_code == 404


async def test_stream_allows_missing_origin_when_claim_matches_allowlist(stack: Any) -> None:
    """Same-origin EventSource often omits Origin; the signed claim must still
    satisfy the allowlist (SEC-E4) without comparing to an empty string."""
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
    token = await _session(api, widget_id)
    auth = {"Origin": ORIGIN, "Authorization": f"Bearer {token}"}
    conv = await api.post(f"/v1/widgets/{widget_id}/conversation", headers=auth)
    conversation_id = conv.json()["conversation_id"]
    message = await api.post(
        f"/v1/widgets/{widget_id}/message",
        json={"conversation_id": conversation_id, "content": "ping"},
        headers=auth,
    )
    assert message.status_code == 202, message.text
    run_id = message.json()["run_id"]

    # No Origin header — the failure mode of same-origin EventSource via the
    # Vite proxy (and prod same-host embeds).
    resp = await api.get(
        f"/v1/widgets/{widget_id}/stream",
        params={"run_id": run_id, "token": token},
    )
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"].startswith("text/event-stream")


# -- per-widget rate limit ----------------------------------------------------


async def test_message_rate_limited_per_widget(stack: Any, redis_client: Redis) -> None:
    api, engine, ws, _runner, app = stack
    app.state.rate_limiter = KeyRateLimiter(redis_client)
    try:
        flow_id = await _crew_flow(api)
        widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN], rate_limit_rpm=1)
        token = await _session(api, widget_id)
        auth = {"Origin": ORIGIN, "Authorization": f"Bearer {token}"}
        conv = await api.post(f"/v1/widgets/{widget_id}/conversation", headers=auth)
        conversation_id = conv.json()["conversation_id"]

        first = await api.post(
            f"/v1/widgets/{widget_id}/message",
            json={"conversation_id": conversation_id, "content": "one"},
            headers=auth,
        )
        assert first.status_code == 202, first.text
        second = await api.post(
            f"/v1/widgets/{widget_id}/message",
            json={"conversation_id": conversation_id, "content": "two"},
            headers=auth,
        )
        assert second.status_code == 429
        assert second.json()["error"]["code"] == "rate_limited"
        await asyncio.sleep(0)  # let any started workflow settle
    finally:
        app.state.rate_limiter = None


# -- P8.6 security: no secret / internal strings in any widget-served payload --


async def test_no_secret_or_internal_strings_in_widget_payloads(stack: Any) -> None:
    """The public widget surface is served to an anonymous visitor on an
    untrusted origin. It must never carry the widget signing secret, and the
    public config must not leak internal identifiers or the origin allowlist
    (which would enable enumeration / partner disclosure)."""
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    # A second allowlisted origin the visitor must never learn about.
    secret_origin = "https://internal-partner.example.net"
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN, secret_origin])

    bodies: list[str] = []

    config = await api.get(f"/v1/widgets/{widget_id}/config")
    assert config.status_code == 200, config.text
    # The config payload carries ONLY display fields — no workspace_id/flow_id,
    # no allowed_origins, no rate_limit_rpm.
    assert set(config.json()) == {"widget_id", "name", "type", "config"}
    bodies.append(config.text)

    # The iframe hosted page is widget-served too.
    bodies.append((await api.get(f"/widget/{widget_id}/embed")).text)

    session = await api.post(
        f"/v1/widgets/{widget_id}/session",
        json={"visitor_id": "sec"},
        headers={"Origin": ORIGIN},
    )
    assert session.status_code == 201, session.text
    bodies.append(session.text)
    token = session.json()["token"]
    auth = {"Origin": ORIGIN, "Authorization": f"Bearer {token}"}

    conv = await api.post(f"/v1/widgets/{widget_id}/conversation", headers=auth)
    bodies.append(conv.text)
    conversation_id = conv.json()["conversation_id"]

    message = await api.post(
        f"/v1/widgets/{widget_id}/message",
        json={"conversation_id": conversation_id, "content": "hello"},
        headers=auth,
    )
    bodies.append(message.text)
    run_id = message.json()["run_id"]

    async with api.stream(
        "GET",
        f"/v1/widgets/{widget_id}/stream",
        params={"run_id": run_id, "token": token},
        headers={"Origin": ORIGIN},
    ) as response:
        bodies.append((await response.aread()).decode())

    haystack = "\n".join(bodies)
    # The widget HMAC signing secret must never traverse to a visitor.
    assert JWT_SECRET not in haystack
    # The other allowlisted origin must not leak on any widget-served payload.
    assert secret_origin not in haystack


# -- P8.7 file upload ----------------------------------------------------------


async def _upload(
    api: httpx.AsyncClient,
    widget_id: str,
    token: str,
    *,
    content_type: str,
    data: bytes,
    filename: str = "note.txt",
) -> httpx.Response:
    return await api.post(
        f"/v1/widgets/{widget_id}/upload",
        content=data,
        headers={
            "Origin": ORIGIN,
            "Authorization": f"Bearer {token}",
            "Content-Type": content_type,
            "X-Filename": filename,
        },
    )


async def test_upload_stores_and_returns_ref(stack: Any) -> None:
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
    token = await _session(api, widget_id)

    resp = await _upload(
        api, widget_id, token, content_type="text/plain", data=b"a quiet note", filename="hi.txt"
    )
    assert resp.status_code == 201, resp.text
    ref = resp.json()
    assert set(ref) == {"id", "name", "content_type", "size", "key"}
    assert ref["name"] == "hi.txt"
    assert ref["content_type"] == "text/plain"
    assert ref["size"] == len(b"a quiet note")
    # The key encodes workspace + widget + visitor so ownership is provable.
    assert ref["key"].startswith(f"widgets/{ws}/{widget_id}/e2e/")


async def test_upload_rejects_disallowed_type(stack: Any) -> None:
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
    token = await _session(api, widget_id)
    resp = await _upload(
        api, widget_id, token, content_type="application/x-msdownload", data=b"MZ..."
    )
    assert resp.status_code == 415
    assert resp.json()["error"]["code"] == "unsupported_media_type"


async def test_upload_rejects_over_size_cap(stack: Any) -> None:
    api, engine, ws, _runner, app = stack
    app.state.settings = type("S", (), {"widget_max_upload_bytes": 16})()
    try:
        flow_id = await _crew_flow(api)
        widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
        token = await _session(api, widget_id)
        resp = await _upload(api, widget_id, token, content_type="text/plain", data=b"x" * 64)
        assert resp.status_code == 413
        assert resp.json()["error"]["code"] == "payload_too_large"
    finally:
        app.state.settings = None


async def test_upload_rejects_secret_in_text(stack: Any) -> None:
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
    token = await _session(api, widget_id)
    secret = b"aws_secret_access_key = AKIAIOSFODNN7EXAMPLEwJalrXUtnFEMIK7MDENGbPxRfiCY\n"
    resp = await _upload(api, widget_id, token, content_type="text/plain", data=secret)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "secret_material_found"


async def test_message_rejects_foreign_attachment(stack: Any) -> None:
    api, engine, ws, _runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
    token = await _session(api, widget_id)
    auth = {"Origin": ORIGIN, "Authorization": f"Bearer {token}"}
    conv = await api.post(f"/v1/widgets/{widget_id}/conversation", headers=auth)
    conversation_id = conv.json()["conversation_id"]

    # A ref whose key belongs to a different visitor is refused (§6.8).
    foreign = {
        "id": str(uuid.uuid4()),
        "name": "steal.txt",
        "content_type": "text/plain",
        "size": 3,
        "key": f"widgets/{ws}/{widget_id}/someone-else/{uuid.uuid4()}",
    }
    resp = await api.post(
        f"/v1/widgets/{widget_id}/message",
        json={"conversation_id": conversation_id, "content": "hi", "attachments": [foreign]},
        headers=auth,
    )
    assert resp.status_code == 404


async def test_message_carries_own_attachment_to_crew(stack: Any) -> None:
    api, engine, ws, runner, _app = stack
    flow_id = await _crew_flow(api)
    widget_id = await _make_widget(engine, ws, flow_id, origins=[ORIGIN])
    token = await _session(api, widget_id)
    auth = {"Origin": ORIGIN, "Authorization": f"Bearer {token}"}

    up = await _upload(
        api, widget_id, token, content_type="text/csv", data=b"a,b\n1,2\n", filename="data.csv"
    )
    assert up.status_code == 201, up.text
    ref = up.json()

    conv = await api.post(f"/v1/widgets/{widget_id}/conversation", headers=auth)
    conversation_id = conv.json()["conversation_id"]
    msg = await api.post(
        f"/v1/widgets/{widget_id}/message",
        json={"conversation_id": conversation_id, "content": "look at this", "attachments": [ref]},
        headers=auth,
    )
    assert msg.status_code == 202, msg.text
    run_id = msg.json()["run_id"]
    async with api.stream(
        "GET",
        f"/v1/widgets/{widget_id}/stream",
        params={"run_id": run_id, "token": token},
        headers={"Origin": ORIGIN},
    ) as response:
        _parse_sse((await response.aread()).decode())

    # The resume payload the crew segment received carries the attachment ref.
    resume = runner.calls[0]["resume_value"]
    assert isinstance(resume, dict)
    assert resume["message"] == "look at this"
    assert resume["attachments"][0]["key"] == ref["key"]
