"""Deployment smoke: drive a real flow run against a *running* Tamtree
instance over HTTP — the Compose and kind/Helm CI jobs both point this at their
API. It exercises the whole path (studio auth → /v1 key → publish → Temporal
worker → object store → run) end to end, on the deterministic FakeModel-free
pipeline nodes so it needs no model credentials.

    uv run python scripts/deploy_smoke.py --base-url http://localhost:8000

Exits 0 only when the run reaches `succeeded`.
"""

from __future__ import annotations

import argparse
import sys
import time
import uuid
from typing import Any

import httpx

# A trivial published-and-runnable pipeline: manual trigger → set a field. No
# model profile required, terminates in well under a second.
SMOKE_FLOW = {
    "api_version": "tamtree.dev/v1",
    "flow_type": "pipeline",
    "nodes": [
        {"id": "start", "type": "tamtree.manual_trigger", "position": [0.0, 0.0]},
        {
            "id": "greet",
            "type": "tamtree.set",
            "position": [200.0, 0.0],
            "params": {"fields": {"greeting": "hello"}},
        },
    ],
    "connections": [{"from_node": "start", "to_node": "greet"}],
    "nodes_in_order": ["start", "greet"],
}

#: `--code` appends a network-off Code step. It succeeds only where code runs
#: isolated: on the shipped Compose stack that
#: means the `code-exec` service is up and reachable from the app.
CODE_NODE = {
    "id": "compute",
    "type": "tamtree.code",
    "position": [400.0, 0.0],
    "params": {
        "language": "python",
        "code": "items = [{'json': {'sum': sum(range(10))}} for _ in items]",
    },
}


def smoke_flow(*, with_code: bool) -> dict[str, Any]:
    if not with_code:
        return SMOKE_FLOW
    return {
        **SMOKE_FLOW,
        "nodes": [*SMOKE_FLOW["nodes"], CODE_NODE],
        "connections": [
            *SMOKE_FLOW["connections"],
            {"from_node": "greet", "to_node": "compute"},
        ],
        "nodes_in_order": [*SMOKE_FLOW["nodes_in_order"], "compute"],
    }


TERMINAL = {"succeeded", "failed", "cancelled", "canceled", "error"}


def _status(payload: dict) -> str:
    # run_flow returns a RunDetail ({run: {...}}); get_run returns a RunOut.
    run = payload.get("run", payload)
    return str(run.get("status", "")).lower()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--timeout", type=float, default=120.0, help="run poll budget (s)")
    parser.add_argument(
        "--insecure",
        action="store_true",
        help=(
            "skip TLS verification — for smoking the production overlay with "
            "DOMAIN=localhost, where Caddy issues from its own internal CA"
        ),
    )
    parser.add_argument(
        "--code",
        action="store_true",
        help="also run a network-off Code step (needs the code-exec service)",
    )
    parser.add_argument("--email", help="account to use (default: a fresh random one)")
    parser.add_argument(
        "--login",
        action="store_true",
        help=(
            "log in to an existing --email account instead of registering one: "
            "after the first account, sign-up is by invitation only"
        ),
    )
    args = parser.parse_args()
    if args.login and not args.email:
        parser.error("--login needs --email")
    base = args.base_url.rstrip("/")

    suffix = uuid.uuid4().hex[:8]
    email = args.email or f"smoke-{suffix}@tamtree.test"
    # Mutating /api requests must carry the studio-client header.
    studio = {"X-Tamtree-Client": "studio"}
    with httpx.Client(base_url=base, timeout=30.0, verify=not args.insecure) as client:
        # 1. Register a fresh workspace, or log in to an existing one (either
        #    sets the studio session cookie).
        if args.login:
            reg = client.post(
                "/api/auth/login",
                headers=studio,
                json={"email": email, "password": "smoke-pw-123456"},
            )
        else:
            reg = client.post(
                "/api/auth/register",
                headers=studio,
                json={"name": "Smoke", "email": email, "password": "smoke-pw-123456"},
            )
        reg.raise_for_status()
        print(f"{'logged in as' if args.login else 'registered'} {email}")

        # The session cookie is issued `Secure` whenever TAMTREE_ENV=prod, which
        # is the shipped Compose default — so an HTTP client will not send it
        # back over plain http://, and every authenticated call below 401s.
        # Browsers do not have this problem against the quickstart, because they
        # treat localhost as a secure context and store Secure cookies there
        # anyway; a non-browser client applies the rule literally.
        #
        # Carrying the cookie in an explicit header reproduces the browser's
        # behaviour rather than working around the server's: it keeps this smoke
        # pointed at the shipped default (prod) instead of quietly re-testing a
        # dev configuration nobody ships.
        #
        # Under prod the cookie is also named `__Host-tamtree_session` (see
        # `auth.SECURE_SESSION_COOKIE`); dev keeps `tamtree_session`. Look for
        # either and send it back under the name it was issued with.
        for cookie_name in ("__Host-tamtree_session", "tamtree_session"):
            session = reg.cookies.get(cookie_name) or client.cookies.get(cookie_name)
            if session:
                studio["Cookie"] = f"{cookie_name}={session}"
                break

        # 2. Mint a /v1 API key (studio-session authenticated, one-time plaintext).
        key_resp = client.post(
            "/api/keys",
            headers=studio,
            json={"name": "smoke", "scopes": ["run:flow", "read:runs", "write:flows"]},
        )
        key_resp.raise_for_status()
        api_key = key_resp.json()["key"]
        auth = {"Authorization": f"Bearer {api_key}"}
        print("minted /v1 key")

        # 3. Create + publish v1 in one call (ungated workspace ⇒ runnable).
        create = client.post(
            "/v1/flows",
            headers=auth,
            json={"name": f"smoke-{suffix}", "definition": smoke_flow(with_code=args.code)},
        )
        create.raise_for_status()
        flow_id = create.json()["id"]
        print(f"created + published flow {flow_id}")

        # 4. Run it. 200 ⇒ already terminal within the sync window; 202 ⇒ poll.
        run = client.post(f"/v1/flows/{flow_id}/run", headers=auth)
        run.raise_for_status()
        run_id = _status_and_id(run.json())
        status = _status(run.json())
        print(f"run {run_id} started (status={status or 'queued'})")

        # 5. Poll to a terminal status.
        deadline = time.monotonic() + args.timeout
        while status not in TERMINAL:
            if time.monotonic() > deadline:
                print(f"TIMEOUT: run {run_id} still {status!r} after {args.timeout}s")
                return 1
            time.sleep(1.0)
            poll = client.get(f"/v1/runs/{run_id}", headers=auth)
            poll.raise_for_status()
            status = _status(poll.json())

    if status == "succeeded":
        print(f"SMOKE PASS: run {run_id} succeeded")
        return 0
    print(f"SMOKE FAIL: run {run_id} ended {status!r}")
    return 1


def _status_and_id(payload: dict) -> str:
    run = payload.get("run", payload)
    return str(run["id"])


if __name__ == "__main__":
    sys.exit(main())
