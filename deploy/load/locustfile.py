"""P10.5 load smoke — Locust. Drives the two hot production surfaces against a
running Tamtree instance:

  * webhook trigger runs  — POST /webhook/{path}          (WebhookUser)
  * chat sessions         — POST /v1/conversations[/…/messages]  (ChatUser)

Target mix (the acceptance shape): ~100 concurrent webhook runs + ~50 chat
sessions. Run headless with 150 users weighted 2:1 (see deploy/load/README.md):

  uv run --with locust locust -f deploy/load/locustfile.py \
    --host http://localhost:8000 --headless -u 150 -r 30 -t 3m

On start the harness self-provisions everything it needs (a fresh workspace, a
FakeModel profile + agent, a published webhook pipeline, and a published crew
chat flow), so it needs no seeded data and no model credentials — the crew runs
on the deterministic FakeModel. On stop it fails the run (non-zero exit) if any
request failed ("no dropped runs") or the p95 latency exceeds the budget.

P1.2 sizing mode (opt-in, additive — the acceptance gate above is unchanged):
setting `TAMTREE_LOAD_SIZING_OUT=<path>` writes a JSON dataset of the run
(per-endpoint percentiles, throughput, the provisioned ids) that
`deploy/load/sizing.py` collects alongside container and database samples. It
changes no budget and no exit code, so a sizing run and a gate run are the same
run with one extra environment variable.
"""

from __future__ import annotations

import json
import os
import time
import uuid

from locust import HttpUser, between, events, task
from locust.env import Environment

# Acceptance budgets. p95 of the accept path (webhook enqueue / chat accept) —
# override via env for slower shared runners.
P95_BUDGET_MS = float(os.environ.get("TAMTREE_LOAD_P95_MS", "1500"))
STUDIO = {"X-Tamtree-Client": "studio"}  # SEC-A4 on /api mutations
# P1.2: where to write the sizing dataset. Unset ⇒ no sizing output at all.
SIZING_OUT = os.environ.get("TAMTREE_LOAD_SIZING_OUT")

WEBHOOK_FLOW = {
    "api_version": "tamtree.dev/v1",
    "flow_type": "pipeline",
    "nodes": [
        {"id": "hook", "type": "tamtree.webhook_trigger", "position": [0.0, 0.0], "params": {}},
        {
            "id": "echo",
            "type": "tamtree.set",
            "position": [200.0, 0.0],
            "params": {"fields": {"ok": True}},
        },
    ],
    "connections": [{"from_node": "hook", "to_node": "echo"}],
    "nodes_in_order": ["hook", "echo"],
}


def _crew_flow(agent_id: str) -> dict:
    return {
        "api_version": "tamtree.dev/v1",
        "flow_type": "crew",
        "nodes": [
            {
                "id": "lead",
                "type": "tamtree.agent",
                "position": [80.0, 160.0],
                "params": {"agent_id": agent_id},
            }
        ],
        "connections": [],
        "nodes_in_order": ["lead"],
    }


@events.test_start.add_listener
def _provision(environment: Environment, **_: object) -> None:
    """Register a workspace and publish the two load-target flows once, before
    the users start. Results are stashed on the environment for the users."""
    import httpx

    host = environment.host or "http://localhost:8000"
    suffix = uuid.uuid4().hex[:8]
    with httpx.Client(base_url=host, timeout=30.0) as c:
        registered = c.post(
            "/api/auth/register",
            headers=STUDIO,
            json={
                "name": "Load",
                "email": f"load-{suffix}@tamtree.test",
                "password": "load-pw-123456",
            },
        )
        registered.raise_for_status()
        # The session cookie is issued `Secure` whenever the server runs with
        # TAMTREE_ENV=prod (app.py: `secure_cookies=settings.env == "prod"`),
        # which is the Compose default. Browsers make an exception for
        # localhost; httpx correctly does not, so it stores the cookie and
        # never sends it back — every subsequent /api call 401s. Replay it as
        # an explicit header so the harness works against the shipped prod
        # shape over plain HTTP, which is what a pre-TLS single-server
        # deployment is.
        # SEC8: a secure deployment names it `__Host-tamtree_session`.
        name = next(
            (n for n in ("__Host-tamtree_session", "tamtree_session") if registered.cookies.get(n)),
            None,
        )
        if name is not None:
            c.headers["Cookie"] = f"{name}={registered.cookies.get(name)}"
        profile = c.post(
            "/api/models",
            headers=STUDIO,
            json={"name": "fake", "provider": "fake", "model": "fakemodel", "is_default": True},
        )
        profile.raise_for_status()
        agent = c.post(
            "/api/agents",
            headers=STUDIO,
            json={"name": "load-lead", "model_profile_id": profile.json()["id"]},
        )
        agent.raise_for_status()
        key = c.post(
            "/api/keys",
            headers=STUDIO,
            json={"name": "load", "scopes": ["run:flow", "read:runs", "write:flows"]},
        )
        key.raise_for_status()
        api_key = key.json()["key"]
        auth = {"Authorization": f"Bearer {api_key}"}

        path = f"load-{suffix}-{uuid.uuid4().hex}"
        webhook_def = dict(WEBHOOK_FLOW)
        webhook_def["nodes"] = [
            {**WEBHOOK_FLOW["nodes"][0], "params": {"path": path}},
            WEBHOOK_FLOW["nodes"][1],
        ]
        webhook = c.post(
            "/v1/flows", headers=auth, json={"name": f"wh-{suffix}", "definition": webhook_def}
        )
        webhook.raise_for_status()

        crew = c.post(
            "/v1/flows",
            headers=auth,
            json={"name": f"crew-{suffix}", "definition": _crew_flow(agent.json()["id"])},
        )
        crew.raise_for_status()

        # Activate both: /v1 publish stages a version, but triggers only
        # register (and the flow only serves webhooks/chat) once it is activated
        # via the studio surface. Uses the register session cookie + SEC-A4.
        for flow_id in (webhook.json()["id"], crew.json()["id"]):
            c.post(f"/api/flows/{flow_id}/activate", headers=STUDIO).raise_for_status()

    environment.tamtree = {  # type: ignore[attr-defined]
        "auth": auth,
        "webhook_path": path,
        "chat_flow_id": crew.json()["id"],
        "api_key": api_key,
        "started_at": time.time(),
    }


@events.quitting.add_listener
def _enforce_budgets(environment: Environment, **_: object) -> None:
    """Acceptance gate: no dropped runs (zero request failures) and p95 within
    budget. Sets a non-zero exit code so CI/`--headless` runs fail on breach."""
    stats = environment.stats.total
    p95 = stats.get_response_time_percentile(0.95)
    failed = False
    if stats.num_failures > 0:
        print(f"LOAD FAIL: {stats.num_failures} dropped requests")
        failed = True
    if p95 > P95_BUDGET_MS:
        print(f"LOAD FAIL: p95 {p95:.0f}ms > budget {P95_BUDGET_MS:.0f}ms")
        failed = True
    if failed:
        environment.process_exit_code = 1
    else:
        print(f"LOAD PASS: {stats.num_requests} requests, 0 failures, p95 {p95:.0f}ms")

    if SIZING_OUT:
        _write_sizing_dataset(environment)


def _write_sizing_dataset(environment: Environment) -> None:
    """P1.2: dump the run's shape as JSON for `sizing.py` to fold into the
    dataset. Deliberately runs *after* the budget check and never touches
    `process_exit_code` — sizing observes the gate, it does not participate."""
    cfg = getattr(environment, "tamtree", {})
    started = cfg.get("started_at")
    duration_s = (time.time() - started) if started else None

    def _entry(stats_entry: object, name: str) -> dict:
        s = stats_entry
        return {
            "name": name,
            "requests": s.num_requests,  # type: ignore[attr-defined]
            "failures": s.num_failures,  # type: ignore[attr-defined]
            "rps": round(s.total_rps, 2),  # type: ignore[attr-defined]
            "p50_ms": s.get_response_time_percentile(0.50),  # type: ignore[attr-defined]
            "p95_ms": s.get_response_time_percentile(0.95),  # type: ignore[attr-defined]
            "p99_ms": s.get_response_time_percentile(0.99),  # type: ignore[attr-defined]
            "avg_ms": round(s.avg_response_time, 1),  # type: ignore[attr-defined]
        }

    dataset = {
        "users": environment.runner.user_count if environment.runner else None,
        "duration_s": round(duration_s, 1) if duration_s else None,
        "budget_p95_ms": P95_BUDGET_MS,
        "total": _entry(environment.stats.total, "TOTAL"),
        "endpoints": [
            _entry(entry, name)
            for (name, _method), entry in sorted(environment.stats.entries.items())
        ],
        "webhook_path": cfg.get("webhook_path"),
        # Deliberately no credential. The provisioned API key is scoped to a
        # throwaway workspace, but a sizing dataset is a file people commit and
        # paste into issues — it has no business carrying anything key-shaped.
    }
    with open(SIZING_OUT, "w") as fh:
        json.dump(dataset, fh, indent=2)
    print(f"SIZING: wrote {SIZING_OUT}")


class WebhookUser(HttpUser):
    """~2/3 of users: fire-and-forget webhook runs."""

    weight = 2
    wait_time = between(0.1, 0.5)

    @task
    def fire(self) -> None:
        cfg = self.environment.tamtree  # type: ignore[attr-defined]
        self.client.post(
            f"/webhook/{cfg['webhook_path']}",
            json={"event": "load", "n": 1},
            name="/webhook/{path}",
        )


class ChatUser(HttpUser):
    """~1/3 of users: a durable chat session — open a conversation, then send
    messages on it."""

    weight = 1
    wait_time = between(0.5, 1.5)

    def on_start(self) -> None:
        cfg = self.environment.tamtree  # type: ignore[attr-defined]
        self._auth = cfg["auth"]
        resp = self.client.post(
            "/v1/conversations",
            headers=self._auth,
            json={"flow_id": cfg["chat_flow_id"]},
            name="/v1/conversations",
        )
        self._conversation_id = resp.json().get("id") if resp.status_code == 201 else None

    @task
    def say(self) -> None:
        if self._conversation_id is None:
            return
        self.client.post(
            f"/v1/conversations/{self._conversation_id}/message",
            headers=self._auth,
            json={"content": "hello"},
            name="/v1/conversations/{id}/message",
        )
