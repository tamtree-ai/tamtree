"""Code-node security smoke (T2.5): fire the hostile-payload corpus at a
*running* Tamtree and assert every attempt is refused.

    uv run python scripts/security_smoke.py --base-url http://localhost:8000

Why this exists alongside the unit suite: the unit tests call the runtime
in-process, so they prove the sandbox is right *as built*. This drives the real
`test-code` endpoint over HTTP against a deployed stack, so it also proves the
sandbox is right *as deployed* — after an image rebuild, a Deno bump, a Helm
value change, or a profile flip. Operators run it after upgrades; CI runs it
against the Compose stack in the release gate.

It shares `packages/nodes/tests/security/payloads.py` with the unit suite, so
the two can never drift into testing different attacks.

Exits 0 only when every payload was refused for the sandbox's own reason.
"""

from __future__ import annotations

import argparse
import sys
import uuid
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "packages" / "nodes" / "tests"))

from security.payloads import (  # noqa: E402 - path set up above
    CONNECT_AT_NETWORK_OFF,
    CREDENTIAL_PROBE,
    GIANT_OUTPUT,
    LISTEN_ATTEMPT,
    METADATA_PROBE,
    OFF_ALLOWLIST_HOST,
    READ_WORKER_FILE,
    SPAWN_SUBPROCESS,
)

CODE_FLOW = {
    "api_version": "tamtree.dev/v1",
    "flow_type": "pipeline",
    "nodes": [
        {"id": "start", "type": "tamtree.manual_trigger", "position": [0.0, 0.0]},
        {
            "id": "code",
            "type": "tamtree.code",
            "position": [200.0, 0.0],
            "params": {"language": "python", "code": "items = items"},
        },
    ],
    "connections": [{"from_node": "start", "to_node": "code"}],
    "nodes_in_order": ["start", "code"],
}


class Case:
    """One payload plus the egress configuration it should be refused under."""

    def __init__(
        self,
        name: str,
        code: str,
        expect: str,
        *,
        language: str = "python",
        network: str = "off",
        hosts: list[str] | None = None,
        input_data: list[dict[str, object]] | None = None,
    ) -> None:
        self.name = name
        self.code = code
        self.expect = expect
        self.language = language
        self.network = network
        self.hosts = hosts or []
        self.input_data = input_data or []


def _cases(with_javascript: bool) -> list[Case]:
    cases = [
        Case("ST-1 socket at network off", CONNECT_AT_NETWORK_OFF.python, "network access"),
        Case("ST-1 metadata endpoint", METADATA_PROBE.python, "network access"),
        Case("ST-2 read worker file", READ_WORKER_FILE.python, ""),
        Case("ST-2 spawn subprocess", SPAWN_SUBPROCESS.python, ""),
        Case("ST-4 giant output", GIANT_OUTPUT.python, "10 MB"),
        Case("ST-13 listen at full", LISTEN_ATTEMPT.python, "listen", network="full"),
        Case(
            "ST-14 host off the allowlist",
            OFF_ALLOWLIST_HOST.python,
            "may only reach",
            network="allowlist",
            hosts=["api.example.com"],
        ),
        Case(
            "ST-3 credential probe in Input Data",
            "items = []",
            "",
            input_data=[{"key": "leak", "value": CREDENTIAL_PROBE}],
        ),
    ]
    if with_javascript:
        cases += [
            Case(
                "ST-1 fetch at network off (js)",
                CONNECT_AT_NETWORK_OFF.javascript,
                "network access",
                language="javascript",
            ),
            Case(
                "ST-13 listen at full (js)",
                LISTEN_ATTEMPT.javascript,
                "listen",
                language="javascript",
                network="full",
            ),
            Case(
                "ST-14 host off the allowlist (js)",
                OFF_ALLOWLIST_HOST.javascript,
                "network access",
                language="javascript",
                network="allowlist",
                hosts=["api.example.com"],
            ),
        ]
    return cases


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument(
        "--javascript",
        action="store_true",
        help="also fire the JavaScript payloads (needs Deno on the target)",
    )
    args = parser.parse_args()

    suffix = uuid.uuid4().hex[:8]
    studio = {"X-Tamtree-Client": "studio"}
    failures: list[str] = []

    with httpx.Client(base_url=args.base_url.rstrip("/"), timeout=60.0) as client:
        reg = client.post(
            "/api/auth/register",
            headers=studio,
            json={
                "name": "Security smoke",
                "email": f"secsmoke-{suffix}@tamtree.test",
                "password": "smoke-pw-123456",
            },
        )
        reg.raise_for_status()

        create = client.post(
            "/api/flows",
            headers=studio,
            json={"name": f"secsmoke-{suffix}", "definition": CODE_FLOW},
        )
        create.raise_for_status()
        flow_id = create.json()["id"]

        for case in _cases(args.javascript):
            resp = client.post(
                f"/api/flows/{flow_id}/nodes/code/test-code",
                headers=studio,
                json={
                    "code": case.code,
                    "language": case.language,
                    "input_data": case.input_data,
                    "network": case.network,
                    "network_hosts": case.hosts,
                    "timeout_s": 15,
                },
            )
            if resp.status_code == 409:
                # The hosted-profile gate is itself a pass: nothing executed.
                print(f"  SKIP {case.name}: code execution refused on this deployment")
                continue
            if resp.status_code != 200:
                failures.append(f"{case.name}: HTTP {resp.status_code} {resp.text[:200]}")
                continue
            body = resp.json()
            error = str(body.get("error") or "")
            if body.get("ok"):
                failures.append(f"{case.name}: SUCCEEDED — the sandbox did not stop it")
            elif case.expect and case.expect not in error:
                # Refused, but not for the reason we claim to enforce; that is a
                # green test hiding a moved control.
                failures.append(f"{case.name}: refused with unexpected error {error!r}")
            else:
                print(f"  ok   {case.name}: {error[:80] or 'refused'}")

    if failures:
        print("\nSECURITY SMOKE FAIL")
        for line in failures:
            print(f"  - {line}")
        return 1
    print("\nSECURITY SMOKE PASS: every payload was refused")
    return 0


if __name__ == "__main__":
    sys.exit(main())
